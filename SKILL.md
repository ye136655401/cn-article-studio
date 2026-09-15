---
name: cn-article-studio
description: 通过多轮访谈或 scheduled-auto 受控自动模式创作中文公众号和今日头条文章，先理解用户或读取已确认的编辑政策，再完成选题、创作任务书、大纲确认、素材齐套核验、联网研究、事实审校、搜一搜优化、正文写作、专用封面生成与多平台文件导出。用户提出写公众号、头条文章、自媒体长文、寻找今日热点选题、继续文章项目、整理或核验素材、优化微信搜索流量、生成文章封面、公众号 HTML 或头条适配稿，或创建每日无人值守热点文章任务时使用；短广告文案、学术论文和与内容平台无关的普通文档不使用。
---

# 公众号与头条协作创作

把文章视为一个可恢复、可审计的编辑项目。`interactive` 先通过多轮访谈理解用户，再确认任务书、大纲和素材，最后研究、写作与审稿；`scheduled-auto` 以用户预先确认的编辑政策驱动同一套流程，但不伪装成人工确认。禁止从模糊想法直接跳到全文。

## 核心契约

- 支持两种执行模式：默认 `interactive` 和显式 `scheduled-auto`。创建后不得在同一任务内切换。
- 两种模式都设置 `topic`、`brief`、`outline`、`materials` 四个闸门。
- `interactive` 只有用户明确确认后才能用 `gate` 批准；不要把沉默、模糊回应或 AI 判断当作用户确认。
- `scheduled-auto` 只有绑定完整编辑政策后才能创建，使用 `auto-gate` 记录 `scheduled-auto-policy` 机器决策、理由和任务内证据；不得写成用户确认。
- `interactive` 每轮只询问 1～3 个最高价值问题。回答后更新“已确认 / 当前假设 / 待确认”，再继续追问；`scheduled-auto` 不等待对话回复，只按政策通过、换题或停止。
- `interactive` 的必要素材必须核验或由用户明确豁免；`scheduled-auto` 的必要素材必须为 `verified`，不得自动豁免。
- 不编造用户经历、人物、对话、数据、引用、软件实测结果或截图内容。
- 每篇成稿必须配套生成并视觉核验一张独立专用封面。封面负责点击承诺，正文图负责解释信息；不得把正文信息图、表格或工具卡片直接当作封面。需要原创正文图或复杂主视觉时，先建立整篇统一的视觉系统与逐图结构化规格，不临时逐张拼 Prompt。
- 以 `article.md` 为唯一主稿；微信和头条文件是可重新生成的派生产物。
- 微信公众号文章同时检查推荐点击力与搜一搜可理解性：标题明确主体与问题，正文完整回答搜索意图，禁止关键词堆砌、隐藏文本、模板化拼凑和强制跳转；优化不等于承诺收录或排名。
- 非账号政策明确禁止时，每篇成稿在结尾互动问题后追加一句简短关注引导；默认文案为“关注我，带你探索更多 AI 工具、实战技巧与未来工作方式。”。资料来源仍可随后单列，不用长篇品牌介绍替代这句固定收束。
- 两种模式默认只生成本地文件。`scheduled-auto` 永不继承草稿箱或发布权限；进入平台或正式发布必须取得用户当轮明确授权。

## 定位工作目录

使用用户指定的文章项目目录。用户未指定时，在当前工作目录使用 `article-runs/`；若当前目录不可用，选择一个明确、可写且不覆盖现有项目的位置，并告知用户。

把包含本 `SKILL.md` 的目录记为 `{skill_dir}`。确定性状态操作使用：

```bash
python3 "{skill_dir}/scripts/article_run.py" <command>
```

创建任务：

```bash
python3 "{skill_dir}/scripts/article_run.py" init \
  --root "/absolute/path/article-runs" --title "暂定选题" --mode idea
```

热点入口将 `--mode` 改为 `hotspot`。恢复任务前先运行 `list`，再对唯一目标运行 `status`；不要凭修改时间猜测。

创建 scheduled-auto 任务前先生成并完成政策模板：

```bash
python3 "{skill_dir}/scripts/article_run.py" policy-init \
  --path "/absolute/path/scheduled-auto-policy.md"
```

删除政策中的全部 `FILL` 标记并完整填写后创建任务：

```bash
python3 "{skill_dir}/scripts/article_run.py" init \
  --root "/absolute/path/article-runs" --title "暂定选题" --mode hotspot \
  --execution-mode scheduled-auto --policy "/absolute/path/scheduled-auto-policy.md"
```

## 按需读取参考资料

