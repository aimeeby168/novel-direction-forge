#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
transfer.py — 拆解框架 → 新书框架 迁移器（novel-direction-forge v1.3.3）

读拆解项目（novel-style-forge 的 deep-dive 成果），把对标的“框架层”抽出来，
生成新书立项目录下的 framework.json + framework.md；
同时把写作项目里已填的“我的版本”（canon 文件）同步进 mine 段，
**重跑不会把已经填好的 mine 冲掉**。

对标原文只做参考；“我的版本”没填就留空并标明，绝不替你编设定。

用法：
  python -X utf8 transfer.py <立项目录> [--source <拆解项目目录>]

“我的版本”从写作项目（handoff.json.target_project）读这些 canon 文件：
  world/xi-system.json      换息体系（name/tiers/cost/recovery/limit/runaway/counter）
  outline/enemy-ladder.json 敌方阶梯（[{tier, opponent, pressure, decision_level, exit, payoff_proof}]）
  roles/function-slots.json 角色功能位（[{slot, role_id, note, gap?}]）
  world/world-rules.json    世界规则（era/calendar/factions/taboo）
  world/ledger.json         账本（clocks 未结 + ledger_seed）
若 canon 文件缺失，回退读 framework.json 里已有的 mine（保底不丢）。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

BJ = timezone(timedelta(hours=8))


def now() -> str:
    return datetime.now(BJ).strftime("%Y-%m-%d %H:%M:%S")


def load_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return default
    except Exception:
        return default


def _first(d: Any, *keys: str, default: Any = "") -> Any:
    cur = d
    for k in keys:
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        elif isinstance(cur, list) and isinstance(k, int) and -len(cur) <= k < len(cur):
            cur = cur[k]
        else:
            return default
    return cur


def _summ_list(items: Any, n: int = 8, fields: tuple = ("name", "title", "id", "summary", "note")) -> List[str]:
    out: List[str] = []
    if not isinstance(items, list):
        return out
    for it in items[:n]:
        if isinstance(it, dict):
            label = next((str(it[f]) for f in fields if it.get(f)), "")
            if not label:
                label = json.dumps(it, ensure_ascii=False)[:40]
            out.append(label)
        else:
            out.append(str(it)[:40])
    return out


def read_enemies(dd: Path) -> Dict[str, Any]:
    es = load_json(dd / "enemies" / "enemy-system.json", {}) or {}
    ladder = es.get("enemy_ladder") or []
    rows = []
    for it in ladder if isinstance(ladder, list) else []:
        if isinstance(it, dict):
            rows.append({k: it.get(k) for k in ("tier", "name", "layer", "label", "chapters", "chapter_range", "pressure", "method") if it.get(k) not in (None, "")})
    sys0 = (es.get("systems") or [{}])
    sys0 = sys0[0] if isinstance(sys0, list) and sys0 else {}
    iq = sys0.get("iq") or {}
    return {
        "source_file": "deep-dive/enemies/enemy-system.json",
        "ladder_count": len(rows),
        "ladder": rows[:12],
        "ladder_md": "deep-dive/enemies/ladder.md",
        "iq_score": iq.get("score"),
        "iq_grade": iq.get("grade"),
        "top_strengths": iq.get("top_strengths") or [],
        "top_weaknesses": iq.get("top_weaknesses") or [],
        "factions": _summ_list(es.get("factions"), 6),
    }


def read_craft(dd: Path) -> Dict[str, Any]:
    c = load_json(dd / "craft" / "craft-map.json", {}) or {}
    gf = c.get("golden_finger") or {}
    if isinstance(gf, list):
        gf = gf[0] if gf else {}
    pl = c.get("pleasure_loop") or {}
    return {
        "source_file": "deep-dive/craft/craft-map.json",
        "summary": (c.get("summary") or "") if isinstance(c.get("summary"), str) else json.dumps(c.get("summary"), ensure_ascii=False)[:600],
        "golden_finger": json.dumps(gf, ensure_ascii=False)[:800] if gf else "",
        "pleasure_loop": json.dumps(pl, ensure_ascii=False)[:600] if pl else "",
        "anchors": _summ_list(c.get("anchors"), 8),
        "warnings": _summ_list(c.get("warnings"), 4),
    }


