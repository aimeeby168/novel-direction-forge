---
name: novel-direction-forge
description: >-
  仿写立项 v1.3.0：以番茄小说为主要战场。读取已完成的整本小说拆解成果（book-map 实测指标、五份写作 DNA、角色卡、主题取证、敌方系统、作者画像），用六轮带选项的对话把“像到什么程度、写谁、写什么世界、打谁、怎么爽、哪里必须不同”逐轮收敛成决策卡，产出配方映射表（功能同构、表达全新）、A/B/C 三案、带番茄上架节点的立项书与交接参数，最后交给 novel-style-forge 开写。立项后另配三道风格闸：负向清单（banlist）、双盲辨识测试（abx）、声纹盲写训练（voice-drill）；双盲结果由页面自动落盘、gate 直读入库并重画曲线。v1.3 起可从拆解项目自动学文风生成「文风卡」并写进写作项目、可用跨书知识库把双盲破绽攒成带版本号的通用规则（≥3 本书复现才晋升）、可直接生成书名与简介候选、可把卷纲/前三章钩子写进数据层、可一键编排三章味道测试。
  当用户说“拆解完了，帮我写我自己的小说 / 仿写一本 / 定个写作方向 / 按这本的骨架开新书 / 要上番茄 / 先别写正文，先把方向聊定 / 我这本要对标 XX / 怎么才算写得像 / 帮我测一下像不像”时使用。
  不适用于：还没有拆解成果却要求直接开写长篇；论文、公文、营销文案等非虚构写作；洗稿、换名照搬、冒充原作者。
---

# 仿写立项（novel-direction-forge v1.3）

## 定位

`novel-style-forge` 负责“读别人的书”，本技能负责“定自己的书”。

它把“我想仿写一本”变成一条可收敛的流水线：

**读拆解成果（intake）→ 提炼可迁移配方（recipe-map）→ 三案并行（pitch）→ 六轮对话定方向（decide）→ 立项书（blueprint）→ 交接参数（handoff）→ 三章味道测试 → 交给写作流水线**

核心信念：**仿写仿的是功能和节奏，不是句子和桥段。** 对话的作用不是把问题一次问完，而是每轮只锁一个决策层，让用户每次只需要回答 4 个带选项的小问题。

**平台默认：番茄小说 · 男频。** 番茄是算法推荐 + 免费广告分成的免费站，写法不是审美问题而是流量问题：8–15 万字发起推荐评估、7 天验证期看章节读完率与追读率、10 万字冷启动、日更 4000/6000 字两档全勤、按 30/50/80/100 万字看读完率、每 3 章一个高潮。平台画像在 `assets/platform-profiles.json`，换平台只换画像，不动流程。

## 核心铁律

1. **一轮一个决策层，一轮最多 4 问**。六轮：定调 → 主角 → 世界 → 主线对手 → 爽点节奏 → 差异化开篇。禁止一次性甩十几问。
2. **每题给 2–4 个具体选项 + 一个推荐默认**。用户说“你定”就采用 `ai_default` 并标 `source=ai`，不追问、不解释三遍。
3. **每轮结束必须复述一句 + 落盘决策卡**（`decide`）。没落盘等于没定，下一轮不许引用。
4. **用户已有想法就直接反向填卡**，跳过对应问题；不要为了流程完整重复问已知信息。
5. **未定就是未定**：立项书里留 `⚠️ 未定（R×Q×）`，不许用默认值假装已定。
6. **搬功能，不搬装置**：配方表每行写清“对标用什么装置实现这个功能 → 我用什么新装置实现同一功能”。连续 8 字与对标装置重合判换皮高风险。
7. **三处必须不同**：主角缺陷、金手指代价、反派动机（或用户在 R5Q1 另定的三处）。这是评审“是不是换皮”的第一落点。
8. **不编造数据**：指标只从拆解产物里读；没跑过的命令标 `NOT RUN`；缺件按 `⚠️` 降级处理，不用“大概是”补。
9. **先味道测试再卷纲**：三章过不了门禁，不许铺分卷。
10. **本技能不写正文**。它交付立项书与交接参数，正文由 `novel-style-forge` 按 `handoff.json` 的约束写。
11. **平台约束优先于个人偏好**。章长、钩子密度、前 8 万字爽点节奏按平台画像走；作者想写 4000 字一章的番茄书，要明确说清代价（追读率会掉），不能默默放行。

## 技能目录

