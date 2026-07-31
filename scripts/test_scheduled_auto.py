#!/usr/bin/env python3
"""Regression tests for cn-article-studio scheduled-auto mode."""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
ARTICLE_RUN = SCRIPT_DIR / "article_run.py"
RENDER = SCRIPT_DIR / "render_platforms.py"

POLICY_TEXT = """# Scheduled Auto 编辑政策

## 账号定位与目标读者
- 面向企业管理者和业务负责人，解释企业 AI 的真实影响和可执行动作。

## 允许的主题
- 企业 AI、智能体、AI Coding、模型更新、治理与生产力；热点窗口七天以内。

## 禁止与高风险主题
- 禁止娱乐八卦、未经授权的客户案例和个人经历；医疗、法律、金融、政治内容停止成稿。

## 来源与事实标准
- 关键事实至少有可打开的官方公告、原始报告、论文或当事方声明；搜索摘要不能作为证据；冲突时采用保守表述或停止。

## 素材与版权边界
- 仅自动使用可核验的公开资料和已明确授权的本地资产；每篇文章必须生成并核验一张专用封面；不使用版权、隐私或署名不清楚的材料。

## 自动决策规则
- 选题必须相关、及时、有读者价值、可证明且素材可获得；任务书必须包含反方与边界；大纲逐节绑定证据；写作前必要素材全部 verified，封面在交付前 verified；不满足时换题或停止。

## 交付与发布边界
- 自动交付主稿、专用封面、审稿报告、决策记录和双平台本地文件；人工复核品牌、版权和格式；禁止打开平台、写入草稿箱或正式发布。
"""


def run_cli(script: Path, *args: str, expected: int = 0) -> subprocess.CompletedProcess[str]:
    environment = dict(os.environ)
    environment["PYTHONUTF8"] = "1"
    result = subprocess.run(
        [sys.executable, str(script), *args],
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
        env=environment,
    )
    if result.returncode != expected:
        raise AssertionError(
            f"expected {expected}, got {result.returncode}\nstdout={result.stdout}\nstderr={result.stderr}"
        )
    return result


def write_test_png(path: Path, width: int = 900, height: int = 383) -> None:
    """Write a valid solid-color RGB PNG using only the standard library."""
    path.parent.mkdir(parents=True, exist_ok=True)
    signature = b"\x89PNG\r\n\x1a\n"

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    row = b"\x00" + b"\x16\x24\x3a" * width
    pixels = row * height
    path.write_bytes(
        signature
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(pixels, 9))
        + chunk(b"IEND", b"")
    )


