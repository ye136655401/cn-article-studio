#!/usr/bin/env python3
"""Create and maintain interactive or scheduled-auto article-studio runs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any


STAGES = [
    "topic",
    "brief",
    "outline",
    "materials",
    "research",
    "draft",
    "review",
    "delivery",
    "complete",
]
GATES = ["topic", "brief", "outline", "materials"]
EXECUTION_MODES = ["interactive", "scheduled-auto"]
MATERIAL_STATUSES = ["pending", "received", "verified", "needs-redo", "waived"]
PROVIDERS = ["user", "public", "generated"]
COVER_MATERIAL_ID = "cover-hero"
COVER_DEFAULT_WIDTH = 900
COVER_DEFAULT_HEIGHT = 383
TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "assets" / "task-templates"
POLICY_HEADINGS = [
    "账号定位与目标读者",
    "允许的主题",
    "禁止与高风险主题",
    "来源与事实标准",
    "素材与版权边界",
    "自动决策规则",
    "交付与发布边界",
]


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def fail(message: str, code: int = 2) -> None:
    print(f"错误：{message}", file=sys.stderr)
    raise SystemExit(code)


def abs_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


def read_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        fail(f"找不到文件：{path}")
    except json.JSONDecodeError as exc:
        fail(f"JSON 无法解析：{path}（{exc}）")
    if not isinstance(data, dict):
        fail(f"JSON 顶层必须是对象：{path}")
    return data


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data_to_write = dict(data)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        json.dump(data_to_write, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_name = handle.name
    os.replace(temp_name, path)


def state_path(run_dir: Path) -> Path:
    return run_dir / "state.json"


def materials_path(run_dir: Path) -> Path:
    return run_dir / "materials.json"


def image_dimensions(path: Path) -> tuple[int, int] | None:
    """Read PNG/JPEG dimensions without adding a third-party dependency."""
    try:
        with path.open("rb") as handle:
            header = handle.read(24)
            if header.startswith(b"\x89PNG\r\n\x1a\n") and len(header) >= 24:
                return (
                    int.from_bytes(header[16:20], "big"),
                    int.from_bytes(header[20:24], "big"),
                )
            if not header.startswith(b"\xff\xd8"):
                return None
            handle.seek(2)
            while True:
                marker_prefix = handle.read(1)
                if not marker_prefix:
                    return None
                if marker_prefix != b"\xff":
                    continue
                marker = handle.read(1)
                while marker == b"\xff":
                    marker = handle.read(1)
                if not marker or marker in {b"\xd8", b"\xd9"}:
                    continue
                size_raw = handle.read(2)
                if len(size_raw) != 2:
                    return None
                segment_size = int.from_bytes(size_raw, "big")
                if segment_size < 2:
                    return None
                if marker[0] in {
                    0xC0,
                    0xC1,
                    0xC2,
                    0xC3,
                    0xC5,
                    0xC6,
                    0xC7,
                    0xC9,
                    0xCA,
                    0xCB,
                    0xCD,
                    0xCE,
                    0xCF,
                }:
                    payload = handle.read(5)
                    if len(payload) != 5:
                        return None
                    return (
                        int.from_bytes(payload[3:5], "big"),
                        int.from_bytes(payload[1:3], "big"),
                    )
                handle.seek(segment_size - 2, os.SEEK_CUR)
    except OSError:
        return None


def cover_validation(
    run_dir: Path, materials: dict[str, Any]
) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate the dedicated WeChat cover required by state version 3+ runs."""
    item = next(
        (entry for entry in materials.get("items", []) if entry.get("id") == COVER_MATERIAL_ID),
        None,
    )
    if item is None:
        return None, [f"缺少专用封面素材：{COVER_MATERIAL_ID}"]
    errors: list[str] = []
    if not item.get("required") or item.get("ready_by") != "delivery":
        errors.append(f"{COVER_MATERIAL_ID} 必须标记为交付阶段必要素材")
    if item.get("status") != "verified":
        errors.append(f"{COVER_MATERIAL_ID} 尚未生成并核验")
    raw_path = str(item.get("path") or "").strip()
    if not raw_path:
        errors.append(f"{COVER_MATERIAL_ID} 缺少本地封面路径")
        return None, errors
    if re.match(r"^[a-z][a-z0-9+.-]*://", raw_path, re.I):
        errors.append(f"{COVER_MATERIAL_ID} 必须交付本地图片，不能只记录 URL")
        return None, errors
    cover_path = Path(raw_path).expanduser()
    if not cover_path.is_absolute():
        cover_path = run_dir / cover_path
    cover_path = cover_path.resolve()
    if not cover_path.is_file():
        errors.append(f"专用封面文件不存在：{cover_path}")
        return None, errors
    dimensions = image_dimensions(cover_path)
    if dimensions is None:
        errors.append(f"专用封面必须为可识别的 PNG 或 JPEG：{cover_path}")
        return None, errors
    width, height = dimensions
    ratio = width / height if height else 0
    target_ratio = COVER_DEFAULT_WIDTH / COVER_DEFAULT_HEIGHT
    if width < COVER_DEFAULT_WIDTH or height < COVER_DEFAULT_HEIGHT:
        errors.append(
            f"专用封面尺寸过小：{width}×{height}；默认至少 {COVER_DEFAULT_WIDTH}×{COVER_DEFAULT_HEIGHT}"
        )
    if abs(ratio - target_ratio) > 0.08:
        errors.append(
            f"专用封面比例不适合公众号主封面：{width}×{height}；默认采用 {COVER_DEFAULT_WIDTH}×{COVER_DEFAULT_HEIGHT}"
        )
    try:
        relative_cover_path = cover_path.relative_to(run_dir).as_posix()
    except ValueError:
        errors.append(f"专用封面必须保存在任务目录内：{cover_path}")
        relative_cover_path = os.path.relpath(cover_path, run_dir)
    details = {
        "material_id": COVER_MATERIAL_ID,
        "path": relative_cover_path,
        "width": width,
        "height": height,
        "status": item.get("status"),
    }
    return details, errors