```text
novel-direction-forge/
├── SKILL.md
├── scripts/
│   ├── direction_forge.py    # init / intake / questions / decide / status / pitch / choose / blueprint / handoff / check / tags
│   │                         #   + v1.3 入口：style-learn / evolve / titles / volume / taste / transfer（v1.3.3）
│   ├── transfer.py           # 拆解框架 → 新书框架迁移器：framework.json / framework.md + 从写作项目 canon 同步 mine（v1.3.3）
│   ├── settings_check.py     # 写作侧设定包镜像清单校验：按 assets/writing-bible-manifest.json 做差集（v1.3.4）
│   ├── forge_ext.py          # 扩展实现：文风自动学习、跨书知识库、书名简介、卷纲数据层、三章味道测试编排
│   ├── recipe_map.py         # init / add / set / check / list（配方表与换皮扫描）
│   ├── scenes.py             # 文戏 / 武戏 / 叙述三档基线采样
│   └── style_drills.py       # banlist / abx / voice-drill（三道风格闸）
├── assets/
│   ├── question-bank.json      # 六轮 27 问题库（含 R1Q5a/b 双主追加问；选项 + 推荐默认 + 影响范围）
│   ├── platform-profiles.json  # 平台画像：番茄 / 通用免费站 / 付费站（章节规格、节点、钩子、红线）
│   ├── tomato-tags.json        # 番茄后台标签全清单与上限
│   ├── banlist.json            # 负向清单：禁用词 / AI 套路 / 腔调 / 口水词配额 / 章末升华 / 桥段禁令
│   ├── drill-scenarios.json    # 14 个通用声纹练笔情境（只给情境不给台词）
│   ├── direction-template/     # 立项目录模板（pitch / blueprint / 对话记录）
│   └── writing-bible-manifest.json # 拆解侧 24 模块 → 写作侧设定包镜像清单（唯一事实源；settings_check.py 读它）
└── references/
    ├── 01-intake.md          # 拆解成果读取清单、字段映射、缺件降级
    ├── 02-dialogue-protocol.md # 六轮话术、异常处理（跳轮/委托/回退/沉默）
    ├── 03-recipe-transfer.md # 可迁移与不可迁移、换皮判定、配方填写范例
    ├── 04-pitch-and-blueprint.md # 三案写法、立项书结构、节拍表
    ├── 05-handoff.md         # 交接参数、参数注入、三章味道测试与验收
    └── 06-tomato-platform.md # 番茄规则、节点排期、书名简介、追读诊断、审核红线
```

按需读取：跑对话前读 `02`；填配方表前读 `03`；写三案/立项书读 `04`；交接与验收读 `05`；番茄的节点、书名、追读诊断、审核红线读 `06`；对不上字段读 `01`。

## 命令行约定

先定位 `<skill_dir>`（本文件所在目录），Windows PowerShell：

```powershell
$env:PYTHONIOENCODING='utf-8'
$S = "<skill_dir>\scripts"
python -X utf8 "$S\direction_forge.py" --help
python -X utf8 "$S\recipe_map.py" --help
```

退出码：`0` 成功；`1` 参数/文件/JSON 错误；`2` `--strict` 下有阻断项。零第三方依赖，Python 3.9+。

## 工作流

### 第 0 步：判断用户处在哪一步

- 只说“想仿写我的小说 / 拆解完了怎么办” → 走第 1 步起全程。
- 已有立项目录，想继续聊 → 先 `status`，从第一个未完成轮次接着问。
- 已定方向要改 → 找到对应决策卡 id，重跑 `decide` 覆盖，再 `blueprint`。
- 想直接写正文 → 先看 `check`；BLOCK 状态下不写正文，把缺项补完。

### 第 1 步：初始化与收料

```powershell
python -X utf8 "$S\direction_forge.py" init "E:\小说写作\<新书>-立项" --title "<暂定书名>" --source "E:\小说写作\小说拆解文风\<对标>-文风拆解" --platform 番茄小说 --channel 男频 --aux "书名=只取哪一维;书名2=只取哪一维" --anti "绝对不想像的那本"
python -X utf8 "$S\direction_forge.py" intake "E:\小说写作\<新书>-立项"
```

`--platform` 决定章节规格、日更档位、上架节点和审核红线；`--channel` 决定默认爽点和书名路数。用户没说就按番茄·男频走，不要为此多问一轮。

`intake` 只汇总已有拆解产物，不新增推断。它给出：
- 规模与节奏实测：章节数、单章均字、句长、短句/长句比、段均字、对白比
- 五阶段趋势（判断原作节奏有没有变形）
- 题材权重（12 主题覆盖率，>90% 标“关键词过宽需人工复核”）
- 反派阶梯（层级 / 章节区间 / 施压方式）
- 章末类型、冲突来源、可学技法与不可复制条目数
- 缺口清单（`advisories`）

**开对话前只读 3 行**：章节数+单章均字、对白比、反派层数。不要把整份 intake 甩给用户。

### 第 2 步：建配方表骨架

```powershell
python -X utf8 "$S\recipe_map.py" init "E:\小说写作\<新书>-立项"
python -X utf8 "$S\recipe_map.py" list "E:\小说写作\<新书>-立项"
```

自动生成 15 行左右：结构/语言（章长、对白比、句长）、章末钩子、冲突来源、题材权重前三、反派前三层、敌方系统失误模式，外加 3 行必须人工填的人物层（开局憋屈装置、翻盘凭证、第一章三件事）。

**“我的替代”为空的行走不了门禁**，这是设计如此：没想出替代方案就等于准备照抄。

### 第 3 步：六轮对话定方向

题库：

| 轮 | 主题 | 要锁的决策 | 关键问题 |
|---|---|---|---|
| 0 | 定调 | 味道距离 / 签约模式 / 频道 / 主分类 / 体量与完读率节点 / 日更档位 | 像到什么程度、进哪个池子 |
| 1 | 主角 | 出身 / 欲望 / 缺陷 / 金手指+代价 | 他凭什么翻盘，代价是什么 |
| 2 | 世界 | 体系 / 代价 / 格局 / 普通人怎么活 | 变强要付出什么 |
| 3 | 主线与对手 | 一句话主线 / 反派梯度 / 动机锚 / 不可兼容点 | 为什么必须打到底 |
| 4 | 爽点节奏 | 爽点主类型 / 间隔 / 钩子 / 卷结构 | 多久给一次爽点 |
| 5 | 差异化开篇 | 三件套 / 读者承诺 / 书名 / 开篇策略 | 哪三处必须不同 |

每轮标准动作：