class ScheduledAutoTests(unittest.TestCase):
    def test_interactive_mode_remains_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            root = Path(temp_value) / "runs"
            created = run_cli(
                ARTICLE_RUN,
                "init",
                "--root",
                str(root),
                "--title",
                "交互模式回归",
                "--mode",
                "idea",
            )
            run_dir = Path(created.stdout.strip())
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["execution_mode"], "interactive")
            self.assertEqual(state["version"], 3)
            materials = json.loads(
                (run_dir / "materials.json").read_text(encoding="utf-8")
            )
            cover = next(item for item in materials["items"] if item["id"] == "cover-hero")
            self.assertTrue(cover["required"])
            self.assertEqual(cover["ready_by"], "delivery")

            run_cli(
                ARTICLE_RUN,
                "auto-gate",
                "--run",
                str(run_dir),
                "--name",
                "topic",
                "--pass",
                "--note",
                "交互模式不能自动批准",
                "--evidence",
                "topic-candidates.md",
                expected=2,
            )
            run_cli(
                ARTICLE_RUN,
                "gate",
                "--run",
                str(run_dir),
                "--name",
                "topic",
                "--approve",
                "--note",
                "用户明确确认选题",
            )
            (run_dir / "brief.md").write_text(
                "# 创作任务书\n\n## 已确认\n\n- 目标读者：企业管理者。\n"
                "- 核心判断：先验证价值。\n- 反方与边界：并非所有场景都适合。\n",
                encoding="utf-8",
            )
            run_cli(
                ARTICLE_RUN,
                "gate",
                "--run",
                str(run_dir),
                "--name",
                "brief",
                "--approve",
                "--note",
                "用户明确确认任务书",
            )
            (run_dir / "outline.md").write_text(
                "# 文章大纲\n\n## 标题\n\n交互文章\n## 第一节\n\n- 目的：解释问题。\n"
                "- 主张：先做低风险验证。\n- 证据：公开来源。\n## 边界\n\n不保证结果。\n",
                encoding="utf-8",
            )
            run_cli(
                ARTICLE_RUN,
                "gate",
                "--run",
                str(run_dir),
                "--name",
                "outline",
                "--approve",
                "--note",
                "用户明确确认大纲",
            )
            run_cli(
                ARTICLE_RUN,
                "material",
                "add",
                "--run",
                str(run_dir),
                "--section",
                "第一节",
                "--description",
                "用户明确同意删除的非核心配图",
                "--required",
                "--provider",
                "user",
            )
            run_cli(
                ARTICLE_RUN,
                "material",
                "update",
                "--run",
                str(run_dir),
                "--id",
                "M001",
                "--status",
                "waived",
                "--note",
                "用户明确豁免并同意删除相关内容",
            )
            run_cli(
                ARTICLE_RUN,
                "gate",
                "--run",
                str(run_dir),
                "--name",
                "materials",
                "--approve",
                "--note",
                "用户明确确认素材方案",
            )
            (run_dir / "article.md").write_text(
                "# 交互文章\n\n" + "这是经过审稿的完整正文。" * 25,
                encoding="utf-8",
            )
            (run_dir / "platforms" / "toutiao.md").write_text(
                "# 交互文章头条版\n\n" + "这是完成内容级适配的正文。" * 25,
                encoding="utf-8",
            )
            (run_dir / "review-report.md").write_text(
                "# 审稿报告\n\n## 结论\n\n- 状态：通过\n- 是否适合平台派生：是\n"
                "## 已通过\n\n事实、逻辑、读者价值、反方、适用边界、素材版权和风险检查全部通过。\n"
                "## 已修问题\n\n删除无法核验的细节，缩小未经证实的判断。\n"
                "## 未验证与风险\n\n发布前仍需人工检查品牌立场、封面、链接和平台格式。\n",
                encoding="utf-8",
            )
            run_cli(ARTICLE_RUN, "stage", "--run", str(run_dir), "--set", "delivery")
            run_cli(RENDER, "--run", str(run_dir), expected=2)
            cover_path = run_dir / "images" / "cover-wechat-900x383.png"
            write_test_png(cover_path, width=899, height=383)
            run_cli(
                ARTICLE_RUN,
                "material",
                "update",
                "--run",
                str(run_dir),
                "--id",
                "cover-hero",
                "--status",
                "verified",
                "--path",
                "images/cover-wechat-900x383.png",
                "--note",
                "已完成缩略图可读性、标题一致性、尺寸和版权检查",
            )
            run_cli(RENDER, "--run", str(run_dir), expected=2)
            write_test_png(cover_path)
            run_cli(RENDER, "--run", str(run_dir))
            run_cli(ARTICLE_RUN, "stage", "--run", str(run_dir), "--set", "complete")
            run_cli(ARTICLE_RUN, "check", "--run", str(run_dir), "--json")

            final_state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(
                final_state["gates"]["topic"]["approval_kind"], "user-confirmed"
            )

    def test_end_to_end_and_fail_closed_guards(self) -> None:
        with tempfile.TemporaryDirectory() as temp_value:
            temp = Path(temp_value)
            policy = temp / "policy.md"
            policy.write_text(POLICY_TEXT, encoding="utf-8")

            missing_root = temp / "missing-policy-run"
            run_cli(
                ARTICLE_RUN,
                "init",
                "--root",
                str(missing_root),
                "--title",
                "应失败",
                "--execution-mode",
                "scheduled-auto",
                expected=2,
            )
            self.assertFalse(missing_root.exists())

            root = temp / "runs"
            created = run_cli(
                ARTICLE_RUN,
                "init",
                "--root",
                str(root),
                "--title",
                "企业 AI 热点测试",
                "--mode",
                "hotspot",
                "--execution-mode",
                "scheduled-auto",
                "--policy",
                str(policy),
            )
            run_dir = Path(created.stdout.strip())
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["execution_mode"], "scheduled-auto")
            self.assertEqual(state["version"], 3)

            run_cli(
                ARTICLE_RUN,
                "gate",
                "--run",
                str(run_dir),
                "--name",
                "topic",
                "--approve",
                "--note",
                "不能伪造人工确认",
                expected=2,
            )
            run_cli(
                ARTICLE_RUN,
                "auto-gate",
                "--run",
                str(run_dir),
                "--name",
                "topic",
                "--pass",
                "--note",
                "证据未完成",
                "--evidence",
                "topic-candidates.md",
                expected=2,
            )

            (run_dir / "topic-candidates.md").write_text(
                "# 选题候选\n\n## 候选\n\n- 候选 A：官方来源充分，低风险。\n\n## 最终决策\n\n"
                "- 决策类型：scheduled-auto 机器政策决策\n- 最终选题：候选 A\n"
                "- 决策原因：符合政策并可证明。\n- 对应政策：允许的主题与来源标准。\n",
                encoding="utf-8",
            )
            run_cli(
                ARTICLE_RUN,
                "auto-gate",
                "--run",
                str(run_dir),
                "--name",
                "topic",
                "--pass",
                "--note",
                "符合允许主题、来源标准和低风险要求",
                "--evidence",
                "topic-candidates.md",
            )

            (run_dir / "brief.md").write_text(
                "# 创作任务书\n\n## 政策约束与已核验\n\n- 目标读者：企业管理者。\n"
                "- 核心判断：先验证价值，再扩大投入。\n- 新增价值：给出行动顺序。\n"
                "- 反方：并非所有企业都应立即部署。\n- 边界：公开资料与当前版本。\n"
                "- 读后行动：完成一次低风险试点。\n- 必须避免：虚构案例和保证结果。\n",
                encoding="utf-8",
            )
            run_cli(
                ARTICLE_RUN,
                "auto-gate",
                "--run",
                str(run_dir),
                "--name",
                "brief",
                "--pass",
                "--note",
                "任务书覆盖读者、判断、反方、边界和禁止项",
                "--evidence",
                "brief.md",
            )

            (run_dir / "outline.md").write_text(
                "# 文章大纲\n\n## 标题方案\n\n1. 企业 AI 热点之后，管理者先做什么\n"
                "## 一句话主张\n\n先验证业务价值和责任边界，再扩大自动化。\n"
                "## 第一节\n\n- 目的：解释事件。\n- 主张：热点不是采购指令。\n"
                "- 证据：官方公告。\n- 推进：从事实进入决策。\n"
                "## 反方与边界\n\n短期试验仍有价值，但不等于全面部署。\n"
                "## 结尾动作\n\n建立一个可回滚试点。\n",
                encoding="utf-8",
            )
            run_cli(
                ARTICLE_RUN,
                "auto-gate",
                "--run",
                str(run_dir),
                "--name",
                "outline",
                "--pass",
                "--note",
                "各节绑定主张、证据、反方和行动",
                "--evidence",
                "outline.md",
            )

            run_cli(
                ARTICLE_RUN,
                "material",
                "add",
                "--run",
                str(run_dir),
                "--section",
                "第一节",
                "--description",
                "支持核心事实的官方公告",
                "--required",
                "--provider",
                "public",
            )
            run_cli(
                ARTICLE_RUN,
                "material",
                "update",
                "--run",
                str(run_dir),
                "--id",
                "M001",
                "--status",
                "waived",
                "--note",
                "自动模式不得接受",
            )
            run_cli(
                ARTICLE_RUN,
                "auto-gate",
                "--run",
                str(run_dir),
                "--name",
                "materials",
                "--pass",
                "--note",
                "不应通过",
                "--evidence",
                "material-manifest.md",
                expected=2,
            )
            run_cli(
                ARTICLE_RUN,
                "material",
                "update",
                "--run",
                str(run_dir),
                "--id",
                "M001",
                "--status",
                "verified",
                "--path",
                "https://example.com/official-source",
                "--copyright",
                "公开来源，仅转述并保留链接",
            )
            run_cli(
                ARTICLE_RUN,
                "auto-gate",
                "--run",
                str(run_dir),
                "--name",
                "materials",
                "--pass",
                "--note",
                "全部必要公开素材已核验，无自动豁免",
                "--evidence",
                "material-manifest.md",
            )

            article = "# 企业 AI 热点之后，管理者先做什么\n\n" + "完整正文段落。" * 30
            toutiao = "# 热点来了，企业先别急着买工具\n\n" + "头条适配正文。" * 30
            review = (
                "# 审稿报告\n\n## 结论\n\n- 状态：通过\n- 是否适合平台派生：是\n"
                "## 已通过\n\n事实、逻辑、反方、边界、版权和风险检查均通过。\n"
                "## 未验证与风险\n\n正式发布前人工检查品牌、封面和平台格式。\n"
            )
            (run_dir / "article.md").write_text(article, encoding="utf-8")
            (run_dir / "platforms" / "toutiao.md").write_text(toutiao, encoding="utf-8")
            (run_dir / "review-report.md").write_text(
                review + "\n<!-- FILL: 张力评分尚未完成 -->\n", encoding="utf-8"
            )
            run_cli(ARTICLE_RUN, "stage", "--run", str(run_dir), "--set", "delivery")
            incomplete_review = run_cli(
                ARTICLE_RUN,
                "check",
                "--run",
                str(run_dir),
                "--json",
                expected=2,
            )
            self.assertIn("review-report.md 仍有 FILL 标记", incomplete_review.stdout)

            (run_dir / "review-report.md").write_text(review, encoding="utf-8")
            run_cli(RENDER, "--run", str(run_dir), expected=2)
            cover_path = run_dir / "images" / "cover-wechat-900x383.png"
            write_test_png(cover_path)
            run_cli(
                ARTICLE_RUN,
                "material",
                "update",
                "--run",
                str(run_dir),
                "--id",
                "cover-hero",
                "--status",
                "verified",
                "--path",
                "images/cover-wechat-900x383.png",
                "--note",
                "封面已生成并完成视觉与尺寸核验",
            )
            run_cli(RENDER, "--run", str(run_dir))
            run_cli(ARTICLE_RUN, "stage", "--run", str(run_dir), "--set", "complete")
            run_cli(ARTICLE_RUN, "check", "--run", str(run_dir), "--json")

            decision_log = (run_dir / "decision-log.md").read_text(encoding="utf-8")
            self.assertIn("scheduled-auto-policy", decision_log)
            report = json.loads(
                (run_dir / "platforms" / "render-report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["execution_mode"], "scheduled-auto")
            self.assertEqual(report["cover"]["path"], "images/cover-wechat-900x383.png")
            self.assertEqual(report["cover"]["width"], 900)

            policy.write_text(POLICY_TEXT + "\n政策发生变化。\n", encoding="utf-8")
            run_cli(RENDER, "--run", str(run_dir), expected=2)


if __name__ == "__main__":
    unittest.main()
