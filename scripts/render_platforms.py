#!/usr/bin/env python3
"""Render reviewed Markdown into local WeChat and Toutiao HTML previews."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from article_run import cover_validation


GATES = ["topic", "brief", "outline", "materials"]


def execution_mode(state: dict[str, Any]) -> str:
    return str(state.get("execution_mode") or "interactive")


def validate_gates_and_policy(run_dir: Path, state: dict[str, Any]) -> None:
    mode = execution_mode(state)
    if mode not in {"interactive", "scheduled-auto"}:
        fail(f"未知 execution_mode：{mode}")
    if mode == "scheduled-auto":
        raw = state.get("policy_path")
        if not raw:
            fail("scheduled-auto 任务缺少 policy_path")
        policy_path = Path(str(raw)).expanduser().resolve()
        if not policy_path.is_file():
            fail(f"scheduled-auto 政策文件不存在：{policy_path}")
        fingerprint = hashlib.sha256(policy_path.read_bytes()).hexdigest()
        if fingerprint != state.get("policy_fingerprint"):
            fail("scheduled-auto 政策文件已在任务创建后变更；拒绝渲染旧决策")

    for gate_name in GATES:
        gate = state.get("gates", {}).get(gate_name, {})
        if not gate.get("approved"):
            actor = "机器政策决策" if mode == "scheduled-auto" else "用户确认"
            fail(f"渲染前必须完成 {gate_name} 闸门（{actor}）")
        kind = gate.get("approval_kind")
        if mode == "scheduled-auto":
            if kind != "scheduled-auto-policy":
                fail(f"{gate_name} 闸门不是 scheduled-auto-policy 决策")
            if not gate.get("evidence"):
                fail(f"{gate_name} 自动闸门缺少证据")
        elif kind not in {None, "user-confirmed"}:
            fail(f"{gate_name} 交互闸门不是用户确认")

    if mode == "scheduled-auto":
        materials = read_json(run_dir / "materials.json")
        incomplete = [
            item
            for item in materials.get("items", [])
            if item.get("required")
            and item.get("ready_by", "materials") == "materials"
            and item.get("status") != "verified"
        ]
        if incomplete:
            ids = ", ".join(str(item.get("id")) for item in incomplete)
            fail(f"scheduled-auto 必要素材必须 verified，不能自动豁免：{ids}")


def fail(message: str, code: int = 2) -> None:
    print(f"错误：{message}", file=sys.stderr)
    raise SystemExit(code)


def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(f"找不到文件：{path}")
    except json.JSONDecodeError as exc:
        fail(f"JSON 无法解析：{path}（{exc}）")
    if not isinstance(data, dict):
        fail(f"JSON 顶层必须是对象：{path}")
    return data


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        handle.write(content)
        temp_name = handle.name
    os.replace(temp_name, path)


def safe_url(value: str, image: bool = False) -> str:
    raw = html.unescape(value.strip())
    parsed = urlparse(raw)
    allowed = {"http", "https"}
    if image:
        if parsed.scheme.lower() == "data" and raw.startswith("data:image/"):
            return html.escape(raw, quote=True)
    else:
        allowed.add("mailto")
    if parsed.scheme and parsed.scheme.lower() not in allowed:
        return "#"
    if image and not parsed.scheme and not raw.startswith(("/", "../")):
        raw = "../" + raw.lstrip("./")
    return html.escape(raw, quote=True)


def inline_markup(text: str) -> str:
    escaped = html.escape(text, quote=False)

    def image_repl(match: re.Match[str]) -> str:
        alt = match.group(1)
        source = safe_url(match.group(2), image=True)
        return (
            f'<img src="{source}" alt="{html.escape(html.unescape(alt), quote=True)}" '
            'style="display:block;max-width:100%;height:auto;margin:20px auto;border-radius:6px;" />'
        )

    def link_repl(match: re.Match[str]) -> str:
        label = match.group(1)
        target = safe_url(match.group(2))
        return (
            f'<a href="{target}" style="color:#2563eb;text-decoration:underline;">'
            f"{label}</a>"
        )

    escaped = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;.*?&quot;)?\)", image_repl, escaped)
    escaped = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+&quot;.*?&quot;)?\)", link_repl, escaped)
    escaped = re.sub(
        r"`([^`]+)`",
        lambda match: (
            '<code style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;'
            'font-size:0.92em;background:#f3f4f6;color:#be123c;padding:2px 5px;'
            f'border-radius:4px;">{match.group(1)}</code>'
        ),
        escaped,
    )
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong style=\"font-weight:700;color:#111827;\">\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    return escaped


def is_table_separator(line: str) -> bool:
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def is_block_start(lines: list[str], index: int) -> bool:
    line = lines[index]
    stripped = line.strip()
    if not stripped:
        return True
    if re.match(r"^(#{1,6})\s+", stripped):
        return True
    if stripped.startswith(("> ", "```")):
        return True
    if re.match(r"^[-*+]\s+", stripped) or re.match(r"^\d+[.)]\s+", stripped):
        return True
    if re.fullmatch(r"(?:---+|___+|\*\*\*+)", stripped):
        return True
    if index + 1 < len(lines) and "|" in stripped and is_table_separator(lines[index + 1]):
        return True
    return False


def heading_style(level: int, platform: str) -> str:
    sizes = {1: 28, 2: 23, 3: 19, 4: 17, 5: 16, 6: 15}
    margin_top = 30 if level <= 2 else 24
    color = "#172554" if platform == "wechat" else "#111827"
    border = "border-left:4px solid #2563eb;padding-left:10px;" if level == 2 else ""
    return (
        f"font-size:{sizes[level]}px;line-height:1.35;font-weight:700;color:{color};"
        f"margin:{margin_top}px 0 12px;{border}"
    )


def render_table(header: list[str], rows: list[list[str]]) -> str:
    ths = "".join(
        f'<th style="border:1px solid #d1d5db;background:#f3f4f6;padding:8px;text-align:left;">{inline_markup(cell.strip())}</th>'
        for cell in header
    )
    trs = []
    for row in rows:
        cells = row + [""] * (len(header) - len(row))
        tds = "".join(
            f'<td style="border:1px solid #d1d5db;padding:8px;vertical-align:top;">{inline_markup(cell.strip())}</td>'
            for cell in cells[: len(header)]
        )
        trs.append(f"<tr>{tds}</tr>")
    return (
        '<div style="overflow-x:auto;margin:18px 0;">'
        '<table style="width:100%;border-collapse:collapse;font-size:14px;line-height:1.6;">'
        f"<thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>"
    )


def split_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def render_markdown(markdown: str, platform: str, strip_first_h1: bool) -> tuple[str, str]:
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    output: list[str] = []
    title = ""
    removed_h1 = False
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue

        if stripped.startswith("```"):
            language = stripped[3:].strip()
            code_lines: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            code = html.escape("\n".join(code_lines))
            lang_label = f" data-language=\"{html.escape(language, quote=True)}\"" if language else ""
            output.append(
                f'<pre{lang_label} style="overflow-x:auto;background:#111827;color:#f9fafb;'
                'padding:14px 16px;border-radius:8px;font-size:13px;line-height:1.6;margin:18px 0;">'
                f'<code style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">{code}</code></pre>'
            )
            continue

        heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading:
            level = len(heading.group(1))
            content = heading.group(2).strip()
            if level == 1 and not title:
                title = re.sub(r"[*_`]", "", content)
            if level == 1 and strip_first_h1 and not removed_h1:
                removed_h1 = True
                index += 1
                continue
            output.append(
                f'<h{level} style="{heading_style(level, platform)}">{inline_markup(content)}</h{level}>'
            )
            index += 1
            continue

        if index + 1 < len(lines) and "|" in stripped and is_table_separator(lines[index + 1]):
            header = split_cells(stripped)
            index += 2
            rows: list[list[str]] = []
            while index < len(lines) and "|" in lines[index] and lines[index].strip():
                rows.append(split_cells(lines[index]))
                index += 1
            output.append(render_table(header, rows))
            continue

        if stripped.startswith("> "):
            quoted: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("> "):
                quoted.append(lines[index].strip()[2:])
                index += 1
            output.append(
                '<blockquote style="margin:18px 0;padding:12px 16px;border-left:4px solid #60a5fa;'
                'background:#eff6ff;color:#334155;line-height:1.75;">'
                + "<br>".join(inline_markup(item) for item in quoted)
                + "</blockquote>"
            )
            continue

        unordered = re.match(r"^[-*+]\s+(.+)$", stripped)
        ordered = re.match(r"^\d+[.)]\s+(.+)$", stripped)
        if unordered or ordered:
            tag = "ul" if unordered else "ol"
            items: list[str] = []
            pattern = r"^[-*+]\s+(.+)$" if unordered else r"^\d+[.)]\s+(.+)$"
            while index < len(lines):
                match = re.match(pattern, lines[index].strip())
                if not match:
                    break
                items.append(match.group(1))
                index += 1
            li = "".join(
                f'<li style="margin:6px 0;">{inline_markup(item)}</li>' for item in items
            )
            output.append(
                f'<{tag} style="padding-left:24px;margin:14px 0;line-height:1.75;">{li}</{tag}>'
            )
            continue

        if re.fullmatch(r"(?:---+|___+|\*\*\*+)", stripped):
            output.append('<hr style="border:0;border-top:1px solid #d1d5db;margin:28px 0;" />')
            index += 1
            continue

        paragraph = [stripped]
        index += 1
        while index < len(lines) and lines[index].strip() and not is_block_start(lines, index):
            paragraph.append(lines[index].strip())
            index += 1
        output.append(
            '<p style="font-size:16px;line-height:1.85;color:#1f2937;margin:14px 0;'
            'text-align:justify;word-break:break-word;">'
            + " ".join(inline_markup(part) for part in paragraph)
            + "</p>"
        )
    return title, "\n".join(output)


def full_document(title: str, body: str, platform: str) -> str:
    bg = "#f5f7fb" if platform == "wechat" else "#f3f4f6"
    width = "680px" if platform == "wechat" else "760px"
    label = "微信公众号预览" if platform == "wechat" else "今日头条预览"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{html.escape(title)}</title>
</head>
<body style="margin:0;background:{bg};font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;">
  <main style="box-sizing:border-box;max-width:{width};margin:24px auto;padding:28px 24px;background:#ffffff;box-shadow:0 8px 28px rgba(15,23,42,.08);">
    <div style="font-size:12px;color:#64748b;margin-bottom:8px;">{label}</div>
    <h1 style="font-size:30px;line-height:1.3;color:#0f172a;margin:0 0 24px;">{html.escape(title)}</h1>
    <article>{body}</article>
  </main>
</body>
</html>
"""