```powershell
# 1) 出题（带 ⭐推荐）
python -X utf8 "$S\direction_forge.py" questions "<目录>" --round 0

# 2) 收答案落盘（“你定”= 采用推荐）
python -X utf8 "$S\direction_forge.py" decide "<目录>" --round 0 --set "R0Q1=b,R0Q2=a,R0Q3=你定,R0Q4=你定"

# 3) 确认进度
python -X utf8 "$S\direction_forge.py" status "<目录>"
```

- 平台支持选择题时，优先用 `interaction_ask` 一次投 3–4 题，选项就是题库里的 label；用户也可以直接自由作答。
- 自由题（R3Q1 主线、R3Q4 不可兼容点、R5Q2 读者承诺）必须给填空模板，例如“主角要 ___，___ 挡着，晚一步 ___ 就没了”。
- 一轮结束复述一句：“定调：换味保骨 + 男频同题材换地图 + 120 万 + 日更 4000”，然后进下一轮。
- **追加问（v1.3）**：R1Q5 答 `d 双主/群像`（或已作答）时会多出 `R1Q5a`（两人关系与主副篇幅，如 8:2）、`R1Q5b`（正文称呼规则：称呼/大名各在什么场合用）。它们不计入 27 问进度，但答了要落盘——`R1Q5b` 会直接变成写作项目的 `name_rules`。
- **角色名单数据层（v1.3）**：用特殊键一次写清谁是谁：
  `decide "<目录>" --round 1 --set "leads=彭小江:小九:主:8/张智豪:阿豪:副:2"`（大名:称呼:位次:篇幅权重[/下一人]）。它同时生成 `name_rules`、进立项书第 2 节、进 `handoff.leads` 与 `project.json.rules.name_rules`。
- 详细话术与异常处理读 `references/02-dialogue-protocol.md`。

### 第 4 步：三案并行

```powershell
python -X utf8 "$S\direction_forge.py" pitch "<目录>"
python -X utf8 "$S\direction_forge.py" decide "<目录>" --set "pitch=B"
```

三案只在一条轴上不同，方便对比：

- **A 同题异构**：题材不变、世界全新（最稳，最容易被说像）
- **B 结构移植**：换题材、留骨架（反差最大，要自己立规则）
- **C 混血远亲**：借节奏 + 掺第二类型（差异化，注意主副比例）

生成的是骨架。选定后把它扩成 300 字 pitching 稿（一句话/主角/世界/差异化/风险），再进立项书。写法见 `references/04-pitch-and-blueprint.md`。

### 第 5 步：填配方表，跑到 PASS

```powershell
python -X utf8 "$S\recipe_map.py" set "<目录>" --id F09 --my "宗祠除名加族老施压，堵门断粮，雇水匪半夜凿船"
python -X utf8 "$S\recipe_map.py" add "<目录>" --layer 人物 --function "反派第一次让步的诱因" --device "<对标用了什么>"
python -X utf8 "$S\recipe_map.py" check "<目录>" --strict
```

- 人物层三行必须**真读** `style/*dna*.md` 与抽读章节后再填，不许凭题材想象。
- `check` 会把“我的替代”与“对标装置”做汉字 n-gram 比对（去数字标点）：`≥8 字` 判高风险，`5–7 字` 判中风险人工复核。
- 门禁：有任何一行未填 → `BLOCK`；有高风险 → `BLOCK`；只有中风险 → `WARN`；全绿 → `PASS`。

### 第 6 步：立项书与门禁

```powershell
python -X utf8 "$S\direction_forge.py" blueprint "<目录>"
python -X utf8 "$S\direction_forge.py" check "<目录>" --strict
```

产出 `blueprint.md` + `blueprint.html`（HTML5+CSS3+JS+emoji，可打印、带目录、无滚动淡入动画，手机端不会整节空白）。

立项书 14 节：一句话定位 / 主角（含 v1.3 的角色名单与称呼规则表）/ 世界 / 主线与对手 / 爽点与节奏（含实测约束表）/ 分卷节拍表 / 前三章钩子 / 差异化红线 / 禁忌清单 / 配方表状态 / **平台上架检查表（含开书标签回填与校验）** / **文风卡（自动学习）** / **跨书成长规则** / 下一步。第 11 节按平台画像列出签约字数、8–15 万推荐评估窗口、7 天验证期、10 万冷启动、完读率节点、黄金三章、书名简介规则、审核红线和上架前自检，并把 `tags.json` 的 7 个阅读标签 + 11 个内容标签连同上限校验一起列出。第 6、7 节从 `volumes.json` 渲染（v1.3），改卷纲用 `volume` 命令，重跑 `blueprint` 不会再把整表冲成“待共创”。

`check` 的阻断项：任一轮未完成、配方表未 PASS、未选方向、立项书仍有 `⚠️ 未定`。**BLOCK 不允许开写正文。**

### 第 7 步：开书表单回填（番茄必做）

```powershell
# 1) 回填标签（只写要改的项，其余保留原值）
python -X utf8 "$S\direction_forge.py" tags "<目录>" --set "主分类=传统玄幻;主题=东方玄幻,高武世界;角色=无女主;阅读情节=升级流,打脸;内容情节=复仇,逆袭;情感=;人设=天才;世界观=洪荒"

# 2) 校验并导出可照抄的表单
python -X utf8 "$S\direction_forge.py" tags "<目录>" --export
```