def execution_mode(state: dict[str, Any]) -> str:
    return str(state.get("execution_mode") or "interactive")


def gate_satisfied(gate: dict[str, Any]) -> bool:
    return bool(gate.get("approved"))


def policy_fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_policy(path: Path) -> str:
    if not path.is_file():
        fail(f"scheduled-auto 政策文件不存在：{path}")
    content = path.read_text(encoding="utf-8").strip()
    if "<!-- FILL:" in content:
        fail(f"scheduled-auto 政策文件仍有 FILL 标记：{path}")
    missing = [heading for heading in POLICY_HEADINGS if f"## {heading}" not in content]
    if missing:
        fail("scheduled-auto 政策文件缺少章节：" + "、".join(missing))
    if len(content) < 400:
        fail("scheduled-auto 政策文件内容过短，无法形成可审计的编辑边界")
    return policy_fingerprint(path)


def bound_policy_error(state: dict[str, Any]) -> str | None:
    if execution_mode(state) != "scheduled-auto":
        return "当前任务不是 scheduled-auto 模式"
    raw = state.get("policy_path")
    if not raw:
        return "scheduled-auto 任务缺少 policy_path"
    path = abs_path(str(raw))
    if not path.is_file():
        return f"scheduled-auto 政策文件不存在：{path}"
    content = path.read_text(encoding="utf-8").strip()
    if "<!-- FILL:" in content:
        return f"scheduled-auto 政策文件仍有 FILL 标记：{path}"
    missing = [heading for heading in POLICY_HEADINGS if f"## {heading}" not in content]
    if missing:
        return "scheduled-auto 政策文件缺少章节：" + "、".join(missing)
    if len(content) < 400:
        return "scheduled-auto 政策文件内容过短，无法形成可审计的编辑边界"
    current = policy_fingerprint(path)
    if current != state.get("policy_fingerprint"):
        return "scheduled-auto 政策文件已在任务创建后变更；请创建新任务，不能静默沿用旧决策"
    return None


def validate_bound_policy(state: dict[str, Any]) -> Path:
    problem = bound_policy_error(state)
    if problem:
        fail(problem)
    path = abs_path(str(state["policy_path"]))
    return path


def empty_gate() -> dict[str, Any]:
    return {
        "approved": False,
        "approved_at": None,
        "approval_kind": "pending",
        "note": "",
        "evidence": [],
    }


def read_state(run_value: str) -> tuple[Path, dict[str, Any]]:
    run_dir = abs_path(run_value)
    return run_dir, read_json(state_path(run_dir))


def save_state(run_dir: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = now_iso()
    write_json(state_path(run_dir), state)


def slugify(text: str) -> str:
    normalized = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", text.strip())
    normalized = re.sub(r"-+", "-", normalized).strip("-").lower()
    return normalized[:48] or "article"


def render_template(name: str, destination: Path, values: dict[str, str]) -> None:
    source = TEMPLATE_DIR / name
    if not source.is_file():
        fail(f"模板缺失：{source}")
    content = source.read_text(encoding="utf-8")
    for key, value in values.items():
        content = content.replace("{{" + key + "}}", value)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content, encoding="utf-8")


def next_run_dir(root: Path, title: str) -> tuple[str, Path]:
    prefix = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = f"{prefix}-{slugify(title)}"
    candidate = root / base
    suffix = 2
    while candidate.exists():
        candidate = root / f"{base}-{suffix}"
        suffix += 1
    return candidate.name, candidate


