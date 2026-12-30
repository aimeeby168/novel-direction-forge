# Changelog

All notable changes to `novel-direction-forge` are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); versions follow [SemVer](https://semver.org/).

## [1.3.0] - 2026-12-30

### Added

- **`style-learn`**: auto-learn a style card (`文风卡.md` + `style-learn.json`) from a `novel-style-forge` deconstruction project; `handoff --apply` injects it into the writing project.
- **`evolve`**: cross-book knowledge base (`novel-direction-knowledge/`), record blind-test lessons, promote a rule only after it recurs in ≥3 books, with version numbers and history.
- **`titles`**: 4 title candidates + blurb draft with length and banned-word checks.
- **`volume`**: volume beat sheet and first-3-chapter hooks persisted to `volumes.json`, re-rendered by `blueprint`.
- **`taste`**: one-command 3-chapter taste test (3× `banlist` + combined 20-question `abx` + summary report).
- **`transfer`**: deconstruction framework → new-book framework skeleton (`framework.json` / `framework.md`).
- **`settings_check`**: writing-side settings-package mirror check against `writing-bible-manifest.json` (stages P0/P1/P2/all).
- `decide` now accepts special keys `leads=...` (role roster + auto `name_rules`), `volume=...`, `hooks=...`; `tags --meta` accepts three fields.
- GitHub release package: README, CHANGELOG, LICENSE (MIT), CONTRIBUTING, SECURITY, pyproject, docs, issue/PR templates, CI workflow, `scripts/preflight_check.py`.

### Unchanged

- Six-round option-driven direction dialogue (tone → protagonist → world → antagonist → payoff rhythm → differentiated opening).
- Formula map (`recipe_map.py`), A/B/C pitch, blueprint, handoff, tags form for Tomato Novel.
- Three style gates (`banlist` → `abx` → `voice-drill`) with `gate`（双样本防运气、防刷题）and automatic result capture from the blind-test page.

## [1.2.x] - 2026-12

- Added banlist / ABX blind test / voice-drill style gates, gate & curve, page auto-result capture.
- Stabilized Tomato platform tags and form backfill.

## [1.0.0] - 2026-12

- Initial six-round direction-forge pipeline: intake → recipe map → pitch → blueprint → handoff.
