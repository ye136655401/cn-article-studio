#!/usr/bin/env python3
"""Focused tests for the optional WeChat visual-narrative renderer."""

from __future__ import annotations

import unittest

from render_platforms import full_document, render_markdown


SAMPLE = """# 测试标题

这是开场冲突。

这是读者正在遇到的问题。

第三段说明文章要解决什么。

## 第一节

正文解释。

> 这是关键判断。

### 第一步

- 动作一
- 动作二

**这是需要单独记住的结论。**

你会选择哪一种？
"""


class VisualNarrativeTests(unittest.TestCase):
    def test_visual_components_and_inline_delivery(self) -> None:
        title, body = render_markdown(
            SAMPLE,
            "wechat",
            strip_first_h1=True,
            layout="visual-narrative",
        )
        self.assertEqual(title, "测试标题")
        self.assertNotIn("<h1", body)
        self.assertIn("CHAPTER 01", body)
        self.assertIn("留给你的问题", body)
        self.assertIn("linear-gradient", body)
        self.assertNotIn("<script", body)
        self.assertNotIn("class=", body)

        document = full_document(title, body, "wechat", "visual-narrative")
        self.assertIn("微信公众号 · 视觉叙事版", document)
        self.assertNotIn("<link", document)

    def test_classic_layout_does_not_gain_visual_chapter_markers(self) -> None:
        _, body = render_markdown(SAMPLE, "wechat", True, "classic")
        self.assertNotIn("CHAPTER 01", body)
        self.assertNotIn("留给你的问题", body)


if __name__ == "__main__":
    unittest.main()