def command_init(args: argparse.Namespace) -> None:
    policy_path: Path | None = None
    policy_hash: str | None = None
    if args.execution_mode == "scheduled-auto":
        if not args.policy:
            fail("scheduled-auto 初始化必须提供 --policy")
        policy_path = abs_path(args.policy)
        policy_hash = validate_policy(policy_path)
    elif args.policy:
        fail("interactive 模式不接受 --policy；只有 scheduled-auto 使用预授权政策")

    root = abs_path(args.root)
    root.mkdir(parents=True, exist_ok=True)
    profile = root / "profile.md"
    if not profile.exists():
        render_template("profile.md", profile, {})

    run_id, run_dir = next_run_dir(root, args.title)
    run_dir.mkdir(parents=True)
    (run_dir / "images").mkdir()
    (run_dir / "platforms").mkdir()

    values = {"TITLE": args.title, "RUN_ID": run_id}
    for name in [
        "topic-candidates.md",
        "brief.md",
        "outline.md",
        "sources.md",
        "draft.md",
        "article.md",
        "review-report.md",
    ]:
        render_template(name, run_dir / name, values)
    render_template("toutiao.md", run_dir / "platforms" / "toutiao.md", values)

    created = now_iso()
    state = {
        "version": 3,
        "run_id": run_id,
        "title": args.title,
        "mode": args.mode,
        "execution_mode": args.execution_mode,
        "policy_path": str(policy_path) if policy_path else None,
        "policy_fingerprint": policy_hash,
        "stage": "topic",
        "status": "active",
        "created_at": created,
        "updated_at": created,
        "gates": {name: empty_gate() for name in GATES},
        "files": {
            "profile": os.path.relpath(profile, run_dir),
            "topic_candidates": "topic-candidates.md",
            "brief": "brief.md",
            "outline": "outline.md",
            "materials": "material-manifest.md",
            "sources": "sources.md",
            "draft": "draft.md",
            "article": "article.md",
            "review": "review-report.md",
            "decision_log": "decision-log.md",
            "toutiao": "platforms/toutiao.md",
        },
    }
    write_json(state_path(run_dir), state)
    materials = {
        "version": 2,
        "updated_at": created,
        "items": [
            {
                "id": COVER_MATERIAL_ID,
                "section": "平台封面",
                "description": "每篇文章配套生成的独立最优封面；承接标题核心冲突与读者利益，不得用正文信息图直接替代",
                "required": True,
                "ready_by": "delivery",
                "provider": "generated",
                "specs": "PNG/JPEG；公众号默认至少 900×383；缩略图文字可读；同时交付其他平台时按其当前要求导出变体",
                "privacy": "不得出现账号、联系人、密钥、内部路径或未授权人物",
                "copyright": "记录生成方式与外部素材授权，不冒充真实截图或现场照片",
                "status": "pending",
                "path": "",
                "note": "先随大纲确定封面短标题与单一主视觉，定稿后生成、视觉验收并标记 verified",
                "updated_at": created,
            }
        ],
    }
    write_json(materials_path(run_dir), materials)
    render_material_manifest(run_dir, materials, args.title)
    render_decision_log(run_dir, state)
    print(run_dir)


def command_policy_init(args: argparse.Namespace) -> None:
    destination = abs_path(args.path)
    if destination.exists():
        fail(f"政策文件已存在，不覆盖：{destination}")
    render_template("scheduled-auto-policy.md", destination, {})
    print(destination)


def format_gate(name: str, gate: dict[str, Any]) -> str:
    mark = "✓" if gate_satisfied(gate) else "·"
    kind = str(gate.get("approval_kind") or "legacy-user-confirmed")
    kind_label = {
        "user-confirmed": "用户确认",
        "scheduled-auto-policy": "机器政策决策",
        "pending": "待决策",
        "legacy-user-confirmed": "旧版用户确认",
    }.get(kind, kind)
    note = f" — {gate.get('note')}" if gate.get("note") else ""
    return f"  {mark} {name} [{kind_label}]{note}"