def find_missing_images(body: str, output_dir: Path) -> list[str]:
    missing: list[str] = []
    for source in re.findall(r'<img\s+[^>]*src="([^"]+)"', body):
        raw = html.unescape(source)
        parsed = urlparse(raw)
        if parsed.scheme or raw.startswith("/"):
            continue
        candidate = (output_dir / raw).resolve()
        if not candidate.exists():
            missing.append(raw)
    return sorted(set(missing))


def main() -> None:
    parser = argparse.ArgumentParser(description="把已审稿 Markdown 渲染为公众号和头条本地 HTML")
    parser.add_argument("--run", required=True, help="文章任务目录")
    args = parser.parse_args()

    run_dir = Path(args.run).expanduser().resolve()
    state = read_json(run_dir / "state.json")
    validate_gates_and_policy(run_dir, state)
    materials = read_json(run_dir / "materials.json")
    cover: dict[str, Any] | None = None
    if isinstance(state.get("version"), int) and state.get("version") >= 3:
        cover, cover_errors = cover_validation(run_dir, materials)
        if cover_errors:
            fail("；".join(cover_errors))

    article_path = run_dir / "article.md"
    toutiao_path = run_dir / "platforms" / "toutiao.md"
    review_path = run_dir / "review-report.md"
    if not article_path.is_file():
        fail(f"缺少主稿：{article_path}")
    if not toutiao_path.is_file():
        fail(f"缺少头条适配稿：{toutiao_path}")
    if not review_path.is_file():
        fail(f"缺少审稿报告：{review_path}")
    article = article_path.read_text(encoding="utf-8")
    toutiao = toutiao_path.read_text(encoding="utf-8")
    review = review_path.read_text(encoding="utf-8")
    if "审稿通过后用正文替换本提示" in article or len(article.strip()) < 80:
        fail("article.md 尚无有效成稿")
    if "根据 `article.md` 完成内容级头条适配后删除本提示" in toutiao or len(toutiao.strip()) < 80:
        fail("platforms/toutiao.md 尚未完成内容级适配")
    if "状态：待审稿" in review or len(review.strip()) < 80:
        fail("review-report.md 尚未完成审稿")

    wechat_title, wechat_body = render_markdown(article, "wechat", strip_first_h1=True)
    toutiao_title, toutiao_body = render_markdown(toutiao, "toutiao", strip_first_h1=True)
    title = wechat_title or str(state.get("title") or "未命名文章")
    toutiao_title = toutiao_title or title

    platform_dir = run_dir / "platforms"
    missing = sorted(
        set(find_missing_images(wechat_body, platform_dir) + find_missing_images(toutiao_body, platform_dir))
    )
    if missing:
        fail("以下本地图片路径无法解析：" + ", ".join(missing))

    atomic_write(platform_dir / "wechat-body.html", wechat_body + "\n")
    atomic_write(platform_dir / "wechat.html", full_document(title, wechat_body, "wechat"))
    atomic_write(platform_dir / "toutiao.html", full_document(toutiao_title, toutiao_body, "toutiao"))
    report = {
        "version": 1,
        "rendered_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "execution_mode": execution_mode(state),
        "gate_decisions": {
            name: {
                "approval_kind": state.get("gates", {}).get(name, {}).get("approval_kind"),
                "approved_at": state.get("gates", {}).get(name, {}).get("approved_at"),
                "evidence": state.get("gates", {}).get(name, {}).get("evidence", []),
            }
            for name in GATES
        },
        "source": "article.md",
        "toutiao_source": "platforms/toutiao.md",
        "cover": cover,
        "outputs": [
            "platforms/wechat.html",
            "platforms/wechat-body.html",
            "platforms/toutiao.html",
        ] + ([str(cover["path"])] if cover else []),
        "external_dependencies": [],
        "missing_images": [],
    }
    atomic_write(
        platform_dir / "render-report.json",
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
