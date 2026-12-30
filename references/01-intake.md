# 01 · 收料：拆解成果怎么读，读不到怎么办

## 1. 只读这些文件

`direction_forge.py intake` 按固定清单找文件，找不到就记缺口，不会瞎猜。

| 拆解文件 | 取什么字段 | 进 intake 的哪块 | 影响哪一轮决策 |
|---|---|---|---|
| `project.json` | `title/genre/platform/pov/imitation_purity`、`rules.*` | 基本身份 + 约束 | 全部（约束表） |
| `book-map/book-map.json` | `summary.chars_mean/chars_min/chars_max`、`dialogue_ratio`、`sentence_len_mean`、`short/long_sentence_ratio`、`paragraph_len_mean`、`segments[]` | 指标 + 五阶段趋势 | R0 体量、R4 节奏 |
| `style/style-profile.json` | `metrics.dialogue_ratio` 等抽样统计 | 交叉校验 book-map | R4 |
| `style/*-dna.md`（五份） | 人工定稿的底色判断 | 只取“有没有、多大”，内容靠人读 | R3 动机、R5 差异化 |
| `roles/roles.json` | `roles[].name/identity/voice.profile.summary` | 角色清单 | R1 主角、R3 反派 |
| `deep-dive/themes/theme-evidence.json` | `themes[].label/coverage/chapters_hit` | 题材权重 | 配方表题材行、R4 爽点 |
| `deep-dive/enemies/enemy-system.json` | `enemy_ladder[].tier/chapter_range/pressure_style`、`systems[].iq`、`all_dumb_moments` | 反派阶梯 + 失误模式 | R3 反派梯度、配方表对手行 |
| `deep-dive/author-profile.json` | `summary.ending_types`、`conflict_sources`、`learnable_techniques`、`do_not_copy` | 章末类型/冲突来源 | R4 钩子、配方表结构行 |
| `outline/volume-outline.md` | 人工卷纲 | 不自动解析，供人参考 | R4 卷结构 |

不读：`chapters/` 正文（会撑爆上下文）、`book-map.html`（给人看的）、`.forge/`（索引库）。

## 2. 缺口怎么降级

| 缺口 | 后果 | 处理 |
|---|---|---|
| 缺 `book-map` | 章长/对白比/句长全无实测 | `handoff` 用保守默认（2200 字 / 对白 0.25 / 句长 26）；立项书约束表标“默认值”，并要求先补 `book_scan.py` |
| 缺 `themes` | 题材权重不可测 | 配方表题材行留空，标“待人工填”；R4Q1 靠用户判断 |
| 缺 `enemy-system` | 反派阶梯没有参照 | R3Q2 默认“三级精简”，并在 blueprint 注明“无对标参照” |
| 缺 `author-profile` | 章末类型/冲突来源缺失 | 钩子按 R4Q3 用户选择走，不引用对标数据 |
| 缺 `roles.json` | 主角声线/反派动机不能继承 | 主角反派全靠新建，交接时 `role_seeds` 只有方向没有声线 |
| `project.json.rules.banned_words` 为空 | 禁忌清单空 | blueprint 标“（拆解项目未提供）”，交接后按 `lexicons.json` 补 |

**降级不是失败**：立项仍可做，但必须在立项书里写明哪些约束是默认值，别让后面写作阶段误以为是实测。

## 3. 常见脏数据

1. **章号跳号**：`book-map.chapters[].chapter_no_source` 为 `seq_no` 时说明标题里没解析出章号，统计仍可信，但引用章节号要按 `seq_no` 说。
2. **主题覆盖过宽**：覆盖率 >90%（例：暴力/冲突命中 3382/3591 章）通常是关键词太宽，只作配比参考，不当“这本书主打暴力”的结论。
3. **极值章**：`chars_max` 可能是 4000+ 的单章，不能直接当章长上限；`handoff` 已按均字 ±35% 夹住。
4. **roles 结构差异**：`roles.json` 顶层可能是 `{roles:[...]}` 也可能是 `{角色名: {...}}`，脚本两种都吃；声线字段可能是 `voice.profile.summary` 也可能只有 `voice.summary`。
5. **五阶段趋势变形**：若第 5 阶段对白比骤降、句长骤升，说明后段在铺大战，配方表的“对白比”应取中位数而非全书均值。

## 4. 什么时候要回去补拆

以下情况建议先回 `novel-style-forge` 补拆，再回来立项：

- 只做了 `writing_dna.py distill`，没跑 `book_scan.py` → 没有章长和节奏实测，R0/R4 只能凭感觉。
- 没做 `deep_dive.py themes` → 12 主题权重缺失，题材配方只能手填。
- 没做 `enemies` → 反派阶梯没有参照，R3 的“对手为什么强”会空。
- 想做“结构移植”（换题材保骨架）却只有语言 DNA → 骨架没拆出来，移植无从谈起。

补拆命令在 `novel-style-forge` 的 SKILL.md 第 2 步，一条条照跑即可。
