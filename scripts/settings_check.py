#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
settings_check.py — 写作侧设定包镜像清单校验（novel-direction-forge v1.3.4）

读 assets/writing-bible-manifest.json（拆解侧 deep-dive 24 模块 → 写作侧设定包镜像清单），
对写作项目做差集：缺哪个模块、缺哪个字段、引用是否合法。

用法：
  python -X utf8 settings_check.py <写作项目> [--stage P0|P1|P2|all] [--json <out.json>] [--md <out.md>]

退出码：0 无 FAIL（WARN 允许）｜1 有 FAIL｜2 参数或文件错
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

BJ = timezone(timedelta(hours=8))
HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
MANIFEST = ASSETS / "writing-bible-manifest.json"

STAGE_ORDER = {"P0": 0, "P1": 1, "P2": 2}


def now() -> str:
    return datetime.now(BJ).strftime("%Y-%m-%d %H:%M:%S")


def load_json(p: Path, default: Any = None) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default
    except Exception:
        return default


def _nonempty(v: Any) -> bool:
    return bool(v) if isinstance(v, (str, list, dict, int, float)) else False


def _role_ids(project: Path) -> set:
    d = load_json(project / "roles" / "roles.json", {}) or {}
    return {r.get("id") for r in d.get("roles", []) if isinstance(r, dict) and r.get("id")}


def _continuity_ids(project: Path) -> set:
    d = load_json(project / "world" / "continuity.json", {}) or {}
    return {f.get("id") for f in d.get("foreshadowing", []) if isinstance(f, dict) and f.get("id")}


def _ledger_var_ids(project: Path) -> set:
    d = load_json(project / "world" / "ledger.json", {}) or {}
    return {v.get("id") for v in d.get("variables", []) if isinstance(v, dict) and v.get("id")}


