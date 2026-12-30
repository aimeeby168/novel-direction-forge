#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
direction_forge.py — novel-direction-forge 立项流水线 CLI

子命令：
  init        建立立项目录（direction.json / 目录骨架）
  intake      读取已有拆解成果，生成 intake.json / intake.md
  questions   输出某一轮的提问清单（带选项与推荐默认）
  decide      记录决策卡（支持 “你定” 采用推荐默认）
  status      查看六轮进度与产物齐全度
  pitch       生成 A/B/C 三个方向提案骨架
  blueprint   组装立项书 blueprint.md + blueprint.html
  handoff     生成交给 novel-style-forge 的交接参数
  check       完整性校验（--strict 有问题返回 2）

零第三方依赖，Python 3.9+。
"""

import argparse
import difflib
import json
import os
import re
import shutil
import sys
from datetime import datetime

SCHEMA = "novel-direction/v1"
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL_DIR, "assets")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
try:
    import forge_ext
except Exception as _e:  # 扩展模块缺失时主流程仍可用
    forge_ext = None
    _FORGE_EXT_ERR = str(_e)
else:
    _FORGE_EXT_ERR = ""
BANK_PATH = os.path.join(ASSETS, "question-bank.json")
PLATFORM_PATH = os.path.join(ASSETS, "platform-profiles.json")
TEMPLATE_DIR = os.path.join(ASSETS, "direction-template")

SOURCE_FILES = {
    "project": "project.json",
    "book_map": os.path.join("book-map", "book-map.json"),
    "style_profile": os.path.join("style", "style-profile.json"),
    "writing_dna": os.path.join("style", "writing-dna.md"),
    "language_dna": os.path.join("style", "language-dna.md"),
    "structure_dna": os.path.join("style", "structure-dna.md"),
    "perspective_dna": os.path.join("style", "perspective-dna.md"),
    "visual_dna": os.path.join("style", "visual-dna.md"),
    "style_soul": os.path.join("style", "style-soul.md"),
    "style_guide": os.path.join("style", "style-guide.md"),
    "roles": os.path.join("roles", "roles.json"),
    "terminology": os.path.join("world", "terminology.json"),
    "continuity": os.path.join("world", "continuity.json"),
    "themes": os.path.join("deep-dive", "themes", "theme-evidence.json"),
    "enemy_system": os.path.join("deep-dive", "enemies", "enemy-system.json"),
    "iq_report": os.path.join("deep-dive", "enemies", "iq-report.json"),
    "author_profile": os.path.join("deep-dive", "author-profile.json"),
    "volume_outline": os.path.join("outline", "volume-outline.md"),
}


# ---------------------------------------------------------------- 基础工具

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


def read_text(path, limit=None):
    if not os.path.isfile(path):
        return ""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()
    return text[:limit] if limit else text


def fmt_num(value, digits=1):
    if isinstance(value, float):
        if abs(value - round(value)) < 1e-9:
            return str(int(round(value)))
        return f"{value:.{digits}f}"
    return str(value)


def humanize(value):
    """把 [标签, 计数] / 嵌套结构压成一行可读文字。"""
    if isinstance(value, (list, tuple)):
        if len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], (int, float)):
            return f"{value[0]}（{value[1]}）"
        return "、".join(humanize(v) for v in value)
    if isinstance(value, dict):
        return "、".join(f"{k}（{v}）" for k, v in value.items())
    return str(value)


def pct(value, digits=1):
    if isinstance(value, (int, float)):
        return f"{value * 100:.{digits}f}%"
    return "—"


def die(msg, code=1):
    print(f"[ERROR] {msg}")
    sys.exit(code)


# ---------------------------------------------------------------- 题库存取

def load_bank():
    bank = load_json(BANK_PATH)
    if not bank:
        die(f"找不到题库：{BANK_PATH}")
    return bank


def load_platform(name):
    """读平台画像；名字对不上时回退到番茄（本技能的默认战场）。"""
    data = load_json(PLATFORM_PATH, {}) or {}
    profiles = data.get("profiles", {}) or {}
    if name and name in profiles:
        return name, profiles[name]
    for key in profiles:
        if name and (name in key or key in name):
            return key, profiles[key]
    if "番茄小说" in profiles:
        return "番茄小说", profiles["番茄小说"]
    return "", {}


def bank_index(bank):
    idx = {}
    for rnd in bank["rounds"]:
        for q in rnd["questions"]:
            idx[q["id"]] = (rnd, q)
            # 追加问（followups）只在该题答“需要展开”时才问，但答了也要能落盘
            for f in (q.get("followups") or []):
                idx[f["id"]] = (rnd, f)
    return idx


def iter_questions(bank):
    """所有题目（含追加问），供打印用。"""
    for rnd in bank["rounds"]:
        for q in rnd["questions"]:
            yield rnd, q, False
            for f in (q.get("followups") or []):
                yield rnd, f, True


def is_followup(qid, bank):
    return any(f.get("id") == qid for _, q, _ in iter_questions(bank) if q.get("followups"))


def parse_leads(value):
    """把「彭小江:小九:主:8/张智豪:阿豪:副:2」切成角色名单。"""
    items, bad = [], []
    for seg in re.split(r"[;；/,，]+", value or ""):
        seg = seg.strip()
        if not seg:
            continue
        parts = [p.strip() for p in re.split(r"[:：]", seg)]
        if len(parts) < 2 or not parts[0]:
            bad.append(seg)
            continue
        rank = parts[2] if len(parts) > 2 and parts[2] else "主"
        weight = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else (8 if rank in ("主", "主角") else 2)
        items.append({"name": parts[0], "alias": parts[1], "rank": rank,
                      "weight": weight, "lines": parts[4] if len(parts) > 4 else ""})
    return items, bad


def build_name_rules(leads):
    if not leads:
        return []
    alias = "、".join(l["alias"] for l in leads if l.get("alias"))
    full = "、".join(l["name"] for l in leads)
    return [f"正文一律用称呼（{alias}），不要用大名 {full}；仅在灵根测试、正式登记、父母唤大名、敌人喊全名时用大名。"]


def forge_ext_purity(label):
    if forge_ext:
        return forge_ext.purity_value(label)
    return (label or "神似"), ""


def round_of(bank, round_no):
    for rnd in bank["rounds"]:
        if int(rnd["round"]) == int(round_no):
            return rnd
    die(f"题库里没有第 {round_no} 轮")


# ---------------------------------------------------------------- 立项目录

def project_paths(root):
    return {
        "root": root,
        "direction": os.path.join(root, "direction.json"),
        "intake_json": os.path.join(root, "intake.json"),
        "intake_md": os.path.join(root, "intake.md"),
        "recipe_json": os.path.join(root, "recipe-map.json"),
        "recipe_md": os.path.join(root, "recipe-map.md"),
        "blueprint_md": os.path.join(root, "blueprint.md"),
        "blueprint_html": os.path.join(root, "blueprint.html"),
        "handoff": os.path.join(root, "handoff.json"),
        "notes": os.path.join(root, "notes"),
    }


def load_direction(root, required=True):
    p = project_paths(root)["direction"]
    data = load_json(p)
    if data is None:
        if required:
            die(f"立项目录未初始化：缺 {p}，先跑 init")
        return None
    return data


def save_direction(root, data):
    data["updated_at"] = now()
    dump_json(project_paths(root)["direction"], data)


def new_direction(title, genre, source_dir, purity, platform="番茄小说", channel="男频"):
    return {
        "schema": SCHEMA,
        "title": title or "未命名新书",
        "genre": genre or "",
        "purity": purity or "换味保骨",
        "platform": platform or "番茄小说",
        "channel": channel or "男频",
        "source": {
            "dir": os.path.abspath(source_dir) if source_dir else "",
            "label": "",
        },
        "aux": [],
        "anti": "",
        "created_at": now(),
        "updated_at": now(),
        "rounds_completed": [],
        "decisions": [],
        "chosen_pitch": None,
        "diff_three": [],
        "reader_promise": "",
        "title_candidates": [],
        "open_questions": [],
        "log": [],
    }


# ---------------------------------------------------------------- init

def parse_aux(spec):
    """辅对标：'书名=只取什么;书名2=只取什么'。只认分号切分，避免中文逗号吃掉自由描述。"""
    out = []
    for chunk in re.split(r"[;；]", spec or ""):
        chunk = chunk.strip()
        if not chunk:
            continue
        sep = "=" if "=" in chunk else ("：" if "：" in chunk else None)
        if sep:
            title, take = chunk.split(sep, 1)
        else:
            title, take = chunk, ""
        out.append({"title": title.strip(), "take": take.strip()})
    return out


def cmd_init(args):
    root = os.path.abspath(args.dir)
    paths = project_paths(root)
    os.makedirs(root, exist_ok=True)
    os.makedirs(paths["notes"], exist_ok=True)

    existed = os.path.isfile(paths["direction"])
    if existed and not args.force:
        print(f"[SKIP] 已存在 {paths['direction']}（要重建加 --force）")
    else:
        data = new_direction(args.title, args.genre, args.source, args.purity,
                             args.platform, args.channel)
        data["aux"] = parse_aux(getattr(args, "aux", ""))
        data["anti"] = (getattr(args, "anti", "") or "").strip()
        _, prof = load_platform(args.platform)
        if not args.channel and prof.get("channel_default"):
            data["channel"] = prof["channel_default"]
        if args.source:
            src = os.path.abspath(args.source)
            pj = load_json(os.path.join(src, "project.json"), {}) or {}
            bm = load_json(os.path.join(src, "book-map", "book-map.json"), {}) or {}
            data["source"]["label"] = bm.get("label") or pj.get("title") or os.path.basename(src)
            if not data["genre"]:
                data["genre"] = pj.get("genre", "")
        save_direction(root, data)
        print(f"[OK] 已建立立项目录：{root}")

    for name in ("pitch-A.md", "pitch-B.md", "pitch-C.md"):
        target = os.path.join(root, name)
        if not os.path.isfile(target):
            tpl = os.path.join(TEMPLATE_DIR, "pitch.md")
            body = read_text(tpl) or "# 方向 {{CODE}}\n\n> 待填\n"
            write_text(target, body.replace("{{CODE}}", name.split("-")[1].split(".")[0]))

    for name, src in (("blueprint.md", "blueprint.md"), ("notes/对话记录.md", "dialogue-log.md")):
        target = os.path.join(root, name)
        if not os.path.isfile(target):
            body = read_text(os.path.join(TEMPLATE_DIR, src))
            if body:
                write_text(target, body)

    print(f"      direction.json / notes/ / pitch-A|B|C.md / blueprint.md 已就位")
    print(f"      下一步：intake {root}" + (f" --source \"{args.source}\"" if args.source else ""))
    return 0


# ---------------------------------------------------------------- intake

def read_source(src):
    src = os.path.abspath(src)
    found, missing, sizes = {}, [], {}
    for key, rel in SOURCE_FILES.items():
        path = os.path.join(src, rel)
        ok = os.path.isfile(path)
        found[key] = ok
        if ok:
            sizes[key] = os.path.getsize(path)
        else:
            missing.append(rel)

    pj = load_json(os.path.join(src, "project.json"), {}) or {}
    bm = load_json(os.path.join(src, "book-map", "book-map.json"), {}) or {}
    sp = load_json(os.path.join(src, "style", "style-profile.json"), {}) or {}
    roles_raw = load_json(os.path.join(src, "roles", "roles.json"), {}) or {}
    themes_raw = load_json(os.path.join(src, "deep-dive", "themes", "theme-evidence.json"), {}) or {}
    enemy_raw = load_json(os.path.join(src, "deep-dive", "enemies", "enemy-system.json"), {}) or {}
    iq_raw = load_json(os.path.join(src, "deep-dive", "enemies", "iq-report.json"), {}) or {}
    profile_raw = load_json(os.path.join(src, "deep-dive", "author-profile.json"), {}) or {}

    summary = bm.get("summary", {}) or {}
    metrics = {
        "chapters": summary.get("chapters") or (pj.get("source", {}) or {}).get("chapters"),
        "chars": summary.get("chars") or (pj.get("source", {}) or {}).get("words"),
        "chars_mean": summary.get("chars_mean"),
        "chars_min": summary.get("chars_min"),
        "chars_max": summary.get("chars_max"),
        "sentence_len_mean": summary.get("sentence_len_mean"),
        "sentence_len_cv": summary.get("sentence_len_cv"),
        "short_sentence_ratio": summary.get("short_sentence_ratio"),
        "long_sentence_ratio": summary.get("long_sentence_ratio"),
        "paragraph_len_mean": summary.get("paragraph_len_mean"),
        "dialogue_ratio": summary.get("dialogue_ratio"),
        "question_density": summary.get("question_density"),
        "exclamation_density": summary.get("exclamation_density"),
    }

    rules = pj.get("rules", {}) or {}
    constraints = {
        "imitation_purity": pj.get("imitation_purity"),
        "sentence_length_target": rules.get("sentence_length_target"),
        "dialogue_ratio_target": rules.get("dialogue_ratio_target"),
        "max_simile_per_1000": rules.get("max_simile_per_1000"),
        "max_emotion_label_per_1000": rules.get("max_emotion_label_per_1000"),
        "allow_internal_thought": rules.get("allow_internal_thought"),
        "banned_words": rules.get("banned_words", []) or [],
        "banned_patterns": rules.get("banned_patterns", []) or [],
        "prefer_terms": rules.get("prefer_terms", {}) or {},
        "name_rules": rules.get("name_rules", []) or [],
    }

    segments = []
    for seg in (bm.get("segments") or []):
        segments.append({
            "chapters": seg.get("chapters"),
            "chars_mean": seg.get("chars_mean"),
            "dialogue_ratio": seg.get("dialogue_ratio"),
            "sentence_len_mean": seg.get("sentence_len_mean"),
        })

    themes = []
    for th in (themes_raw.get("themes") or []):
        themes.append({
            "id": th.get("id"),
            "label": th.get("label"),
            "hits": th.get("hits"),
            "chapters_hit": th.get("chapters_hit"),
            "coverage": th.get("coverage"),
            "coverage_note": "偏宽，需人工复核" if (th.get("coverage") or 0) > 0.9 else "",
        })
    themes.sort(key=lambda t: (t.get("coverage") or 0), reverse=True)

    ladder = []
    for step in (enemy_raw.get("enemy_ladder") or []):
        ladder.append({
            "tier": step.get("tier"),
            "chapter_range": step.get("chapter_range"),
            "pressure_style": step.get("pressure_style"),
        })

    systems = []
    for sysd in (enemy_raw.get("systems") or []):
        iq = sysd.get("iq") or {}
        systems.append({
            "title": sysd.get("title"),
            "total": iq.get("total") or iq.get("overall"),
            "grade": iq.get("grade"),
            "risk": iq.get("risk"),
        })

    roles = []
    raw_roles = roles_raw.get("roles") if isinstance(roles_raw, dict) else roles_raw
    if isinstance(raw_roles, dict):
        raw_roles = list(raw_roles.values())
    for role in (raw_roles or []):
        if isinstance(role, dict):
            roles.append({
                "name": role.get("name"),
                "identity": role.get("identity") or role.get("role"),
                "voice_summary": ((role.get("voice") or {}).get("profile") or {}).get("summary")
                                 or (role.get("voice") or {}).get("summary"),
            })

    dna_docs = []
    for key in ("writing_dna", "language_dna", "structure_dna", "perspective_dna",
                "visual_dna", "style_soul", "style_guide"):
        if found.get(key):
            dna_docs.append({"key": key, "chars": sizes.get(key, 0)})

    prof_summary = (profile_raw.get("summary") or {})
    endings = prof_summary.get("ending_types") or []
    conflicts = prof_summary.get("conflict_sources") or []
    techniques = prof_summary.get("learnable_techniques") or []
    do_not_copy = prof_summary.get("do_not_copy") or []

    advisories = []
    if not found["book_map"]:
        advisories.append("缺 book-map：章长/对白比/句长都没有实测值，充实项目前只能靠自填，handoff 会用保守默认。")
    if not found["deep_dive"] if "deep_dive" in found else not found["themes"]:
        advisories.append("缺主题取证：题材权重不可测，配方表里的主题行需要人工填写。")
    if not found["enemy_system"]:
        advisories.append("缺敌方系统：反派梯度只能按题材惯例给三级默认。")
    if not found["author_profile"]:
        advisories.append("缺作者画像：结局类型、冲突来源不可用，卷末设计会少一层参考。")
    if not found["roles"]:
        advisories.append("缺角色卡：主角声线、反派动机只能新建，不能继承。")
    if (metrics.get("chars_mean") or 0) > 4000:
        advisories.append("对标单章字数偏大，若走免费站日更需下调到 2200-2600。")
    if not constraints.get("banned_words"):
        advisories.append("project.json 没有禁用词表，立项书会留空，建议先补再交接。")

    return {
        "source_dir": src,
        "label": bm.get("label") or f"{pj.get('title', '')}-{(pj.get('source') or {}).get('author', '')}".strip("-"),
        "title": pj.get("title", ""),
        "genre": pj.get("genre", ""),
        "platform": pj.get("platform", ""),
        "pov": pj.get("pov", ""),
        "imitation_purity": pj.get("imitation_purity", ""),
        "found": found,
        "missing": missing,
        "metrics": metrics,
        "segments": segments,
        "constraints": constraints,
        "themes": themes,
        "enemy_ladder": ladder,
        "enemy_systems": systems,
        "roles": roles,
        "dna_docs": dna_docs,
        "author_profile": {
            "cards": profile_raw.get("valid_cards") or len(profile_raw.get("cards") or []),
            "ending_types": endings,
            "conflict_sources": conflicts,
            "learnable_techniques_count": len(techniques),
            "do_not_copy_count": len(do_not_copy),
            "avg_scores": prof_summary.get("avg_scores") or {},
        },
        "iq": {
            "systems": systems,
            "dumb_moments": len(enemy_raw.get("all_dumb_moments") or []),
        },
        "advisories": advisories,
        "generated_at": now(),
    }


def intake_markdown(intake):
    m = intake.get("metrics") or {}
    c = intake.get("constraints") or {}
    lines = []
    lines.append(f"# 拆解成果 intake · {intake.get('label') or '未命名'}")
    lines.append("")
    lines.append(f"- 来源目录：`{intake.get('source_dir')}`")
    lines.append(f"- 对标：**{intake.get('title') or '—'}** ｜ 题材：{intake.get('genre') or '—'} ｜ 平台：{intake.get('platform') or '—'}")
    lines.append(f"- 生成时间：{intake.get('generated_at')}")
    lines.append("")
    lines.append("## 1. 规模与节奏实测")
    lines.append("")
    lines.append("| 指标 | 数值 | 用途 |")
    lines.append("|---|---|---|")
    rows = [
        ("章节数", fmt_num(m.get("chapters")) if m.get("chapters") else "—", "卷数与节奏基线"),
        ("总字数", f"{m.get('chars'):,}" if m.get("chars") else "—", "体量判断"),
        ("单章均字", fmt_num(m.get("chars_mean")), "handoff 章长目标"),
        ("单章区间", f"{fmt_num(m.get('chars_min'))}–{fmt_num(m.get('chars_max'))}", "章节呼吸范围"),
        ("句长均值", fmt_num(m.get("sentence_len_mean"), 2), "句子长度约束"),
        ("短句占比", pct(m.get("short_sentence_ratio")), "节奏锋利度参考"),
        ("长句占比", pct(m.get("long_sentence_ratio")), "铺陈密度参考"),
        ("段均字数", fmt_num(m.get("paragraph_len_mean")), "段落切分习惯"),
        ("对白占比", pct(m.get("dialogue_ratio")), "对白比目标"),
    ]
    for r in rows:
        lines.append(f"| {r[0]} | {r[1]} | {r[2]} |")
    lines.append("")

    segs = intake.get("segments") or []
    if segs:
        lines.append("## 2. 五阶段趋势（判断节奏有没有变形）")
        lines.append("")
        lines.append("| 阶段 | 章数 | 单章均字 | 对白比 | 句长 |")
        lines.append("|---|---|---|---|---|")
        for i, seg in enumerate(segs, 1):
            lines.append(f"| {i} | {fmt_num(seg.get('chapters'))} | {fmt_num(seg.get('chars_mean'))} | "
                         f"{pct(seg.get('dialogue_ratio'))} | {fmt_num(seg.get('sentence_len_mean'), 2)} |")
        lines.append("")

    themes = intake.get("themes") or []
    if themes:
        lines.append("## 3. 题材权重（全书专题取证）")
        lines.append("")
        lines.append("| 主题 | 命中章数 | 覆盖率 | 备注 |")
        lines.append("|---|---|---|---|")
        for th in themes[:12]:
            lines.append(f"| {th.get('label')} | {fmt_num(th.get('chapters_hit'))} | "
                         f"{pct(th.get('coverage'))} | {th.get('coverage_note') or ''} |")
        lines.append("")

    ladder = intake.get("enemy_ladder") or []
    if ladder:
        lines.append("## 4. 反派阶梯（配方表可直接引用）")
        lines.append("")
        lines.append("| 层级 | 章节区间 | 施压方式 |")
        lines.append("|---|---|---|")
        for step in ladder:
            lines.append(f"| {step.get('tier')} | {step.get('chapter_range')} | {str(step.get('pressure_style') or '')[:60]} |")
        lines.append("")

    ap = intake.get("author_profile") or {}
    if ap.get("ending_types") or ap.get("conflict_sources"):
        lines.append("## 5. 章末与冲突来源（写钩子时对照）")
        lines.append("")
        if ap.get("ending_types"):
            lines.append("- 章末类型：" + "、".join(humanize(x) for x in ap["ending_types"][:8]))
        if ap.get("conflict_sources"):
            lines.append("- 冲突来源：" + "、".join(humanize(x) for x in ap["conflict_sources"][:10]))
        lines.append(f"- 可学技法条目：{ap.get('learnable_techniques_count')} 条；不可复制清单：{ap.get('do_not_copy_count')} 条")
        lines.append("")

    roles = intake.get("roles") or []
    if roles:
        lines.append(f"## 6. 已有角色卡（{len(roles)} 个）")
        lines.append("")
        for role in roles[:14]:
            lines.append(f"- **{role.get('name') or '—'}**：{role.get('identity') or '—'}")
        lines.append("")

    lines.append("## 7. 可用与缺口")
    lines.append("")
    usable = []
    if intake.get("found", {}).get("book_map"):
        usable.append("章长/对白比/句长 → 直接转写作约束")
    if ladder:
        usable.append("反派阶梯 → 直接转反派梯度")
    if themes:
        usable.append("主题覆盖率 → 判断原作靠什么留人")
    if ap.get("ending_types"):
        usable.append("章末类型 → 钩子轮换表")
    if intake.get("found", {}).get("roles"):
        usable.append("角色卡 → 声线与动机参照")
    for u in usable:
        lines.append(f"- ✅ {u}")
    for adv in (intake.get("advisories") or []):
        lines.append(f"- ⚠️ {adv}")
    lines.append("")
    lines.append("> 这份 intake 只汇总已有拆解产物，不新增推断。缺口按 ⚠️ 处理，不用默认值假装有数据。")
    lines.append("")
    return "\n".join(lines)


def cmd_intake(args):
    root = os.path.abspath(args.dir)
    data = load_direction(root)
    src = args.source or data.get("source", {}).get("dir")
    if not src:
        die("没有对标拆解目录：用 --source 指定，或 init 时带上")
    if not os.path.isdir(src):
        die(f"对标目录不存在：{src}")

    intake = read_source(src)
    data["source"]["dir"] = intake["source_dir"]
    data["source"]["label"] = intake["label"]
    if not data.get("genre"):
        data["genre"] = intake.get("genre", "")
    if not data.get("purity") or data.get("purity") == "换味保骨":
        data["purity"] = "换味保骨"
    data["log"].append({"at": now(), "event": "intake", "source": intake["source_dir"]})
    save_direction(root, data)

    paths = project_paths(root)
    dump_json(paths["intake_json"], intake)
    write_text(paths["intake_md"], intake_markdown(intake))

    m = intake["metrics"]
    print(f"[OK] intake 完成：{intake['label']}")
    print(f"     章节 {fmt_num(m.get('chapters'))} ｜ 单章均字 {fmt_num(m.get('chars_mean'))} ｜ "
          f"对白比 {pct(m.get('dialogue_ratio'))} ｜ 句长 {fmt_num(m.get('sentence_len_mean'), 2)}")
    print(f"     产物：{paths['intake_json']}")
    print(f"           {paths['intake_md']}")
    if intake["missing"]:
        print(f"     缺口 {len(intake['missing'])} 项：" + "，".join(intake["missing"][:6]))
    return 0


# ---------------------------------------------------------------- questions

def print_question(q, decided=None):
    print("")
    print(f"### {q['id']} · {q.get('topic')}")
    print(f"问：{q['ask']}")
    if q.get("why"):
        print(f"为什么问：{q['why']}")
    if decided:
        print(f"已定：{decided.get('value')}（{decided.get('source')}）")
        return
    options = q.get("options") or []
    if q.get("free") or not options:
        print(f"（自由作答）提示：{q.get('free_hint') or ''}")
        print(f"推荐默认：{q.get('ai_default')}")
        return
    for opt in options:
        mark = " ⭐推荐" if opt.get("id") == q.get("ai_default") else ""
        print(f"  {opt['id']}) {opt['label']} — {opt.get('desc', '')}{mark}")
    if q.get("free_hint"):
        print(f"  补充：{q['free_hint']}")


def cmd_questions(args):
    bank = load_bank()
    root = os.path.abspath(args.dir) if args.dir else ""
    data = load_direction(root, required=False) if root else None
    decisions = {d["id"]: d for d in (data or {}).get("decisions", [])}

    rounds = bank["rounds"] if args.all else [round_of(bank, args.round)]
    for rnd in rounds:
        print("")
        print(f"===== {rnd['name']}（{len(rnd['questions'])} 问） =====")
        print(f"目标：{rnd['goal']}")
        if rnd.get("opening"):
            print(f"开场：{rnd['opening']}")
        for q in rnd["questions"]:
            print_question(q, decisions.get(q["id"]))
            for f in (q.get("followups") or []):
                if decisions.get(q["id"]) or decisions.get(f["id"]):
                    print_question(f, decisions.get(f["id"]))
    print("")
    print("回答方式：`decide <目录> --round N --set \"R0Q1=b,R0Q2=c\"`；"
          "说“你定”即采用 ⭐推荐；自由题直接写文字。")
    return 0


# ---------------------------------------------------------------- decide

def cmd_decide(args):
    bank = load_bank()
    idx = bank_index(bank)
    root = os.path.abspath(args.dir)
    data = load_direction(root)

    pairs = []
    if args.json:
        raw = load_json(os.path.abspath(args.json))
        if not isinstance(raw, dict):
            die("--json 文件必须是 {\"R0Q1\": \"b\"} 形式的对象")
        pairs = list(raw.items())
    if args.set:
        # 只在“分隔符后面紧跟 键=” 时才切分，避免把自由作答里的中文逗号切断
        chunks = re.split(r"[,;；]\s*(?=[A-Za-z][A-Za-z0-9_]{2,10}=)", args.set)
        for chunk in chunks:
            chunk = chunk.strip()
            if not chunk:
                continue
            if "=" not in chunk:
                die(f"无法解析：{chunk}（要写成 R0Q1=b，多题用英文逗号或分号隔开）")
            qid, value = chunk.split("=", 1)
            pairs.append((qid.strip(), value.strip()))
    if not pairs:
        die("没有要记录的答案：用 --set 或 --json")

    notes = {}
    for item in (args.notes or []):
        if ":" in item:
            k, v = item.split(":", 1)
            notes[k.strip()] = v.strip()

    existing = {d["id"]: d for d in data.get("decisions", [])}
    changed = []
    for qid, value in pairs:
        key = qid.lower()
        if key == "pitch":
            code = value.upper()
            if code not in ("A", "B", "C"):
                print(f"[WARN] pitch 只能填 A/B/C，收到 {value}，跳过")
                continue
            data["chosen_pitch"] = code
            changed.append({"id": "pitch", "topic": "方向选定", "value": code,
                            "source": "user", "reason": notes.get(qid, "")})
            continue
        if key == "diff":
            items = [x.strip() for x in re.split(r"[;；,，/]+", value) if x.strip()]
            data["diff_three"] = items[:3]
            changed.append({"id": "diff", "topic": "差异化三件套",
                            "value": "、".join(items[:3]), "source": "user",
                            "reason": notes.get(qid, "")})
            continue
        if key == "title":
            data["title"] = value
            changed.append({"id": "title", "topic": "书名", "value": value,
                            "source": "user", "reason": notes.get(qid, "")})
            continue
        if key in ("leads", "lead", "角色名单"):
            items, bad = parse_leads(value)
            if bad:
                print("[WARN] 这几段没解析出「大名:称呼」：" + "、".join(bad))
            if items:
                data["leads"] = items
                data["name_rules"] = build_name_rules(items)
                changed.append({"id": "leads", "round": 1, "topic": "角色名单与称呼",
                                "value": " / ".join(f"{i['name']}（{i['alias']}，{i['rank']}{i['weight']}）"
                                                    for i in items),
                                "source": "user", "reason": notes.get(qid, "")})
            continue
        if key in ("meta", "form", "开书"):
            meta = data.setdefault("meta", {})
            for chunk in re.split(r"[;；]", value):
                if "=" in chunk:
                    k, v = chunk.split("=", 1)
                    if k.strip():
                        meta[k.strip()] = v.strip()
            changed.append({"id": "meta", "round": 5, "topic": "开书表单三字段",
                            "value": "；".join(f"{k}={v}" for k, v in (data.get("meta") or {}).items()),
                            "source": "user", "reason": notes.get(qid, "")})
            continue
        if key in ("volume", "volumes", "卷纲"):
            store = load_json(os.path.join(root, "volumes.json"), {}) or {}
            store.setdefault("schema", "novel-direction/volumes@1")
            store.setdefault("volumes", [])
            store.setdefault("hooks", [])
            for chunk in re.split(r"[;；]", value):
                if "=" not in chunk:
                    continue
                no, body = chunk.split("=", 1)
                parts = [p.strip() for p in re.split(r"[|｜]", body)] + [""] * 4
                entry = {"no": int(no.strip()), "goal": parts[0], "opponent": parts[1],
                         "payoff": parts[2], "turn": parts[3]}
                store["volumes"] = [v for v in store["volumes"] if v.get("no") != entry["no"]]
                store["volumes"].append(entry)
            store["volumes"].sort(key=lambda v: v.get("no") or 0)
            store["updated_at"] = now()
            dump_json(os.path.join(root, "volumes.json"), store)
            changed.append({"id": "volume", "round": 4, "topic": "分卷节拍",
                            "value": f"{len(store['volumes'])} 卷", "source": "user",
                            "reason": notes.get(qid, "")})
            continue
        if key in ("hooks", "前三章"):
            store = load_json(os.path.join(root, "volumes.json"), {}) or {}
            store.setdefault("volumes", [])
            store.setdefault("hooks", [])
            for chunk in re.split(r"[;；]", value):
                if "=" not in chunk:
                    continue
                no, body = chunk.split("=", 1)
                parts = [p.strip() for p in re.split(r"[|｜]", body)] + [""]
                entry = {"no": int(no.strip()), "hook": parts[0], "beat": parts[1]}
                store["hooks"] = [h for h in store["hooks"] if h.get("no") != entry["no"]]
                store["hooks"].append(entry)
            store["hooks"].sort(key=lambda h: h.get("no") or 0)
            store["updated_at"] = now()
            dump_json(os.path.join(root, "volumes.json"), store)
            changed.append({"id": "hooks", "round": 4, "topic": "前三章钩子",
                            "value": "；".join(f"{h['no']}={h['hook']}" for h in store["hooks"]),
                            "source": "user", "reason": notes.get(qid, "")})
            continue
        if key in ("purity", "味道距离"):
            data["purity"] = value
            pv, note = forge_ext_purity(value)
            changed.append({"id": "purity", "round": 0, "topic": "味道距离",
                            "value": f"{value}（style_forge 用 {pv}）", "source": "user",
                            "reason": notes.get(qid, "")})
            continue
        if qid not in idx and not is_followup(qid, bank):
            print(f"[WARN] 题库里没有 {qid}，跳过")
            continue
        rnd, q = idx[qid]
        source = "user"
        label = value
        option_id = None
        if value.lower() in ("你定", "ai", "默认", "default", "你看着办"):
            option_id = q.get("ai_default")
            label = resolve_label(q, option_id)
            source = "ai"
        else:
            for opt in (q.get("options") or []):
                if value == opt["id"]:
                    option_id = opt["id"]
                    label = opt["label"]
                    break
            else:
                if q.get("free") or not q.get("options"):
                    label = value
                else:
                    # 只认完全相同的选项文字；其余保留用户原话（多选组合/自定义）
                    for opt in (q.get("options") or []):
                        if value == opt["label"]:
                            option_id = opt["id"]
                            label = opt["label"]
                            break
                    else:
                        label = value

        card = {
            "id": qid,
            "round": rnd["round"],
            "topic": q.get("topic"),
            "question": q.get("ask"),
            "option_id": option_id,
            "value": label,
            "source": source,
            "reason": notes.get(qid, ""),
            "at": now(),
        }
        if qid in existing:
            card["reason"] = card["reason"] or existing[qid].get("reason", "")
        existing[qid] = card
        changed.append(card)

    data["decisions"] = sorted(existing.values(), key=lambda d: (d["round"], d["id"]))
    # 频道决定后面所有标签清单，定完就同步到项目身份上
    _ch = next((d.get("value", "") for d in data["decisions"] if d.get("id") == "R0Q6"), "")
    if "女频" in _ch:
        data["channel"] = "女频"
    elif "男频" in _ch:
        data["channel"] = "男频"
    done = []
    for rnd in bank["rounds"]:
        if all(q["id"] in existing for q in rnd["questions"]):
            done.append(rnd["round"])
    data["rounds_completed"] = done

    for card in changed:
        print(f"[OK] {card['id']} {card['topic']} = {card['value']}" + ("（推荐默认）" if card["source"] == "ai" else ""))

    save_direction(root, data)

    total, filled = 0, 0
    for rnd in bank["rounds"]:
        total += len(rnd["questions"])
        filled += sum(1 for q in rnd["questions"] if q["id"] in existing)
    print(f"     进度：{filled}/{total} 问，已完成轮次 {done}")
    return 0


def resolve_label(q, option_id):
    for opt in (q.get("options") or []):
        if opt["id"] == option_id:
            return opt["label"]
    return q.get("ai_default", "")


# ---------------------------------------------------------------- status

def cmd_status(args):
    bank = load_bank()
    root = os.path.abspath(args.dir)
    data = load_direction(root)
    paths = project_paths(root)
    done = {d["id"]: d for d in data.get("decisions", [])}

    print("")
    print(f"== 立项进度 · {data.get('title')} ==")
    print(f"对标：{data.get('source', {}).get('label') or '—'} ｜ 纯度：{data.get('purity')} ｜ "
          f"平台：{data.get('platform') or '—'} {data.get('channel') or ''} ｜ 更新：{now()}")
    print("")
    print("| 轮次 | 主题 | 完成 |")
    print("|---|---|---|")
    for rnd in bank["rounds"]:
        n = sum(1 for q in rnd["questions"] if q["id"] in done)
        flag = "✅" if n == len(rnd["questions"]) else ("🟡" if n else "⬜")
        print(f"| {rnd['round']} | {rnd['name']} | {flag} {n}/{len(rnd['questions'])} |")
    print("")
    checks = [
        ("intake", paths["intake_json"]),
        ("配方表", paths["recipe_json"]),
        ("三案提案", os.path.join(root, "pitch-A.md")),
        ("立项书", paths["blueprint_md"]),
        ("交接参数", paths["handoff"]),
    ]
    for name, path in checks:
        print(f"  {'✅' if os.path.isfile(path) else '⬜'} {name}：{path}")
    if data.get("chosen_pitch"):
        print(f"  ✅ 选定方向：{data['chosen_pitch']}")
    if data.get("open_questions"):
        print("  待定问题：")
        for q in data["open_questions"]:
            print(f"    - {q}")
    return 0


# ---------------------------------------------------------------- pitch

PITCH_SPECS = [
    {
        "code": "A",
        "name": "同题异构",
        "axis": "题材不变、世界全新",
        "desc": "仍在同类型赛道，换世界、换势力、换体系名；爽点节奏沿用对标。读者迁移成本最低，最稳。",
        "risk": "最容易被说“像原作”，必须靠三件套拉开。",
        "fit": "想尽快起量、有稳定读者来源。",
    },
    {
        "code": "B",
        "name": "结构移植",
        "axis": "题材换、骨架留",
        "desc": "把卷章结构、人设功能位、爽点节拍搬到另一类型（玄幻→都市异能 / 仙侠→废土）。反差最大。",
        "risk": "新读者要重新教育，前 10 章必须自己立规则。",
        "fit": "有明确想写的类型，愿意花成本做设定。",
    },
    {
        "code": "C",
        "name": "混血远亲",
        "axis": "借节奏 + 掺第二类型",
        "desc": "保留对标的爽点节奏与钩子密度，再掺一条副线类型（悬疑/商战/种田/情感），做差异钩子。",
        "risk": "两条线容易互相稀释，需要明确主副比例。",
        "fit": "想差异化又不想完全离开原作读者圈。",
    },
]


def dec_value(data, qid):
    for d in data.get("decisions", []):
        if d["id"] == qid:
            return d.get("value")
    return None


def cmd_pitch(args):
    root = os.path.abspath(args.dir)
    data = load_direction(root)
    genre = data.get("genre") or "（题材未定）"

    base = {
        "hero_from": dec_value(data, "R1Q1"),
        "hero_want": dec_value(data, "R1Q2"),
        "hero_flaw": dec_value(data, "R1Q3"),
        "gift": dec_value(data, "R1Q4"),
        "conflict": dec_value(data, "R3Q1"),
        "villain_anchor": dec_value(data, "R3Q3"),
        "hero_promise": dec_value(data, "R5Q2"),
    }

    for spec in PITCH_SPECS:
        path = os.path.join(root, f"pitch-{spec['code']}.md")
        body = []
        body.append(f"# 方向 {spec['code']} · {spec['name']}")
        body.append("")
        body.append(f"**一句话**：{base['conflict'] or '（核心冲突待定，第 3 轮 R3Q1）'}")
        body.append("")
        body.append(f"**轴线**：{spec['axis']}")
        body.append("")
        body.append(f"**怎么改**：{spec['desc']}")
        body.append("")
        body.append("## 主角")
        body.append("")
        body.append(f"- 出身处境：{base['hero_from'] or '（待定 R1Q1）'}")
        body.append(f"- 核心欲望：{base['hero_want'] or '（待定 R1Q2）'}")
        body.append(f"- 致命缺陷：{base['hero_flaw'] or '（待定 R1Q3）'}")
        body.append(f"- 金手指与代价：{base['gift'] or '（待定 R1Q4）'}")
        body.append("")
        body.append("## 世界")
        body.append("")
        body.append(f"- 题材落点：{genre}（本方案按「{spec['axis']}」调整）")
        body.append("- 规则与代价：见第 3 轮决策")
        body.append("")
        body.append("## 主线与对手")
        body.append("")
        body.append(f"- 反派动机锚：{base['villain_anchor'] or '（待定 R3Q3）'}")
        body.append("")
        body.append("## 差异化")
        body.append("")
        body.append(f"- 读者承诺：{base['hero_promise'] or '（待定 R5Q2）'}")
        body.append(f"- 本方案主打差异：{spec['axis']}")
        body.append("")
        body.append("## 风险")
        body.append("")
        body.append(f"- {spec['risk']}")
        body.append("")
        body.append("## 适合")
        body.append("")
        body.append(f"- {spec['fit']}")
        body.append("")
        body.append("> 这是骨架，不是成稿。选定后我把这一案扩成 300 字 pitching 稿，再进 blueprint。")
        body.append("")
        write_text(path, "\n".join(body))
        print(f"[OK] {path}")

    print("")
    print("三案差异只在一条轴上，方便对比：题材位置 / 结构来源 / 混合比例。")
    print("选定后：`decide <目录> --set \"pitch=A\"`（或直接告诉我选哪个）")
    return 0


# ---------------------------------------------------------------- blueprint

def mark(value, qid, note=""):
    if value:
        return str(value)
    tag = f"⚠️ 未定（{qid}{('·' + note) if note else ''}）"
    return tag


def blueprint_markdown(data, intake, recipe, root=""):
    d = lambda q: dec_value(data, q)
    title = data.get("title") or "未命名新书"
    genre = data.get("genre") or "（未定）"
    label = data.get("source", {}).get("label") or "（未标注对标）"
    c = (intake or {}).get("constraints") or {}
    m = (intake or {}).get("metrics") or {}

    lines = []
    lines.append(f"# 《{title}》立项书")
    lines.append("")
    lines.append(f"> 对标：{label} ｜ 题材：{genre} ｜ 纯度：{data.get('purity')} ｜ "
                 f"平台：{data.get('platform') or '番茄小说'}·{data.get('channel') or '男频'} ｜ 生成：{now()}")
    lines.append("")

    lines.append("## 1. 一句话定位")
    lines.append("")
    lines.append(f"- **主线**：{mark(d('R3Q1'), 'R3Q1')}")
    lines.append(f"- **读者承诺**：{mark(d('R5Q2'), 'R5Q2')}")
    lines.append(f"- **不可兼容点**：{mark(d('R3Q4'), 'R3Q4')}")
    lines.append("")
    _aux = data.get("aux") or []
    _anti = (data.get("anti") or "").strip()
    if _aux or _anti:
        lines.append("**参照清单（只进参照，不进骨架）**")
        lines.append("")
        for it in _aux:
            lines.append(f"- 参照《{it.get('title') or '—'}》：只取 {it.get('take') or '（未写维度）'}")
        if _anti:
            lines.append(f"- 反例《{_anti}》：这套路不许出现")
        lines.append("")

    lines.append("## 2. 主角")
    lines.append("")
    lines.append("| 项 | 内容 |")
    lines.append("|---|---|")
    lines.append(f"| 出身处境 | {mark(d('R1Q1'), 'R1Q1')} |")
    lines.append(f"| 核心欲望 | {mark(d('R1Q2'), 'R1Q2')} |")
    lines.append(f"| 致命缺陷 | {mark(d('R1Q3'), 'R1Q3')} |")
    lines.append(f"| 金手指与代价 | {mark(d('R1Q4'), 'R1Q4')} |")
    lines.append("")
    lines.append("> 缺陷与金手指代价必须写进角色卡 `ooc_guardrails`，写作时不许临时取消。")
    lines.append("")
    if data.get("leads"):
        lines.append("**角色名单与称呼规则**（写进 project.json 的 rules.name_rules，正文按这条查）")
        lines.append("")
        lines.append("| 大名 | 正文称呼 | 位次 | 篇幅权重 | 线 |")
        lines.append("|---|---|---|---:|---|")
        for l in data["leads"]:
            lines.append(f"| {l.get('name')} | {l.get('alias')} | {l.get('rank')} | {l.get('weight')} | {l.get('lines') or '—'} |")
        lines.append("")
        for r in (data.get("name_rules") or build_name_rules(data["leads"])):
            lines.append(f"- {r}")
        lines.append("")

    lines.append("## 3. 世界")
    lines.append("")
    lines.append("| 项 | 内容 |")
    lines.append("|---|---|")
    lines.append(f"| 力量体系 | {mark(d('R2Q1'), 'R2Q1')} |")
    lines.append(f"| 规则代价 | {mark(d('R2Q2'), 'R2Q2')} |")
    lines.append(f"| 势力格局 | {mark(d('R2Q3'), 'R2Q3')} |")
    lines.append(f"| 普通人怎么活 | {mark(d('R2Q4'), 'R2Q4')} |")
    lines.append("")

    lines.append("## 4. 主线与对手")
    lines.append("")
    lines.append("| 项 | 内容 |")
    lines.append("|---|---|")
    lines.append(f"| 反派梯度 | {mark(d('R3Q2'), 'R3Q2')} |")
    lines.append(f"| 动机主锚 | {mark(d('R3Q3'), 'R3Q3')} |")
    lines.append("")
    ladder = (intake or {}).get("enemy_ladder") or []
    if ladder:
        lines.append("对标敌方阶梯（改造时按自定梯度重排，不照抄层级名）：")
        lines.append("")
        lines.append("| 层级 | 章节区间 | 施压方式 |")
        lines.append("|---|---|---|")
        for step in ladder:
            lines.append(f"| {step.get('tier')} | {step.get('chapter_range')} | {str(step.get('pressure_style') or '')[:40]} |")
        lines.append("")

    lines.append("## 5. 爽点与节奏")
    lines.append("")
    lines.append("| 项 | 内容 |")
    lines.append("|---|---|")
    lines.append(f"| 爽点主类型 | {mark(d('R4Q1'), 'R4Q1')} |")
    lines.append(f"| 爽点间隔 | {mark(d('R4Q2'), 'R4Q2')} |")
    lines.append(f"| 章末钩子 | {mark(d('R4Q3'), 'R4Q3')} |")
    lines.append(f"| 卷结构 | {mark(d('R4Q4'), 'R4Q4')} |")
    lines.append("")
    lines.append("写作约束（从对标实测推导，交接时写入 project.json）：")
    lines.append("")
    lines.append("| 约束 | 目标值 | 来源 |")
    lines.append("|---|---|---|")
    lines.append(f"| 单章字数 | {fmt_num(m.get('chars_mean')) if m.get('chars_mean') else '—'} 字（区间 {fmt_num(m.get('chars_min'))}–{fmt_num(m.get('chars_max'))}） | 对标实测 |")
    lines.append(f"| 对白占比 | {pct(m.get('dialogue_ratio'))} | 对标实测 |")
    lines.append(f"| 句长均值 | {fmt_num(m.get('sentence_len_mean'), 1)} 字 | 对标实测 |")
    lines.append(f"| 比喻/千字 | ≤ {fmt_num(c.get('max_simile_per_1000'))} | 拆解约束 |")
    lines.append(f"| 情绪标签/千字 | ≤ {fmt_num(c.get('max_emotion_label_per_1000'))} | 拆解约束 |")
    lines.append("")

    lines.append("## 6. 分卷与节拍表")
    lines.append("")
    vol_map = {"三卷（起—转—合）": 3, "五卷": 5, "单卷多单元": 4}
    n_vol = vol_map.get(str(d("R4Q4") or ""), 5)
    vdata = load_json(os.path.join(root, "volumes.json"), {}) if root else {}
    vdata = vdata or {}
    filled_vols = {v.get("no"): v for v in (vdata.get("volumes") or [])}
    lines.append("| 卷 | 目标 | 主要对手 | 爽点结算 | 卷末转折 |")
    lines.append("|---|---|---|---|---|")
    for i in range(1, max(n_vol, max(filled_vols or [0])) + 1):
        v = filled_vols.get(i) or {}
        cells = [v.get(k) or "待共创" for k in ("goal", "opponent", "payoff", "turn")]
        lines.append(f"| 第{i}卷 | {' | '.join(cells)} |")
    lines.append("")
    if filled_vols:
        lines.append("> 卷表来自 volumes.json；改卷纲用 `volume --set \"1=目标|对手|爽点|转折;...\"`，重跑 blueprint 不会丢。")
    else:
        lines.append("> 分卷表留白是有意的：先做三章味道测试，再按实际声线补卷纲，避免大纲漂亮但文风不对。")
    lines.append("")

    lines.append("## 7. 前三章钩子")
    lines.append("")
    filled_hooks = {h.get("no"): h for h in (vdata.get("hooks") or [])}
    lines.append("| 章 | 钩子类型 | 要留给读者的问题 |")
    lines.append("|---|---|---|")
    for i in range(1, 4):
        h = filled_hooks.get(i) or {}
        lines.append(f"| 第{i}章 | {h.get('hook') or mark(d('R4Q3'), 'R4Q3')} | {h.get('beat') or '待共创'} |")
    lines.append("")
    if not filled_hooks:
        lines.append("> 填钩子用 `volume --hooks \"1=悬念|具体问题;2=...;3=...\"`，重跑 blueprint 不会丢。")
        lines.append("")

    lines.append("## 8. 差异化红线（三件套）")
    lines.append("")
    diff = data.get("diff_three") or []
    if diff:
        for item in diff:
            lines.append(f"- 🔴 {item}")
    else:
        lines.append("- 🔴 主角缺陷：必须与对标不同")
        lines.append("- 🔴 金手指代价：必须与对标不同")
        lines.append("- 🔴 反派动机：必须与对标不同")
    lines.append("")
    lines.append("这三条是评审“是不是换皮”的第一落点，改稿时不许绕过。")
    lines.append("")

    lines.append("## 9. 禁忌清单")
    lines.append("")
    banned_words = c.get("banned_words") or []
    banned_patterns = c.get("banned_patterns") or []
    lines.append("- 禁用词：" + ("、".join([str(x) for x in banned_words[:20]]) if banned_words else "（拆解项目未提供，交接后补）"))
    lines.append("- 禁用句式：" + ("、".join([str(x) for x in banned_patterns[:10]]) if banned_patterns else "（拆解项目未提供，交接后补）"))
    lines.append(f"- 不许复制对标原句：连续 12 字相同即红线（originality.py 扫描）")
    lines.append("")

    lines.append("## 10. 配方表状态")
    lines.append("")
    if recipe:
        rs = recipe.get("risk_summary", {})
        lines.append(f"- 条目数：{len(recipe.get('items', []))} ｜ 换皮风险 高 {rs.get('high', 0)} / 中 {rs.get('mid', 0)} / 低 {rs.get('low', 0)}")
        lines.append(f"- 门禁：**{recipe.get('gate', 'UNKNOWN')}**")
        pending = [i["id"] for i in recipe.get("items", []) if not i.get("my_version")]
        if pending:
            lines.append(f"- 待填替代方案：{', '.join(pending[:12])}")
    else:
        lines.append("- ⚠️ 还没建配方表：跑 `recipe_map.py init`")
    lines.append("")

    lines.append("## 11. 平台上架检查表")
    lines.append("")
    _tags = load_tags(root)
    _spec = load_tag_spec()
    if _spec:
        _probs, _warns = check_tags(_tags, _spec, data.get("channel"))
        lines.append("### 开书表单 · 标签回填（照抄到后台）")
        lines.append("")
        lines.append("| 项 | 内容 | 后台规则 |")
        lines.append("|---|---|---|")
        lines.append("| 主分类 | " + ("、".join(_tags["read"]["主分类"]) or "⚠️ 未填") + " | 必选 1 个，**签约后不可改** |")
        lines.append("| 主题 | " + ("、".join(_tags["read"]["主题"]) or "（空）") + " | ≤2 |")
        lines.append("| 角色 | " + ("、".join(_tags["read"]["角色"]) or "（空）") + " | ≤2 |")
        lines.append("| 情节（阅读） | " + ("、".join(_tags["read"]["情节"]) or "（空）") + " | ≤2 |")
        lines.append("| 情节（内容） | " + ("、".join(_tags["content"]["情节"]) or "（空）") + " | ≤4 |")
        lines.append("| 情感 | " + ("、".join(_tags["content"]["情感"]) or "（空）") + " | ≤2 |")
        lines.append("| 人设 | " + ("、".join(_tags["content"]["人设"]) or "（空）") + " | ≤4 |")
        lines.append("| 世界观 | " + ("、".join(_tags["content"]["世界观"]) or "（空）") + " | ≤1 |")
        lines.append("")
        lines.append(f"- 校验：**{'通过' if not _probs else '有问题'}**"
                     + (f"（{'; '.join(_probs)}）" if _probs else "")
                     + (f"；提示 {'; '.join(_warns)}" if _warns else ""))
        lines.append("- 生成可照抄的表单：`direction_forge.py tags <目录> --export`")
        lines.append("")
    prof_name, prof = load_platform(data.get("platform"))
    if prof:
        cc = prof.get("chapter_chars", {})
        lines.append(f"**{prof_name} · {data.get('channel') or prof.get('channel_default', '男频')}**"
                     f"（{prof.get('model', '')}）")
        lines.append("")
        lines.append("### 硬节点")
        lines.append("")
        lines.append("| 节点 | 要求 |")
        lines.append("|---|---|")
        ms = prof.get("milestones", {})
        if ms.get("sign_min_words"):
            lines.append(f"| 签约最低字数 | {ms['sign_min_words']} 字 |")
        if ms.get("evaluation_window"):
            lines.append(f"| 推荐评估窗口 | {ms['evaluation_window'][0]}–{ms['evaluation_window'][1]} 字 |")
        for req in (ms.get("evaluation_requirements") or []):
            lines.append(f"| 评估前置 | {req} |")
        if ms.get("verify_period_days"):
            lines.append(f"| 验证期 | {ms['verify_period_days']} 天小流量验证，看章节读完率与追读率 |")
        if ms.get("cold_start_words"):
            lines.append(f"| 冷启动 | 签约 + 满 {ms['cold_start_words']} 字 + 近 7 天稳定更新 + 安全审核 |")
        if ms.get("complete_rate_nodes"):
            lines.append(f"| 完读率节点 | {' / '.join(str(x) for x in ms['complete_rate_nodes'])} 字 |")
        lines.append("")
        lines.append("### 章节与节奏")
        lines.append("")
        lines.append(f"- 单章 {cc.get('min')}–{cc.get('max')} 字，目标 {cc.get('target')} 字；段落 ≤{prof.get('paragraph_max_chars')} 字")
        hp = prof.get("hook_policy", {})
        lines.append(f"- 每章末尾留钩子；每 {hp.get('peak_every_chapters')} 章一个高潮"
                     + (f"（{hp.get('rhythm')}）" if hp.get("rhythm") else ""))
        if hp.get("front_load_words"):
            lines.append(f"- 前 {hp['front_load_words']} 字是评估主考察段：{hp.get('front_load_note', '')}")
        lines.append(f"- 日更：{prof.get('daily_words', {}).get('normal')} 字（普通全勤）/ "
                     f"{prof.get('daily_words', {}).get('advanced')} 字（进阶全勤）")
        lines.append("")
        gold = prof.get("gold_three", {})
        if gold.get("must"):
            lines.append(f"### 黄金三章（{gold.get('chapters')} 章 / 约 {gold.get('words')} 字）")
            lines.append("")
            for i, item in enumerate(gold["must"], 1):
                lines.append(f"{i}. {item}")
            if gold.get("forbid"):
                lines.append("")
                lines.append("禁止：" + "；".join(gold["forbid"]))
            lines.append("")
        lines.append("### 书名与简介")
        lines.append("")
        for rule in (prof.get("title_rules") or []):
            lines.append(f"- 书名：{rule}")
        for rule in (prof.get("intro_rules") or []):
            lines.append(f"- 简介：{rule}")
        lines.append("")
        lines.append("### 审核红线")
        lines.append("")
        for rule in (prof.get("review_redlines") or []):
            lines.append(f"- ⛔ {rule}")
        lines.append("")
        lines.append("### 上架前自检")
        lines.append("")
        for item in (prof.get("checks") or []):
            lines.append(f"- [ ] {item}")
        lines.append("")
        lines.append("> 平台规则会变，以上数字截至 2026-12，落地前以作者后台当年公告为准；“书架比”等经验值为业内做法，非官方硬规则。")
    else:
        lines.append("- ⚠️ 未配置平台画像，跑 init 时确认 `--platform`")
    lines.append("")

    lines.append("## 12. 文风卡（自动学习自拆解项目）")
    lines.append("")
    learned = (load_json(os.path.join(root, "style-learn.json"), {}) if root else {}) or {}
    if learned:
        lb = learned.get("load_bearing") or {}
        lines.append(f"- 来源：`{learned.get('source_dir')}` ｜ 指纹 `{learned.get('digest')}` ｜ 学于 {learned.get('generated_at')}")
        lines.append(f"- 七参数 {len(learned.get('spec_params') or [])} 条 ｜ 人情味手法 {len(learned.get('texture_techniques') or [])} 条 ｜ 红线 {len(learned.get('redlines') or [])} 条")
        lines.append(f"- 撑分三项：长句占比 {lb.get('long_sentence_ratio')} ｜ 问号密度 {lb.get('question_density')} ｜ 拟声词密度 {lb.get('onomatopoeia_density') or '（缺）'}")
        for w in (learned.get("warnings") or []):
            lines.append(f"- ⚠️ {w}")
        lines.append("- 全文见同目录 `文风卡.md`（交接时一并写入写作项目根目录）")
    else:
        lines.append("- ⚠️ 还没学：跑 `style-learn <目录>` 从拆解项目的 style/ 与 deep-dive/ 自动生成")
    lines.append("")

    lines.append("## 13. 跨书成长规则")
    lines.append("")
    ev_rules, ev_ver, ev_cand = (forge_ext.rules_digest() if forge_ext else ([], 0, 0))
    if ev_rules:
        lines.append(f"- 知识库版本 v{ev_ver} ｜ 已成规则 {len(ev_rules)} 条 ｜ 候选 {ev_cand} 条")
        for r in ev_rules:
            lines.append(f"- ✅ {r}")
    else:
        lines.append(f"- 知识库 v{ev_ver}：暂无 ≥3 本书复现的通用规则（候选 {ev_cand} 条在攒证据）")
        lines.append("- 记账：`evolve --record <立项目录> --drills <双盲记录.json>`；汇总：`evolve`")
    lines.append("")

    lines.append("## 14. 下一步")
    lines.append("")
    lines.append("1. 补配方表 `recipe-map.md` 的“我的替代”列，跑 `recipe_map.py check` 到 PASS")
    lines.append("2. `handoff` 生成交接参数")
    lines.append("3. `style_forge.py init` 建写作项目，把参数注入 `project.json`")
    lines.append("4. 先写前三章味道测试 → 过门禁 → 再补卷纲")
    lines.append("")
    return "\n".join(lines)


def blueprint_html(data, intake, recipe, root=""):
    d = lambda q: dec_value(data, q)
    vdata = (load_json(os.path.join(root, "volumes.json"), {}) if root else {}) or {}
    vol_rows = {v.get("no"): v for v in (vdata.get("volumes") or [])}
    hook_rows = {h.get("no"): h for h in (vdata.get("hooks") or [])}
    title = data.get("title") or "未命名新书"
    genre = data.get("genre") or "—"
    label = data.get("source", {}).get("label") or "—"
    m = (intake or {}).get("metrics") or {}
    c = (intake or {}).get("constraints") or {}
    diff = data.get("diff_three") or ["主角缺陷", "金手指代价", "反派动机"]

    def cell(qid):
        v = d(qid)
        return (f"<b>{v}</b>" if v else f'<span class="warn">⚠️ 未定 · {qid}</span>')

    def card(title_, rows):
        body = "".join(f'<div class="row"><span class="k">{k}</span><span class="v">{v}</span></div>' for k, v in rows)
        return f'<section class="card"><h3>{title_}</h3>{body}</section>'

    lines = []
    lines.append("<!DOCTYPE html>")
    lines.append('<html lang="zh-CN"><head><meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append(f"<title>《{title}》立项书</title>")
    lines.append("<style>")
    lines.append("""