def read_plot(dd: Path) -> Dict[str, Any]:
    p = load_json(dd / "plot" / "plot-map.json", {}) or {}
    arcs = p.get("arcs") or []
    return {
        "source_file": "deep-dive/plot/plot-map.json",
        "summary": p.get("summary") if isinstance(p.get("summary"), (dict, str)) else "",
        "arc_count": len(arcs) if isinstance(arcs, list) else 0,
        "arcs": _summ_list(arcs, 8),
        "ledger_md": "deep-dive/plot/foreshadow-ledger.md",
    }


def read_characters(dd: Path) -> Dict[str, Any]:
    c = load_json(dd / "characters" / "characters.json", {}) or {}
    chars = c.get("characters") or []
    top = []
    for it in chars[:10] if isinstance(chars, list) else []:
        if isinstance(it, dict):
            top.append({"name": it.get("name") or it.get("name_main") or it.get("id"), "tier": it.get("tier") or it.get("level"), "role": it.get("role") or it.get("identity")})
    return {
        "source_file": "deep-dive/characters/characters.json",
        "total": len(chars) if isinstance(chars, list) else 0,
        "top": top,
        "performance_md": "deep-dive/characters/performance-map.md",
        "relationships": "deep-dive/characters/relationships.json",
    }


def read_world(dd: Path) -> Dict[str, Any]:
    w = load_json(dd / "world" / "world-map.json", {}) or {}
    s = load_json(dd / "systems" / "system-map.json", {}) or {}
    m = load_json(dd / "martial" / "martial-map.json", {}) or {}
    t = load_json(dd / "timeline" / "timeline-map.json", {}) or {}
    return {
        "world_file": "deep-dive/world/world-map.json",
        "world_summary": json.dumps(w.get("summary"), ensure_ascii=False)[:400] if w.get("summary") else "",
        "world_sections": [k for k in w.keys() if k not in ("meta", "generated_at", "disclaimer")][:12],
        "systems": {"weapons": len(s.get("weapons") or []), "accessories": len(s.get("accessories") or []), "currencies": len(s.get("currencies") or []), "stages": len(s.get("character_stages") or [])},
        "martial": {"arts": len(m.get("arts") or []), "manuals": len(m.get("manuals") or []), "factions": len(m.get("factions") or [])},
        "timeline": {"phases": len(t.get("phases") or []), "nodes": len(t.get("nodes") or []), "world_history": len(t.get("world_history") or [])},
        "files": ["deep-dive/world/world-map.json", "deep-dive/systems/system-map.json", "deep-dive/martial/martial-map.json", "deep-dive/timeline/timeline-map.json", "deep-dive/martial-manual/manual-map.json", "deep-dive/arts/arts-map.json"],
    }


# ---------------------------------------------------------------------------
# mine：写作项目 canon → framework.mine
# ---------------------------------------------------------------------------

EMPTY_MINE = {
    "xi_system": {"name": "", "tiers": [], "cost": "", "recovery": "", "limit": "", "runaway": "", "counter": ""},
    "enemy_ladder": [{"tier": "", "opponent": "", "pressure": "", "decision_level": "", "exit": "", "payoff_proof": ""}],
    "character_slots": [{"slot": "", "role_id": "", "note": ""}],
    "world_rules": {"era": "", "calendar": "", "factions": [], "taboo": []},
    "clocks": [],
    "ledger_seed": {"variables": [], "limits": [], "holders": []},
}


def _target_project(proj_dir: Path) -> Path | None:
    h = load_json(proj_dir / "handoff.json", {}) or {}
    tp = h.get("target_project")
    if isinstance(tp, str) and tp and Path(tp).expanduser().exists():
        return Path(tp).expanduser()
    return None


