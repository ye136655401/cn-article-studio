# cn-article-studio

面向中文公众号与今日头条的可恢复、可审计文章工作流。它支持两种执行模式：

- `interactive`：保留选题、任务书、大纲、素材四个人工确认闸门。
- `scheduled-auto`：由用户事先确认的编辑政策驱动四个机器闸门，自动完成本地研究、写作、审稿和平台文件派生。

`scheduled-auto` 不是自动发布器。它不会自动获得公众号或头条草稿箱、上传、定时发布、群发或正式发布权限。

## 能做什么

- 从用户想法或当天热点建立文章项目。
- 形成选题候选、任务书、大纲和素材清单。
- 联网研究、来源记录、事实审校和两遍修改。
- 检查共鸣、读者收获、互动问题、标题冲突与正文推进。
- 生成唯一主稿 `article.md`，再派生公众号 HTML 和头条适配稿。
- 记录执行状态、闸门依据、材料核验和自动决策日志。

## 安装

把本仓库克隆到 Codex 可发现的 skills 目录之一，例如：

```powershell
git clone https://github.com/ye136655401/cn-article-studio.git "$env:USERPROFILE\.agents\skills\cn-article-studio"
```

同一台设备只保留一个安装位置，避免 `.agents\skills` 与 `.codex\skills` 重复发现。

## 快速开始

默认交互模式：

```powershell
python scripts/article_run.py init --root C:\work\article-runs --title "暂定选题" --mode idea
```

热点入口把 `--mode` 改为 `hotspot`。

无人值守模式先生成并填写政策：

```powershell
python scripts/article_run.py policy-init --path C:\work\scheduled-auto-policy.md
```

删除政策中的全部 `FILL` 标记并确认规则后创建任务：

```powershell
python scripts/article_run.py init `
  --root C:\work\article-runs `
  --title "暂定选题" `
  --mode hotspot `
  --execution-mode scheduled-auto `
  --policy C:\work\scheduled-auto-policy.md
```

完整契约见 [SKILL.md](SKILL.md)，无人值守边界见 [references/scheduled-auto.md](references/scheduled-auto.md)。

## 安全边界

- 不把机器判断写成用户确认。
- `scheduled-auto` 的必要素材必须全部 `verified`，不能自动 `waived`。
- 不编造经历、人物、对话、数据、引用、截图内容或实测结果。
- 政策缺失、指纹变化、关键事实冲突或素材版权不清时失败关闭。
- 两种模式默认只生成本地文件；进入平台与正式发布需要用户当轮明确授权。

## 验证

```powershell
python -m py_compile scripts/article_run.py scripts/render_platforms.py scripts/test_scheduled_auto.py
python scripts/test_scheduled_auto.py
```

## License

[MIT](LICENSE)