:root{--ink:#1b1a18;--paper:#faf7f0;--line:#e2dbcc;--accent:#a63c2a;--accent2:#2f5d50;--muted:#7a7267}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font-family:"Noto Serif SC","Source Han Serif SC","Songti SC",serif;line-height:1.75}
header{padding:42px 24px 24px;border-bottom:3px double var(--line);background:linear-gradient(180deg,#fffdf8,#f6f1e6)}
header .tag{display:inline-block;font-size:12px;letter-spacing:.2em;color:var(--accent);border:1px solid var(--accent);padding:2px 10px;border-radius:2px;margin-bottom:14px}
header h1{margin:0 0 8px;font-size:34px;letter-spacing:.04em}
header .meta{color:var(--muted);font-size:13px}
main{max-width:1040px;margin:0 auto;padding:28px 20px 80px}
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 26px}
.toc a{font-size:13px;color:var(--accent2);text-decoration:none;border:1px solid var(--line);background:#fff;padding:5px 11px;border-radius:14px}
.toc a:hover{background:var(--accent2);color:#fff;border-color:var(--accent2)}
section.card{background:#fff;border:1px solid var(--line);border-radius:8px;padding:18px 20px;margin:0 0 18px;box-shadow:0 1px 0 rgba(0,0,0,.02)}
section.card h3{margin:0 0 12px;font-size:17px;color:var(--accent2);border-left:4px solid var(--accent2);padding-left:10px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
.row{display:flex;gap:12px;padding:7px 0;border-bottom:1px dashed var(--line);font-size:14.5px}
.row:last-child{border-bottom:0}
.k{flex:0 0 96px;color:var(--muted);font-size:13px}
.v{flex:1}
.warn{color:var(--accent);background:#fdf1ee;border:1px solid #f0c8bf;border-radius:3px;padding:1px 6px;font-size:12.5px}
.metrics{display:flex;flex-wrap:wrap;gap:10px}
.metric{flex:1 1 130px;background:#f7f3e9;border:1px solid var(--line);border-radius:6px;padding:10px 12px}
.metric .n{font-size:20px;font-weight:700;color:var(--accent)}
.metric .l{font-size:12px;color:var(--muted)}
table{width:100%;border-collapse:collapse;font-size:13.5px;margin-top:8px}
th,td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12.5px;background:#f9f5ec}
.redline{background:#fdf1ee;border:1px solid #e8b9ae;border-left:4px solid var(--accent);border-radius:6px;padding:14px 16px}
.redline li{margin:4px 0}
.chip{display:inline-block;font-size:12px;padding:1px 8px;border-radius:10px;margin-right:6px}
.chip.h{background:#fbe3dd;color:var(--accent);border:1px solid #eec6bb}
.chip.m{background:#fbf0da;color:#8a6412;border:1px solid #ecd9ae}
.chip.l{background:#e7f1ec;color:var(--accent2);border:1px solid #c2ded2}
footer{margin-top:30px;padding-top:14px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
@media print{.toc{display:none}body{background:#fff}section.card{box-shadow:none;break-inside:avoid}}
@media(max-width:600px){header h1{font-size:26px}.k{flex-basis:80px}}
""")
    lines.append("</style></head><body>")
    lines.append(f'<header><div class="tag">立项书 · NOVEL DIRECTION</div><h1>《{title}》</h1>')
    lines.append(f'<div class="meta">对标 {label} ｜ 题材 {genre} ｜ 纯度 {data.get("purity")} ｜ '
                 f'平台 {data.get("platform") or "番茄小说"}·{data.get("channel") or "男频"} ｜ 生成 {now()}</div></header>')
    lines.append("<main>")
    lines.append('<nav class="toc">'
                 '<a href="#pos">定位</a><a href="#hero">主角</a><a href="#world">世界</a>'
                 '<a href="#plot">主线</a><a href="#pace">节奏</a><a href="#vol">分卷</a>'
                 '<a href="#diff">差异化</a><a href="#ban">禁忌</a>'
                 '<a href="#stylecard">文风卡</a><a href="#evolve">成长</a>'
                 '<a href="#plat">上架</a><a href="#next">下一步</a></nav>')

    lines.append('<section class="card" id="pos"><h3>🎯 一句话定位</h3>')
    lines.append(f'<div class="row"><span class="k">主线</span><span class="v">{cell("R3Q1")}</span></div>')
    lines.append(f'<div class="row"><span class="k">读者承诺</span><span class="v">{cell("R5Q2")}</span></div>')
    lines.append(f'<div class="row"><span class="k">不可兼容点</span><span class="v">{cell("R3Q4")}</span></div>')
    _aux_h = data.get("aux") or []
    _anti_h = (data.get("anti") or "").strip()
    if _aux_h or _anti_h:
        _txt = "；".join([f"《{i.get('title')}》取{i.get('take') or '—'}" for i in _aux_h])
        if _anti_h:
            _txt = (_txt + " ／ " if _txt else "") + f"反例《{_anti_h}》"
        _txt = _txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        lines.append(f'<div class="row"><span class="k">参照</span><span class="v">{_txt}</span></div>')
    lines.append("</section>")

    lines.append('<div class="grid">')
    lines.append(card("🧍 主角", [
        ("出身", cell("R1Q1")), ("欲望", cell("R1Q2")),
        ("缺陷", cell("R1Q3")), ("金手指", cell("R1Q4")),
    ]))
    lines.append(card("🌍 世界", [
        ("体系", cell("R2Q1")), ("代价", cell("R2Q2")),
        ("格局", cell("R2Q3")), ("普通人", cell("R2Q4")),
    ]))
    lines.append("</div>")

    ladder = (intake or {}).get("enemy_ladder") or []
    lines.append('<section class="card" id="plot"><h3>⚔️ 主线与对手</h3>')
    lines.append(f'<div class="row"><span class="k">反派梯度</span><span class="v">{cell("R3Q2")}</span></div>')
    lines.append(f'<div class="row"><span class="k">动机主锚</span><span class="v">{cell("R3Q3")}</span></div>')
    if ladder:
        lines.append("<table><thead><tr><th>对标层级</th><th>章节区间</th><th>施压方式</th></tr></thead><tbody>")
        for step in ladder:
            lines.append(f"<tr><td>{step.get('tier')}</td><td>{step.get('chapter_range')}</td>"
                         f"<td>{str(step.get('pressure_style') or '')[:50]}</td></tr>")
        lines.append("</tbody></table>")
        lines.append('<p style="font-size:12.5px;color:var(--muted);margin:8px 0 0">层级只作参考，改造时重排，不照抄层级名。</p>')
    lines.append("</section>")

    lines.append('<section class="card" id="pace"><h3>🔥 爽点与节奏</h3>')
    lines.append(f'<div class="row"><span class="k">爽点主类型</span><span class="v">{cell("R4Q1")}</span></div>')
    lines.append(f'<div class="row"><span class="k">爽点间隔</span><span class="v">{cell("R4Q2")}</span></div>')
    lines.append(f'<div class="row"><span class="k">章末钩子</span><span class="v">{cell("R4Q3")}</span></div>')
    lines.append(f'<div class="row"><span class="k">卷结构</span><span class="v">{cell("R4Q4")}</span></div>')
    lines.append('<div class="metrics" style="margin-top:12px">')
    metric_rows = [
        ("单章均字", fmt_num(m.get("chars_mean")) if m.get("chars_mean") else "—"),
        ("对白占比", pct(m.get("dialogue_ratio"))),
        ("句长均值", fmt_num(m.get("sentence_len_mean"), 1)),
        ("比喻/千字", f"≤{fmt_num(c.get('max_simile_per_1000'))}"),
        ("情绪标签/千字", f"≤{fmt_num(c.get('max_emotion_label_per_1000'))}"),
    ]
    for label_, value_ in metric_rows:
        lines.append(f'<div class="metric"><div class="n">{value_}</div><div class="l">{label_}</div></div>')
    lines.append("</div></section>")

    vol_map = {"三卷（起—转—合）": 3, "五卷": 5, "单卷多单元": 4}
    n_vol = max(vol_map.get(str(d("R4Q4") or ""), 5), max(vol_rows or [0]))
    lines.append('<section class="card" id="vol"><h3>📚 分卷与节拍表</h3>')
    lines.append("<table><thead><tr><th>卷</th><th>目标</th><th>主要对手</th><th>爽点结算</th><th>卷末转折</th></tr></thead><tbody>")
    for i in range(1, n_vol + 1):
        v = vol_rows.get(i) or {}
        cells = [v.get(k) or "待共创" for k in ("goal", "opponent", "payoff", "turn")]
        lines.append(f"<tr><td>第{i}卷</td>" + "".join(f"<td>{x}</td>" for x in cells) + "</tr>")
    lines.append("</tbody></table>")
    if vol_rows:
        lines.append('<p style="font-size:12.5px;color:var(--muted);margin:8px 0 0">改卷纲用 <code>volume --set</code>，重跑 blueprint 不会丢。</p>')
    else:
        lines.append('<p style="font-size:12.5px;color:var(--muted);margin:8px 0 0">留白是有意的：先过三章味道测试，再按实际声线补卷纲。</p>')
    lines.append("</section>")

    lines.append('<section class="card" id="diff"><h3>🚧 差异化红线</h3><div class="redline"><ul>')
    for item in diff:
        lines.append(f"<li>🔴 {item}</li>")
    lines.append("</ul><p style=\"font-size:12.5px;color:var(--muted);margin:6px 0 0\">"
                 "这三处是读者判断“换皮”的第一落点，改稿不许绕过。</p></div></section>")

    banned_words = c.get("banned_words") or []
    banned_patterns = c.get("banned_patterns") or []
    lines.append('<section class="card" id="ban"><h3>⛔ 禁忌清单</h3>')
    lines.append(f'<div class="row"><span class="k">禁用词</span><span class="v">'
                 f'{"、".join([str(x) for x in banned_words[:24]]) or "（未提供）"}</span></div>')
    lines.append(f'<div class="row"><span class="k">禁用句式</span><span class="v">'
                 f'{"、".join([str(x) for x in banned_patterns[:12]]) or "（未提供）"}</span></div>')
    lines.append('<div class="row"><span class="k">原创红线</span><span class="v">连续 12 字与对标相同即红线</span></div>')
    lines.append("</section>")

    learned = (load_json(os.path.join(root, "style-learn.json"), {}) if root else {}) or {}
    if learned:
        lb = learned.get("load_bearing") or {}
        lines.append('<section class="card" id="stylecard"><h3>🖋️ 文风卡（自动学习）</h3>')
        lines.append(f'<div class="row"><span class="k">来源</span><span class="v">{learned.get("source_label")}'
                     f'（指纹 {learned.get("digest")}）</span></div>')
        lines.append('<div class="metrics" style="margin:10px 0">')
        for label_, value_ in (("长句占比", fmt_num(lb.get("long_sentence_ratio"), 2)),
                               ("问号密度", lb.get("question_density")),
                               ("段均字", fmt_num(learned.get("paragraph_len_mean"), 1)),
                               ("句长均值", fmt_num(learned.get("sentence_len_mean"), 1)),
                               ("对白占比", fmt_num(learned.get("dialogue_ratio"), 2))):
            lines.append(f'<div class="metric"><div class="n">{value_ if value_ is not None else "—"}</div>'
                         f'<div class="l">{label_}</div></div>')
        lines.append("</div>")
        for r in (learned.get("calibration") or [])[:2]:
            lines.append(f'<div class="row"><span class="k">写前校准</span><span class="v">{r}</span></div>')
        for t in (learned.get("texture_techniques") or [])[:4]:
            lines.append(f'<div class="row"><span class="k">{t.get("name")}</span><span class="v">{t.get("desc")}</span></div>')
        for w in (learned.get("warnings") or []):
            lines.append(f'<div class="row"><span class="k">⚠️ 缺口</span><span class="v">{w}</span></div>')
        lines.append('<div class="row"><span class="k">全文</span><span class="v">文风卡.md（交接时拷进写作项目）</span></div>')
        lines.append("</section>")

    ev_rules, ev_ver, ev_cand = (forge_ext.rules_digest() if forge_ext else ([], 0, 0))
    lines.append('<section class="card" id="evolve"><h3>🌱 跨书成长规则</h3>')
    lines.append(f'<div class="row"><span class="k">知识库版本</span><span class="v">v{ev_ver}（候选 {ev_cand} 条）</span></div>')
    if ev_rules:
        for r in ev_rules:
            lines.append(f'<div class="row"><span class="k">✅ 生效</span><span class="v">{r}</span></div>')
    else:
        lines.append('<div class="row"><span class="k">状态</span><span class="v">'
                     '还没有 ≥3 本书复现的规则，还在攒证据（不足 3 本不晋升）</span></div>')
    lines.append("</section>")

    if recipe:
        rs = recipe.get("risk_summary", {})
        lines.append('<section class="card"><h3>🧪 配方表状态</h3>')
        lines.append(f'<div class="row"><span class="k">条目</span><span class="v">{len(recipe.get("items", []))} 条</span></div>')
        lines.append('<div class="row"><span class="k">换皮风险</span><span class="v">'
                     f'<span class="chip h">高 {rs.get("high", 0)}</span>'
                     f'<span class="chip m">中 {rs.get("mid", 0)}</span>'
                     f'<span class="chip l">低 {rs.get("low", 0)}</span></span></div>')
        lines.append(f'<div class="row"><span class="k">门禁</span><span class="v"><b>{recipe.get("gate", "UNKNOWN")}</b></span></div>')
        lines.append("</section>")

    prof_name, prof = load_platform(data.get("platform"))
    if prof:
        cc = prof.get("chapter_chars", {})
        ms = prof.get("milestones", {})
        gold = prof.get("gold_three", {})
        hp = prof.get("hook_policy", {})
        lines.append('<section class="card" id="plat"><h3>📈 平台上架检查表</h3>')
        lines.append(f'<div class="row"><span class="k">平台</span><span class="v"><b>{prof_name} · '
                     f'{data.get("channel") or prof.get("channel_default")}</b> — {prof.get("model", "")}</span></div>')
        lines.append(f'<div class="row"><span class="k">章节规格</span><span class="v">{cc.get("min")}–{cc.get("max")} 字'
                     f'（目标 {cc.get("target")}），段落 ≤{prof.get("paragraph_max_chars")} 字，'
                     f'日更 {prof.get("daily_words", {}).get("normal")}/{prof.get("daily_words", {}).get("advanced")} 字</span></div>')
        lines.append(f'<div class="row"><span class="k">节奏</span><span class="v">每章留钩子；每 '
                     f'{hp.get("peak_every_chapters")} 章一个高潮'
                     f'{("（" + hp.get("rhythm") + "）") if hp.get("rhythm") else ""}</span></div>')
        rows = []
        if ms.get("sign_min_words"):
            rows.append(("签约", f"{ms['sign_min_words']} 字可申请"))
        if ms.get("evaluation_window"):
            rows.append(("推荐评估", f"{ms['evaluation_window'][0]}–{ms['evaluation_window'][1]} 字窗口；需封面 + 达 8 万字 + 发起前连续 3 天日更 4000 字"))
        if ms.get("verify_period_days"):
            rows.append(("验证期", f"{ms['verify_period_days']} 天小流量，看章节读完率与追读率"))
        if ms.get("cold_start_words"):
            rows.append(("冷启动", f"签约 + 满 {ms['cold_start_words']} 字 + 近 7 天稳定更新 + 安全审核"))
        if ms.get("complete_rate_nodes"):
            rows.append(("完读率节点", " / ".join(f"{x} 字" for x in ms["complete_rate_nodes"])))
        if rows:
            lines.append("<table><thead><tr><th>节点</th><th>要求</th></tr></thead><tbody>")
            for k, v in rows:
                lines.append(f"<tr><td>{k}</td><td>{v}</td></tr>")
            lines.append("</tbody></table>")
        if gold.get("must"):
            lines.append(f'<p style="margin:14px 0 6px;font-weight:700;font-size:14px">黄金三章（约 {gold.get("words")} 字）</p><ul style="margin:0;padding-left:20px;font-size:13.5px">')
            for item in gold["must"]:
                lines.append(f"<li>{item}</li>")
            lines.append("</ul>")
            if gold.get("forbid"):
                lines.append(f'<p style="font-size:12.5px;color:var(--accent);margin:8px 0 0">禁止：{"；".join(gold["forbid"])}</p>')
        red = prof.get("review_redlines") or []
        if red:
            lines.append('<p style="margin:14px 0 6px;font-weight:700;font-size:14px">审核红线</p><ul style="margin:0;padding-left:20px;font-size:13px;color:#7a2b1d">')
            for item in red:
                lines.append(f"<li>⛔ {item}</li>")
            lines.append("</ul>")
        checks = prof.get("checks") or []
        if checks:
            lines.append('<p style="margin:14px 0 6px;font-weight:700;font-size:14px">上架前自检</p><ul style="margin:0;padding-left:20px;font-size:13px">')
            for item in checks:
                lines.append(f"<li>☐ {item}</li>")
            lines.append("</ul>")
        lines.append('<p style="font-size:12px;color:var(--muted);margin:10px 0 0">规则截至 2026-12，'
                     '落地前以作者后台当年公告为准；书架比等为业内经验值。</p>')
        lines.append("</section>")

    lines.append('<section class="card" id="next"><h3>➡️ 下一步</h3><ol style="margin:0;padding-left:20px;font-size:14px">')
    for step in ["补配方表“我的替代”列，跑到 PASS",
                 "handoff 生成交接参数",
                 "style_forge.py init 建写作项目并注入参数",
                 "写前三章味道测试 → 过门禁 → 补卷纲"]:
        lines.append(f"<li>{step}</li>")
    lines.append("</ol></section>")

    lines.append('<footer>立项书由 novel-direction-forge 生成 · 所有“未定”标记都必须先闭环，再进写作。</footer>')
    lines.append("</main></body></html>")
    return "\n".join(lines)


def cmd_blueprint(args):
    root = os.path.abspath(args.dir)
    data = load_direction(root)
    paths = project_paths(root)
    intake = load_json(paths["intake_json"], {}) or {}
    recipe = load_json(paths["recipe_json"], {}) or {}
    md = blueprint_markdown(data, intake, recipe, root)
    write_text(paths["blueprint_md"], md)
    write_text(paths["blueprint_html"], blueprint_html(data, intake, recipe, root))
    print(f"[OK] {paths['blueprint_md']}")
    print(f"[OK] {paths['blueprint_html']}")
    missing = [q for q in ("R0Q1", "R1Q1", "R2Q1", "R3Q1", "R4Q1", "R5Q2") if not dec_value(data, q)]
    if missing:
        print(f"     仍有未定项：{', '.join(missing)}（立项书里标了 ⚠️）")
    return 0


# ---------------------------------------------------------------- handoff

def cmd_handoff(args):
    root = os.path.abspath(args.dir)
    data = load_direction(root)
    paths = project_paths(root)
    intake = load_json(paths["intake_json"], {}) or {}
    m = intake.get("metrics") or {}
    c = intake.get("constraints") or {}

    target = os.path.abspath(args.target) if args.target else ""
    chars_mean = m.get("chars_mean") or 2400
    d = lambda q: dec_value(data, q)

    # 平台画像：对标实测先夹到平台区间内，否则自由站的 3000 字章长会直接拖死追读
    prof_name, prof = load_platform(data.get("platform"))
    pcc = prof.get("chapter_chars") or {}
    lo = pcc.get("min") or chars_mean * 0.75
    hi = pcc.get("max") or chars_mean * 1.35
    chapter_target = int(round(min(max(chars_mean, lo), hi)))
    chapter_min = int(round(max(max(m.get("chars_min") or chars_mean * 0.75, chars_mean * 0.75), lo)))
    chapter_max = int(round(min(min(m.get("chars_max") or chars_mean * 1.35, chars_mean * 1.35), hi)))
    clamp_note = ""
    if abs(chapter_target - chars_mean) > 1:
        clamp_note = (f"对标均字 {fmt_num(chars_mean)} 不在 {prof_name} 区间 "
                      f"{lo}–{hi} 内，已收到 {chapter_target}")

    hook_value = str(d("R4Q3") or "悬念")
    hooks = [h for h in re.split(r"[+/、,，\s]+", hook_value) if h]

    purity_label = data.get("purity") or "换味保骨"
    purity_cli, purity_note = forge_ext_purity(purity_label)

    role_seeds = []
    for l in (data.get("leads") or []):
        role_seeds.append({
            "role": "主角" if l.get("rank") in ("主", "主角") else "副主角",
            "name": l.get("name"), "alias": l.get("alias"), "rank": l.get("rank"),
            "weight": l.get("weight"), "lines": l.get("lines", ""),
        })
    role_seeds += [
        {"role": "主角原型", "from": d("R1Q1"), "want": d("R1Q2"),
         "flaw": d("R1Q3"), "gift": d("R1Q4")},
        {"role": "反派", "anchor": d("R3Q3")},
    ]

    style_card = forge_ext.style_digest_for_handoff(root) if forge_ext else {}
    evolve_rules, evolve_version, evolve_candidates = (
        forge_ext.rules_digest() if forge_ext else ([], 0, 0))

    handoff = {
        "schema": "novel-handoff/v1",
        "generated_at": now(),
        "direction_dir": root,
        "target_project": target,
        "title": data.get("title"),
        "genre": data.get("genre"),
        "style_forge_init": {
            "title": data.get("title"),
            "genre": data.get("genre"),
            "purity": purity_cli,
            "purity_label": purity_label,
            "purity_note": purity_note,
            "platform": prof_name,
            "channel": data.get("channel"),
        },
        "platform": {
            "name": prof_name,
            "channel": data.get("channel") or prof.get("channel_default"),
            "model": prof.get("model"),
            "chapter_chars": pcc,
            "daily_words": prof.get("daily_words"),
            "milestones": prof.get("milestones"),
            "hook_policy": prof.get("hook_policy"),
            "gold_three": prof.get("gold_three"),
            "metrics": prof.get("metrics"),
            "review_redlines": prof.get("review_redlines"),
            "rules_note": "平台规则会变，截至 2026-12，落地前以作者后台当年公告为准",
        },
        "style_card": style_card,
        "evolve": {
            "rules_version": evolve_version,
            "promoted_count": len(evolve_rules),
            "candidate_count": evolve_candidates,
            "rules": evolve_rules,
            "knowledge_dir": (forge_ext.KNOW_DIR if forge_ext else ""),
        },
        "constraints": {
            "chapter_chars": {
                "target": chapter_target,
                # 对标极值章与平台区间取交集
                "min": chapter_min,
                "max": chapter_max,
                "platform": pcc.get("target"),
                "note": clamp_note,
            },
            "dialogue_ratio": max([x for x in (c.get("dialogue_ratio_target"),
                                               m.get("dialogue_ratio"),
                                               prof.get("dialogue_ratio_target")) if x] or [0.25]),
            "sentence_len_target": c.get("sentence_length_target") or m.get("sentence_len_mean"),
            "short_sentence_ratio": m.get("short_sentence_ratio"),
            "max_simile_per_1000": c.get("max_simile_per_1000"),
            "max_emotion_label_per_1000": c.get("max_emotion_label_per_1000"),
            "banned_words": c.get("banned_words") or [],
            "banned_patterns": c.get("banned_patterns") or [],
            "hook_types": hooks,
            "payoff_interval": d("R4Q2"),
            "volume_count_hint": d("R4Q4"),
        },
        "role_seeds": role_seeds,
        "leads": data.get("leads") or [],
        "name_rules": data.get("name_rules") or build_name_rules(data.get("leads") or []),
        "volume_seeds": {"structure": d("R4Q4"), "note": "先写三章味道测试，再补卷纲",
                         "volumes": (load_json(os.path.join(root, "volumes.json"), {}) or {}).get("volumes") or [],
                         "hooks": (load_json(os.path.join(root, "volumes.json"), {}) or {}).get("hooks") or []},
        "diff_three": data.get("diff_three") or ["主角缺陷", "金手指代价", "反派动机"],
        "reader_promise": d("R5Q2"),
        "source_banned_sentences": "originality.py 阈值 12 字",
        "next_commands": [],
        "checks": [
            "gate_audit.py（七道门禁 + 六项一致性）",
            "originality.py（对标准确到 12 字重合）",
        ],
    }

    if data.get("chosen_pitch"):
        handoff["chosen_pitch"] = data["chosen_pitch"]

    style_forge = args.style_forge or os.path.join(
        os.path.dirname(SKILL_DIR), "novel-style-forge", "scripts", "style_forge.py")
    if target:
        handoff["next_commands"].append(
            f'python -X utf8 "{style_forge}" init "{target}" --title "{data.get("title")}" '
            f'--genre "{data.get("genre")}" --purity "{purity_cli}"')
    handoff["next_commands"].append(
        'python -X utf8 "<novel-style-forge>/scripts/style_forge.py" new-chapter <项目> --number 1 --title "<章名>"')

    dump_json(paths["handoff"], handoff)
    data["log"].append({"at": now(), "event": "handoff", "target": target})
    save_direction(root, data)

    if args.apply:
        pj = os.path.join(target, "project.json") if target else ""
        if not pj or not os.path.isfile(pj):
            print(f"[WARN] --apply 需要已存在的写作项目：{pj or '（未给 --target）'}")
        else:
            proj = load_json(pj, {}) or {}
            rules = proj.setdefault("rules", {})
            c = handoff["constraints"]
            rules["sentence_length_target"] = c["sentence_len_target"]
            rules["dialogue_ratio_target"] = c["dialogue_ratio"]
            rules["max_simile_per_1000"] = c["max_simile_per_1000"]
            rules["max_emotion_label_per_1000"] = c["max_emotion_label_per_1000"]
            rules["banned_words"] = sorted(set((rules.get("banned_words") or []) + c["banned_words"]))
            rules["banned_patterns"] = sorted(set((rules.get("banned_patterns") or []) + c["banned_patterns"]))
            rules.setdefault("chapter_chars", c["chapter_chars"])
            rules.setdefault("hook_types", c["hook_types"])
            if handoff.get("name_rules"):
                rules["name_rules"] = handoff["name_rules"]
            if handoff.get("style_card"):
                rules["style_card"] = handoff["style_card"]
            if handoff.get("evolve", {}).get("rules"):
                rules["evolve_rules"] = {
                    "version": handoff["evolve"]["rules_version"],
                    "items": handoff["evolve"]["rules"],
                }
            proj["imitation_purity"] = proj.get("imitation_purity") or data.get("purity")
            proj["direction_source"] = paths["handoff"]
            if handoff.get("leads"):
                proj["leads"] = handoff["leads"]
            dump_json(pj, proj)
            # 文风卡落到写作项目，改稿时逐条对照；不覆盖拆解项目自己的 DNA
            card_src = os.path.join(root, "文风卡.md")
            if os.path.isfile(card_src):
                shutil.copyfile(card_src, os.path.join(target, "文风卡.md"))
            print(f"[OK] 已把约束写入 {pj}（rules.sentence_length_target / dialogue_ratio_target / banned_* / name_rules / style_card）")

    print(f"[OK] {paths['handoff']}")
    print(f"     平台 {prof_name}·{data.get('channel') or prof.get('channel_default')} ｜ "
          f"单章 {handoff['constraints']['chapter_chars']['min']}–{handoff['constraints']['chapter_chars']['max']} 字"
          f"（目标 {handoff['constraints']['chapter_chars']['target']}）")
    if clamp_note:
        print(f"     注意：{clamp_note}")
    print(f"     对白比 {fmt_num(handoff['constraints']['dialogue_ratio'], 2)} ｜ "
          f"钩子 {','.join(hooks) or '—'} ｜ 每 {prof.get('hook_policy', {}).get('peak_every_chapters')} 章一个高潮")
    if target:
        print("     下一步执行：")
        print("       " + handoff["next_commands"][0])
    else:
        print("     未指定 --target，交接命令留了占位符")
    return 0


# ---------------------------------------------------------------- check

# ---------------------------------------------------------------- tags（番茄开书表单回填）

TAG_KEYS = {
    "主分类": ("read", "主分类"),
    "主题": ("read", "主题"),
    "角色": ("read", "角色"),
    "阅读情节": ("read", "情节"),
    "内容情节": ("content", "情节"),
    "情感": ("content", "情感"),
    "人设": ("content", "人设"),
    "世界观": ("content", "世界观"),
}

# 主角/女主人数靠标签表达：角色标几个人，情感就不能标成另一种模式
TAG_CONFLICTS = {
    "多女主": ["1v1", "双洁", "单女主", "无CP", "无女主"],
    "单女主": ["多CP", "无CP", "无女主"],
    "无女主": ["1v1", "双洁", "单女主", "多CP", "追妻", "宠妻", "追夫", "宠夫", "先婚后爱", "替身", "白月光"],
    "无CP": ["1v1", "多CP", "追妻", "宠妻", "追夫", "宠夫", "先婚后爱"],
}


def load_tag_spec():
    return load_json(os.path.join(ASSETS, "tomato-tags.json"), {}) or {}


def load_tags(root):
    data = load_json(os.path.join(root, "tags.json"), {}) or {}
    data.setdefault("read", {"主分类": [], "主题": [], "角色": [], "情节": []})
    data.setdefault("content", {"情节": [], "情感": [], "人设": [], "世界观": []})
    return data


def parse_tag_set(spec):
    out = {}
    for chunk in re.split(r"[;；]", spec or ""):
        chunk = chunk.strip()
        if not chunk or "=" not in chunk:
            continue
        key, vals = chunk.split("=", 1)
        key = key.strip()
        if key not in TAG_KEYS:
            continue
        out[key] = [x.strip() for x in re.split(r"[,，、/]", vals) if x.strip()]
    return out


def channel_spec(spec, channel=""):
    """标签清单分频道：先取该频道的包，取不到退回男频。"""
    packs = spec.get("channels") or {}
    name = channel if channel in packs else ("男频" if "男频" in packs else "")
    pack = packs.get(name) or {}
    return {
        "name": name,
        "rules": pack.get("rules") or spec.get("rules") or {},
        "read": pack.get("read") or spec.get("read") or {},
        "content": pack.get("content") or spec.get("content") or {},
    }


def check_tags(data, spec, channel=""):
    problems, warns = [], []
    pack = channel_spec(spec, channel)
    if channel and pack["name"] and channel != pack["name"]:
        warns.append(f"频道「{channel}」没有收录，回退用{pack['name']}清单校验")
    for key, (grp, name) in TAG_KEYS.items():
        vals = (data.get(grp, {}) or {}).get(name) or []
        rules = (pack["rules"] or {}).get(grp, {}) or {}
        limit = rules.get(name)
        pool = (pack[grp] or {}).get(name) or []
        if limit and len(vals) > limit:
            problems.append(f"{key} 选了 {len(vals)} 个，后台上限 {limit}")
        for v in vals:
            if pool and v not in pool:
                near = difflib.get_close_matches(v, pool, n=2, cutoff=0.5)
                warns.append(f"{key}「{v}」不在后台清单" + (f"，接近：{'/'.join(near)}" if near else ""))
    # 角色人数与感情线必须自洽，否则读者预期和正文会对不上
    roles = set((data.get("read", {}) or {}).get("角色") or [])
    emos = set((data.get("content", {}) or {}).get("情感") or [])
    rplot = set((data.get("read", {}) or {}).get("情节") or [])
    for role, bad in TAG_CONFLICTS.items():
        if role not in roles:
            continue
        hit = (emos | rplot) & set(bad)
        if hit:
            problems.append(f"标签冲突：角色「{role}」不能和「{'、'.join(sorted(hit))}」同时选")
    if len((data.get("read", {}) or {}).get("主分类") or []) != 1:
        problems.append("主分类必须且只能选 1 个（签约后不能改）")
    return problems, warns


META_KEYS = {"签约模式": "sign_mode", "主角名": "lead_names", "简介": "intro"}


def parse_meta_set(spec):
    out = {}
    for chunk in re.split(r"[;；]", spec or ""):
        chunk = chunk.strip()
        if not chunk or "=" not in chunk:
            continue
        key, val = chunk.split("=", 1)
        key = key.strip()
        if key in META_KEYS:
            out[META_KEYS[key]] = val.strip()
    return out


def _norm_mode(v):
    return re.sub(r"(模式|签约)$", "", str(v or "").strip())


def check_meta(meta, spec, leads):
    """签约模式 / 主角名 / 简介 这三格的校验——它们以前只能手改 md。"""
    problems, warns = [], []
    modes = spec.get("sign_modes") or []
    mode = meta.get("sign_mode")
    if not mode:
        warns.append("签约模式还没定（半连载仅支持部分品类，签约后不能改）")
    elif modes:
        pool = {_norm_mode(m): m for m in modes}
        if _norm_mode(mode) not in pool:
            problems.append(f"签约模式「{mode}」不在后台清单：{' / '.join(modes)}")
        elif pool[_norm_mode(mode)] != mode:
            warns.append(f"签约模式「{mode}」建议按后台原文写「{pool[_norm_mode(mode)]}」")

    names = meta.get("lead_names")
    if not names:
        if leads:
            names = "、".join(l["name"] for l in leads)
        else:
            warns.append("主角名还没填（后台两个输入框，各 ≤5 字）")
    names = names or ""
    limit = (spec.get("fields") or {}).get("主角名", 5)
    parts = [x.strip() for x in re.split(r"[、,，/|｜]+", names) if x.strip()]
    if parts:
        if len(parts) > 2:
            warns.append(f"主角名给了 {len(parts)} 个，后台只填 2 个：{parts[0]}、{parts[1]}")
        for p in parts[:2]:
            if len(p) > limit:
                problems.append(f"主角名「{p}」{len(p)} 字，超过 {limit} 字")
        if leads:
            auto = [l["name"] for l in leads[:2]]
            if [p for p in parts[:2] if p in auto]:
                pass  # 与角色名单一致
            else:
                warns.append(f"主角名「{'、'.join(parts[:2])}」和角色名单「{'、'.join(auto)}」对不上")

    intro = meta.get("intro") or ""
    lo = (spec.get("fields") or {}).get("简介最少", 50)
    hi = (spec.get("fields") or {}).get("简介最多", 500)
    if not intro:
        warns.append(f"简介还没写（{lo}–{hi} 字，可在后台粘贴）")
    else:
        n = len(re.sub(r"\s", "", intro))
        if n < lo:
            problems.append(f"简介 {n} 字，少于 {lo} 字")
        if n > hi:
            problems.append(f"简介 {n} 字，超过 {hi} 字")
    return problems, warns


def cmd_tags(args):
    root = os.path.abspath(args.dir)
    os.makedirs(root, exist_ok=True)
    spec = load_tag_spec()
    if not spec:
        die("缺少 assets/tomato-tags.json")
    data = load_tags(root)
    djson_path = os.path.join(root, "direction.json")
    dj = load_json(djson_path, {}) or {}

    if args.set:
        meta_set = parse_meta_set(args.set)
        if meta_set:
            meta = dj.setdefault("meta", {})
            meta.update(meta_set)
            dump_json(djson_path, dj)
        picked = parse_tag_set(args.set)
        if not picked and not meta_set:
            die("没解析出内容。格式：--set \"主分类=传统玄幻;主题=东方玄幻,高武世界;角色=无女主\"")
        for key, vals in picked.items():
            grp, name = TAG_KEYS[key]
            data[grp][name] = vals
        data["updated_at"] = now()
        write_text(os.path.join(root, "tags.json"), json.dumps(data, ensure_ascii=False, indent=2))
    elif args.meta:
        meta = dj.setdefault("meta", {})
        meta.update(parse_meta_set(args.meta))
        dump_json(djson_path, dj)

    _ch = (load_json(os.path.join(root, "direction.json"), {}) or {}).get("channel", "")
    pack = channel_spec(spec, _ch)
    problems, warns = check_tags(data, spec, _ch)
    mprob, mwarn = check_meta(dj.get("meta") or {}, spec, dj.get("leads") or [])
    problems += mprob
    warns += mwarn
    rules = pack["rules"]
    print(f"== 开书标签 · {os.path.basename(root)} · {pack['name'] or '男频'} ==")
    print(f"  阅读标签（{rules.get('read', {}).get('tip', '')}）")
    for key in ("主分类", "主题", "角色", "阅读情节"):
        grp, name = TAG_KEYS[key]
        vals = data["read"].get(name) or []
        limit = (rules.get("read", {}) or {}).get(name, "?")
        print(f"    {key}〔{len(vals)}/{limit}〕" + ("：" + "、".join(vals) if vals else "：（空）"))
    print(f"  内容标签（{rules.get('content', {}).get('tip', '')}）")
    for key in ("内容情节", "情感", "人设", "世界观"):
        grp, name = TAG_KEYS[key]
        vals = data["content"].get(name) or []
        limit = (rules.get("content", {}) or {}).get(name, "?")
        print(f"    {key}〔{len(vals)}/{limit}〕" + ("：" + "、".join(vals) if vals else "：（空）"))
    for p in problems:
        print(f"  [FAIL] {p}")
    for w in warns:
        print(f"  [WARN] {w}")

    _meta = dj.get("meta") or {}
    print("  开书表单三字段")
    print(f"    签约模式：{_meta.get('sign_mode') or '⚠️ 待选'}")
    print(f"    主角名：{_meta.get('lead_names') or '⚠️ 待填'}")

    if args.export:
        fpath = os.path.join(root, "开书表单.md")
        write_text(fpath, render_form(root, data, spec))
        print(f"\n[OK] 开书表单：{fpath}")
    return 0 if not problems else 2


def render_form(root, data, spec):
    d = load_json(os.path.join(root, "direction.json"), {}) or {}
    meta = d.get("meta") or {}
    leads = d.get("leads") or []
    fields = spec.get("fields", {}) or {}
    title = d.get("title") or ""
    channel = d.get("channel") or ""
    lines = ["# 番茄开书表单（照抄到后台）", "",
             f"> 频道：{channel or '⚠️ 待定'} ｜ 更新时间：{now()}", "",
             "| 后台字段 | 填什么 | 规则 |", "|---|---|---|"]
    tmark = f"{title}（{len(title)}/{fields.get('书名', 15)} 字）" if title else "⚠️ 待定"
    lines.append(f"| 书本名称 | {tmark} | ≤{fields.get('书名', 15)} 字，不含书名号 |")
    mode = meta.get("sign_mode")
    lines.append("| 签约模式 | " + (f"{mode}" if mode else f"⚠️ 待选：{' / '.join(spec.get('sign_modes', []))}")
                 + " | 半连载仅支持部分品类 |")
    lines.append(f"| 目标读者 | {channel or '⚠️ 待定'} | {' / '.join(spec.get('readers', []))} |")
    r = data["read"]
    lines.append("| 阅读标签 · 主分类 | " + ("、".join(r["主分类"]) or "⚠️ 待定") + " | 必选且只能 1 个，签约后不可改 |")
    lines.append("| 阅读标签 · 主题 | " + ("、".join(r["主题"]) or "（可空）") + " | 最多 2 个 |")
    lines.append("| 阅读标签 · 角色 | " + ("、".join(r["角色"]) or "（可空）") + " | 最多 2 个 |")
    lines.append("| 阅读标签 · 情节 | " + ("、".join(r["情节"]) or "（可空）") + " | 最多 2 个 |")
    c = data["content"]
    lines.append("| 内容标签 · 情节 | " + ("、".join(c["情节"]) or "（可空）") + " | 最多 4 个 |")
    lines.append("| 内容标签 · 情感 | " + ("、".join(c["情感"]) or "（可空）") + " | 最多 2 个 |")
    lines.append("| 内容标签 · 人设 | " + ("、".join(c["人设"]) or "（可空）") + " | 最多 4 个 |")
    lines.append("| 内容标签 · 世界观 | " + ("、".join(c["世界观"]) or "（可空）") + " | 最多 1 个 |")
    lead_names = meta.get("lead_names") or "；".join(
        f"{l['name']}（正文称呼 {l['alias']}）" for l in leads[:2])
    lines.append(f"| 主角名 | {lead_names or ('⚠️ 两个，各 ≤' + str(fields.get('主角名', 5)) + ' 字')} | 各 ≤{fields.get('主角名', 5)} 字；建议与角色标签一致 |")
    intro = meta.get("intro") or ""
    if intro:
        n = len(re.sub(r"\s", "", intro))
        lines.append(f"| 作品简介 | 见下方「简介」（{n} 字） | {fields.get('简介最少', 50)}–{fields.get('简介最多', 500)} 字，不写低俗/暴力/血腥 |")
    else:
        lines.append(f"| 作品简介 | ⚠️ 待写 {fields.get('简介最少', 50)}–{fields.get('简介最多', 500)} 字 | 不写低俗/暴力/血腥 |")
    if leads:
        lines.append("| 正文称呼规则 | " + "；".join(d.get("name_rules") or build_name_rules(leads)) + " | 写进写作项目 rules.name_rules |")
    lines.append("")
    if intro:
        intro_n = len(re.sub(r"\s", "", intro))
        lines += ["## 简介", "", intro, "", f"（{intro_n} 字）", ""]
    lines.append("## 一键复制")
    lines.append("")
    lines.append("```")
    lines.append(f"主分类：{'、'.join(r['主分类']) or '待定'}")
    lines.append(f"主题：{'、'.join(r['主题']) or '无'}")
    lines.append(f"角色：{'、'.join(r['角色']) or '无'}")
    lines.append(f"情节：{'、'.join(r['情节']) or '无'}")
    lines.append(f"内容-情节：{'、'.join(c['情节']) or '无'}")
    lines.append(f"内容-情感：{'、'.join(c['情感']) or '无'}")
    lines.append(f"内容-人设：{'、'.join(c['人设']) or '无'}")
    lines.append(f"内容-世界观：{'、'.join(c['世界观']) or '无'}")
    lines.append("```")
    return "\n".join(lines) + "\n"


def cmd_check(args):
    root = os.path.abspath(args.dir)
    paths = project_paths(root)
    data = load_direction(root)
    bank = load_bank()
    problems, warns = [], []

    if not os.path.isfile(paths["intake_json"]):
        problems.append("缺 intake.json（先跑 intake）")

    done = {d["id"]: d for d in data.get("decisions", [])}
    for rnd in bank["rounds"]:
        miss = [q["id"] for q in rnd["questions"] if q["id"] not in done]
        if miss:
            problems.append(f"第 {rnd['round']} 轮未完成：{', '.join(miss)}")

    recipe = load_json(paths["recipe_json"])
    if not recipe:
        problems.append("缺 recipe-map.json（先跑 recipe_map.py init）")
    else:
        if recipe.get("gate") != "PASS":
            problems.append(f"配方表门禁未过：{recipe.get('gate')}（跑 recipe_map.py check）")
        empty = [i["id"] for i in recipe.get("items", []) if not i.get("my_version")]
        if empty:
            problems.append(f"配方表 {len(empty)} 条没有替代方案：{', '.join(empty[:10])}")

    if not data.get("chosen_pitch"):
        problems.append("还没选定方向（decide --set \"pitch=A|B|C\"）")

    # 番茄：阅读标签签约后不能改，所以开书前必须回填到位
    if "番茄" in (data.get("platform") or ""):
        spec = load_tag_spec()
        if spec:
            tdata = load_tags(root)
            tprobs, twarns = check_tags(tdata, spec)
            if not (tdata.get("read", {}) or {}).get("主分类"):
                problems.append("番茄必填：主分类还没定（tags --set \"主分类=...\"），签约后不能改")
            problems.extend([f"开书标签：{x}" for x in tprobs if x not in problems and not x.startswith("主分类必须")])
            warns.extend([f"开书标签：{x}" for x in twarns])

    bp = paths["blueprint_md"]
    if not os.path.isfile(bp):
        problems.append("缺 blueprint.md（先跑 blueprint）")
    else:
        text = read_text(bp)
        if "⚠️ 未定" in text:
            count = text.count("⚠️ 未定")
            problems.append(f"立项书还有 {count} 处未定，先回对话补齐")
        if len(text) < 1200:
            warns.append("立项书篇幅过短，可能只是骨架")

    if not os.path.isfile(paths["handoff"]):
        warns.append("还没生成 handoff.json")

    print("")
    print(f"== 立项门禁 · {data.get('title')} ==")
    if not problems and not warns:
        print("✅ PASS：可以交接给 novel-style-forge 开写。")
        return 0
    for p in problems:
        print(f"❌ {p}")
    for w in warns:
        print(f"⚠️  {w}")
    if problems:
        print("")
        print("结论：BLOCK —— 有阻断项，先闭环；不存在“勉强能写”。")
        return 2 if args.strict else 0
    print("")
    print("结论：WARN —— 可以写，但建议先补警告项。")
    return 0


# ---------------------------------------------------------------- pitch 选定

def cmd_choose(args):
    root = os.path.abspath(args.dir)
    data = load_direction(root)
    code = args.code.upper()
    if code not in ("A", "B", "C"):
        die("--code 只能是 A / B / C")
    data["chosen_pitch"] = code
    data["log"].append({"at": now(), "event": "choose_pitch", "code": code})
    save_direction(root, data)
    print(f"[OK] 选定方向 {code}：{os.path.join(root, f'pitch-{code}.md')}")
    return 0


# ---------------------------------------------------------------- main

def build_parser():
    p = argparse.ArgumentParser(
        prog="direction_forge.py",
        description="novel-direction-forge 立项流水线：拆解成果 → 对话定方向 → 立项书 → 交接参数",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  python -X utf8 direction_forge.py init E:\\小说写作\\新书-立项 --title \"书名\" --source \"E:\\...\\葬神刀-文风拆解\"\n"
            "  python -X utf8 direction_forge.py intake E:\\小说写作\\新书-立项\n"
            "  python -X utf8 direction_forge.py questions E:\\小说写作\\新书-立项 --round 0\n"
            "  python -X utf8 direction_forge.py decide E:\\小说写作\\新书-立项 --round 0 --set \"R0Q1=b,R0Q2=a\"\n"
            "  python -X utf8 direction_forge.py blueprint E:\\小说写作\\新书-立项\n"
            "  python -X utf8 direction_forge.py handoff E:\\小说写作\\新书-立项 --target E:\\小说写作\\新书\n"
        ))
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="建立立项目录")
    s.add_argument("dir")
    s.add_argument("--title", default="")
    s.add_argument("--genre", default="")
    s.add_argument("--source", default="", help="已拆解的对标项目目录")
    s.add_argument("--purity", default="换味保骨")
    s.add_argument("--platform", default="番茄小说", help="番茄小说 / 通用免费站 / 付费站")
    s.add_argument("--channel", default="", help="男频 / 女频（默认取平台画像）")
    s.add_argument("--aux", default="", help="辅对标：书名=只取哪一维，多个用分号隔开")
    s.add_argument("--anti", default="", help="反例书名：绝对不能像它")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("intake", help="读取拆解成果")
    s.add_argument("dir")
    s.add_argument("--source", default="")
    s.set_defaults(func=cmd_intake)

    s = sub.add_parser("questions", help="输出提问清单")
    s.add_argument("dir", nargs="?")
    s.add_argument("--round", type=int, default=0)
    s.add_argument("--all", action="store_true")
    s.set_defaults(func=cmd_questions)

    s = sub.add_parser("decide", help="记录决策卡")
    s.add_argument("dir")
    s.add_argument("--round", type=int, default=None)
    s.add_argument("--set", default="", help='"R0Q1=b,R0Q2=你定"')
    s.add_argument("--json", default="", help='{"R0Q1":"b"} 文件')
    s.add_argument("--notes", action="append", help='"R0Q1:理由" 可多次')
    s.set_defaults(func=cmd_decide)

    s = sub.add_parser("status", help="查看进度")
    s.add_argument("dir")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("pitch", help="生成 A/B/C 三案")
    s.add_argument("dir")
    s.set_defaults(func=cmd_pitch)

    s = sub.add_parser("choose", help="选定方向")
    s.add_argument("dir")
    s.add_argument("--code", required=True)
    s.set_defaults(func=cmd_choose)

    s = sub.add_parser("tags", help="番茄开书表单：标签回填与校验")
    s.add_argument("dir")
    s.add_argument("--set", default="",
                   help='主分类=传统玄幻;主题=东方玄幻,高武世界;角色=无女主;内容情节=复仇,逆袭;'
                        '签约模式=半连载;主角名=彭小江、张智豪;简介=...')
    s.add_argument("--meta", default="", help='只填三字段：签约模式=...;主角名=...;简介=...')
    s.add_argument("--export", action="store_true", help="生成 开书表单.md")
    s.set_defaults(func=cmd_tags)

    s = sub.add_parser("blueprint", help="生成立项书")
    s.add_argument("dir")
    s.set_defaults(func=cmd_blueprint)

    s = sub.add_parser("handoff", help="生成交接参数")
    s.add_argument("dir")
    s.add_argument("--target", default="", help="正式写作项目目录")
    s.add_argument("--style-forge", default="", help="style_forge.py 路径")
    s.add_argument("--apply", action="store_true",
                   help="把约束合并写入 <target>/project.json 的 rules（需项目已 init）")
    s.set_defaults(func=cmd_handoff)

    s = sub.add_parser("check", help="完整性校验")
    s.add_argument("dir")
    s.add_argument("--strict", action="store_true")
    s.set_defaults(func=cmd_check)

    # ---- v1.3 扩展子命令（实现都在 forge_ext.py）
    def need_ext():
        if not forge_ext:
            die(f"扩展模块 forge_ext.py 没加载上：{_FORGE_EXT_ERR}")

    def ext_wrap(name):
        def deco(fn):
            def run(args):
                need_ext()
                return fn(args)
            return run
        return deco

    s = sub.add_parser("style-learn", help="从拆解项目自动学文风，生成 文风卡.md / style-learn.json")
    s.add_argument("dir")
    s.add_argument("--source", default="", help="拆解项目目录（默认取 direction.json 里的对标）")
    s.set_defaults(func=ext_wrap("style-learn")(forge_ext.cmd_style_learn) if forge_ext else (lambda a: die(f"扩展模块缺失：{_FORGE_EXT_ERR}")))

    s = sub.add_parser("evolve", help="跨书知识库：记账 / 汇总 / 晋升通用规则")
    s.add_argument("dir", nargs="?")
    s.add_argument("--record", default="", help="把某个立项目录记成一条 lesson")
    s.add_argument("--drills", default="", help="该项目的 双盲记录.json")
    s.add_argument("--spec", default="", help="spec 验收 json（默认找 立项目录/spec-verify.json）")
    s.add_argument("--note", default="", help="人工备注（可写破绽轴，如“长句率偏低”）")
    s.set_defaults(func=ext_wrap("evolve")(forge_ext.cmd_evolve) if forge_ext else (lambda a: die(f"扩展模块缺失：{_FORGE_EXT_ERR}")))

    s = sub.add_parser("titles", help="书名候选 + 简介草稿（带字数校验）")
    s.add_argument("dir")
    s.add_argument("--nouns", default="", help='身份=杂役;意象=抽丁簿;器物=名册;动作=改规矩')
    s.add_argument("--pick", default="", help="选中的书名")
    s.set_defaults(func=ext_wrap("titles")(forge_ext.cmd_titles) if forge_ext else (lambda a: die(f"扩展模块缺失：{_FORGE_EXT_ERR}")))

    s = sub.add_parser("volume", help="卷节拍表与前三章钩子（写进 volumes.json）")
    s.add_argument("dir")
    s.add_argument("--set", default="", help='"1=目标|对手|爽点|转折;2=..."')
    s.add_argument("--hooks", default="", help='"1=悬念|问题;2=...;3=..."')
    s.set_defaults(func=ext_wrap("volume")(forge_ext.cmd_volume) if forge_ext else (lambda a: die(f"扩展模块缺失：{_FORGE_EXT_ERR}")))

    s = sub.add_parser("taste", help="三章味道测试一键编排（banlist + abx + 汇总）")
    s.add_argument("dir")
    s.add_argument("chapters", nargs="+", help="第1/2/3 章稿路径")
    s.add_argument("--project", required=True, help="拆解项目目录（banlist 用）")
    s.add_argument("--source", required=True, help="对标原文 txt（abx 用）")
    s.add_argument("--out", default="")
    s.add_argument("--rounds", type=int, default=20)
    s.add_argument("--chars", type=int, default=200)
    s.add_argument("--seed", type=int, default=71)
    s.add_argument("--originality", action="store_true", help="顺带跑 12 字查重")
    s.set_defaults(func=ext_wrap("taste")(forge_ext.cmd_taste) if forge_ext else (lambda a: die(f"扩展模块缺失：{_FORGE_EXT_ERR}")))

    # v1.3.2：拆解框架 → 新书框架迁移器（独立脚本 transfer.py）
    s = sub.add_parser("transfer", help="拆解框架 → 新书框架迁移器（生成 framework.json / framework.md 骨架）")
    s.add_argument("dir", help="立项目录")
    s.add_argument("--source", default="", help="拆解项目目录（默认读 direction.json 的 source.dir）")

    def _run_transfer(a):
        import subprocess
        tp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transfer.py")
        cmd = [sys.executable, "-X", "utf8", tp, a.dir]
        if getattr(a, "source", ""):
            cmd += ["--source", a.source]
        return subprocess.call(cmd)

    s.set_defaults(func=_run_transfer)

    return p


def main():
    ensure_utf8()
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()