def _ledger_mine(ledger: Dict[str, Any]) -> Dict[str, Any]:
    cal = ledger.get("calendar") or {}
    day_now = cal.get("day_index")
    clocks = []
    for c in ledger.get("clocks") or []:
        if not isinstance(c, dict) or c.get("status", "open") != "open":
            continue
        due = c.get("due_day")
        rel = ""
        if isinstance(due, int) and isinstance(day_now, int):
            diff = due - day_now
            rel = "今天" if diff == 0 else (f"还有{diff}天" if diff > 0 else f"已过{-diff}天")
        clocks.append({
            "id": c.get("id"), "name": c.get("name"), "start_day": c.get("start_day"),
            "due_day": due, "due_time": c.get("due_time"), "relative_at_sync": rel,
            "note": c.get("note", ""),
        })
    variables = [{"id": v.get("id"), "name": v.get("name"), "value": v.get("value"), "unit": v.get("unit")}
                 for v in ledger.get("variables") or [] if isinstance(v, dict)]
    limits = [{"id": l.get("id"), "name": l.get("name"), "limit": l.get("limit"), "used": l.get("used"), "unit": l.get("unit", "")}
              for l in ledger.get("limits") or [] if isinstance(l, dict)]
    holders = [{"item": h.get("item"), "holder": h.get("holder")} for h in ledger.get("holders") or [] if isinstance(h, dict)]
    return {"day_index": day_now, "label": cal.get("label", ""), "clocks": clocks,
            "variables": variables, "limits": limits, "holders": holders}


def sync_mine(proj_dir: Path) -> Dict[str, Any]:
    """canon 文件优先；缺的键回退已有 framework.json.mine；再缺用空模板。"""
    existing = (load_json(proj_dir / "framework.json", {}) or {}).get("mine") or {}
    mine = json.loads(json.dumps(EMPTY_MINE, ensure_ascii=False))
    tp = _target_project(proj_dir)
    filled: List[str] = []
    if tp:
        xi = load_json(tp / "world" / "xi-system.json")
        if isinstance(xi, dict) and xi:
            mine["xi_system"] = xi
            filled.append("xi_system")
        ladder = load_json(tp / "outline" / "enemy-ladder.json")
        if isinstance(ladder, dict):
            ladder = ladder.get("ladder") or ladder.get("layers") or []
        if isinstance(ladder, list) and ladder:
            mine["enemy_ladder"] = ladder
            filled.append("enemy_ladder")
        slots = load_json(tp / "roles" / "function-slots.json")
        if isinstance(slots, dict):
            slots = slots.get("slots") or []
        if isinstance(slots, list) and slots:
            mine["character_slots"] = slots
            filled.append("character_slots")
        wr = load_json(tp / "world" / "world-rules.json")
        if isinstance(wr, dict) and wr:
            mine["world_rules"] = wr
            filled.append("world_rules")
        led = load_json(tp / "world" / "ledger.json")
        if isinstance(led, dict) and led:
            lm = _ledger_mine(led)
            if lm["clocks"]:
                mine["clocks"] = lm["clocks"]
            mine["ledger_seed"] = {"variables": lm["variables"], "limits": lm["limits"], "holders": lm["holders"]}
            filled.append("clocks+ledger_seed")
    # 回退：canon 没给的，保留已有 framework.mine 里填过的
    for k in ("xi_system", "enemy_ladder", "character_slots", "world_rules", "clocks", "ledger_seed"):
        if k not in filled and k not in ("clocks",) and not (k == "ledger_seed" and "clocks+ledger_seed" in filled):
            ev = existing.get(k)
            if ev and ev != EMPTY_MINE.get(k):
                mine[k] = ev
    mine["_synced"] = {"from": str(tp) if tp else "", "filled": filled, "synced_at": now()}
    return mine


