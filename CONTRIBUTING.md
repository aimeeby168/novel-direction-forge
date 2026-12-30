# 贡献指南

感谢你愿意改进《AI小说仿写立项工具》（`novel-direction-forge`）！

协作流程、分支、提交信息与发版规则见 [docs/GITHUB_STANDARD.md](docs/GITHUB_STANDARD.md)；发版检查见 [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md)。

## 1. 提交 Issue

优先使用仓库 Issue 模板：

- **Bug 报告**：Python 版本、操作系统、执行命令、完整报错、最小复现输入（请使用公版/自制文本，勿贴未公开小说全文）。
- **功能建议**：使用场景、期望产物、与现有模块的关系；新决策维度请附字段口径与验收方式。

## 2. 本地开发

```bash
git clone https://github.com/aimeeby168/novel-direction-forge.git
cd novel-direction-forge
python -X utf8 scripts/preflight_check.py
```

环境要求：

- Python 3.9+；仅使用标准库，不引入第三方运行依赖。
- 所有读写文本使用 UTF-8。
- 脚本必须可从任意工作目录独立运行，不依赖当前路径。

## 3. 代码约定

- 退出码：`0` 成功；`1` 参数/文件/JSON 错误；`2` `--strict` 或门禁发现必须处理的问题。
- 自动层只给线索和检查结果，不编造设定或运行结果；推荐默认须可被 `source=ai` 标记，方便作者回改。
- 面向番茄的平台规则需标注快照日期；换平台只改 `assets/platform-profiles.json` 与标签库，不动主流程。
- HTML 产物为自包含单文件（HTML5 + CSS3 + emoji + 原生 JS），不引外部库/网络资源。
- 修改 `SKILL.md` 时保持简洁；详细字段口径写进 `references/`，并确保 `SKILL.md` 有入口引用。

## 4. 新增/修改命令检查表

- [ ] 命令支持 `--help`，并在 `SKILL.md`、`README.md`、`references/` 与 `CHANGELOG.md` 同步更新。
- [ ] 若属于 `direction_forge.py` 子命令，已更新 parser/dispatch 与 `--help` 示例。
- [ ] 输出 JSON / MD / HTML 按模块需要齐备；路径均可用参数或当前工作目录推导。
- [ ] 用至少一本合法持有的拆解项目完整跑通，并在 PR 中说明（不要提交小说原文与试跑产物）。
- [ ] 运行 `python -X utf8 scripts/preflight_check.py` 通过。

## 5. 分支与提交

```bash
git checkout -b feat/<short-name>
git add .
git commit -m "feat: 简述改动"
```

提交信息使用 Conventional Commits：`feat:` / `fix:` / `docs:` / `refactor:` / `test:` / `chore:`。

## 6. Pull Request

- 一个 PR 聚焦一件事，说明**改了什么、为什么、如何验证**。
- 附 `preflight_check.py` 输出或相关命令结果。
- 不要提交：小说原文、未公开手稿、个人立项目录（`*-立项/`、`drills/`、`taste/`、`direction.json` 等）、`.env`、密钥、数据库、压缩包。
- 维护者合并前检查：功能正确性、自动层边界、文档同步、许可证兼容性（MIT）。

## 7. 版权与许可

提交贡献即表示你同意以本仓库的 **MIT License** 授权你的贡献，并确认你拥有提交内容的合法权利。不要搬运他人受版权保护的代码、小说全文或独特表达。