- 真实清单在 `assets/tomato-tags.json`，是从后台两个弹窗抓的：主分类 17、主题 34、角色 22、阅读情节 80；内容情节 144、情感 58、人设 94、世界观 60。
- **三个以前只能手改 md 的字段（v1.3 起可写可校验）**：签约模式、主角名、简介。
  ```powershell
  python -X utf8 "$S\direction_forge.py" tags "<目录>" --meta "签约模式=半连载模式;主角名=彭小江、张智豪" --export
  # 简介单独灌入（多行用 --set 的 meta= 形式，或直接写 direction.json 的 meta.intro）
  ```
  校验口径：签约模式按后台原文比对（写“半连载”会给“建议写 半连载模式”的 WARN，不阻断）；主角名各 ≤5 字、只填前两个，并对齐 `leads`；简介 50–500 字。三字段成就进 `开书表单.md` 表格 + 简介正文段，**重跑 `--export` 不再冲掉**。
- 硬规则由脚本挡：主分类必须且只能 1 个（**签约后不能改**）、主题/角色/阅读情节各 ≤2、内容情节 ≤4、情感 ≤2、人设 ≤4、世界观 ≤1；写了清单外的名字会 WARN 并给近似建议。
- 产出 `开书表单.md`：书名（≤15 字）、签约模式、目标读者、7 个阅读标签、11 个内容标签、主角名（各 ≤5 字）、简介（50–500 字），逐项对着后台填。
- 标签不是创意输入，是**结果校验**：主角、世界、主线定完才回填；回填时对不上，要么改标签、要么改设定，不许两边都留着。

### 第 8 步：交接给写作流水线

```powershell
# 1) 生成交接参数（章长/对白比/句长/钩子/禁用词/角色种子）
python -X utf8 "$S\direction_forge.py" handoff "<目录>" --target "E:\小说写作\<新书>"

# 2) 建写作项目（novel-style-forge）
python -X utf8 "<novel-style-forge>\scripts\style_forge.py" init "E:\小说写作\<新书>" --title "<书名>" --genre "<题材>" --purity "<纯度>"

# 3) 把约束合并进 project.json 的 rules
python -X utf8 "$S\direction_forge.py" handoff "<目录>" --target "E:\小说写作\<新书>" --apply
```

- `handoff` 同时写出 `role_seeds`（主角/反派）与 `volume_seeds`，用于第一步填 `roles.json`；v1.3 起 `role_seeds` 带 `leads`（大名/称呼/位次/权重），`volume_seeds` 带已填的卷表与前三章钩子。
- **味道距离自动翻译（v1.3）**：立项侧说“同味换世 / 换味保骨 / 只留骨”，`style_forge init` 只认 `形似 / 神似 / 复刻`。`handoff` 现在直接给可执行值并在 `purity_note` 写明映射（同味换世→形似、换味保骨→神似、只留骨→复刻），不用再撞 `invalid choice`。
- **`--apply` 追加写入（v1.3）**：除原有 `rules` 项外，还写 `rules.name_rules`（正文称呼规则）、`rules.style_card`（文风卡精简版）、`rules.evolve_rules`（跨书规则，有才写）、`project.json.leads`，并把 `文风卡.md` 拷到写作项目根目录。不覆盖拆解项目自己的 DNA 文件。
- `handoff` 会把对标实测章长夹进平台区间（番茄 1900–2600，目标取实测与区间交集），对白比取「对标 / 平台」较高值（番茄 0.30），并写入 `platform` 块（节点、黄金三章、审核红线、指标口径）。
- `--apply` 只合并 `rules`（句长/对白比/比喻上限/情绪标签上限/禁用词/禁用句式/章长/钩子），不覆盖已有设定。
- 之后按 `novel-style-forge` 第 4–6 步：建章节目录 → brief → 写前三章 → `gate_audit.py` + `originality.py`。
- **三章味道测试通过**才回填 `outline/volume-outline.md`，再铺分卷。

### 第 8.5 步：自动学文风 / 跨书成长 / 数据层（v1.3 新增）

这四件事以前靠人抄、靠人记、靠人重填；现在全部有命令。

#### 1）从拆解项目自动学文风 → 文风卡

```powershell
python -X utf8 "$S\direction_forge.py" style-learn "<立项目录>"            # 对标目录默认取 direction.json
python -X utf8 "$S\direction_forge.py" style-learn "<立项目录>" --source "<拆解项目>"
```

读六处、产两份：

| 读什么 | 落成什么 |
|---|---|
| `style/style-profile.json` 的 metrics | 表层指标表（句长/短句/长句/段长/对白/问号密度）+ 撑分三项 |
| `deep-dive/spec/style-spec.json` 的 seven_params | 七参数断言与区间 |
| `deep-dive/coach/write-brief.json` 的 style_params | 亲笔断言（写前照抄的口径） |
| `deep-dive/human-texture/rules.json` 的 techniques | 人情味手法清单（借物传情/留白不解释…） |
| `style/writing-dna.md` 的项目级红线、写前 30 秒校准卡 | 红线 + 开写前 30 秒校准清单 |
| `deep-dive/characters/cards/<主角>.json` 的 voice | 声线锚（称呼/口癖/样句/语域） |

产物：`style-learn.json`（机器用，带指纹 digest）与 `文风卡.md`（人读，8 节，写前 30 秒看第 1、2 节）。`handoff` 自动带 `style_card`，`--apply` 把卡拷进写作项目——**不用再把 DNA 里的数字手抄进 project.json**。拆解产物缺项时只报缺口（例如没有拟声词密度），不补造数字。

#### 2）自动成长：跨书知识库（≥3 本才晋升）