def build_framework(proj_dir: Path, src_dir: Path) -> Dict[str, Any]:
    dd = src_dir / "deep-dive"
    direction = load_json(proj_dir / "direction.json", {}) or {}
    recipe = load_json(proj_dir / "recipe-map.json", {}) or {}
    volumes = load_json(proj_dir / "volumes.json", {}) or {}
    recipe_items = []
    for it in (recipe.get("items") or [])[:40]:
        if isinstance(it, dict):
            recipe_items.append({"id": it.get("id"), "layer": it.get("layer"), "function": it.get("function"), "transfer": it.get("transfer"), "my_version": (it.get("my_version") or "")[:120]})
    return {
        "schema": "novel-direction/framework@1",
        "generated_at": now(),
        "project_title": direction.get("title") or proj_dir.name,
        "source": {"label": direction.get("source", {}).get("label") if isinstance(direction.get("source"), dict) else "", "dir": str(src_dir)},
        "note": "对标层只作参考；“mine”从写作项目 canon 文件同步（world/xi-system.json、outline/enemy-ladder.json、roles/function-slots.json、world/world-rules.json、world/ledger.json），缺的留空待填，不许拿对标内容顶替。",
        "enemy_ladder": read_enemies(dd),
        "craft": read_craft(dd),
        "plot": read_plot(dd),
        "characters": read_characters(dd),
        "world": read_world(dd),
        "recipe": recipe_items,
        "volumes": volumes,
        "mine": sync_mine(proj_dir),
    }


def _mine_filled(mine: Dict[str, Any], key: str) -> bool:
    v = (mine or {}).get(key)
    if not v:
        return False
    if key == "xi_system":
        return bool(isinstance(v, dict) and v.get("name"))
    if key == "world_rules":
        return bool(isinstance(v, dict) and (v.get("era") or v.get("calendar") or v.get("factions") or v.get("taboo")))
    if key == "ledger_seed":
        return bool(isinstance(v, dict) and (v.get("variables") or v.get("limits") or v.get("holders")))
    if isinstance(v, dict):
        return any(v.get(k) for k in ("name", "era", "calendar", "factions", "taboo"))
    if isinstance(v, list):
        if not v:
            return False
        if isinstance(v[0], dict):
            return any(any(it.get(k) for k in it if k not in ("gap", "note")) for it in v if isinstance(it, dict))
        return True
    return True


