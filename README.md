# 公众号与头条协作创作

通过多轮访谈或受控自动模式，经大纲确认、素材齐套与事实审校生成公众号与头条文章，并为每篇成稿配套生成一张经过视觉验收的专用封面。

把文章视为一个可恢复、可审计的编辑项目。默认交互模式先通过多轮访谈理解用户，再确认任务书、结构和素材，最后研究、写作与审稿；`scheduled-auto` 则以用户预先确认的编辑政策驱动同一套流程。禁止从模糊想法直接跳到全文，也禁止把机器决策写成用户确认。

它支持两种执行模式：

- `interactive`：保留选题、任务书、大纲、素材四个人工确认闸门。
- `scheduled-auto`：由用户事先确认的编辑政策驱动四个机器闸门，自动完成本地研究、写作、审稿和平台文件派生。

`scheduled-auto` 不是自动发布器。它不会自动获得公众号或头条草稿箱、上传、定时发布、群发或正式发布权限。

两种模式遵循同一条编辑主线：理解用户或读取政策 → 明确任务书 → 确认大纲 → 素材齐套 → 定向研究 → 事实审校 → 正文写作 → 专用封面 → 双平台适配。

## 能做什么

- 从用户想法或当天热点建立文章项目。
- 形成选题候选、任务书、大纲和素材清单。
- 联网研究、来源记录、事实审校和两遍修改。
- 检查共鸣、读者收获、互动问题、标题冲突与正文推进。
- 兼顾微信公众号推荐点击力与搜一搜可理解性：定义目标搜索问题，生成搜索/推荐/平衡标题，检查前 200 字答案、正文自包含、原创增量、多媒体说明与反作弊风险。
- 默认在互动问题后追加一句简短关注引导；账号档案或平台政策可替换或禁用，不扩写成多重营销口播。
- 生成唯一主稿 `article.md`，再派生公众号 HTML 和头条适配稿。
- 可选生成“视觉叙事版”公众号 HTML，用章节条、结论卡、清单卡和互动卡强化长文阅读节奏，同时保留默认版便于对比。
- 为每篇成稿生成独立专用封面，执行缩略图、标题一致性、尺寸、裁切、版权和隐私检查。
- 多图文章先建立统一视觉系统与 `visual-plan.md`，按图片类型分配不同布局，先做单图冒烟再批量生成；产品 UI、数据图和证据截图保持原图，不交给生成模型重画。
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

已完成审稿和素材闸门后，可额外生成视觉叙事版公众号文件：

```powershell
python scripts/render_platforms.py --run C:\work\article-runs\任务目录 --wechat-layout visual-narrative
```

## 安全边界

- 不把机器判断写成用户确认。
- `scheduled-auto` 的必要素材必须全部 `verified`，不能自动 `waived`。
- 新任务自动登记 `cover-hero`；没有生成并核验专用封面时，平台渲染失败关闭。
- 不编造经历、人物、对话、数据、引用、截图内容或实测结果。
- 不通过关键词堆砌、隐藏文字、模板化拼凑、强制关注/跳转或诱导刷搜索来换取流量；搜一搜准备度通过不等于平台保证收录或排名。
- 政策缺失、指纹变化、关键事实冲突或素材版权不清时失败关闭。
- 两种模式默认只生成本地文件；进入平台与正式发布需要用户当轮明确授权。

## 验证

```powershell
python -m py_compile scripts/article_run.py scripts/render_platforms.py scripts/test_scheduled_auto.py scripts/test_visual_narrative.py
python scripts/test_scheduled_auto.py
python scripts/test_visual_narrative.py
```

## License

[MIT](LICENSE)
