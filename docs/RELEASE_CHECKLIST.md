# 发布检查清单

发版前逐项勾选：

- [ ] `VERSION` 已更新为 `X.Y.Z`，且 `SKILL.md` 头部、`pyproject.toml`、`README.md` 徽章与之一致
- [ ] `CHANGELOG.md` 顶部新增 `## [X.Y.Z] - YYYY-MM-DD` 条目
- [ ] `README.md` 版本亮点区：最新版本置顶，按 SemVer 严格降序，无重复
- [ ] 新增命令已同步写入 `SKILL.md`、`README.md`、`references/`
- [ ] `python -X utf8 scripts/preflight_check.py` 退出码 0
- [ ] 每个脚本 `--help` 正常（Windows / Linux 都可运行）
- [ ] `assets/*.json` 全部可解析；平台规则快照日期已核对
- [ ] 仓库中没有小说原文、试跑产物（`*-立项/`、`drills/`、`taste/`）、`.env`、密钥、数据库、压缩包
- [ ] CI `validate` 全矩阵通过
- [ ] 打 tag `vX.Y.Z`，创建 Release，说明取自 `CHANGELOG.md`
- [ ] Release 附件按需上传自定义命名的源码压缩包（如 `novel-direction-forge-vX.Y.Z.zip`）