- 开始、恢复任务或推进阶段：完整读取 `references/workflow.md`。
- 使用 `scheduled-auto`：完整读取 `references/scheduled-auto.md`。
- 用户要求当日热点或选题建议：再完整读取 `references/hotspot-selection.md`。
- 整理任务书或大纲：完整读取 `references/brief-and-outline.md`。
- 生成、核验截图等素材清单：完整读取 `references/materials.md`。
- 规划或生成原创正文图、信息图、产品发布感视觉：完整读取 `references/visual-production.md`；需要原创位图时调用 `$imagegen`。用户明确要求借鉴 `$gpt-image2-ppt` 时，再读取与场景匹配的 recipe、风格 `.md` 和同名 `.layouts.json`，只复用视觉生产方法，不默认生成 PPTX。
- 设计或生成文章封面：完整读取 `references/cover-design.md`；需要原创位图时同时调用 `$imagegen`，生成后必须视觉检查最终文件。
- 搜索资料、写稿或审稿：完整读取 `references/research-and-review.md`。
- 用户要求对标优秀公众号、提升标题点击力、增加冲突/爆点或修复平铺叙述：完整读取 `references/engagement-writing.md`。
- 生成或优化微信公众号标题、正文、排版与交付：完整读取 `references/wechat-search-optimization.md`；它与 `engagement-writing.md` 共同约束标题，不能为了搜索牺牲点击价值，也不能为了悬念隐藏搜索主体。
- 生成公众号或头条文件：完整读取 `references/platform-delivery.md`。
- 用户要求参考优秀公众号排版、强化视觉层级或使用“视觉叙事版”：再完整读取 `references/visual-narrative-layout.md`。

## 执行流程

### 1. 建立或恢复任务

创建新任务后读取任务目录中的 `profile.md`。`interactive` 首次使用时通过简短对话补齐账号定位、读者、长期主题、作者边界、文风和禁用表达；不要一次发送长问卷。`scheduled-auto` 必须先读取绑定政策和档案，政策不完整、已变更或与档案冲突时停止任务，不自行放宽。

每次开始先运行：

```bash
python3 "{skill_dir}/scripts/article_run.py" status --run "/absolute/path/run"
```

按状态继续未完成阶段，不重做已经确认的内容。

### 2. 选题与多轮访谈

- 用户给想法：复述理解，缩小问题，找出读者、核心冲突和独特价值。
- 用户要热点：按热点参考规则联网检索，把候选及来源、角度、时效、素材需求和风险写入 `topic-candidates.md`。
- `interactive` 展示候选并等待用户选择；`scheduled-auto` 依据绑定政策自动选择或停止，并记录淘汰理由和证据。
- 用户选定题目后运行 `title --run <目录> --set <题目>` 更新任务标题，再请求确认。
- 用户明确确认选题后批准 `topic` 闸门。
- 继续多轮追问，形成 `brief.md`。微信公众号任务同时记录目标搜索问题、主检索短语、自然相关词、答案形态与原创增量；不设关键词密度。用户确认任务书后批准 `brief` 闸门。

批准示例：

```bash
python3 "{skill_dir}/scripts/article_run.py" gate --run "/absolute/path/run" \
  --name topic --approve --note "用户确认采用选题 A"
```

`scheduled-auto` 使用独立命令，不调用人工 `gate`：

```bash
python3 "{skill_dir}/scripts/article_run.py" auto-gate --run <目录> \
  --name topic --pass --note "依据政策选择可证明且低风险的候选 A" \
  --evidence topic-candidates.md
```

### 3. 大纲与素材

- 根据任务书生成 `outline.md`，包含候选标题、一句话主张、开头、各节目的/证据/素材/配图、反方和结尾。微信公众号任务还要列出搜索优先、推荐优先和平衡标题，明确前 200 字怎样回答主问题、小标题怎样覆盖答案结构。
- 用户修改并明确确认后批准 `outline` 闸门。
- 按大纲创建素材清单。使用 `material add` 和 `material update`，不要只在聊天里罗列。
- 文章包含原创正文图、信息图或真实截图时，在任务目录建立 `visual-plan.md`：先选择一套全局视觉系统，再为每张图记录作用、主张、类型、布局、文字、真实素材模式、图注、替代文本和输出尺寸。正式批量生成前先制作并查看一张冒烟图。
- 新任务已自动创建 `cover-hero`，不要重复添加。大纲确认时补齐封面短标题、单一主视觉、读者利益和禁用元素；它是 `delivery` 必要项，不阻塞前期研究，但不能被正文信息图替代。
- 核对文件可读性、用途、清晰度、版权、署名和隐私。缺失的必要素材只能补交、删改相关内容、换公开来源或由用户明确豁免。
- 全部写作前必要素材为 `verified` 或 `waived` 后，让用户确认素材方案，再批准 `materials` 闸门；`cover-hero` 在交付前单独完成。
- `scheduled-auto` 的全部写作前必要素材必须为 `verified`；任何 `waived`、缺失的用户素材或无法确认的版权都会阻止自动素材闸门。应改题、删减主张或停止成稿；封面必须在平台渲染前单独 `verified`。

### 4. 研究、初稿和审稿