知识库默认在 `..\novel-direction-knowledge\`（与两个 skill 同级，可用环境变量 `NDF_KNOWLEDGE` 改），不被 skill 同步覆盖。

```powershell
# 每次一本书收工，记一条账（双盲曲线、spec、破绽轴）
python -X utf8 "$S\direction_forge.py" evolve --record "<立项目录>" --drills "<双盲记录.json>" --spec "<spec 验收.json>" --note "长句率偏低"
# 看账本、看晋升
python -X utf8 "$S\direction_forge.py" evolve
```

- `lessons.json`：每本书一行（书名、纯度、频道、spec、每轮双盲 rate/seed/band、破绽轴、备注）。
- `rules.json`：**同一破绽轴在 ≥3 本不同书复现才晋升为通用规则**（带 `version` 与 `history`，版本号随晋升递增）；不足 3 本留在 `candidates` 继续攒证据。
- 破绽轴识别：从 `双盲诊断.md`、`--note` 里按词表归类（长句率/问号/拟声词/数字密度/对白提示语/感叹号/解释性叙述/段落节奏）。
- 成长会**真的改输出**：立项书第 13 节列出当前生效规则，`handoff.evolve.rules` 带进写作项目 `rules.evolve_rules`——规则不是摆设。

#### 3）书名与简介：生成 + 校验

```powershell
python -X utf8 "$S\direction_forge.py" titles "<立项目录>" --nouns "身份=杂役;意象=抽丁簿;器物=名册;动作=改规矩"
```

按番茄巅峰榜命名法出 4 个候选（否定身份 / 短意象 / 器物 / 动作前置），自动查 ≤15 字、去重；再出一版简介草稿并校验 50–500 字与禁用词。产物 `书名与简介.md`。选中后用 `decide --set "title=书名"` 落盘。

#### 4）卷纲与前三章钩子：写进数据层

```powershell
python -X utf8 "$S\direction_forge.py" volume "<目录>" --set "1=目标|主要对手|爽点结算|卷末转折;2=..."
python -X utf8 "$S\direction_forge.py" volume "<目录>" --hooks "1=悬念|要留的问题;2=反转|...;3=新麻烦|..."
```

写入 `volumes.json`，`blueprint` 从数据渲染，**重跑不会覆盖**；也可以用 `decide --set "volume=..."/"hooks=..."`。没填的卷仍是“待共创”，不许假装已定。

#### 5）三章味道测试一键编排

```powershell
python -X utf8 "$S\direction_forge.py" taste "<目录>" "第1章.md" "第2章.md" "第3章.md" `
  --project "<拆解项目>" --source "<对标原文.txt>" --out "<出稿目录>" --rounds 20 --seed 71 --originality
```

一次跑完：逐章 `banlist`（硬项 0 容忍）→ 三章合并 `abx`（默认 20 题，单章凑不够题量）→ 可选 12 字查重 → 写 `三章味道测试.md` 汇总。测完把 `ABX-RESULT` 行或页面 localStorage 喂 `gate --from-json` 入库。

### 第 9 步：开写后的三道风格闸

立项解决“写什么”，这三道闸解决“像不像”。**顺序不能颠倒**：先禁掉不该出现的，再测能不能分辨，最后练声线。

```powershell
$DR = "<novel-direction-forge>\scripts\style_drills.py"

# 闸一：负向清单（每章写完就跑，硬项 0 容忍）
python -X utf8 "$DR" banlist --draft "<章稿.md>" --project "<拆解项目>" --out "<出稿目录>"

# 闸二：双盲辨识（前三章、每卷首章、每 10 万字各测一次）
python -X utf8 "$DR" abx --draft "<章稿.md>" --source "<对标原文.txt>" --rounds 5 --chars 200 --out "<出稿目录>"

# 闸三：声纹盲写（开写前 20 组，主角/反派/长辈/损友各 5 组）
python -X utf8 "$DR" voice-drill --list --project "<拆解项目>"
python -X utf8 "$DR" voice-drill "江寒" --project "<拆解项目>" --out "<出稿目录>" --seed 7
python -X utf8 "$DR" voice-drill "江寒" --project "<拆解项目>" --check "<你的练笔.md>" --out "<出稿目录>"
```

| 闸 | 抓什么 | 判定 | 怎么用 |
|---|---|---|---|
| banlist | 禁用词、AI 套路句（瞳孔/嘴角/呼吸）、文青腔、说教腔、情感说明书、口水词配额、AI 副词密度、章末升华 | 硬项命中 → `FAIL`（退出码 2）；腔调/副词超密度 → `WARN` | 每章必跑；`FAIL` 先改再谈像不像 |
| abx | 分不清哪段是原文、哪段是你写的 | 正确率 ≤55% 极佳 / 56–75% 有破绽 / >75% 差距明显 | 生成单文件 HTML，手机也能开；答案在 `双盲答案-勿先看.json`，测完再看 |
| voice-drill | 角色说错话（OOC）、句长跑偏、口癖丢失 | 口癖项为参考分；禁用句命中直接扣到“OOC 风险” | 先盲写出题，再 `--check` 体检；同一角色连练 3 组再换人 |

三条纪律：

1. **banlist 先于 abx**：连“瞳孔一缩”都没删干净，双盲一定被猜出来，测了没意义。
2. **abx 是唯一客观的“像不像”**：参数达标不等于读感像；正确率压到 55% 以下再铺量。
3. **voice-drill 服务于新书角色**：`--check` 对新书主角跑时，口癖命中按参考分看（人名换了，口癖自然不同），句长、短句率、标点习惯、禁用句四项才是硬指标。