def check_module(project: Path, mod: Dict[str, Any]) -> Tuple[List[str], List[str], str]:
    """返回 (errors, warnings, detail)。detail 给“已有什么/缺什么”的一句话。"""
    E: List[str] = []
    W: List[str] = []
    mirror = mod.get("mirror") or ""
    files = list(mod.get("files") or [])
    if not files:
        # 只标了阶段、还没定镜像位置（如经脉/秘籍逐境）→ TODO，不算 FAIL
        return E, W, "TODO：" + (mod.get("skip_reason") or "待定镜像文件")
    for rel in files:
        # 引用型文件（如 world/xi-system.json 已由 transfer 建）允许不在本模块重复要求
        fp = project / rel
        if not fp.exists():
            E.append(f"缺文件 {rel}")
        elif fp.stat().st_size < 8:
            E.append(f"空文件 {rel}")
    if E:
        return E, W, f"缺 {len(E)} 个文件（{mirror}）"

    val = mod.get("validator") or ""
    if val == "md_table":
        txt = (project / files[0]).read_text(encoding="utf-8")
        rows = [l for l in txt.splitlines() if l.strip().startswith("|") and "---" not in l]
        if len(rows) < 3:
            W.append(f"{files[0]} 表格行不足 3 行（现在 {len(rows)}）")
        return E, W, f"{files[0]} 表格 {max(0, len(rows) - 1)} 行"
    if val == "md_sections":
        txt = (project / "outline/story-bible.md").read_text(encoding="utf-8")
        miss = [f for f in (mod.get("fields") or []) if f not in txt]
        if miss:
            E.append("story-bible.md 缺节/缺词：" + "、".join(miss))
        return E, W, f"story-bible.md 缺 {len(miss)} 项" if miss else "story-bible.md 字段齐"
    if val == "relationships":
        d = load_json(project / "roles/relationships.json", {}) or {}
        rows = d.get("relationships") or (d if isinstance(d, list) else [])
        ids = _role_ids(project)
        if isinstance(rows, list):
            for r in rows:
                if isinstance(r, dict):
                    for k in ("source", "target"):
                        if ids and r.get(k) and r[k] not in ids:
                            W.append(f"关系 {r.get('source')}→{r.get('target')} 的 {k} 不在 roles.json")
        return E, W, f"关系 {len(rows) if isinstance(rows, list) else 0} 条"
    if val == "roles":
        d = load_json(project / "roles/roles.json", {}) or {}
        roles = d.get("roles") or []
        if not roles:
            E.append("roles/roles.json 没有角色")
        for r in roles:
            if isinstance(r, dict) and not r.get("voice"):
                W.append(f"角色 {r.get('id')} 缺 voice 声线")
        return E, W, f"角色 {len(roles)} 张"
    if val == "enemy_ladder":
        d = load_json(project / "outline/enemy-ladder.json", {}) or {}
        ladder = d.get("ladder") or d.get("layers") or (d if isinstance(d, list) else [])
        if not isinstance(ladder, list) or not ladder:
            E.append("outline/enemy-ladder.json 里没有 ladder")
            return E, W, "敌方阶梯为空"
        need = ["tier", "opponent", "pressure", "decision_level", "exit", "payoff_proof"]
        for i, r in enumerate(ladder, 1):
            if not isinstance(r, dict):
                continue
            for k in need:
                if not _nonempty(r.get(k)):
                    E.append(f"敌方阶梯第 {i} 层（{r.get('opponent', '?')}）缺 {k}")
            for k in ("core_motive", "valid_grievance", "wound", "fear", "resources"):
                if not _nonempty(r.get(k)):
                    W.append(f"敌方阶梯第 {i} 层（{r.get('opponent', '?')}）缺 {k}（防降智字段）")
        if len(ladder) < 5:
            W.append(f"敌方阶梯只填了 {len(ladder)} 层（建议五层：单元→灰色→卷BOSS→更高层→终极）")
        return E, W, f"阶梯 {len(ladder)} 层"
    if val == "performance":
        d = load_json(project / "roles/performance.json", {}) or {}
        rows = d.get("characters") or d.get("entries") or d.get("performances") or []
        ids = _role_ids(project)
        for r in rows if isinstance(rows, list) else []:
            if isinstance(r, dict) and r.get("role_id") and ids and r["role_id"] not in ids:
                E.append(f"performance 引用不存在的角色 id：{r['role_id']}")
        if isinstance(rows, list) and not rows:
            E.append("roles/performance.json 里没有角色表现条目")
        return E, W, f"表现矩阵角色 {len(rows) if isinstance(rows, list) else 0} 个"
    if val == "map":
        m = load_json(project / "world/map.json", {}) or {}
        places = m.get("places") or (m if isinstance(m, list) else [])
        if not places:
            E.append("world/map.json 里没有 places")
        fac = load_json(project / "world/factions.json", {}) or {}
        frows = fac.get("factions") or (fac if isinstance(fac, list) else [])
        fnames = {str(f.get("name") or f.get("id")) for f in frows if isinstance(f, dict)}
        if not frows:
            E.append("world/factions.json 里没有 factions")
        for i, p in enumerate(places if isinstance(places, list) else [], 1):
            if not isinstance(p, dict):
                continue
            for k in ("name", "category", "terrain", "atmosphere", "forbidden", "plot_link"):
                if not _nonempty(p.get(k)):
                    W.append(f"地点第 {i} 个（{p.get('name', '?')}）缺 {k}")
            own = p.get("faction")
            if own and fnames and own not in fnames:
                E.append(f"地点 {p.get('name')} 的 faction 不在 factions.json：{own}")
        for i, f in enumerate(frows if isinstance(frows, list) else [], 1):
            if isinstance(f, dict):
                for k in ("name", "goal", "resources", "led_by", "internal_conflict", "protagonist_relation"):
                    if not _nonempty(f.get(k)):
                        W.append(f"势力第 {i} 个（{f.get('name', '?')}）缺 {k}")
        return E, W, f"地点 {len(places) if isinstance(places, list) else 0}｜势力 {len(frows) if isinstance(frows, list) else 0}"
    if val == "systems_and_prices":
        s = load_json(project / "world/systems.json", {}) or {}
        for key, label in (("currencies", "货币"), ("weapons", "兵器"), ("accessories", "信物/饰品"), ("character_stages", "角色阶段")):
            v = s.get(key) or []
            if not v:
                W.append(f"world/systems.json 缺 {label}（{key}）")
        pr = load_json(project / "world/prices.json", {}) or {}
        rows = pr.get("prices") or pr.get("items") or (pr if isinstance(pr, list) else [])
        if not rows:
            E.append("world/prices.json 里没有 prices")
        vids = _ledger_var_ids(project)
        for r in rows if isinstance(rows, list) else []:
            if not isinstance(r, dict):
                continue
            for k in ("name", "unit"):
                if not _nonempty(r.get(k)):
                    W.append(f"价格条目（{r.get('name', '?')}）缺 {k}")
            if not _nonempty(r.get("value")) and not _nonempty(r.get("price")):
                W.append(f"价格条目（{r.get('name', '?')}）缺 value/price")
            var = r.get("ledger_var")
            if var and vids and var not in vids:
                W.append(f"价格 {r.get('name')} 的 ledger_var 不在账本变量：{var}")
        return E, W, f"货币/兵器/信物/阶段={len(s.get('currencies') or [])}/{len(s.get('weapons') or [])}/{len(s.get('accessories') or [])}/{len(s.get('character_stages') or [])}｜价格 {len(rows) if isinstance(rows, list) else 0} 条"
    if val == "identity":
        d = load_json(project / "world/identity.json", {}) or {}
        if not (d.get("ladders") or d.get("characters") or d.get("costume_stages")):
            E.append("world/identity.json 里没有 ladders/characters/costume_stages")
        return E, W, "身份阶梯/角色/服化道"
    if val == "beats":
        d = load_json(project / "outline/chapter-beats.json", {}) or {}
        beats = d.get("beats") or d.get("chapters") or (d if isinstance(d, list) else [])
        if not isinstance(beats, list) or not beats:
            E.append("outline/chapter-beats.json 里没有 beats")
            return E, W, "细纲为空"
        ids = _role_ids(project)
        fids = _continuity_ids(project)
        need = ["chapter", "title", "event", "hook", "step", "foreshadow", "ledger_delta", "characters"]
        nums = []
        for b in beats:
            if not isinstance(b, dict):
                continue
            ch = b.get("chapter") or b.get("no")
            if isinstance(ch, int):
                nums.append(ch)
            for k in need:
                if k not in b:
                    W.append(f"第{ch}章细纲缺字段 {k}")
                elif k in ("event", "hook", "step") and not _nonempty(b.get(k)):
                    E.append(f"第{ch}章细纲 {k} 为空")
            for cid in (b.get("characters") or []):
                if ids and cid not in ids:
                    E.append(f"第{ch}章细纲出场角色不在 roles.json：{cid}")
            for fid in (b.get("foreshadow") or []):
                key = fid if isinstance(fid, str) else (fid.get("id") if isinstance(fid, dict) else "")
                if key and fids and key not in fids:
                    E.append(f"第{ch}章细纲伏笔 id 不在 continuity：{key}")
        if nums and sorted(nums) != list(range(min(nums), max(nums) + 1)):
            W.append(f"细纲章号不连续：{sorted(nums)}")
        return E, W, f"细纲 {len(beats)} 章"
    if val == "generic_list":
        d = load_json(project / files[0], {}) or {}
        rows = d.get("items") or d.get("entries") or (d if isinstance(d, list) else [])
        if isinstance(rows, list) and not rows:
            W.append(f"{files[0]} 为空")
        return E, W, f"{files[0]} {len(rows) if isinstance(rows, list) else 0} 条"
    # 默认：只查存在
    return E, W, "文件存在"


