# 05 · 交接：把方向变成可执行的写作约束

## 1. handoff.json 是什么

它是本技能和 `novel-style-forge` 之间的唯一契约。写作阶段不再回头问“当初想怎么写”，只读这个文件。

| 字段 | 含义 | 写作阶段谁用 |
|---|---|---|
| `style_forge_init` | 建项目用的 title / genre / purity | `style_forge.py init` |
| `constraints.chapter_chars` | 单章目标与区间（均字 ±35% 夹住，排除极值章） | brief、门禁 D 节奏 |
| `constraints.dialogue_ratio` | 对白占比目标 | 门禁 E 对白自然度 |
| `constraints.sentence_len_target` | 句长均值 | 门禁 D |
| `constraints.short_sentence_ratio` | 短句占比基线 | 漂移判断 |
| `constraints.max_simile_per_1000` | 比喻密度上限 | 门禁 B 套路词 |
| `constraints.max_emotion_label_per_1000` | 情绪标签密度上限 | 门禁 C 情绪呈现 |
| `constraints.banned_words` / `banned_patterns` | 禁用词与句式 | 门禁 A/B |
| `constraints.hook_types` | 章末钩子主类型 | brief 章末设计 |
| `constraints.payoff_interval` | 爽点间隔 | 卷纲节拍 |
| `role_seeds` | 主角/反派四条种子（出身/欲望/缺陷/金手指；动机锚） | 填 `roles.json` |
| `diff_three` | 差异三件套 | `ooc_guardrails` + 红线 |
| `reader_promise` | 读者承诺 | 简介、每卷结算 |

## 2. 交接四步

```powershell
$S = "<novel-direction-forge>\scripts"
$F = "<novel-style-forge>\scripts"
$D = "E:\小说写作\<新书>-立项"
$P = "E:\小说写作\<新书>"

# 1) 出参数
python -X utf8 "$S\direction_forge.py" handoff $D --target $P

# 2) 建写作项目
python -X utf8 "$F\style_forge.py" init $P --title "<书名>" --genre "<题材>" --purity "<纯度>"

# 3) 把约束合并进 project.json 的 rules
python -X utf8 "$S\direction_forge.py" handoff $D --target $P --apply

# 4) 校验
python -X utf8 "$S\direction_forge.py" check $D --strict
python -X utf8 "$F\style_forge.py" check-state $P
```

`--apply` 只合并这些键，不动用户已有设定：
`sentence_length_target` / `dialogue_ratio_target` / `max_simile_per_1000` / `max_emotion_label_per_1000` / `banned_words`（并集）/ `banned_patterns`（并集）/ `chapter_chars`（仅在缺失时写入）/ `hook_types`（仅在缺失时写入）。

## 3. 填 roles.json 的最小要求

`role_seeds` 只是四条方向，进 `roles.json` 要扩成完整角色卡：

| 字段 | 从哪儿来 |
|---|---|
| `core_beliefs` | 核心欲望 + 世界规则（他信什么才活得下去） |
| `fears` / `wounds` | 出身处境倒推（被什么伤过） |
| `defenses` | 致命缺陷的反面（固执的人靠什么撑住） |
| `obsessions` | 核心欲望的极端化 |
| `voice.profile` | 语言 DNA + 这个人的身份/地域/教养 |
| `ooc_guardrails` | **原样写入差异三件套** |
| `state.emotion` | 第一章开局情绪 |

反派同样要填，且 `valid_grievance`（他的不满是否成立）不能空——空就是“为坏而坏”。

## 4. 三章味道测试

顺序：`new-chapter` → 写 `brief.md` → 写 `正文.md` → `gate_audit.py` → 填 `consistency.json` → 复跑 → `originality.py`。

验收标准（三项同时满足才算过）：

1. **门禁**：`gate.md` 无 P0；P1 项已处理或说明豁免；六项一致性 ≤1 项 warn 且无 fail。
2. **原创性**：`originality.py` 为 LOW，或 MEDIUM 且逐条处理。
3. **声音**：把三章给别人读，能说出“这是个什么性子的人”，且和对标主角不是一个性子。

过不了怎么办：

| 症状 | 原因 | 回哪一步 |
|---|---|---|
| 语句像但没味道 | 只学了句法，没学叙述姿态 | 回 `writing-dna.md` / `perspective-dna.md`，重定底色 |
| 味道对了但节奏拖 | 章长与钩子密度没落地 | 查 `handoff.constraints`，brief 里压场景数 |
| 主角像对标主角 | 缺陷没差异化，或缺陷没在正文生效 | 回三件套，改主角缺陷并重写第 2–3 章 |
| 每章都靠巧合推进 | 反派动机锚是“利益”，太好写 | 改 `R3Q3` 为信念/创伤，重排对手动作 |
| 读者不追 | 读者承诺没在第一二章兑现 | 改 `R5Q2` 或调整前三章钩子 |

## 5. 交接后的回写

三章通过后，回填方向文件，保持单一事实源：

1. `decide --set "R5Q4=已通过味道测试"`（记录状态）
2. 补 `outline/volume-outline.md`（写作项目里），同时在立项书第 6 节补分卷表
3. 若写作中发现方向要变，**先改立项决策卡**，再改正文；不要正文改一套、立项书还是旧的

## 6. 常见失败

1. **跳过 handoff 直接写**：写作阶段没有约束，十章后节奏全飘，返工成本最高。
2. **`--apply` 覆盖了用户手写的 rules**：只合并不覆盖是设计；若用户已改过同名字段，`--apply` 会以 handoff 为准——所以先看 diff 再跑。
3. **角色卡只填名字**：`role_seeds` 不是角色卡，四条方向要扩成信念/恐惧/防御/声线。
4. **前三章写得像大纲**：brief 里的潜台词写进了正文，直接触发门禁 C/G。
5. **配方表 PASS 就以为安全**：`check` 只比重合度，真正的换皮要看三件套是否生效。
6. **两个目录不同步**：立项书改了、handoff 没重跑，写作阶段还在用旧约束。改完方向必须重跑 `handoff`。