**开写闸（v1.2.1 起）：`spec ≥95` 且 双盲"两轮不同 seed 都 ≤45%、平均 ≤42%"，才允许开写。**

```powershell
python -X utf8 "$DR" gate --spec 100 --rate 38 --rounds 16 --seed 23 --draft "第1-3章" --log "<出稿目录>\双盲记录.json"
```

### 测完自动落盘：不用截图，不用手抄（v1.2.2 起）

`abx` 生成的页面会把结果自动写进三处，AI 直接读、用户不用截图：

| 位置 | 内容 | AI 怎么读 |
|---|---|---|
| `localStorage` | `abx:latest`、`abx:all`、`abx:<稿>:<seed>`，含逐题作答与对错 | 浏览器里 `evaluate` 取 `localStorage.getItem("abx:latest")` |
| 页面标题 | `双盲 44% (7/16) · seed53 · 稿名` | 读标签标题即可，`listTabs` 就能看 |
| 结果区 | `ABX-RESULT {"draft":...,"seed":53,"rounds":16,"right":7,"rate":44}` + 复制按钮 | `getPageText` 抠这一行 |

拿到结果后一条命令入库并重画曲线：

```powershell
# 方式一：喂 JSON（localStorage 原文、或 ABX-RESULT 后半段）
python -X utf8 "$DR" gate --from-json '{"draft":"试笔v7","seed":53,"rounds":16,"rate":44,"spec":100}' --log "<出稿目录>\双盲记录.json"
# 方式二：喂文件（把结果存成 json 后直接给路径）
python -X utf8 "$DR" gate --from-json "<结果.json>" --log "<出稿目录>\双盲记录.json"
# 手改过记录、想重画曲线
python -X utf8 "$DR" curve --log "<出稿目录>\双盲记录.json"
```

`gate` 每入库一轮会自动刷新三张表：`双盲记录.json`（机器日志）、`开写闸结果.md`（本轮判定）、`双盲曲线.md`（全部轮次的曲线图 + 按稿汇总）。**曲线只认 JSON，不认手抄**——以后不要在 md 里手填正确率，改完稿测完跑 `gate` 就有了。

> 注意：`file://` 页面各自的 localStorage 相互隔离，所以跨轮累积靠的是 `双盲记录.json`；页面存储只保它自己那一轮，AI 读完即入库。

| 档位 | 条件 | 动作 |
|---|---|---|
| `PASS` | 两轮不同 seed 都 ≤45% 且平均 ≤42%（单轮 ≤30% 直接过） | 开写；≤30% 可当基线模板 |
| `RETEST` | 单轮 ≤45% 只测了一次；或 46–60% | 换 seed 再测一轮 / 按错题改一轮 |
| `REVISE` | 两轮平均 >42%；或 61–75% | 按 5 轴改：感叹号 / 提示语 / 心理直说 / 数字密度 / 长句与段长 |
| `FAIL` | >75% | 停写，回 banlist + 七参数 |
| `STOP` | 同一稿测满 3 轮仍不过 | 停止刷题，改稿再测 |
| `REPEAT` | 同稿同 seed 又测一次（同页重测） | 只记作答稳定性，不开新一轮、不覆盖前轮判定；要定案换新 seed 出新题 |
| `BLOCK` | spec <95 | 先修参数，双盲测了也没意义 |

**为什么要防运气**：正确率是“猜”的结果。8 题里 ≤3 对（≤40%）有 **36%** 概率纯靠猜拿到；16 题 ≤6 对 23%；20 题 ≤8 对 25%。所以题量必须 ≥16（正式章节合并到 20），且两套 seed 都达标，运气概率才降到 ~9%。**只测一轮就宣布过闸，这个门是漏的。**

abx 支持多稿合并凑题量（单章 2200 字只够 8–10 题）：

```powershell
python -X utf8 "$DR" abx --draft "第1章.md" "第2章.md" "第3章.md" --source "<原文.txt>" --rounds 20 --chars 200 --seed 23
```

`banlist.json` 与 `drill-scenarios.json` 在 `assets/` 下，直接改 JSON 就能扩词表和情境；不要改脚本里的判定阈值口径。

### 第 10 步：拆解框架迁移器（transfer.py，v1.3.3 起）——把对标的“骨架”搬到新书

立项后要把“对标书为什么能用”搬成新书能填的框架，一条命令从拆解项目里取骨架，并把写作项目已填的“我的版本”同步进 `mine`：

```powershell
python -X utf8 "$S\direction_forge.py" transfer "<立项目录>"
# 产出 <立项目录>/framework.json + framework.md
```