def run(project: Path, stage: str) -> Dict[str, Any]:
    man = load_json(MANIFEST, {}) or {}
    mods = man.get("modules") or []
    max_rank = 9 if stage == "all" else STAGE_ORDER.get(stage.upper(), 0)
    results = []
    for m in mods:
        st = m.get("stage", "")
        if st == "skip":
            continue
        if STAGE_ORDER.get(st, 9) > max_rank:
            continue
        E, W, detail = check_module(project, m)
        results.append({
            "id": m.get("id"), "name": m.get("name"), "stage": st,
            "mirror": m.get("mirror"), "status": "TODO" if str(detail).startswith("TODO") else ("FAIL" if E else ("WARN" if W else "PASS")),
            "errors": E, "warnings": W, "detail": detail,
        })
    fails = sum(1 for r in results if r["status"] == "FAIL")
    warns = sum(1 for r in results if r["status"] == "WARN")
    return {"schema": "novel-direction/settings-check@1", "generated_at": now(), "project": str(project),
            "stage": stage.upper(), "manifest": str(MANIFEST), "results": results,
            "summary": {"total": len(results), "pass": len(results) - fails - warns, "warn": warns, "fail": fails}}


def render_md(res: Dict[str, Any]) -> str:
    s = res["summary"]
    L = [f"# 设定包镜像检查 · {Path(res['project']).name}（阶段 {res['stage']}）", "",
         f"> {res['generated_at']} ｜ 清单：`{res['manifest']}`", "",
         f"**汇总**：共 {s['total']} 项｜PASS {s['pass']}｜WARN {s['warn']}｜FAIL {s['fail']}", "",
         "| 状态 | 模块 | 阶段 | 镜像文件 | 结果 |", "|---|---|---|---|---|"]
    for r in res["results"]:
        L.append(f"| {r['status']} | {r['name']} | {r['stage']} | {r['mirror']} | {r['detail']} |")
    L.append("")
    for st in ("FAIL", "WARN"):
        rows = [r for r in res["results"] if r["status"] == st]
        if rows:
            L.append(f"## {st} 明细")
            for r in rows:
                for e in r["errors"] if st == "FAIL" else r["warnings"]:
                    L.append(f"- [{r['name']}] {e}")
            L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="settings_check", description="写作侧设定包镜像清单校验")
    ap.add_argument("project", help="写作项目目录")
    ap.add_argument("--stage", default="P0", help="检查到哪个阶段：P0（默认，卷1开写前）/ P1 / P2 / all")
    ap.add_argument("--json", default="", help="写 JSON 结果到文件")
    ap.add_argument("--md", default="", help="写 Markdown 结果到文件")
    args = ap.parse_args(argv)
    project = Path(args.project).expanduser().resolve()
    if not project.exists():
        print(f"[FAIL] 找不到写作项目: {project}")
        return 2
    if not MANIFEST.exists():
        print(f"[FAIL] 找不到清单: {MANIFEST}")
        return 2
    res = run(project, args.stage)
    md = render_md(res)
    print(md)
    if args.json:
        Path(args.json).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] JSON → {args.json}")
    if args.md:
        Path(args.md).write_text(md + "\n", encoding="utf-8")
        print(f"[OK] MD → {args.md}")
    return 1 if res["summary"]["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())