def command_status(args: argparse.Namespace) -> None:
    run_dir, state = read_state(args.run)
    materials = read_json(materials_path(run_dir))
    required = [
        item
        for item in materials.get("items", [])
        if item.get("required") and item.get("ready_by", "materials") == "materials"
    ]
    delivery_required = [
        item
        for item in materials.get("items", [])
        if item.get("required") and item.get("ready_by", "materials") == "delivery"
    ]
    ready_statuses = (
        {"verified"}
        if execution_mode(state) == "scheduled-auto"
        else {"verified", "waived"}
    )
    ready = [
        item
        for item in required
        if item.get("status") in ready_statuses
    ]
    delivery_ready = [item for item in delivery_required if item.get("status") == "verified"]
    if args.json:
        payload = dict(state)
        payload["run_dir"] = str(run_dir)
        payload["materials_summary"] = {
            "total": len(materials.get("items", [])),
            "required": len(required),
            "required_ready": len(ready),
            "delivery_required": len(delivery_required),
            "delivery_required_ready": len(delivery_ready),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    print(f"任务：{state.get('title')} ({state.get('run_id')})")
    print(f"目录：{run_dir}")
    print(
        f"入口：{state.get('mode')}  执行模式：{execution_mode(state)}  "
        f"阶段：{state.get('stage')}  状态：{state.get('status')}"
    )
    print("闸门：")
    for name in GATES:
        print(format_gate(name, state.get("gates", {}).get(name, {})))
    print(f"写作必要素材：{len(ready)}/{len(required)} 已核验或豁免")
    print(f"交付必要素材：{len(delivery_ready)}/{len(delivery_required)} 已核验")


def command_list(args: argparse.Namespace) -> None:
    root = abs_path(args.root)
    if not root.exists():
        fail(f"任务根目录不存在：{root}")
    rows = []
    for path in sorted(root.iterdir(), reverse=True):
        if not path.is_dir() or not state_path(path).is_file():
            continue
        state = read_json(state_path(path))
        rows.append(
            {
                "run_id": state.get("run_id"),
                "title": state.get("title"),
                "stage": state.get("stage"),
                "status": state.get("status"),
                "execution_mode": execution_mode(state),
                "updated_at": state.get("updated_at"),
                "path": str(path),
            }
        )
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    if not rows:
        print("没有文章任务。")
        return
    for row in rows:
        print(
            f"{row['run_id']}  [{row['execution_mode']}/{row['stage']}/{row['status']}]  "
            f"{row['title']}\n  {row['path']}"
        )


def command_title(args: argparse.Namespace) -> None:
    run_dir, state = read_state(args.run)
    if gate_satisfied(state.get("gates", {}).get("topic", {})):
        fail("选题已经确认；如需改变选题，先撤销 topic 闸门")
    state["title"] = args.set.strip()
    if not state["title"]:
        fail("标题不能为空")
    save_state(run_dir, state)
    command_status(argparse.Namespace(run=str(run_dir), json=False))


def file_has_fill_marker(path: Path) -> bool:
    if not path.is_file():
        return True
    return "<!-- FILL:" in path.read_text(encoding="utf-8")


def incomplete_required_materials(
    materials: dict[str, Any],
    execution: str = "interactive",
    ready_by: str = "materials",
) -> list[dict[str, Any]]:
    ready_statuses = {"verified"} if execution == "scheduled-auto" else {"verified", "waived"}
    return [
        item
        for item in materials.get("items", [])
        if item.get("required")
        and item.get("ready_by", "materials") == ready_by
        and item.get("status") not in ready_statuses
    ]


def normalize_evidence(run_dir: Path, values: list[str]) -> list[str]:
    normalized: list[str] = []
    for value in values:
        candidate = Path(value)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (run_dir / candidate).resolve()
        try:
            relative = resolved.relative_to(run_dir)
        except ValueError:
            fail(f"自动闸门证据必须位于任务目录内：{value}")
        if not resolved.is_file():
            fail(f"自动闸门证据不存在：{resolved}")
        if len(resolved.read_text(encoding="utf-8").strip()) < 40:
            fail(f"自动闸门证据内容过短：{resolved}")
        normalized.append(relative.as_posix())
    return sorted(set(normalized))


def render_decision_log(run_dir: Path, state: dict[str, Any]) -> None:
    mode = execution_mode(state)
    lines = [
        f"# 决策记录：{state.get('title', '')}",
        "",
        f"- 执行模式：`{mode}`",
        f"- 绑定政策：{state.get('policy_path') or '不适用'}",
        f"- 政策指纹：{state.get('policy_fingerprint') or '不适用'}",
        "",
        "## 闸门记录",
        "",
        "| 闸门 | 状态 | 决策类型 | 时间 | 说明 | 证据 |",
        "|---|---|---|---|---|---|",
    ]
    for name in GATES:
        gate = state.get("gates", {}).get(name, {})
        evidence = "<br>".join(str(item) for item in gate.get("evidence", []))
        lines.append(
            "| "
            + " | ".join(
                [
                    name,
                    "通过" if gate_satisfied(gate) else "待决策",
                    md_cell(gate.get("approval_kind") or "pending"),
                    md_cell(gate.get("approved_at")),
                    md_cell(gate.get("note")),
                    md_cell(evidence),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "> `scheduled-auto-policy` 表示依据已绑定编辑政策作出的机器决策，不代表用户对本次具体内容逐项确认。",
            "",
        ]
    )
    (run_dir / "decision-log.md").write_text("\n".join(lines), encoding="utf-8")


def command_gate(args: argparse.Namespace) -> None:
    run_dir, state = read_state(args.run)
    if execution_mode(state) != "interactive":
        fail("scheduled-auto 任务不能使用人工 gate 命令；请使用 auto-gate 记录机器政策决策")
    gates = state.setdefault("gates", {})
    for name in GATES:
        gates.setdefault(name, empty_gate())
    index = GATES.index(args.name)

    if args.approve:
        for previous in GATES[:index]:
            if not gate_satisfied(gates[previous]):
                fail(f"必须先由用户确认 {previous} 闸门")
        if not args.note.strip():
            fail("批准闸门必须用 --note 记录用户的明确确认")
        if args.name == "brief" and file_has_fill_marker(run_dir / "brief.md"):
            fail("brief.md 仍有 FILL 标记，先完成任务书")
        if args.name == "outline" and file_has_fill_marker(run_dir / "outline.md"):
            fail("outline.md 仍有 FILL 标记，先完成大纲")
        if args.name == "materials":
            materials = read_json(materials_path(run_dir))
            incomplete = incomplete_required_materials(materials)
            if incomplete:
                ids = ", ".join(str(item.get("id")) for item in incomplete)
                fail(f"必要素材尚未核验或豁免：{ids}")
        gates[args.name] = {
            "approved": True,
            "approved_at": now_iso(),
            "approval_kind": "user-confirmed",
            "note": args.note.strip(),
            "evidence": [],
        }
        next_stage = {
            "topic": "brief",
            "brief": "outline",
            "outline": "materials",
            "materials": "research",
        }[args.name]
        current_stage = state.get("stage", "topic")
        if current_stage not in STAGES or STAGES.index(current_stage) < STAGES.index(next_stage):
            state["stage"] = next_stage
    else:
        for name in GATES[index:]:
            gates[name] = empty_gate()
        state["stage"] = args.name

    save_state(run_dir, state)
    render_decision_log(run_dir, state)
    command_status(argparse.Namespace(run=str(run_dir), json=False))


def command_auto_gate(args: argparse.Namespace) -> None:
    run_dir, state = read_state(args.run)
    validate_bound_policy(state)
    gates = state.setdefault("gates", {})
    for name in GATES:
        gates.setdefault(name, empty_gate())
    index = GATES.index(args.name)

    if args.pass_gate:
        for previous in GATES[:index]:
            if not gate_satisfied(gates[previous]):
                fail(f"必须先完成 {previous} 自动闸门")
        if not args.note.strip():
            fail("自动闸门必须用 --note 记录机器决策理由")
        required_file = {
            "topic": "topic-candidates.md",
            "brief": "brief.md",
            "outline": "outline.md",
            "materials": "material-manifest.md",
        }[args.name]
        evidence = normalize_evidence(run_dir, args.evidence or [])
        if required_file not in evidence:
            fail(f"{args.name} 自动闸门证据必须包含 {required_file}")
        if args.name == "topic" and not meaningful_file(
            run_dir / "topic-candidates.md", "决策类型：待确认"
        ):
            fail("topic-candidates.md 尚未记录最终机器政策决策")
        if args.name == "brief" and file_has_fill_marker(run_dir / "brief.md"):
            fail("brief.md 仍有 FILL 标记，先完成任务书")
        if args.name == "outline" and file_has_fill_marker(run_dir / "outline.md"):
            fail("outline.md 仍有 FILL 标记，先完成大纲")
        if args.name == "materials":
            materials = read_json(materials_path(run_dir))
            incomplete = incomplete_required_materials(materials, "scheduled-auto")
            if incomplete:
                ids = ", ".join(str(item.get("id")) for item in incomplete)
                fail(f"scheduled-auto 必要素材必须 verified，不能自动豁免：{ids}")
        gates[args.name] = {
            "approved": True,
            "approved_at": now_iso(),
            "approval_kind": "scheduled-auto-policy",
            "note": args.note.strip(),
            "evidence": evidence,
        }
        next_stage = {
            "topic": "brief",
            "brief": "outline",
            "outline": "materials",
            "materials": "research",
        }[args.name]
        current_stage = state.get("stage", "topic")
        if current_stage not in STAGES or STAGES.index(current_stage) < STAGES.index(next_stage):
            state["stage"] = next_stage
    else:
        for name in GATES[index:]:
            gates[name] = empty_gate()
        state["stage"] = args.name

    save_state(run_dir, state)
    render_decision_log(run_dir, state)
    command_status(argparse.Namespace(run=str(run_dir), json=False))


def requirements_for_stage(stage: str) -> list[str]:
    index = STAGES.index(stage)
    if index <= STAGES.index("topic"):
        return []
    if index <= STAGES.index("brief"):
        return ["topic"]
    if index <= STAGES.index("outline"):
        return ["topic", "brief"]
    if index <= STAGES.index("materials"):
        return ["topic", "brief", "outline"]
    return GATES


def command_stage(args: argparse.Namespace) -> None:
    run_dir, state = read_state(args.run)
    for gate_name in requirements_for_stage(args.set):
        if not gate_satisfied(state.get("gates", {}).get(gate_name, {})):
            fail(f"进入 {args.set} 前必须确认 {gate_name} 闸门")
    state["stage"] = args.set
    state["status"] = "completed" if args.set == "complete" else "active"
    save_state(run_dir, state)
    command_status(argparse.Namespace(run=str(run_dir), json=False))


def material_id(items: list[dict[str, Any]]) -> str:
    maximum = 0
    for item in items:
        match = re.fullmatch(r"M(\d+)", str(item.get("id", "")))
        if match:
            maximum = max(maximum, int(match.group(1)))
    return f"M{maximum + 1:03d}"


def md_cell(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", "<br>")


def render_material_manifest(
    run_dir: Path, materials: dict[str, Any], title: str | None = None
) -> None:
    if title is None:
        title = read_json(state_path(run_dir)).get("title", "")
    lines = [
        f"# 素材清单：{title}",
        "",
        "| 编号 | 章节 | 素材与用途 | 必要性 | 提供方 | 规格 | 隐私/版权 | 状态 | 路径或 URL | 备注 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for item in materials.get("items", []):
        privacy_copyright = "；".join(
            part
            for part in [item.get("privacy", ""), item.get("copyright", "")]
            if part
        )
        lines.append(
            "| "
            + " | ".join(
                [
                    md_cell(item.get("id")),
                    md_cell(item.get("section")),
                    md_cell(item.get("description")),
                    (
                        "交付必须"
                        if item.get("required") and item.get("ready_by") == "delivery"
                        else "写作必须"
                        if item.get("required")
                        else "可选"
                    ),
                    md_cell(item.get("provider")),
                    md_cell(item.get("specs")),
                    md_cell(privacy_copyright),
                    md_cell(item.get("status")),
                    md_cell(item.get("path")),
                    md_cell(item.get("note")),
                ]
            )
            + " |"
        )
    if not materials.get("items"):
        lines.append("| — | — | 暂无；请根据已确认大纲逐项添加 | — | — | — | — | — | — | — |")
    lines.extend(
        [
            "",
            "> 状态说明：pending 待提供；received 已收到；verified 已核验；needs-redo 需重做；waived 仅限 interactive 模式下用户明确豁免。scheduled-auto 的必要素材必须 verified。",
            "",
        ]
    )
    (run_dir / "material-manifest.md").write_text("\n".join(lines), encoding="utf-8")


def load_materials(run_dir: Path) -> dict[str, Any]:
    data = read_json(materials_path(run_dir))
    if not isinstance(data.get("items"), list):
        fail("materials.json 的 items 必须是数组")
    return data


def save_materials(run_dir: Path, data: dict[str, Any]) -> None:
    data["updated_at"] = now_iso()
    write_json(materials_path(run_dir), data)
    render_material_manifest(run_dir, data)


def command_material_add(args: argparse.Namespace) -> None:
    run_dir, _ = read_state(args.run)
    data = load_materials(run_dir)
    items = data["items"]
    item_id = args.id or material_id(items)
    if any(item.get("id") == item_id for item in items):
        fail(f"素材编号已存在：{item_id}")
    item = {
        "id": item_id,
        "section": args.section,
        "description": args.description,
        "required": args.required,
        "ready_by": args.ready_by,
        "provider": args.provider,
        "specs": args.specs or "",
        "privacy": args.privacy or "",
        "copyright": args.copyright or "",
        "status": "pending",
        "path": "",
        "note": "",
        "updated_at": now_iso(),
    }
    items.append(item)
    save_materials(run_dir, data)
    print(json.dumps(item, ensure_ascii=False, indent=2))


def command_material_update(args: argparse.Namespace) -> None:
    run_dir, _ = read_state(args.run)
    data = load_materials(run_dir)
    target = next((item for item in data["items"] if item.get("id") == args.id), None)
    if target is None:
        fail(f"找不到素材：{args.id}")
    for field in ["status", "path", "note", "specs", "privacy", "copyright"]:
        value = getattr(args, field, None)
        if value is not None:
            target[field] = value
    if args.status == "verified" and target.get("path"):
        value = str(target["path"])
        if not re.match(r"^[a-z][a-z0-9+.-]*://", value, re.I):
            candidate = Path(value).expanduser()
            if not candidate.is_absolute():
                candidate = run_dir / candidate
            if not candidate.exists():
                fail(f"要标记 verified 的本地素材不存在：{candidate}")
    target["updated_at"] = now_iso()
    save_materials(run_dir, data)
    print(json.dumps(target, ensure_ascii=False, indent=2))


def command_material_list(args: argparse.Namespace) -> None:
    run_dir, _ = read_state(args.run)
    data = load_materials(run_dir)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    if not data["items"]:
        print("暂无素材。")
        return
    for item in data["items"]:
        necessity = (
            "交付必须"
            if item.get("required") and item.get("ready_by") == "delivery"
            else "写作必须"
            if item.get("required")
            else "可选"
        )
        print(
            f"{item.get('id')} [{necessity}/{item.get('status')}] "
            f"{item.get('section')} — {item.get('description')}"
        )


def meaningful_file(path: Path, disallowed_text: str) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8").strip()
    return len(text) > 40 and disallowed_text not in text


def collect_check(run_dir: Path, state: dict[str, Any]) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if state.get("version") not in {1, 2, 3}:
        errors.append("state.json version 不受支持")
    if state.get("stage") not in STAGES:
        errors.append("未知阶段")
    mode = execution_mode(state)
    if mode not in EXECUTION_MODES:
        errors.append("未知 execution_mode")
    if mode == "scheduled-auto":
        problem = bound_policy_error(state)
        if problem:
            errors.append(problem)
    seen_unapproved = False
    for name in GATES:
        gate = state.get("gates", {}).get(name, {})
        approved = gate_satisfied(gate)
        if seen_unapproved and approved:
            errors.append(f"闸门顺序不一致：{name} 已批准但上游未批准")
        if not approved:
            seen_unapproved = True
        if approved and mode == "scheduled-auto":
            if gate.get("approval_kind") != "scheduled-auto-policy":
                errors.append(f"{name} 闸门不是 scheduled-auto-policy 决策")
            if not gate.get("evidence"):
                errors.append(f"{name} 自动闸门缺少证据")
        if approved and mode == "interactive":
            kind = gate.get("approval_kind")
            if kind not in {None, "user-confirmed"}:
                errors.append(f"{name} 交互闸门不是用户确认")

    materials = load_materials(run_dir)
    incomplete = incomplete_required_materials(materials, mode)
    if gate_satisfied(state.get("gates", {}).get("materials", {})) and incomplete:
        errors.append("materials 已批准，但仍有未核验的必要素材")

    stage = state.get("stage")
    if stage in STAGES:
        for required_gate in requirements_for_stage(stage):
            if not gate_satisfied(state.get("gates", {}).get(required_gate, {})):
                errors.append(f"当前阶段 {stage} 缺少 {required_gate} 闸门")

    if file_has_fill_marker(run_dir / "brief.md"):
        warnings.append("brief.md 尚未完成")
    if file_has_fill_marker(run_dir / "outline.md"):
        warnings.append("outline.md 尚未完成")
    if stage in {"delivery", "complete"}:
        delivery_incomplete = incomplete_required_materials(materials, mode, "delivery")
        if delivery_incomplete:
            ids = ", ".join(str(item.get("id")) for item in delivery_incomplete)
            errors.append(f"交付阶段仍有未核验的必要素材：{ids}")
        if isinstance(state.get("version"), int) and state.get("version") >= 3:
            _, cover_errors = cover_validation(run_dir, materials)
            errors.extend(cover_errors)
        if not meaningful_file(run_dir / "article.md", "审稿通过后用正文替换本提示"):
            errors.append("article.md 尚无有效成稿")
        if not meaningful_file(
            run_dir / "platforms" / "toutiao.md", "根据 `article.md` 完成内容级头条适配后删除本提示"
        ):
            errors.append("platforms/toutiao.md 尚未完成内容级适配")
        if not meaningful_file(run_dir / "review-report.md", "状态：待审稿"):
            errors.append("review-report.md 尚未完成审稿")
        elif file_has_fill_marker(run_dir / "review-report.md"):
            errors.append("review-report.md 仍有 FILL 标记，审稿结论或评分未完成")
    if mode == "scheduled-auto" and not (run_dir / "decision-log.md").is_file():
        errors.append("scheduled-auto 缺少 decision-log.md")
    if stage == "complete":
        for name in ["wechat.html", "wechat-body.html", "toutiao.html"]:
            if not (run_dir / "platforms" / name).is_file():
                errors.append(f"缺少平台产物：platforms/{name}")
    return {"errors": errors, "warnings": warnings}


def command_check(args: argparse.Namespace) -> None:
    run_dir, state = read_state(args.run)
    result = collect_check(run_dir, state)
    result["run_dir"] = str(run_dir)  # type: ignore[assignment]
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"检查：{run_dir}")
        if not result["errors"] and not result["warnings"]:
            print("✓ 未发现问题")
        for item in result["errors"]:
            print(f"✗ {item}")
        for item in result["warnings"]:
            print(f"! {item}")
    if result["errors"]:
        raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="公众号与头条文章任务状态工具")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="创建文章任务")
    init.add_argument("--root", required=True, help="文章任务根目录")
    init.add_argument("--title", required=True, help="暂定选题")
    init.add_argument("--mode", choices=["idea", "hotspot"], default="idea")
    init.add_argument(
        "--execution-mode", choices=EXECUTION_MODES, default="interactive"
    )
    init.add_argument("--policy", help="scheduled-auto 使用的已完成编辑政策文件")
    init.set_defaults(func=command_init)

    policy_init = sub.add_parser("policy-init", help="创建 scheduled-auto 编辑政策模板")
    policy_init.add_argument("--path", required=True)
    policy_init.set_defaults(func=command_policy_init)

    status = sub.add_parser("status", aliases=["show"], help="显示任务状态")
    status.add_argument("--run", required=True)
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=command_status)

    listing = sub.add_parser("list", help="列出任务")
    listing.add_argument("--root", required=True)
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(func=command_list)

    title = sub.add_parser("title", help="在选题确认前更新任务标题")
    title.add_argument("--run", required=True)
    title.add_argument("--set", required=True)
    title.set_defaults(func=command_title)

    gate = sub.add_parser("gate", help="批准或撤销用户确认闸门")
    gate.add_argument("--run", required=True)
    gate.add_argument("--name", choices=GATES, required=True)
    action = gate.add_mutually_exclusive_group(required=True)
    action.add_argument("--approve", action="store_true")
    action.add_argument("--revoke", action="store_true")
    gate.add_argument("--note", default="")
    gate.set_defaults(func=command_gate)

    auto_gate = sub.add_parser("auto-gate", help="记录 scheduled-auto 机器政策决策")
    auto_gate.add_argument("--run", required=True)
    auto_gate.add_argument("--name", choices=GATES, required=True)
    auto_action = auto_gate.add_mutually_exclusive_group(required=True)
    auto_action.add_argument("--pass", dest="pass_gate", action="store_true")
    auto_action.add_argument("--revoke", action="store_true")
    auto_gate.add_argument("--note", default="")
    auto_gate.add_argument(
        "--evidence", action="append", default=[], help="任务目录内的决策证据文件，可重复"
    )
    auto_gate.set_defaults(func=command_auto_gate)

    stage = sub.add_parser("stage", help="设置当前阶段")
    stage.add_argument("--run", required=True)
    stage.add_argument("--set", choices=STAGES, required=True)
    stage.set_defaults(func=command_stage)

    material = sub.add_parser("material", help="管理素材清单")
    material_sub = material.add_subparsers(dest="material_command", required=True)

    material_add = material_sub.add_parser("add", help="添加素材")
    material_add.add_argument("--run", required=True)
    material_add.add_argument("--id")
    material_add.add_argument("--section", required=True)
    material_add.add_argument("--description", required=True)
    necessity = material_add.add_mutually_exclusive_group()
    necessity.add_argument("--required", dest="required", action="store_true")
    necessity.add_argument("--optional", dest="required", action="store_false")
    material_add.set_defaults(required=True)
    material_add.add_argument("--provider", choices=PROVIDERS, default="user")
    material_add.add_argument(
        "--ready-by", choices=["materials", "delivery"], default="materials"
    )
    material_add.add_argument("--specs")
    material_add.add_argument("--privacy")
    material_add.add_argument("--copyright")
    material_add.set_defaults(func=command_material_add)

    material_update = material_sub.add_parser("update", help="更新素材")
    material_update.add_argument("--run", required=True)
    material_update.add_argument("--id", required=True)
    material_update.add_argument("--status", choices=MATERIAL_STATUSES)
    material_update.add_argument("--path")
    material_update.add_argument("--note")
    material_update.add_argument("--specs")
    material_update.add_argument("--privacy")
    material_update.add_argument("--copyright")
    material_update.set_defaults(func=command_material_update)

    material_list = material_sub.add_parser("list", help="列出素材")
    material_list.add_argument("--run", required=True)
    material_list.add_argument("--json", action="store_true")
    material_list.set_defaults(func=command_material_list)

    check = sub.add_parser("check", help="检查任务一致性")
    check.add_argument("--run", required=True)
    check.add_argument("--json", action="store_true")
    check.set_defaults(func=command_check)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