- **读什么**：`enemies/enemy-system.json`（敌方阶梯 6 层）｜`craft/craft-map.json`（配方表 15 条、爽点/金手指/仇恨供给/货币）｜`characters/characters.json`（按功能位分槽）｜`systems` + `martial`｜`timeline`｜`plot`。
- **产出什么**：`framework.json` = 对标层（`enemy_ladder / craft / plot / characters / world / recipe / volumes`） + `mine` 六段（`xi_system / enemy_ladder / character_slots / world_rules / clocks / ledger_seed`）；`framework.md` 是给人看的一页表，“我的版本”有内容就渲染、空才标待填。
- **mine 从哪来**（v1.3.3，重跑**不会冲掉**已填的 mine）：读 `handoff.json.target_project` 指向的写作项目里五份 canon —— `world/xi-system.json`（换息体系 seven 字段 + tiers）｜`outline/enemy-ladder.json`（五层对手：施压/决策水平/退场/爽点凭证）｜`roles/function-slots.json`（主角/副线/施压者/引路人/见证人/垫脚/拖后腿，空缺写 `gap: true`）｜`world/world-rules.json`（era/calendar/factions/taboo）｜`world/ledger.json`（未结 clocks + 变量/限额/物品种子）。canon 文件缺的键回退已有 `framework.json.mine`。
- **口径**：迁移器只搬“结构/槽位/阶梯”，不搬专名、桥段与原句；“我的版本”只认写作项目 canon 文件，别手改 `framework.json`（改 canon 再跑 transfer 覆盖同步）。未到那一卷的照实写“待定/待写”，别提前编满。

### 第 11 步：防漏检查：设定包镜像清单（settings_check.py，v1.3.4 起）

**铁律：规划写作侧设定（总纲/地图/势力/体系/人物/细纲/开篇/时间线…）前，先读 `assets/writing-bible-manifest.json` 做差集，不许凭记忆列清单。** 本清单是拆解侧 deep-dive 24 模块 → 写作侧的镜像/跳过对照表（每个镜像模块写清：镜像文件、必填字段、阶段 P0/P1/P2、校验方式；不镜像的写明承接方）。

```powershell
python -X utf8 "$S\settings_check.py" "<写作项目>" --stage P0        # 卷1开写前：必须 0 FAIL
python -X utf8 "$S\settings_check.py" "<写作项目>" --stage P1        # 开新卷前：含 P0+P1
python -X utf8 "$S\settings_check.py" "<写作项目>" --stage all       # 卷末/每10万字体检：看 P2 该补啥
```

- **不作为每章固定动作**：每章只靠 `forge_assist brief` 带本章需要的 beat/场景/对手/表现提示；全清单检查只在 4 个触发点跑——① 立项 handoff 建写作项目后（P0）② 开新卷前（P1）③ 拆解侧模块有新增/升级时同步清单 ④ 卷末/每 10 万字（all）。
- **阶段口径**：P0=卷1开写前必须有（故事圣经 story-bible/地图/factions/定价与体系/敌方卡/角色/章级细纲/前10章开篇）｜P1=卷1内滚动（关系图/表现矩阵/身份服化道/旧案时间线/敌方功法）｜P2=卷2+按需（百艺/经脉/秘籍逐境）｜skip=不镜像并写明承接方（如 300 字验货、标签、健康）。
- **维护**：拆解侧出现新模块（deep-dive 新目录）→ 先在 manifest 里加一条（`mirror/files/fields/stage/validator`，或 `stage: skip` + `skip_reason`），再谈写作侧要不要建。`settings_check.py` 的 validator 识别 `enemy_ladder / map / systems_and_prices / beats / roles / relationships / performance / identity / md_table / md_sections / generic_list`。

## 对话协议要点（完整版见 references/02）

- **一次只问一轮**。用户回“都行”，就把该轮全部按推荐默认走，标 `source=ai`。
- **鼓励自由作答**。用户说“我要写一个漕帮渡口的故事”，直接把这句话拆进 R0Q2/R3Q1，不再问同类问题。
- **允许跳轮**。用户跳过第 2 轮直接聊爽点，就记录到第 4 轮，`status` 会显示缺口，最后统一补。
- **允许回退**。用户改主意，重跑 `decide` 覆盖同 id；`direction.json` 保留 `log`。
- **禁止术语墙**。问“金手指形态”时补一句“就是别人没有、只有他有的那个本事”。
- **禁止替用户做审美判断**。给推荐可以，说“这样最好”不行；推荐后面要跟一句代价。

## 质量门禁（交付前逐项确认）

- [ ] `intake.json` 存在，且断言的指标都能在拆解产物里找到出处。
- [ ] 六轮 24 问全部落盘；`source=ai` 的条目已向用户明示“这些是我按推荐定的，你可以改”。
- [ ] 配方表 `gate=PASS`（或 `WARN` 且每一条中风险都已说明为何只是功能同构）。
- [ ] 差异三件套已写死，且与配方表 `must_differ` 一致。
- [ ] `blueprint.md` 无 `⚠️ 未定`；`blueprint.html` 能正常打开。
- [ ] `handoff.json` 的章长区间不是极值章（已按均字 ±35% 夹住）。
- [ ] `--apply` 后 `project.json.rules` 已含句长/对白比/禁用词，且未覆盖用户已有设定。
- [ ] `handoff.json` 的章长区间落在平台区间内（番茄 1900–2600）；若对标均字被夹过，已在交付时说明。
- [ ] 立项书第 11 节完整，未出现“未配置平台画像”；黄金三章、书名规则、审核红线都在。
- [ ] 审核红线已逐条过一遍（涉政 / 色情 / 过度血腥 / 涉黑涉毒 / 封建迷信 / 医疗指导 / 未成年人）。
- [ ] 前 8 万字节奏已规划：每 3 章一个高潮，章章有钩子。
- [ ] 前三章各跑过 `banlist`，硬项为 0（不是“大概没有”）。
- [ ] 开写闸跑过 `gate`：spec ≥95，且两轮不同 seed 的双盲都 ≤45%、平均 ≤42%（结果为 `PASS`）；曲线见 `双盲曲线.md`。
- [ ] 同稿测不满 3 轮就过不了 → 已按 `STOP` 改稿，没有继续刷题。
- [ ] 开写前对主角/反派各跑过 ≥5 组 `voice-drill`，`--check` 得分 ≥70。
- [ ] 跑过 `style-learn`：`文风卡.md` 与 `style-learn.json` 已生成，缺口（如无拟声词密度）已在卡里明示，没有补造数字。
- [ ] `--apply` 后 `project.json.rules` 含 `name_rules` 与 `style_card`，`文风卡.md` 已拷到写作项目根目录。
- [ ] 卷表与前三章钩子写在 `volumes.json`（`volume --set/--hooks`），重跑 `blueprint` 后仍在，不是手改 md。
- [ ] 开书表单三字段（签约模式 / 主角名 / 简介）在 `direction.json.meta`，`tags --export` 重跑不丢。
- [ ] `evolve --record` 已记账；立项书第 13 节标出知识库版本，无晋升规则时明说“还在攒证据”，不假装有。
- [ ] 写作侧设定包跑过 `settings_check.py <写作项目> --stage P0` 且 0 FAIL；列设定清单前读过 `assets/writing-bible-manifest.json`，没有凭记忆漏模块（地图/势力/体系/敌方/细纲/开篇）。
- [ ] 交付时说明：定了什么、哪些是推荐默认、还剩哪些判断要作者拍板。