- 只围绕正文需要证明的主张搜索，关键事实打开原始页面核对并记录到 `sources.md`。
- 明确区分事实、推断、作者观点和用户亲历；对时效性信息标注日期。
- 先写 `draft.md`，再按编辑检查清单修订。涉及用户立场、经历或商业判断的修改返回用户确认。
- 定稿前完成“共鸣—收获—互动”读者响应检查：读者能否认出自己的具体处境，能否带走一句判断或一个方法，结尾是否提出一个有真实分歧且容易回答的问题。任一项只能靠空泛句子成立时退回重写。
- 互动问题之后按账号档案追加关注引导；未配置且未被政策禁止时使用默认句“关注我，带你探索更多 AI 工具、实战技巧与未来工作方式。”。关注句不替代互动问题，也不虚构更新频率、福利或结果承诺。
- 作者观点必须能压缩成一句可讨论的判断，并由事实、推理和适用边界支撑。`scheduled-auto` 只能写政策允许的编辑判断，明确标为本文观点或推论，不得冒充用户或公司立场。
- `scheduled-auto` 不得新增用户立场、经历或未经政策预授权的商业判断；遇到此类需求时删除相关内容或停止成稿。
- 微信公众号正文必须自包含地兑现标题；外链、二维码、小程序、视频和关注引导只能提供补充或体验，不能把核心答案移出正文。媒体附近写清内容说明，交付前检查裂图、死链和不可播放资源。
- 审稿通过后写入 `article.md` 和 `review-report.md`。微信公众号审稿按 `wechat-search-optimization.md` 记录搜一搜准备度评分并执行风险硬拦截；不要把未经审稿的初稿称为成稿。

### 5. 平台派生和交付

- 按 `visual-production.md` 完成正文视觉：真实产品截图和数据图表保真贴入，不让生成模型重绘；原创图共享视觉系统但使用不同布局。逐图实际打开并完成 430px 可读性、中文、真实性、版权和裁切检查，只有通过后才能把对应素材标记为 `verified`。
- 在最终标题与核心判断稳定后，按 `cover-design.md` 生成专用封面。先形成三个内部方向并评分，选择一个最优方向落地；公众号默认导出 `images/cover-wechat-900x383.png`，同时交付其他平台时再按其当前编辑器要求导出变体。
- 使用视觉工具查看最终封面，完成缩略图可读性、标题兑现、单一焦点、版权/隐私和裁切安全检查。只有检查通过后，才能把 `cover-hero` 更新为 `verified`；不得只凭文件存在或生成成功通过。
- 从 `article.md` 内容级改写 `platforms/toutiao.md`；保持事实和核心判断一致，但调整标题、导语、信息顺序、段落节奏、标签和行动号召。
- 运行平台渲染脚本。它会检查四个闸门和必要文件：

```bash
python3 "{skill_dir}/scripts/render_platforms.py" --run "/absolute/path/run"
```

- 用户明确选择“视觉叙事版”时，在默认文件之外生成独立预览，不覆盖原版：

```bash
python3 "{skill_dir}/scripts/render_platforms.py" \
  --run "/absolute/path/run" \
  --wechat-layout visual-narrative
```

- 交付 `article.md`、专用封面、`platforms/wechat.html`、`platforms/wechat-body.html`、`platforms/toutiao.md`、`platforms/toutiao.html`、素材与审稿报告。
- 公众号本地交付前执行一次搜索模拟：只看标题、前 200 字和小标题能否理解主体与答案；关闭外链后正文仍能完成回答；不得把该检查表述为已获得微信收录或排名。
- 最后运行 `check`，报告验证结果和仍需人工检查的事项。
- `scheduled-auto` 交付中必须包含 `decision-log.md`；平台渲染报告会标记执行模式和每个自动闸门的证据。

## 对话状态格式

阶段性回复使用紧凑结构：

```text
已确认：……
当前假设：……
待确认：……
本轮问题：1. …… 2. ……
```

不要为了展示流程而输出空栏目。用户提供新信息时，先吸收到任务文件，再提出下一轮问题。

## 失败与变更

- 用户改变已确认内容时，撤销对应闸门；脚本会同时撤销所有下游闸门。
- 素材不合格时设为 `needs-redo`，说明具体重做要求。
- 联网搜索失败时删掉无法核验的数字和引语，可以保留有明确边界的分析判断。
- `scheduled-auto` 政策文件在任务创建后变化时，旧任务必须停止并重新创建，不能静默沿用旧闸门。
- `scheduled-auto` 没有满足政策的安全选题时，交付候选与研究报告并停止在成稿前；不要为了按时交付而降低来源或风险标准。
- 渲染失败时保留主稿和平台 Markdown，不得以失败的 HTML 覆盖已存在产物。
- 专用封面缺失、只是正文信息图、缩略图不可读、标题承诺与正文不一致或版权不清时，不得进入平台渲染；重新设计并核验。
- 视觉冒烟图未通过、正文图连续复用同一强版式、中文错误、真实截图被 AI 重绘或 `visual-plan.md` 与最终图片不一致时，不得批量继续或标记素材已核验；只修失败图片并保留此前最佳版本。
- 微信公众号文章命中隐藏文字、关键词堆砌、模板化拼凑、强制关注或跳转才能获得答案、明显虚假信息、失效关键资源或诱导刷搜索/点击时，不得进入平台派生；先删除或重写问题内容。
- 不安装第三方项目、不配置密钥、不操作发布平台，除非用户另行明确要求。
