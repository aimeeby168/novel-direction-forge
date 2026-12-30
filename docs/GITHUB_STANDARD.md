# GitHub 协作与发布规范

## 1. 分支模型

- `main`：随时可发版，受保护（PR + CI 通过才可合并）。
- 功能/修复分支：`feat/<short-name>`、`fix/<short-name>`、`docs/<short-name>`。
- 合并策略：Squash merge，合并后删除分支。

## 2. 提交信息

使用 Conventional Commits：`feat:` / `fix:` / `docs:` / `refactor:` / `test:` / `chore:`。一条提交只做一件事，说明“改了什么、为什么”。

## 3. PR 要求

- 关联 Issue；说明改动、验证命令与输出摘要。
- CI `validate` 矩阵（Ubuntu / Windows × Python 3.9 / 3.13）全绿。
- 不提交小说原文、试跑产物、个人立项目录、密钥、数据库、压缩包。
- 新命令/字段同步更新 `SKILL.md`、`README.md`、`references/`、`CHANGELOG.md`。

## 4. 版本号与发版

- 采用 SemVer：`MAJOR.MINOR.PATCH`，当前为 `1.3.0`。
- 发版时：更新 `VERSION` → `SKILL.md` 标题/描述里的版本 → `pyproject.toml` → `CHANGELOG.md` → `README.md` 顶部版本亮点。
- README「版本亮点」必须**严格 SemVer 降序、最新版本置顶**，同一版本不重复。
- Git tag：`vX.Y.Z`；Release 说明从 `CHANGELOG.md` 对应条目摘录。
- 发版前跑 `python -X utf8 scripts/preflight_check.py`，退出码必须为 0。

## 5. 边界

- 自动层只给线索和检查结果，不编造设定、不伪造数据；推荐默认标 `source=ai`。
- 平台规则是带日期的快照，更新时在 `assets/platform-profiles.json` / `tomato-tags.json` 写明日期。
- 兼容 `novel-style-forge` 时以对方 `SKILL.md` 的接口为准，不复制对方整份代码。