## 边界

- 不改写、不代写正文；正文归 `novel-style-forge`。
- 不替用户决定题材和审美，只提供带代价的选项。
- 对标文本仅用于分析功能与节奏；未获授权不得复制原作表达或商业洗稿。
- 若用户要求“照搬原文只改人名”，只做配方表里“功能 → 新装置”的替换方案，不提供逐句改写。
- 脚本不可用时按第 2–7 步手工完成同样的检查，并明确标注脚本 `NOT RUN`；不要编造门禁结果。

## 实测踩坑与约定（v1.3.1，2026-12-30 首跑《我不是杂役》补充）

- **2026-12-30 漏模块事故**：给《我不是杂役》规划写作侧设定时，只按写作项目现状列了“总纲/势力/地图/细纲”，漏掉拆解侧已有的**体系/价格、场景表现矩阵、身份阶层服化道、前10章开篇、旧案时间线、敌方动机档案**。根因：凭记忆列计划，没先读拆解侧 24 模块清单。修复：固化 `assets/writing-bible-manifest.json` + `settings_check.py`；写在 SKILL 第 11 步与质量门禁；**以后规划写作侧设定前必须先读清单做差集**，不是每次写正文都查（每章由 brief 带要素）。

- `taste` 的逐章 `banlist` 按章各存一个目录：`banlist/<章名>/负向清单检查.md`；汇总报告的章名写成 `第N章-xxx/正文.md`（旧版同目录会互相覆盖，已修）。
- `volume --set/--hooks` 写完只是进 `volumes.json`，**必须重跑 `blueprint`** 才会刷新立项书第 6/7 节（命令现在会提示）。
- 双盲的 `draft` 名统一用「书名-第1~3章」，页面 localStorage 里的 draft 与 `gate --from-json` 保持一致，按稿汇总才不会散。
- 单轮正确率 ≤30% 直接判 `PASS`（优秀基线），不用再换 seed 补测；31–45% 才需两轮不同 seed 都 ≤45% 且平均 ≤42%。
- `evolve --record` 之后重跑一次 `blueprint`，第 13 节才会反映刚记的账。
- 卷纲的顺序：三章味道测试 `gate` PASS → 才填 `volumes.json` → 回填写作项目 `outline/volume-outline.md`（五卷弧 + 角色弧线 + 伏笔总表），并把已回收伏笔在 continuity 里标 `payoff_chapter`。
- 写作项目的事实 `known_by`、新角色建卡等坑见 novel-style-forge SKILL.md 的「实测踩坑」一节。
- `transfer`（v1.3.3）只搬结构不搬专名/桥段/原句：对标层是原样对照，`mine` 由写作项目 canon 文件同步（`world/xi-system.json`、`outline/enemy-ladder.json`、`roles/function-slots.json`、`world/world-rules.json`、`world/ledger.json`），重跑不冲掉已填项；`characters.json` 888 人只按功能位分槽，不逐个迁。

- **补齐 P0 六项的顺序（2026-12-30《我不是杂役》实测）**：先写 `outline/story-bible.md`（总纲）→ `world/prices.json`/`systems.json`（价格/体系）→ `world/factions.json`+`map.json`+`map.md`（势力/地图）→ `outline/enemy-cards.json`+回填 `enemy-ladder.json` 动机字段 → `outline/chapter-beats.json`（第1–15章，1–3回填已写、4–15待写）→ `outline/plot.json`+`opening.md`；跑 `settings_check.py --stage P0` 直到 FAIL 0。
- **settings_check 的引用硬约束**：`map.json` 里每个地点的 `faction` 必须原样等于 `factions.json` 的 `name`，**不能带括号备注**（如“彭氏宗族（旁支末户）”会判 FAIL，括号信息放 `sub`/`note` 字段）；`prices.json` 待定条目占位要写 `value: "待定"` 不能写 `null`（否则 WARN 缺 value）；`enemy-ladder.json` 每层补 `core_motive/valid_grievance/wound/fear/resources` 并把敌卡 `id` 填进 `card_ref`。
- **细纲/敌卡/新地名凡本轮新拟的草案**（如第4–15章新情节、西厢/收条/族老会）须在汇报里显式标“待九哥拍板”，不得当作已定 canon 直接写进正文。
