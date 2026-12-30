# 《AI小说仿写立项工具Skill软件》

> **novel-direction-forge · v1.3.0**  
> 一套面向中文网络小说的本地化 AI Agent Skill：把“我想仿写一本”变成可收敛、可门禁、可交接的六轮立项流水线。  
> 协作配套：[novel-style-forge](https://github.com/aimeeby168/novel-style-forge)（拆解与写作）。

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-1.3.0-orange.svg)](VERSION)
[![No Dependencies](https://img.shields.io/badge/dependencies-stdlib--only-brightgreen.svg)](#环境要求)

---

**版本亮点（按 SemVer 严格降序，最新版本置顶）**

> **v1.3.0 从立项到开写闸的完整闭环**：新增 `style-learn`（从拆解项目自动学文风生成「文风卡」并注入写作项目）、`evolve`（跨书知识库，破绽轴 ≥3 本书复现才晋升带版本号的通用规则）、`titles`（书名候选＋简介草稿）、`volume`（卷表与前三章钩子写入数据层）、`taste`（三章味道测试一键编排）。  
> 六轮带选项对话定方向：定调 → 主角 → 世界 → 主线对手 → 爽点节奏 → 差异化开篇；配方表逐行做“功能同构、表达全新”的换皮风险扫描。  
> 三道风格闸：`banlist` 负向清单、`abx` 双盲辨识测试（页面自动落盘）、`gate` 开写闸（双样本防运气、防刷题），以及 `voice-drill` 角色声纹盲写训练与体检。

## 目录

- [这是什么](#这是什么)
- [核心能力](#核心能力)
- [仓库结构](#仓库结构)
- [环境要求](#环境要求)
- [安装与启用](#安装与启用)
- [快速开始](#快速开始)
- [六轮对话问什么](#六轮对话问什么)
- [三道风格闸](#三道风格闸)
- [产物](#产物)
- [门禁](#门禁)
- [番茄平台硬约束](#番茄平台硬约束)
- [注意事项与边界](#注意事项与边界)
- [贡献与许可](#贡献与许可)

---

## 这是什么

`novel-direction-forge` 是“仿写立项”技能：拿一本已经用 `novel-style-forge` 拆完的小说（`book-map` 实测指标、五份写作 DNA、角色卡、主题取证、敌方系统、作者画像），用**六轮带选项的对话**把写作方向聊定，产出配方表、A/B/C 三案、立项书和交接参数，再交给 `novel-style-forge` 开写。

它不是写作工具，是**决定怎么写**的工具。正文仍然归 `novel-style-forge`。

一句话流程：

**读拆解成果（intake）→ 提炼可迁移配方（recipe-map）→ 三案并行（pitch）→ 六轮对话定方向（decide）→ 立项书（blueprint）→ 交接参数（handoff）→ 三章味道测试 → 交给写作流水线**

核心信念：**仿写仿的是功能和节奏，不是句子和桥段。** 对话每一轮只锁一个决策层，让用户每次只需回答 4 个带选项的小问题。

**默认战场：番茄小说 · 男频。** 章长、钩子密度、前 8 万字节奏、上架节点、审核红线都按番茄画像来；换平台只换 `assets/platform-profiles.json` 的画像，流程不动。

## 核心能力

| 能力 | 说明 |
|---|---|
| 拆解成果读数（intake） | 汇总实测指标、题材权重、反派阶梯与缺口；主对标 1 本（骨架）+ 辅对标 0–2 本（各取一维）+ 反例 1 本 |
| 六轮定向对话（questions/decide） | 一轮最多 4 问，每题带 ⭐推荐默认；回“你定”按推荐走并标 `source=ai` |
| 配方映射表（recipe_map） | 功能 → 我的替代方案，逐行检查换皮/高重合风险 |
| A/B/C 三案与立项书（pitch/blueprint） | 三案骨架对比选定；输出可打印的立项书 HTML |
| 番茄开书表单（tags） | 按番茄后台字段顺序回填标签并校验上限、字数与禁用词 |
| 交接（handoff） | 把决策参数写进写作项目的 `project.json.rules`，写作阶段不再回头问方向 |
| 文风学习（style-learn） | 从 `novel-style-forge` 拆解项目自动生成 `文风卡.md` / `style-learn.json` |
| 跨书知识库（evolve） | 双盲破绽按书入账，同一结论 ≥3 本书复现才晋升通用规则并版本化 |
| 书名与简介（titles） | 按番茄命名法出 4 个书名候选＋简介草稿，自动校验字数与禁用词 |
| 卷表与钩子（volume） | 卷节拍表、前三章钩子写进 `volumes.json`，重跑 blueprint 不丢 |
| 三章味道测试（taste） | 三章 `banlist` + 合并 20 题 `abx` + 汇总报告一键跑 |
| 拆解框架迁移（transfer） | 生成新书 `framework.json` / `framework.md` 骨架 |
| 设定包核对（settings_check） | 按 `writing-bible-manifest.json` 做拆解侧 → 写作侧镜像差集检查 |

## 仓库结构

```text
novel-direction-forge/
├── SKILL.md                  # Agent Skill 主说明（v1.3）
├── README.md                 # 本文件
├── 使用说明.md                # 中文使用手册（命令与产物详解）
├── 迭代待补.md                # 已知待补清单与后续方向
├── VERSION                   # 1.3.0
├── CHANGELOG.md              # 版本记录
├── LICENSE                   # MIT
├── CONTRIBUTING.md           # 贡献指南
├── SECURITY.md               # 安全与隐私说明
├── pyproject.toml            # 项目元数据（非 pip 安装包）
├── assets/
│   ├── platform-profiles.json   # 平台画像（默认番茄）
│   ├── tomato-tags.json         # 番茄标签库
│   ├── question-bank.json       # 六轮题库
│   ├── banlist.json             # 负向清单词表
│   ├── drill-scenarios.json     # 声纹盲写情境
│   ├── emotion-flavors.json     # 情绪味道
│   ├── writing-bible-manifest.json # 设定包镜像清单
│   └── direction-template/      # 立项产物模板
├── references/               # 01–07 分步字段口径手册
├── scripts/
│   ├── direction_forge.py    # 主流水线（init/intake/questions/decide/status/pitch/
│   │                         # choose/tags/blueprint/handoff/check/style-learn/evolve/
│   │                         # titles/volume/taste/transfer）
│   ├── forge_ext.py          # v1.3 扩展：style-learn / evolve / titles / volume / taste
│   ├── recipe_map.py         # 配方表
│   ├── style_drills.py       # 三道风格闸：banlist / abx / gate / curve / voice-drill
│   ├── scenes.py             # 场景/题材辅助
│   ├── transfer.py           # 拆解框架 → 新书框架迁移
│   └── settings_check.py     # 写作侧设定包镜像清单校验
├── docs/                     # 协作规范与发布清单
└── .github/                  # Issue / PR 模板与 CI
```

## 环境要求

- Python **3.9+**（仅使用标准库，无需 `pip install`）。
- 所有文本读写使用 UTF-8；Windows 建议命令前加 `python -X utf8`。
- 立项前需要有一份已完成的 `novel-style-forge` 拆解项目；本仓库不内置任何小说原文或拆解产物。

## 安装与启用

```bash
git clone https://github.com/aimeeby168/novel-direction-forge.git
cd novel-direction-forge
python -X utf8 scripts/direction_forge.py --help
```

也可以直接把仓库复制进你的 Agent Skill 目录，例如 Claude Code / 通用 Agent 的 `.skills/novel-direction-forge`，或豆包工作空间的 `.user_skills/novel-direction-forge`。不复制也能当纯命令行工具用。

> 跨书知识库默认放在本仓库同级的 `novel-direction-knowledge/`，可用环境变量 `NDF_KNOWLEDGE` 指定位置。

## 快速开始

下面用 PowerShell 演示；Linux/macOS 把 `$S` 换成 `scripts`、`.` 换成 `./` 即可。

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$S   = "scripts"
$D   = "D:\写作\新书-立项"
$SRC = "D:\写作\拆解\某本书-文风拆解"

# 1. 建立项目录 + 读拆解成果
# 主对标 1 本（骨架）+ 辅对标 0–2 本（各只取一维）+ 反例 1 本
python -X utf8 "$S\direction_forge.py" init $D --title "暂定书名" --source $SRC `
  --platform 番茄小说 --channel 男频 `
  --aux "某爽文书=爽点密度;某悬疑书=信息量" --anti "某本拖更流水账"
python -X utf8 "$S\direction_forge.py" intake $D

# 2. 建配方表骨架
python -X utf8 "$S\recipe_map.py" init $D

# 3. 六轮对话：出题 → 收答案
python -X utf8 "$S\direction_forge.py" questions $D --round 0
python -X utf8 "$S\direction_forge.py" decide $D --round 0 --set "R0Q1=b,R0Q2=a,R0Q3=你定,R0Q4=你定"
python -X utf8 "$S\direction_forge.py" status $D

# 4. 三案 + 选定
python -X utf8 "$S\direction_forge.py" pitch $D
python -X utf8 "$S\direction_forge.py" decide $D --set "pitch=B"

# 5. 填配方表（每行都要有替代方案）
python -X utf8 "$S\recipe_map.py" set $D --id F09 --my "宗祠除名加族老施压，堵门断粮，雇水匪半夜凿船"
python -X utf8 "$S\recipe_map.py" check $D --strict

# 6. 立项书 + 门禁
python -X utf8 "$S\direction_forge.py" blueprint $D
python -X utf8 "$S\direction_forge.py" check $D --strict

# 7. 番茄开书表单回填（主分类签约后不能改）
python -X utf8 "$S\direction_forge.py" tags $D --set "主分类=传统玄幻;主题=东方玄幻,高武世界;角色=无女主;阅读情节=升级流,打脸;内容情节=复仇,逆袭;人设=天才;世界观=洪荒"
python -X utf8 "$S\direction_forge.py" tags $D --meta "签约模式=半连载模式;主角名=彭小江、张智豪"
python -X utf8 "$S\direction_forge.py" tags $D --export

# 8. 交接给写作项目
python -X utf8 "$S\direction_forge.py" handoff $D --target "D:\写作\新书"

# 9. 开写后的三道风格闸
$DR = "$S\style_drills.py"
python -X utf8 $DR banlist --draft "D:\写作\新书\第1章.md" --project $SRC --out "D:\写作\新书\drills"
python -X utf8 $DR abx --draft "D:\写作\新书\第1章.md" --source "D:\写作\原书.txt" --rounds 5 --out "D:\写作\新书\drills"
python -X utf8 $DR voice-drill --list --project $SRC
```

### v1.3 新增命令速查

| 命令 | 干什么 | 产出 | 什么时候跑 |
|---|---|---|---|
| `style-learn $D [--source 拆解项目]` | 把拆解项目读成文风卡 | `文风卡.md` + `style-learn.json` | 立项一开始；之后 `handoff --apply` 带进写作项目 |
| `evolve --record $D --drills 双盲记录.json` / `evolve` | 跨书记账 + 晋升（≥3 本复现才成规则） | `lessons.json`、`rules.json` | 每本书收工记一条 |
| `titles $D [--nouns "身份=杂役;器物=名册"]` | 书名候选 + 简介草稿 | `书名与简介.md` | R5Q3 那轮 |
| `volume $D --set "1=目标\|对手\|爽点\|转折" --hooks "1=悬念\|问题"` | 卷表 / 前三章钩子入库 | `volumes.json` | 卷纲定了随时写 |
| `taste $D 第1章.md 第2章.md 第3章.md --project 拆解项目 --source 原书.txt` | 三章味道测试一键跑 | `taste/三章味道测试.md` + 双盲页 | 开写闸之前 |

`decide` 还支持特殊键：`leads=彭小江:小九:主:8/张智豪:阿豪:副:2`（角色名单 + 自动生成 `name_rules`）、`volume=...`、`hooks=...`。

## 六轮对话问什么

| 轮 | 主题 | 4 个决策点 |
|---|---|---|
| 0 | 定调 | 味道距离 / 签约模式 / 频道 / 主分类 / 体量与完读率节点 / 日更档位 |
| 1 | 主角 | 出身处境 / 核心欲望 / 致命缺陷 / 金手指形态与代价 / 感情线与主角人数 |
| 2 | 世界规则 | 力量体系 / 规则代价 / 势力格局 / 普通人怎么活 |
| 3 | 主线与对手 | 一句话主线 / 反派梯度 / 动机锚 / 不可兼容点 |
| 4 | 爽点节奏 | 爽点主类型 / 爽点间隔 / 章末钩子 / 卷结构 |
| 5 | 差异化开篇 | 三件套 / 读者承诺 / 书名方向 / 开篇策略 |

每题都有 ⭐推荐默认。回答“你定”就按推荐走，`direction.json` 里标 `source=ai`，方便回头只改这几条。

## 三道风格闸

立项管“写什么”，这三道闸管“像不像”。顺序固定：**先禁，再测，后练**。

| 闸 | 命令 | 产出 | 何时跑 |
|---|---|---|---|
| 负向清单 | `banlist --draft 稿 --project 拆解项目` | `负向清单检查.md/.json` | 每章 |
| 双盲辨识 | `abx --draft 稿 --source 原书.txt --rounds 5` | `双盲测试.html` + 答案 json | 前三章、每卷首章、每 10 万字 |
| 声纹盲写 | `voice-drill 角色名 --project 拆解项目` | `声纹练笔-角色-种子.md` | 开写前 20 组 |
| 声纹体检 | `voice-drill 角色名 --check 稿` | `声纹体检-角色.md` | 每练完一组 |
| 开写闸 | `gate --spec 分 --rate 正确率 --rounds 题量 --seed N` | `双盲记录.json` + `开写闸结果.md` + `双盲曲线.md` | 每轮测完必跑 |
| 结果直读 | `gate --from-json '<页面存的 JSON>'` | 同上（免手抄） | 测完页面已自动存好 |
| 重画曲线 | `curve --log 双盲记录.json` | `双盲曲线.md` | 手改过记录后 |

判分口径：

- **banlist**：禁用词 / AI 套路句命中即 `FAIL`（退出码 2）；腔调、副词超密度、口水词超配额、章末升华记 `WARN`；全过 `PASS`。
- **abx**：正确率 ≤55% 极佳、56–75% 有破绽、>75% 差距明显；答案在 `双盲答案-勿先看.json`，测完再开。
- **开写闸**：`spec ≥95` 且两轮不同 seed 都 ≤45%、平均 ≤42%（单轮 ≤30% 直接过）；同稿 3 轮不过 → `STOP`，改稿再测；同稿同 seed 重测 → `REPEAT`，只记稳定性。
- **结果自动落盘**：`abx` 页面测完自动写 `localStorage`、页面标题与一行 `ABX-RESULT {...}`，再喂 `gate --from-json`。
- **voice-drill --check**：句长 30 + 短句率 20 + 标点习惯 15 + 口癖 15 + 无禁用句 20，满分 100；命中禁用句直接判 `OOC 风险`。

扩词表和练笔情境改 `assets/banlist.json`、`assets/drill-scenarios.json` 即可，不用动脚本。

## 产物

| 文件 | 内容 |
|---|---|
| `direction.json` | 决策卡总档（含来源、理由、时间、log） |
| `intake.json/.md` | 拆解成果汇总（实测指标、题材权重、反派阶梯、缺口） |
| `recipe-map.json/.md` | 配方表（功能 → 我的替代 + 换皮风险） |
| `pitch-A/B/C.md` | 三案骨架 |
| `blueprint.md/.html` | 立项书（HTML 可打印） |
| `handoff.json` | 给写作流水线的参数 |
| `文风卡.md` | v1.3：从拆解项目自动学来的文风硬约束（写前 30 秒看前两节） |
| `style-learn.json` | v1.3：文风卡的机器版（带指纹，供 handoff 注入） |
| `volumes.json` | v1.3：卷表 + 前三章钩子 |
| `书名与简介.md` | v1.3：书名候选 + 简介草稿 + 校验结果 |
| `taste/三章味道测试.md` | v1.3：三章一键测试汇总（banlist×3 + abx 合并） |
| `notes/对话记录.md` | 问什么、答什么、为什么这么选 |
| `drills/负向清单检查.md` | 禁用词 / 套路句 / 腔调 / 口水词逐条命中 |
| `drills/双盲测试.html` | 单文件测验页（手机可开，自带判分，测完自动存结果） |
| `drills/双盲记录.json` | 机器日志（gate 写入，曲线的唯一数据源） |
| `drills/双盲曲线.md` | 自动生成的曲线表 + 按稿汇总（勿手改） |
| `drills/开写闸结果.md` | 本轮判定页（gate 重写） |
| `drills/声纹练笔-*.md` / `声纹体检-*.md` | 声纹情境题 + 写前声纹卡 + 自评/体检 |
| `framework.json/.md` | `transfer` 生成的拆解框架迁移骨架 |

## 门禁

- 任一轮未完成 → `BLOCK`
- 配方表有未填行或高风险重合 → `BLOCK`
- 立项书还有 `⚠️ 未定` → `BLOCK`
- 前三章 `banlist` 有硬项命中 → `BLOCK`（退出码 2）
- 前三章 `abx` 正确率 >75% → `WARN`，先调参数再铺量
- `voice-drill --check` <70 分 → `WARN`，重练该角色
- 只有中风险 → `WARN`（逐条说明）
- 全绿 → `PASS`，可以开写

`BLOCK` 状态下不写正文：宁可少写，不写换皮。

## 番茄平台硬约束

| 项 | 数值 |
|---|---|
| 书名 / 简介 | 书名 ≤15 字；简介 50–500 字 |
| 阅读标签 | 主分类必选 1 个（签约后不可改）；主题 / 角色 / 情节各 ≤2 |
| 内容标签 | 情节 ≤4 / 情感 ≤2 / 人设 ≤4 / 世界观 ≤1 |
| 单章 | 1900–2600 字（目标 2200），段落 ≤60 字 |
| 日更 | 4000 字（普通全勤）/ 6000 字（进阶全勤） |
| 签约 / 推荐评估 | 满 2 万字可申请；8–15 万字发起推荐评估，需封面 + 8 万字 + 连续 3 天日更 4000+ |
| 验证期 / 冷启动 | 7 天看读完率与追读率；签约 + 10 万字 + 近 7 天稳定更新 + 安全审核 |
| 完读率节点 | 30 / 50 / 80 / 100 万字 |
| 节奏 | 每章有钩子；每 3 章一个高潮；前 8 万字爽点密集 |

书名写法、审核红线与数据诊断详见 `references/06-tomato-platform.md`。

## 注意事项与边界

- 本项目**不提供小说原文**，也不附带任何真实作品的拆解产物；请使用你合法拥有或授权的文本。
- 仿写是“功能同构、表达全新”，不鼓励洗稿、换名照搬或冒充原作者；配方表高风险行会被门禁拦下。
- 自动层只给原文线索与检查结果，不代替作者定方向；立项决策以 `direction.json` 和作者确认为准。
- 平台规则会变化：`assets/platform-profiles.json` 与 `assets/tomato-tags.json` 为带日期快照，开书前请以番茄后台当前页面为准。
- 所有脚本本地离线运行、仅用标准库、不联网不上传文本；详见 [SECURITY.md](SECURITY.md)。

## 贡献与许可

欢迎提交 Issue / PR：先读 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [docs/GITHUB_STANDARD.md](docs/GITHUB_STANDARD.md)。

- 许可证：**MIT License**（见 [LICENSE](LICENSE)）。
- 提交前自检：`python -X utf8 scripts/preflight_check.py`（或按 [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) 手动执行）。