def render_md(fw: Dict[str, Any]) -> str:
    e, c, p, ch, w = fw["enemy_ladder"], fw["craft"], fw["plot"], fw["characters"], fw["world"]
    mine = fw.get("mine") or {}
    L = [f"# 《{fw['project_title']}》框架迁移（拆解 → 新书）", "", f"> {fw['generated_at']} ｜ 来源：{fw['source']['label']}（{fw['source']['dir']}）",
         "> 对标只列事实；“我的版本”从写作项目 canon 同步，空项才待填（待填项不许开写）。", ""]

    # 1 敌方阶梯
    L += ["## 1. 敌方阶梯（对标）", "", f"- 层数：{e['ladder_count']}｜IQ 分：{e.get('iq_score')}（{e.get('iq_grade')}）｜强：{('、'.join(e.get('top_strengths') or []) or '—')}｜弱：{('、'.join(e.get('top_weaknesses') or []) or '—')}", ""]
    if e["ladder"]:
        L.append("| 层 | 名称/内容 |")
        L.append("|---|---|")
        for row in e["ladder"]:
            L.append(f"| {row.get('tier') or row.get('layer') or ''} | {row.get('name') or row.get('label') or json.dumps(row, ensure_ascii=False)} |")
        L.append("")
    L.append("### 我的版本")
    if _mine_filled(mine, "enemy_ladder"):
        L.append("")
        L.append(f"来源：`{fw['project_title']}/outline/enemy-ladder.json`")
        L.append("")
        L.append("| 层 | 对手 | 施压方式 | 决策水平 | 退场 | 爽点凭证 |")
        L.append("|---|---|---|---|---|---|")
        for r in mine["enemy_ladder"]:
            if isinstance(r, dict):
                L.append(f"| {r.get('tier', '')} | {r.get('opponent', '')} | {r.get('pressure', '')} | {r.get('decision_level', '')} | {r.get('exit', '')} | {r.get('payoff_proof', '')} |")
    else:
        L.append("**待填**：五层对手 = ＿＿→＿＿→＿＿→＿＿→＿＿（写进 `outline/enemy-ladder.json`）")
    L.append("")

    # 2 世界与体系
    L += ["## 2. 世界与体系（对标）", "", f"- 系统：武器 {w['systems']['weapons']}｜饰品 {w['systems']['accessories']}｜货币 {w['systems']['currencies']}｜角色阶段 {w['systems']['stages']}",
          f"- 武学：武学 {w['martial']['arts']}｜秘籍 {w['martial']['manuals']}｜势力 {w['martial']['factions']}｜时间线：阶段 {w['timeline']['phases']}｜节点 {w['timeline']['nodes']}｜世界史 {w['timeline']['world_history']}", ""]
    L.append("### 我的版本 · 换息体系")
    if _mine_filled(mine, "xi_system"):
        xi = mine["xi_system"]
        L.append("")
        L.append(f"来源：`{fw['project_title']}/world/xi-system.json`")
        L.append("")
        L.append(f"- 名称：{xi.get('name', '')}｜出处：{xi.get('source', '')}")
        for t in xi.get("tiers") or []:
            if isinstance(t, dict):
                L.append(f"- {t.get('tier', '')}：{t.get('effect', '')}｜代价：{t.get('cost', '')}｜状态：{t.get('status', '')}")
        for k, label in (("cost", "代价"), ("recovery", "恢复"), ("limit", "上限"), ("runaway", "失控/过度"), ("counter", "克制/禁令")):
            v = xi.get(k)
            if isinstance(v, list):
                v = "；".join(str(x) for x in v)
            if v:
                L.append(f"- {label}：{v}")
    else:
        L.append("**待填**：`world/xi-system.json` 换息体系表（阶/效果/代价/恢复/失控/上限/克制）")
    if _mine_filled(mine, "world_rules"):
        wr = mine["world_rules"]
        L.append("")
        L.append("### 我的版本 · 世界规则")
        L.append(f"- 年代：{wr.get('era', '')}｜历法：{wr.get('calendar', '')}")
        if wr.get("factions"):
            L.append("- 势力：" + "；".join(str(x) for x in wr["factions"]))
        if wr.get("taboo"):
            L.append("- 禁忌：" + "；".join(str(x) for x in wr["taboo"]))
    L.append("")

    # 3 写作工艺
    L += ["## 3. 写作工艺（对标）", ""]
    if c.get("summary"):
        L.append(f"- 摘要：{str(c['summary'])[:300]}")
    if c.get("golden_finger"):
        L.append(f"- 金手指：{c['golden_finger'][:300]}")
    if c.get("pleasure_loop"):
        L.append(f"- 爽点循环：{c['pleasure_loop'][:300]}")
    L += ["", "- **我的版本**：主角翻盘凭证=旧副册+换息（已写进第1–3章）；金手指代价/爽点间隔见 `volumes.json` 与账本 `limits`/`clocks`。", ""]

    # 4 剧情与角色
    L += ["## 4. 剧情与角色（对标）", "", f"- 剧情弧 {p['arc_count']} 条：{('；'.join(p['arcs'][:4]) or '—')}",
          f"- 角色 {ch['total']} 个，S 级前列：{('、'.join(str(x.get('name')) for x in ch['top'][:8] if x.get('name')) or '—')}", ""]
    L.append("### 我的版本 · 角色功能位")
    if _mine_filled(mine, "character_slots"):
        L.append("")
        L.append(f"来源：`{fw['project_title']}/roles/function-slots.json`")
        L.append("")
        L.append("| 功能位 | 角色 id | 说明 |")
        L.append("|---|---|---|")
        for r in mine["character_slots"]:
            if isinstance(r, dict):
                L.append(f"| {r.get('slot', '')} | {r.get('role_id', '') or '（空缺）'} | {r.get('note', '')} |")
    else:
        L.append("**待填**：角色功能位（施压者/引路人/见证人/垫脚/拖后腿）写进 `roles/function-slots.json`")
    L.append("")
    if mine.get("clocks"):
        L.append("### 我的版本 · 未结倒计时（来自账本）")
        for ck in mine["clocks"]:
            if isinstance(ck, dict):
                L.append(f"- {ck.get('id', '')}｜{ck.get('name', '')}｜due 第{ck.get('due_day', '?')}天（{ck.get('relative_at_sync', '')}{' ' + str(ck.get('due_time')) if ck.get('due_time') else ''}）")
        L.append("")
    if mine.get("ledger_seed") and (mine["ledger_seed"].get("variables") or mine["ledger_seed"].get("limits")):
        ls = mine["ledger_seed"]
        L.append("### 我的版本 · 账本种子（来自 world/ledger.json）")
        L.append("- 变量：" + "；".join(f"{v.get('name', v.get('id'))}={v.get('value')}{v.get('unit', '')}" for v in ls.get("variables", []) if isinstance(v, dict)))
        for lim in ls.get("limits", []):
            if isinstance(lim, dict):
                L.append(f"- 限额：{lim.get('name', lim.get('id'))} {lim.get('used')}/{lim.get('limit')}")
        L.append("")

    # 5 配方表
    L += ["## 5. 配方表已迁项（recipe-map）", ""]
    if fw["recipe"]:
        L += ["| id | 层 | 功能 | 我的替代 |", "|---|---|---|---|"]
        for r in fw["recipe"][:20]:
            L.append(f"| {r['id']} | {r['layer']} | {str(r['function'])[:40]} | {str(r['my_version'])[:40]} |")
        L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="transfer", description="拆解框架 → 新书框架 迁移器")
    ap.add_argument("dir", help="立项目录")
    ap.add_argument("--source", default="", help="拆解项目目录（默认读 direction.json 的 source.dir）")
    args = ap.parse_args(argv)
    proj = Path(args.dir).expanduser().resolve()
    if not proj.exists():
        print(f"[FAIL] 找不到立项目录: {proj}")
        return 1
    direction = load_json(proj / "direction.json", {}) or {}
    src_str = args.source or (direction.get("source") or {}).get("dir") or ""
    if not src_str:
        print("[FAIL] 没给 --source，direction.json 里也没有 source.dir")
        return 1
    src = Path(src_str).expanduser().resolve()
    if not src.exists():
        print(f"[FAIL] 找不到拆解项目: {src}")
        return 1
    fw = build_framework(proj, src)
    out_json = proj / "framework.json"
    out_md = proj / "framework.md"
    out_json.write_text(json.dumps(fw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_md.write_text(render_md(fw) + "\n", encoding="utf-8")
    mine = fw.get("mine") or {}
    synced = mine.get("_synced") or {}
    print(f"[OK] 已生成框架迁移: {out_json}")
    print(f"[OK] 人读版: {out_md}")
    print(f"  - 敌方阶梯: {fw['enemy_ladder']['ladder_count']} 层｜配方表: {len(fw['recipe'])} 条｜角色: {fw['characters']['total']} 个")
    print(f"  - mine 已同步: {', '.join(synced.get('filled') or []) or '无（canon 文件还没建）'}｜来源: {synced.get('from') or '—'}")
    missing = [k for k in ("xi_system", "enemy_ladder", "character_slots", "world_rules", "clocks", "ledger_seed") if not _mine_filled(mine, k)]
    if missing:
        print(f"  - 仍待填: {', '.join(missing)}")
    else:
        print("  - mine 六段均已填（重跑不会冲掉；改 canon 文件后再跑 transfer 同步）")
    return 0


if __name__ == "__main__":
    sys.exit(main())