#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recipe_map.py — 配方表：把对标拆成“可迁移的功能”，逐条换上自己的方案

功能是功能，表达是表达。配方表只搬功能，不复刻装置；
我的替代方案与对标装置出现 8 字以上连续重合即判换皮高风险。

子命令：
  init    从 intake.json 推导骨架行（指标/主题/反派阶梯）
  add     手工加一行（人物、桥段、名场面功能）
  set     填某一行的“我的替代”
  check   换皮风险扫描 + 门禁（BLOCK/WARN/PASS）
  list    打印当前配方表

零第三方依赖，Python 3.9+。
"""

import argparse
import json
import os
import sys
from datetime import datetime

SCHEMA = "novel-recipe/v1"
SHORT_OVERLAP = 8   # 连续重合阈值（与 originality.py 的短阈值一致）
MID_OVERLAP = 5

LAYERS = ["开篇", "结构", "语言", "人物", "对手", "题材", "情感"]


def ensure_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_json(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def dump_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def die(msg, code=1):
    print(f"[ERROR] {msg}")
    sys.exit(code)


def humanize(value):
    """把 [标签, 计数] / 嵌套结构压成一行可读文字。"""
    if isinstance(value, (list, tuple)):
        if len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], (int, float)):
            return f"{value[0]}（{value[1]}）"
        return "、".join(humanize(v) for v in value)
    if isinstance(value, dict):
        return "、".join(f"{k}（{v}）" for k, v in value.items())
    return str(value)


def fmt(value, digits=1):
    if isinstance(value, float):
        if abs(value - round(value)) < 1e-9:
            return str(int(round(value)))
        return f"{value:.{digits}f}"
    return str(value) if value is not None else "—"


def pct(value):
    return f"{value * 100:.1f}%" if isinstance(value, (int, float)) else "—"


def normalize_for_overlap(s):
    """只保留汉字与字母：数字、标点、空格不参与比对，避免“字，区间”这类虚词误报。"""
    out = []
    for ch in s or "":
        if "\u4e00" <= ch <= "\u9fff" or "a" <= ch.lower() <= "z":
            out.append(ch)
    return "".join(out)


def longest_common_substring(a, b):
    if not a or not b:
        return 0
    best = 0
    prev = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        ai = a[i - 1]
        for j in range(1, len(b) + 1):
            if ai == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
        prev = cur
    return best


def paths(root):
    return {
        "recipe_json": os.path.join(root, "recipe-map.json"),
        "recipe_md": os.path.join(root, "recipe-map.md"),
        "intake_json": os.path.join(root, "intake.json"),
    }


# ---------------------------------------------------------------- 骨架推导

def derive_rows(intake):
    m = intake.get("metrics") or {}
    ap = intake.get("author_profile") or {}
    rows = []
    seq = [0]

    def nid():
        seq[0] += 1
        return f"F{seq[0]:02d}"

    def add(layer, function, device, evidence, transfer="high", note=""):
        rows.append({
            "id": nid(),
            "layer": layer,
            "function": function,
            "source_device": device,
            "evidence": evidence,
            "transfer": transfer,
            "my_version": "",
            "risk": "unknown",
            "note": note,
        })

    if m.get("chars_mean"):
        add("结构", "单章信息量与读者呼吸节奏",
            f"单章均 {fmt(m.get('chars_mean'))} 字，区间 {fmt(m.get('chars_min'))}–{fmt(m.get('chars_max'))}；段均 {fmt(m.get('paragraph_len_mean'))} 字",
            "book-map/book-map.json → summary.chars_mean / paragraph_len_mean",
            "high", "这是最容易照搬的量化层，换成自己的数字即可，但节奏感要保住")

    if m.get("dialogue_ratio"):
        add("语言", "用对白推进情节的比例",
            f"对白占 {pct(m.get('dialogue_ratio'))}，其余为叙述与动作",
            "book-map/book-map.json → summary.dialogue_ratio",
            "high", "对白比变化会直接改变阅读手感")

    if m.get("sentence_len_mean"):
        add("语言", "句子的锋利度与铺陈密度",
            f"句长均值 {fmt(m.get('sentence_len_mean'), 2)} 字；短句 {pct(m.get('short_sentence_ratio'))}，长句 {pct(m.get('long_sentence_ratio'))}",
            "book-map/book-map.json → summary.sentence_len_mean / short_ratio",
            "high", "对应语言 DNA 的句法层")

    endings = ap.get("ending_types") or []
    if endings:
        add("结构", "章末留人的方式",
            "、".join(humanize(x) for x in endings[:4]),
            "deep-dive/author-profile.json → summary.ending_types",
            "high", "钩子类型决定追更率，必须换成自己的组合")

    conflicts = ap.get("conflict_sources") or []
    if conflicts:
        add("结构", "冲突的常见来源",
            "、".join(humanize(x) for x in conflicts[:6]),
            "deep-dive/author-profile.json → summary.conflict_sources",
            "mid", "冲突来源同构可以，但具体事件必须全新")

    themes = (intake.get("themes") or [])[:3]
    for th in themes:
        add("题材", f"靠「{th.get('label')}」持续供能",
            f"覆盖 {pct(th.get('coverage'))}，命中 {fmt(th.get('chapters_hit'))} 章",
            "deep-dive/themes/theme-evidence.json → themes[].coverage",
            "mid", "主题权重可以照搬配比，具体场面要换")

    ladder = intake.get("enemy_ladder") or []
    for step in ladder[:3]:
        add("对手", f"「{step.get('tier')}」层对手的施压方式",
            str(step.get("pressure_style") or "")[:60],
            f"deep-dive/enemies/enemy-system.json → enemy_ladder[{step.get('chapter_range')}]",
            "high", "层级和施压方式最容易撞车，必须换成自建势力与手段")

    for sysd in (intake.get("enemy_systems") or [])[:2]:
        add("对手", "敌方阵营的协同与失误模式",
            f"系统评分 {fmt(sysd.get('total'))}，等级 {sysd.get('grade') or '—'}，风险 {sysd.get('risk') or '—'}",
            "deep-dive/enemies/iq-report.json → systems[].iq",
            "mid", "对标的降智点是我要避开的坑，不是要复刻的桥段")

    # 固定三个必须人工补的人物层空行
    for layer, function, note in [
        ("人物", "主角开局处境的“憋屈装置”", "对标用了什么具体事件把主角按进泥里，我要换什么事件"),
        ("人物", "主角翻盘的第一个“凭证”", "对标给了什么，我给什么；功能相同、物件全新"),
        ("开篇", "第一章的三件事（钩子/立场/悬念）", "逐条写清第一章必须完成的动作"),
    ]:
        add(layer, function, "", "待人工填：读 style/*dna*.md 与 chapters 后填写", "high", note)

    return rows


def new_recipe(label, source_dir, items):
    return {
        "schema": SCHEMA,
        "label": label or "",
        "source_dir": source_dir or "",
        "created_at": now(),
        "updated_at": now(),
        "items": items,
        "must_differ": ["主角缺陷", "金手指代价", "反派动机"],
        "risk_summary": {"high": 0, "mid": 0, "low": 0, "unknown": 0},
        "gate": "BLOCK",
        "gate_note": "",
        "change_log": [],
    }


# ---------------------------------------------------------------- 命令

def cmd_init(args):
    root = os.path.abspath(args.dir)
    p = paths(root)
    intake = load_json(p["intake_json"])
    if not intake:
        die(f"缺 {p['intake_json']}，先在立项目录跑 direction_forge.py intake")

    existed = os.path.isfile(p["recipe_json"])
    if existed and not args.force:
        print(f"[SKIP] 已存在 {p['recipe_json']}（重建加 --force，会丢已填内容）")
        return 0

    rows = derive_rows(intake)
    recipe = new_recipe(intake.get("label"), intake.get("source_dir"), rows)
    recipe["gate_note"] = "骨架行已生成；“我的替代”全部为空，填完并跑 check 才放行。"
    dump_json(p["recipe_json"], recipe)
    print(f"[OK] {p['recipe_json']}（{len(rows)} 行骨架）")
    print("     下一步：对每行填 my_version，用 set 命令或直接改 JSON；人物层三行要真读 DNA 后填")
    print(f"     然后跑：recipe_map.py check {root}")
    return 0


def load_recipe(root, required=True):
    p = paths(root)
    recipe = load_json(p["recipe_json"])
    if recipe is None and required:
        die(f"缺 {p['recipe_json']}，先跑 recipe_map.py init")
    return recipe


def save_recipe(root, recipe):
    recipe["updated_at"] = now()
    dump_json(os.path.join(root, "recipe-map.json"), recipe)


def cmd_add(args):
    root = os.path.abspath(args.dir)
    recipe = load_recipe(root)
    existing = {i["id"] for i in recipe["items"]}
    n = 1
    while f"F{n:02d}" in existing:
        n += 1
    item = {
        "id": f"F{n:02d}",
        "layer": args.layer,
        "function": args.function,
        "source_device": args.device or "",
        "evidence": args.evidence or "手工补充",
        "transfer": args.transfer,
        "my_version": args.my or "",
        "risk": "unknown",
        "note": args.note or "",
    }
    recipe["items"].append(item)
    save_recipe(root, recipe)
    print(f"[OK] 已加入 {item['id']}：{item['function']}")
    return 0


def cmd_set(args):
    root = os.path.abspath(args.dir)
    recipe = load_recipe(root)
    hit = None
    for item in recipe["items"]:
        if item["id"].upper() == args.id.upper():
            hit = item
            break
    if not hit:
        die(f"没有条目 {args.id}")
    if args.my is not None:
        hit["my_version"] = args.my
    if args.transfer:
        hit["transfer"] = args.transfer
    if args.note is not None:
        hit["note"] = args.note
    if args.function:
        hit["function"] = args.function
    if args.device is not None:
        hit["source_device"] = args.device
    save_recipe(root, recipe)
    print(f"[OK] {hit['id']} 我的替代：{hit.get('my_version') or '（空）'}")
    print(f"     记得跑 check 重算换皮风险")
    return 0


def evaluate(recipe):
    highs, mids, lows, unknown = 0, 0, 0, 0
    pending = []
    for item in recipe["items"]:
        mine = (item.get("my_version") or "").strip()
        device = (item.get("source_device") or "").strip()
        if not mine:
            item["risk"] = "unknown"
            unknown += 1
            pending.append(item["id"])
            continue
        overlap = longest_common_substring(normalize_for_overlap(mine),
                                           normalize_for_overlap(device)) if device else 0
        item["overlap"] = overlap
        if overlap >= SHORT_OVERLAP:
            item["risk"] = "high"
            highs += 1
        elif overlap >= MID_OVERLAP:
            item["risk"] = "mid"
            mids += 1
        else:
            item["risk"] = "low"
            lows += 1

    if unknown:
        gate = "BLOCK"
        note = f"{unknown} 行还没有替代方案：{', '.join(pending[:8])}"
    elif highs:
        gate = "BLOCK"
        note = f"{highs} 行与对标装置连续重合 ≥{SHORT_OVERLAP} 字，等于换皮"
    elif mids:
        gate = "WARN"
        note = f"{mids} 行与对标有 {MID_OVERLAP}-{SHORT_OVERLAP - 1} 字重合，逐条复核是否只是功能同构"
    else:
        gate = "PASS"
        note = "全部为功能同构、表达全新"

    recipe["risk_summary"] = {"high": highs, "mid": mids, "low": lows, "unknown": unknown}
    recipe["gate"] = gate
    recipe["gate_note"] = note
    return recipe


def render_md(recipe):
    rs = recipe.get("risk_summary", {})
    lines = []
    lines.append(f"# 配方表 · {recipe.get('label') or '未标注对标'}")
    lines.append("")
    lines.append(f"- 生成：{recipe.get('created_at')} ｜ 更新：{recipe.get('updated_at')}")
    lines.append(f"- 换皮风险：高 {rs.get('high', 0)} ｜ 中 {rs.get('mid', 0)} ｜ 低 {rs.get('low', 0)} ｜ 未填 {rs.get('unknown', 0)}")
    lines.append(f"- 门禁：**{recipe.get('gate')}** —— {recipe.get('gate_note')}")
    lines.append("")
    lines.append("> 规则：搬功能，不搬装置。我的替代与对标装置连续重合 ≥8 字判高风险，5-7 字人工复核。")
    lines.append("")
    lines.append("| ID | 层 | 功能（我要复现的效果） | 对标装置 | 我的替代 | 可迁移 | 风险 |")
    lines.append("|---|---|---|---|---|---|---|")
    for item in recipe.get("items", []):
        risk = item.get("risk", "unknown")
        emoji = {"high": "🔴 高", "mid": "🟡 中", "low": "🟢 低", "unknown": "⚪ 未填"}.get(risk, risk)
        device = (item.get("source_device") or "").replace("|", "／")
        mine = (item.get("my_version") or "").replace("|", "／") or "（待填）"
        lines.append(f"| {item['id']} | {item['layer']} | {item['function']} | {device} | {mine} | "
                     f"{item.get('transfer', '')} | {emoji}{('（重合 ' + str(item['overlap']) + ' 字）') if item.get('overlap') else ''} |")
    lines.append("")
    lines.append("## 必须不同的三处")
    lines.append("")
    for item in recipe.get("must_differ", []):
        lines.append(f"- 🔴 {item}")
    lines.append("")
    notes = [(i["id"], i["note"]) for i in recipe.get("items", []) if i.get("note")]
    if notes:
        lines.append("## 填写提示")
        lines.append("")
        for fid, note in notes:
            lines.append(f"- **{fid}**：{note}")
        lines.append("")
    return "\n".join(lines)


def cmd_check(args):
    root = os.path.abspath(args.dir)
    recipe = load_recipe(root)
    recipe = evaluate(recipe)
    save_recipe(root, recipe)
    p = paths(root)
    write_text(p["recipe_md"], render_md(recipe))

    rs = recipe["risk_summary"]
    print("")
    print(f"== 配方表换皮扫描 · {recipe.get('label') or ''} ==")
    print(f"   条目 {len(recipe['items'])} ｜ 高 {rs['high']} ｜ 中 {rs['mid']} ｜ 低 {rs['low']} ｜ 未填 {rs['unknown']}")
    for item in recipe["items"]:
        if item.get("risk") == "high":
            print(f"   🔴 {item['id']} 重合 {item.get('overlap')} 字：{item.get('my_version')}")
    print(f"   门禁：{recipe['gate']} —— {recipe['gate_note']}")
    print(f"   报告：{p['recipe_md']}")
    if recipe["gate"] == "BLOCK":
        return 2 if args.strict else 0
    return 0


def cmd_list(args):
    root = os.path.abspath(args.dir)
    recipe = load_recipe(root)
    for item in recipe["items"]:
        print(f"{item['id']} [{item['layer']}] {item['function']}")
        print(f"     对标：{item.get('source_device') or '—'}")
        print(f"     我的：{item.get('my_version') or '（待填）'}   风险 {item.get('risk')}")
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="recipe_map.py",
        description="配方表：功能可迁移，表达必须全新",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  python -X utf8 recipe_map.py init E:\\小说写作\\新书-立项\n"
            "  python -X utf8 recipe_map.py set E:\\小说写作\\新书-立项 --id F05 --my \"主角在宗祠被除名，母亲病重无钱\"\n"
            "  python -X utf8 recipe_map.py add E:\\小说写作\\新书-立项 --layer 人物 --function \"反派第一次让步的诱因\" --device \"...\"\n"
            "  python -X utf8 recipe_map.py check E:\\小说写作\\新书-立项 --strict\n"
        ))
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="从 intake 推导骨架行")
    s.add_argument("dir")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("add", help="手工加一行")
    s.add_argument("dir")
    s.add_argument("--layer", required=True, choices=LAYERS)
    s.add_argument("--function", required=True)
    s.add_argument("--device", default="")
    s.add_argument("--evidence", default="")
    s.add_argument("--transfer", default="high", choices=["high", "mid", "low"])
    s.add_argument("--my", default="")
    s.add_argument("--note", default="")
    s.set_defaults(func=cmd_add)

    s = sub.add_parser("set", help="填写某行替代方案")
    s.add_argument("dir")
    s.add_argument("--id", required=True)
    s.add_argument("--my", default=None)
    s.add_argument("--transfer", default="", choices=["", "high", "mid", "low"])
    s.add_argument("--device", default=None)
    s.add_argument("--function", default="")
    s.add_argument("--note", default=None)
    s.set_defaults(func=cmd_set)

    s = sub.add_parser("check", help="换皮风险扫描")
    s.add_argument("dir")
    s.add_argument("--strict", action="store_true")
    s.set_defaults(func=cmd_check)

    s = sub.add_parser("list", help="打印配方表")
    s.add_argument("dir")
    s.set_defaults(func=cmd_list)
    return p


def main():
    ensure_utf8()
    args = build_parser().parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()
