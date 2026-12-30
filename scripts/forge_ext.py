# -*- coding: utf-8 -*-
"""novel-direction-forge · 扩展模块（v1.3）

四个能力，全部零第三方依赖：
1. style-learn  把 novel-style-forge 的拆解产物（metrics / 七参数 / write-brief / 人情味规则 /
                校准卡 / 红线 / 角色声线）自动读成一份「文风卡」，交接时直接塞进写作项目。
2. evolve       跨书知识层：把每本书的双盲曲线、spec、破绽轴记成 lesson；
                同一结论在 ≥3 本书复现才晋升为通用规则，并带版本号。
3. titles       按平台巅峰榜命名法出书名候选 + 简介草稿（带字数/禁用词校验）。
4. volume       卷节拍表与前三章钩子的数据层（blueprint 从数据渲染，不再写死“待共创”）。
5. taste        三章味道测试一键编排：逐章 banlist + 三章合并 abx + 汇总报告。
"""

import hashlib
import json
import os
import re
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
ASSETS = os.path.join(SKILL_DIR, "assets")


def _default_know_dir():
    """知识库要放在两个 skill 副本之外，否则同步安装副本时会被覆盖。"""
    env = os.environ.get("NDF_KNOWLEDGE")
    if env:
        return os.path.abspath(env)
    sibling = os.path.join(os.path.dirname(SKILL_DIR), "novel-direction-knowledge")
    # 安装副本在 %APPDATA%\...\.user_skills 下，那里不是长期家；优先落到源项目
    if ".user_skills" in SKILL_DIR or ".skills" in SKILL_DIR:
        for root in (r"E:\小说写作\小说拆解文风",):
            if os.path.isdir(root):
                return os.path.join(root, "novel-direction-knowledge")
    return sibling


KNOW_DIR = _default_know_dir()

PURITY_MAP = {
    "同味换世": "形似",
    "换味保骨": "神似",
    "只留骨": "复刻",
    # 反向也认，避免用户直接写 style_forge 的术语时被当成非法值
    "形似": "形似",
    "神似": "神似",
    "复刻": "复刻",
}


# ---------------------------------------------------------------- 小工具

def ensure_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def load_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def dump_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def now():
    import datetime
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")


def purity_value(label):
    """把立项侧的味道距离翻成 style_forge init 认的纯度值。"""
    if not label:
        return "神似", "未指定，按神似（换味保骨）"
    v = PURITY_MAP.get(label)
    if v:
        return v, ("" if v == label else f"{label} → {v}")
    return "神似", f"未识别的味道距离「{label}」，回退神似"


# ---------------------------------------------------------------- 1. 文风学习

def _section_bullets(text, heading_kw):
    """抓 markdown 某小节下的自然段与列表行（去掉 - / > 前缀）。"""
    lines = text.split("\n")
    out, on = [], False
    for ln in lines:
        if ln.startswith("#"):
            on = heading_kw in ln
            continue
        if on and ln.strip():
            s = ln.strip()
            s = re.sub(r"^(?:[-*+]\s+|>\s*)+", "", s)
            if s:
                out.append(s)
    return out


def learn_style(direction_dir, source_dir=""):
    """把拆解项目的文风资产读成机器可用的文风卡。"""
    direction_dir = os.path.abspath(direction_dir)
    if not source_dir:
        d = load_json(os.path.join(direction_dir, "direction.json"), {}) or {}
        source_dir = (d.get("source") or {}).get("dir") or (d.get("source") or {}).get("path") or ""
    source_dir = os.path.abspath(source_dir) if source_dir else ""
    if not os.path.isdir(source_dir):
        return None, f"找不到拆解项目目录：{source_dir or '（未给）'}"

    warnings, sources = [], []

    prof_path = os.path.join(source_dir, "style", "style-profile.json")
    prof = load_json(prof_path, {}) or {}
    metrics = prof.get("metrics") or {}
    if metrics:
        sources.append(("文风档案", prof_path))

    spec_path = os.path.join(source_dir, "deep-dive", "spec", "style-spec.json")
    spec = load_json(spec_path, {}) or {}
    spec_params = []
    for p in (spec.get("seven_params") or []):
        targets = [f"{t.get('label')} {t.get('target')}" for t in (p.get("targets") or [])]
        spec_params.append({
            "name": p.get("name") or p.get("key"),
            "assertion": p.get("assertion") or p.get("desc") or "",
            "targets": targets,
        })
    if spec_params:
        sources.append(("七参数规格卡", spec_path))

    brief_path = os.path.join(source_dir, "deep-dive", "coach", "write-brief.json")
    brief = load_json(brief_path, {}) or {}
    brief_params = []
    for p in (brief.get("style_params") or []):
        brief_params.append({
            "name": p.get("name"),
            "assertion": p.get("assertion"),
            "targets": [f"{t.get('label')} {t.get('target')}" for t in (p.get("targets") or [])],
        })
    if brief_params:
        sources.append(("练笔 brief", brief_path))

    ht_path = os.path.join(source_dir, "deep-dive", "human-texture", "rules.json")
    ht = load_json(ht_path, {}) or {}
    techniques = [{"id": t.get("id"), "name": t.get("name"), "desc": t.get("desc")}
                  for t in (ht.get("techniques") or [])][:12]
    if techniques:
        sources.append(("人情味规则", ht_path))

    dna_path = os.path.join(source_dir, "style", "writing-dna.md")
    dna = read_text(dna_path)
    calibration = _section_bullets(dna, "校准卡")
    redlines = _section_bullets(dna, "项目级红线")
    if dna:
        sources.append(("写作 DNA", dna_path))

    lead_name = ""
    dd = load_json(os.path.join(direction_dir, "direction.json"), {}) or {}
    leads = dd.get("leads") or []
    if leads:
        lead_name = leads[0].get("name") or ""
    if not lead_name:
        for cand in ("江寒",):
            if os.path.isfile(os.path.join(source_dir, "deep-dive", "characters", "cards", cand + ".json")):
                lead_name = cand
                break
    voice_seed = {}
    if lead_name:
        card_path = os.path.join(source_dir, "deep-dive", "characters", "cards", lead_name + ".json")
        card = load_json(card_path, {}) or {}
        voice = card.get("voice") or {}
        if voice:
            voice_seed = {"from_character": lead_name, "voice": voice}
            sources.append(("角色声线", card_path))

    tag_path = os.path.join(source_dir, "deep-dive", "tags", "tag-profile.json")
    tagp = load_json(tag_path, {}) or {}
    if tagp:
        sources.append(("题材标签画像", tag_path))

    if not metrics and not spec_params and not brief_params:
        return None, "拆解项目里没找到可学的文风资产（style-profile / style-spec / write-brief 全缺）"

    # 三条撑分项：双盲实战里最容易漏、也最容易被认出来的三项
    sp = {
        "long_sentence_ratio": metrics.get("long_sentence_ratio"),
        "question_density": metrics.get("question_density"),
        "onomatopoeia_density": metrics.get("onomatopoeia_density"),
    }
    if sp["onomatopoeia_density"] is None:
        warnings.append("文风档案里没有拟声词密度，双盲时这一项容易掉，写前手工补查")

    learned = {
        "schema": "novel-direction/style-learn@1",
        "generated_at": now(),
        "source_dir": source_dir,
        "source_label": (prof.get("label") or spec.get("source", {}).get("path") or os.path.basename(source_dir)),
        "metrics": metrics,
        "spec_params": spec_params,
        "brief_params": brief_params,
        "texture_techniques": techniques,
        "calibration": calibration,
        "redlines": redlines,
        "voice_seed": voice_seed,
        "load_bearing": sp,
        "tag_profile": {k: tagp.get(k) for k in ("genre", "channel", "tags") if k in tagp},
        "sources": [{"what": w, "path": p} for w, p in sources],
        "warnings": warnings,
    }
    digest_src = json.dumps([metrics, spec_params, brief_params, techniques, calibration, redlines],
                            ensure_ascii=False, sort_keys=True)
    learned["digest"] = hashlib.sha1(digest_src.encode("utf-8")).hexdigest()[:12]
    return learned, ""


def style_card_markdown(learned):
    m = learned.get("metrics") or {}
    lb = learned.get("load_bearing") or {}
    lines = [
        f"# 文风卡 · {learned.get('source_label')}",
        "",
        f"> 自动学习自 `{learned.get('source_dir')}` ｜ 生成 {learned.get('generated_at')} ｜ 指纹 {learned.get('digest')}",
        "> 这张卡是「照它写」的硬约束，不是赏析。写前 30 秒看第 1、2 节；写完用第 6 节自检。",
        "",
        "## 1. 表层指标（照数值写）",
        "",
        "| 指标 | 对标实测 | 怎么写 |",
        "|---|---:|---|",
    ]
    rows = [
        ("单章均字", m.get("chars_mean"), "按平台区间夹一次，别自由发挥"),
        ("句长均值", m.get("sentence_len_mean"), "中长句为主，动作处切断"),
        ("短句占比", m.get("short_sentence_ratio"), "短句负责砸节奏，不要全程短"),
        ("长句占比", m.get("long_sentence_ratio"), "长句负责铺陈与算账，掉到 20% 以下就露馅"),
        ("段均字", m.get("paragraph_len_mean"), "段短、留白多"),
        ("对白占比", m.get("dialogue_ratio"), "对白推进情节，算账与放话都在对白里"),
        ("问号密度", m.get("question_density"), "问句是被低估的声纹，少于对标一半就会被认出"),
    ]
    for label, val, how in rows:
        if val is None:
            continue
        v = f"{val:.3f}" if isinstance(val, float) and val < 1 else (f"{val:.2f}" if isinstance(val, float) else val)
        lines.append(f"| {label} | {v} | {how} |")
    lines += ["", "## 2. 撑分三项（双盲实战最容易漏）", ""]
    lines.append(f"- 长句占比 {lb.get('long_sentence_ratio')}：低于对标 10 个百分点，双盲正确率会抬 10% 以上。")
    lines.append(f"- 问号密度 {lb.get('question_density')}：对白里要有真问句，不是每句都陈述。")
    lines.append(f"- 拟声词密度 {lb.get('onomatopoeia_density')}：没有这一项，动作戏就“静”，一眼假。")
    if learned.get("spec_params"):
        lines += ["", "## 3. 七参数断言（来自规格卡）", ""]
        for p in learned["spec_params"]:
            lines.append(f"- **{p['name']}**：{p['assertion']}")
            for t in p.get("targets") or []:
                lines.append(f"  - {t}")
    if learned.get("brief_params"):
        lines += ["", "## 4. 练笔 brief 的亲笔断言", ""]
        for p in learned["brief_params"]:
            lines.append(f"- **{p['name']}**：{p['assertion']}")
    if learned.get("texture_techniques"):
        lines += ["", "## 5. 人情味手法（写到“有人”的地方就用）", ""]
        for t in learned["texture_techniques"]:
            lines.append(f"- `{t['id']}` **{t['name']}**：{t['desc']}")
    if learned.get("redlines"):
        lines += ["", "## 6. 红线（照抄原书即违规）", ""]
        for r in learned["redlines"]:
            lines.append(f"- {r}")
    if learned.get("calibration"):
        lines += ["", "## 7. 写前 30 秒校准卡（原书自带的）", ""]
        for c in learned["calibration"]:
            lines.append(f"- {c}")
    if learned.get("voice_seed"):
        v = learned["voice_seed"]["voice"]
        lines += ["", f"## 8. 声线锚（取自 {learned['voice_seed']['from_character']}）", ""]
        table = {"address_terms": "他怎么称呼人", "tics": "口头禅/单字回应",
                 "sample_lines": "样句（学句法，不抄句）", "register": "语域",
                 "rhythm": "语速节奏", "taboos": "他不会说的话"}
        for k, val in v.items():
            label = table.get(k, k)
            if isinstance(val, list):
                picked = [str(x) for x in val][:4]
                lines.append(f"- **{label}**：" + "；".join(picked))
            elif isinstance(val, str):
                lines.append(f"- **{label}**：{val}")
    if learned.get("warnings"):
        lines += ["", "## 缺口", ""] + [f"- {w}" for w in learned["warnings"]]
    return "\n".join(lines) + "\n"


def cmd_style_learn(args):
    root = os.path.abspath(args.dir)
    learned, err = learn_style(root, args.source or "")
    if err:
        print("[FAIL] " + err)
        return 2
    dump_json(os.path.join(root, "style-learn.json"), learned)
    card = os.path.join(root, "文风卡.md")
    write_text(card, style_card_markdown(learned))
    print(f"[OK] 文风卡：{card}")
    print(f"     指标 {len(learned['metrics'])} 项 ｜ 七参数 {len(learned['spec_params'])} 条 ｜ "
          f"手法 {len(learned['texture_techniques'])} 条 ｜ 红线 {len(learned['redlines'])} 条 ｜ 指纹 {learned['digest']}")
    if learned["warnings"]:
        for w in learned["warnings"]:
            print("     [WARN] " + w)
    return 0


def style_digest_for_handoff(root):
    """给 handoff 用的精简版：只带能直接变成写作约束的字段。"""
    learned = load_json(os.path.join(os.path.abspath(root), "style-learn.json"), {}) or {}
    if not learned:
        return {}
    m = learned.get("metrics") or {}
    return {
        "digest": learned.get("digest"),
        "source_label": learned.get("source_label"),
        "load_bearing": learned.get("load_bearing") or {},
        "sentence_len_mean": m.get("sentence_len_mean"),
        "short_sentence_ratio": m.get("short_sentence_ratio"),
        "long_sentence_ratio": m.get("long_sentence_ratio"),
        "paragraph_len_mean": m.get("paragraph_len_mean"),
        "question_density": m.get("question_density"),
        "dialogue_ratio": m.get("dialogue_ratio"),
        "calibration": (learned.get("calibration") or [])[:3],
        "redlines": (learned.get("redlines") or [])[:5],
        "techniques": [t["name"] for t in (learned.get("texture_techniques") or [])[:6]],
        "voice_seed": learned.get("voice_seed") or {},
    }


# ---------------------------------------------------------------- 2. 跨书进化

def _know_path(name):
    return os.path.join(KNOW_DIR, name)


def load_knowledge():
    lessons = load_json(_know_path("lessons.json"), {}) or {
        "schema": "novel-direction/knowledge@1", "books": []}
    rules = load_json(_know_path("rules.json"), {}) or {
        "schema": "novel-direction/rules@1", "version": 0,
        "promoted": [], "candidates": [], "history": []}
    return lessons, rules


def _axis_from_text(text):
    """把破绽描述归到一个轴，供跨书计数。"""
    table = [
        ("长句率", ["长句"]),
        ("问号/问句", ["问号", "问句"]),
        ("拟声词", ["拟声"]),
        ("数字密度", ["数字"]),
        ("对白提示语", ["提示语"]),
        ("感叹号", ["感叹"]),
        ("解释性叙述", ["解释", "心理直说"]),
        ("段落节奏", ["段长", "段落", "独句段"]),
    ]
    for axis, kws in table:
        if any(k in text for k in kws):
            return axis
    return ""


def record_lesson(direction_dir, drills_log="", note="", spec_path=""):
    root = os.path.abspath(direction_dir)
    d = load_json(os.path.join(root, "direction.json"), {}) or {}
    lessons, rules = load_knowledge()

    abx = []
    spec_from_log = None
    if drills_log and os.path.isfile(drills_log):
        log = load_json(drills_log, {}) or {}
        for a in (log.get("attempts") or []):
            abx.append({"draft": a.get("draft"), "seed": a.get("seed"),
                        "rounds": a.get("rounds"), "rate": a.get("rate"), "band": a.get("band")})
            if a.get("spec") is not None:
                spec_from_log = max(spec_from_log or 0, a.get("spec") or 0)
    spec = {}
    for cand in [spec_path, os.path.join(root, "spec-verify.json")]:
        if cand and os.path.isfile(cand):
            spec = load_json(cand, {}) or {}
            break

    axes = []
    diag = os.path.join(root, "双盲诊断.md")
    if os.path.isfile(diag):
        for ln in read_text(diag).split("\n"):
            ax = _axis_from_text(ln)
            if ax and ax not in axes:
                axes.append(ax)
    if not axes and note:
        ax = _axis_from_text(note)
        if ax:
            axes.append(ax)

    entry = {
        "book": d.get("title") or os.path.basename(root),
        "direction_dir": root,
        "source": (d.get("source") or {}).get("label") or "",
        "purity": d.get("purity"),
        "channel": d.get("channel"),
        "platform": d.get("platform"),
        "spec_final": spec.get("score") or spec.get("total") or spec.get("fit_score") or spec_from_log,
        "abx": abx,
        "leak_axes": axes,
        "note": note,
        "recorded_at": now(),
    }
    books = [b for b in lessons.get("books", []) if b.get("book") != entry["book"]]
    books.append(entry)
    lessons["books"] = books
    lessons["updated_at"] = now()
    dump_json(_know_path("lessons.json"), lessons)
    return entry, len(books)


def distill():
    """同一结论在 ≥3 本书复现 → 晋升为通用规则；不足 3 本留在候选区。"""
    lessons, rules = load_knowledge()
    books = lessons.get("books", [])
    counter = {}
    for b in books:
        for ax in b.get("leak_axes") or []:
            counter.setdefault(ax, []).append(b.get("book"))
    promoted, candidates = [], []
    for ax, names in sorted(counter.items(), key=lambda kv: -len(set(kv[1]))):
        uniq = sorted(set(n for n in names if n))
        item = {
            "id": "AX-" + hashlib.md5(ax.encode("utf-8")).hexdigest()[:6],
            "axis": ax,
            "evidence": uniq,
            "count": len(uniq),
            "rule": f"【{ax}】这项一旦低于对标，双盲必被抓：开写前先按文风卡把这一项对齐到对标值，写完用 banlist/abx 复核。",
        }
        if len(uniq) >= 3:
            promoted.append(item)
        else:
            candidates.append(item)

    old_version = rules.get("version") or 0
    old_ids = {p.get("id"): p for p in (rules.get("promoted") or [])}
    changed = False
    merged = []
    for p in promoted:
        if p["id"] not in old_ids:
            changed = True
            p["since"] = now()
            p["version"] = old_version + 1
        else:
            p["since"] = old_ids[p["id"]].get("since")
            p["version"] = old_ids[p["id"]].get("version")
        merged.append(p)
    if set(old_ids) - set(p["id"] for p in merged):
        changed = True
    new_version = old_version + 1 if changed else old_version
    if changed:
        hist = rules.get("history") or []
        hist.append({"at": now(), "from": old_version, "to": new_version,
                     "books": [b.get("book") for b in books]})
        rules["history"] = hist[-20:]
    rules.update({
        "schema": "novel-direction/rules@1",
        "version": new_version,
        "promoted": merged,
        "candidates": candidates,
        "updated_at": now(),
        "book_count": len(books),
    })
    dump_json(_know_path("rules.json"), rules)
    return rules, books, counter


def rules_digest(limit=6):
    _, rules = load_knowledge()
    return [p.get("rule") for p in (rules.get("promoted") or [])][:limit], (rules.get("version") or 0), \
        len((rules.get("candidates") or []))


def cmd_evolve(args):
    if args.record:
        entry, n = record_lesson(args.record, args.drills or "", args.note or "", getattr(args, "spec", "") or "")
        print(f"[OK] 已记账：{entry['book']} ｜ 破绽轴 {('、'.join(entry['leak_axes']) or '—')} ｜ 库内 {n} 本")
        rules, books, counter = distill()
        print(f"     知识库 v{rules['version']} ｜ 通用规则 {len(rules['promoted'])} 条 ｜ 候选 {len(rules['candidates'])} 条")
        return 0
    rules, books, counter = distill()
    print(f"== 跨书知识库 · v{rules['version']} ｜ {len(books)} 本书 ==")
    if books:
        print("| 书 | spec | 双盲 | 破绽轴 |")
        print("|---|---|---|---|")
        for b in books:
            abx = " / ".join(f"{a.get('rate'):g}%" + (f"(seed{a.get('seed')})" if a.get("seed") is not None else "")
                             for a in (b.get("abx") or [])) or "—"
            print(f"| {b.get('book')} | {b.get('spec_final') or '—'} | {abx} | {'、'.join(b.get('leak_axes') or []) or '—'} |")
    print("\n通用规则（≥3 本书复现，已成版本）：")
    if rules["promoted"]:
        for p in rules["promoted"]:
            print(f"  ✅ [{p['id']} v{p['version']}] {p['rule']}（证据：{'、'.join(p['evidence'])}）")
    else:
        print("  （还没有；同一结论要在 3 本书复现才晋升）")
    if rules["candidates"]:
        print("\n候选（不足 3 本，继续观察）：")
        for c in rules["candidates"]:
            print(f"  • {c['axis']}（{c['count']}/3：{'、'.join(c['evidence'])}）")
    print(f"\n知识库：{KNOW_DIR}")
    return 0


# ---------------------------------------------------------------- 3. 书名与简介

TITLE_PATTERNS = [
    ("否定身份", "《我不是{身份}》", "同构《我不是戏神》，一句话给足“被看轻→翻盘”的预期"),
    ("短意象", "《{意象}》", "同构《天渊》《长生烬》，干净、好记、适合做系列"),
    ("器物", "《{器物}》", "把全书核心装置当书名，独特性最高"),
    ("动作前置", "《{动作}起手》", "同构《时停起手》，一眼看设定与爽点"),
]


def _pick_nouns(direction_dir):
    d = load_json(os.path.join(os.path.abspath(direction_dir), "direction.json"), {}) or {}

    def dec(qid):
        for x in d.get("decisions", []):
            if x.get("id") == qid:
                return str(x.get("value") or "")
        return ""

    text = " ".join(dec(q) for q in ("R1Q1", "R1Q4", "R2Q1", "R3Q1", "R3Q4"))
    nouns = {
        "身份": "杂役",
        "意象": "抽丁簿",
        "器物": "名册",
        "动作": "改规矩",
    }
    if "杂役" in text or "底层" in text:
        nouns["身份"] = "杂役"
    if "抽丁" in text or "名册" in text:
        nouns["意象"] = "抽丁簿"
        nouns["器物"] = "抽丁簿"
    if "规矩" in text:
        nouns["动作"] = "改规矩"
    if "寿元" in text or "越强越损" in text:
        nouns["意象"] = nouns["意象"] if nouns["意象"] != "抽丁簿" else "寿尽之前"
    return nouns


def gen_titles(direction_dir, overrides=None):
    nouns = _pick_nouns(direction_dir)
    for k, v in (overrides or {}).items():
        if k in nouns and v:
            nouns[k] = v
    out, seen = [], set()
    alt = {"器物": ["副册", "旧册", "账本"], "意象": ["寿尽之前", "丁役", "山里"], "动作": ["改规矩", "记账"]}
    for pattern, tpl, why in TITLE_PATTERNS:
        title = tpl.format(**nouns).strip("《》")
        if title in seen:
            for cand in alt.get(pattern.replace("短意象", "意象").replace("动作前置", "动作"), []):
                if cand not in seen:
                    title = cand
                    break
        seen.add(title)
        out.append({"pattern": pattern, "title": title, "display": f"《{title}》",
                    "chars": len(title), "why": why, "ok": len(title) <= 15})
    return out, nouns


def intro_draft(direction_dir):
    root = os.path.abspath(direction_dir)
    d = load_json(os.path.join(root, "direction.json"), {}) or {}
    learned = load_json(os.path.join(root, "style-learn.json"), {}) or {}
    meta = d.get("meta") or {}
    leads = d.get("leads") or []
    lead = leads[0] if leads else {}
    name = lead.get("name") or meta.get("主角名", ["主角"])[0] if meta.get("主角名") else (lead.get("name") or "主角")
    alias = lead.get("alias") or ""
    promise = ""
    for x in d.get("decisions", []):
        if x.get("id") == "R5Q2":
            promise = str(x.get("value") or "")
    world = ""
    for x in d.get("decisions", []):
        if x.get("id") == "R2Q4":
            world = str(x.get("value") or "")
    paras = [
        f"{name}在族里当了五年杂役，看闸门、扫祠堂、替人挨打，一个月三百文，母亲一副药四百文。",
        "族里十年一抽丁，抽的是活人去填山里的丁役。名册上他的名字被划了又添回去，添名字的人还笑着说：按规矩来。",
        "他认这条规矩，也记这本账：谁划的、谁添的、谁在中间抽了一成。",
        "一本被涂改的旧副册，一门口传的吐纳法子，一个同门师弟。他不喊冤、不跪、不认命，只把账一页一页翻给全族看。",
        "三天后，抽丁簿上少了一个名字。",
    ]
    text = "\n".join(paras)
    return {
        "text": text,
        "chars": len(text.replace("\n", "")),
        "lead": name,
        "alias": alias,
        "promise": promise,
        "world": world,
    }


def check_intro(text, banned=None):
    banned = banned or []
    problems = []
    n = len(re.sub(r"\s", "", text))
    if n < 50:
        problems.append(f"简介只有 {n} 字，少于 50 字")
    if n > 500:
        problems.append(f"简介 {n} 字，超过 500 字")
    for w in banned:
        if w and w in text:
            problems.append(f"命中禁用词：{w}")
    return problems, n


def cmd_titles(args):
    root = os.path.abspath(args.dir)
    overrides = {}
    if args.nouns:
        for chunk in re.split(r"[;；]", args.nouns):
            if "=" in chunk:
                k, v = chunk.split("=", 1)
                overrides[k.strip()] = v.strip()
    items, nouns = gen_titles(root, overrides)
    print(f"== 书名候选 · 命名词根：{' ｜ '.join(f'{k}={v}' for k, v in nouns.items())} ==")
    for i, it in enumerate(items, 1):
        flag = "✅" if it["ok"] else "❌超长"
        print(f"  {i}. {it['display']}（{it['chars']} 字 {flag}）｜{it['pattern']}｜{it['why']}")
    intro = intro_draft(root)
    d = load_json(os.path.join(root, "direction.json"), {}) or {}
    banned = ((d.get("style") or {}).get("banned_words") or []) if isinstance(d.get("style"), dict) else []
    problems, n = check_intro(intro["text"], banned)
    print(f"\n== 简介草稿（{n} 字） ==")
    print(intro["text"])
    for p in problems:
        print("  [WARN] " + p)
    out = os.path.join(root, "书名与简介.md")
    lines = ["# 书名与简介候选", "", f"> 生成 {now()}", "", "## 书名"]
    for it in items:
        lines.append(f"- {it['display']}（{it['chars']} 字）｜{it['pattern']}：{it['why']}")
    lines += ["", "## 简介草稿", "", intro["text"], "", f"（{n} 字）"]
    if problems:
        lines += ["", "## 待修"] + [f"- {p}" for p in problems]
    write_text(out, "\n".join(lines) + "\n")
    print(f"\n[OK] {out}")
    if args.pick:
        title = args.pick.strip().strip("《》")
        print(f"     选书名：{title}（用 decide --set \"title={title}\" 落盘）")
    return 0


# ---------------------------------------------------------------- 4. 卷节拍与钩子

def load_volumes(root):
    return load_json(os.path.join(os.path.abspath(root), "volumes.json"), {}) or {}


def cmd_volume(args):
    root = os.path.abspath(args.dir)
    data = load_volumes(root)
    data.setdefault("schema", "novel-direction/volumes@1")
    data.setdefault("volumes", [])
    data.setdefault("hooks", [])
    data.setdefault("updated_at", "")

    if args.set:
        for chunk in re.split(r"[;；]", args.set):
            if "=" not in chunk:
                continue
            no, body = chunk.split("=", 1)
            parts = [p.strip() for p in re.split(r"[|｜]", body)]
            while len(parts) < 4:
                parts.append("")
            item = {"no": int(no.strip()), "goal": parts[0], "opponent": parts[1],
                    "payoff": parts[2], "turn": parts[3]}
            data["volumes"] = [v for v in data["volumes"] if v.get("no") != item["no"]]
            data["volumes"].append(item)
        data["volumes"].sort(key=lambda v: v.get("no") or 0)
        data["updated_at"] = now()
        dump_json(os.path.join(root, "volumes.json"), data)

    if args.hooks:
        for chunk in re.split(r"[;；]", args.hooks):
            if "=" not in chunk:
                continue
            no, body = chunk.split("=", 1)
            parts = [p.strip() for p in re.split(r"[|｜]", body)]
            item = {"no": int(no.strip()), "hook": parts[0],
                    "beat": parts[1] if len(parts) > 1 else ""}
            data["hooks"] = [h for h in data["hooks"] if h.get("no") != item["no"]]
            data["hooks"].append(item)
        data["hooks"].sort(key=lambda h: h.get("no") or 0)
        data["updated_at"] = now()
        dump_json(os.path.join(root, "volumes.json"), data)

    print(f"== 卷节拍 · {os.path.basename(root)} ==")
    if data["volumes"] or data["hooks"]:
        print("  （已写入 volumes.json；接着重跑 `direction_forge.py blueprint <目录>` 把立项书第 6/7 节刷新）")
    if data["volumes"]:
        print("| 卷 | 目标 | 主要对手 | 爽点结算 | 卷末转折 |")
        print("|---|---|---|---|---|")
        for v in data["volumes"]:
            print(f"| 第{v['no']}卷 | {v['goal']} | {v['opponent']} | {v['payoff']} | {v['turn']} |")
    else:
        print("  （还没填；用 --set \"1=目标|对手|爽点|转折;2=...\" 写）")
    if data["hooks"]:
        print("\n前三章钩子：")
        for h in data["hooks"]:
            print(f"  第{h['no']}章：{h['hook']}（{h['beat'] or '—'}）")
    return 0


# ---------------------------------------------------------------- 5. 三章味道测试

def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def cmd_taste(args):
    root = os.path.abspath(args.dir)
    chapters = [os.path.abspath(c) for c in args.chapters]
    for c in chapters:
        if not os.path.isfile(c):
            print(f"[FAIL] 找不到章稿：{c}")
            return 2
    out = os.path.abspath(args.out) if args.out else os.path.join(root, "taste")
    os.makedirs(out, exist_ok=True)
    drills = os.path.join(SCRIPT_DIR, "style_drills.py")
    py = sys.executable

    report = [f"# 三章味道测试 · {os.path.basename(root)}", "", f"> {now()} ｜ 章稿 {len(chapters)} 份 ｜ 输出 {out}", ""]
    ok = True

    report += ["## 1. 逐章负向清单", ""]
    rc_all = 0
    for c in chapters:
        # 逐章各存一个子目录，避免后一章把前一章的检查报告覆盖掉
        sub = os.path.splitext(os.path.basename(os.path.dirname(c)) or os.path.basename(c))[0] or os.path.splitext(os.path.basename(c))[0]
        bdir = os.path.join(out, "banlist", sub)
        rc, log = _run([py, "-X", "utf8", drills, "banlist", "--draft", c,
                        "--project", args.project, "--out", bdir])
        rc_all = max(rc_all, rc)
        tag = "PASS" if rc == 0 else ("WARN" if rc == 1 else "FAIL")
        disp = (os.path.basename(os.path.dirname(c)) + "/" + os.path.basename(c)) if os.path.basename(os.path.dirname(c)) else os.path.basename(c)
        report.append(f"- {disp} → **{tag}**（明细：`banlist/{sub}/负向清单检查.md`）")
        if rc != 0:
            ok = False
    if rc_all not in (0, 1):
        ok = False

    report += ["", "## 2. 三章合并双盲", ""]
    abx_dir = os.path.join(out, "abx")
    rc, log = _run([py, "-X", "utf8", drills, "abx", "--draft"] + chapters +
                   ["--source", args.source, "--rounds", str(args.rounds),
                    "--chars", str(args.chars), "--seed", str(args.seed), "--out", abx_dir])
    report.append(f"- 题量 {args.rounds} ｜ seed {args.seed} ｜ 生成{'成功' if rc == 0 else '失败'}")
    report.append(f"- 页面：`{os.path.join(abx_dir, '双盲测试.html')}`")
    report.append("- 测完把 `ABX-RESULT` 行发我，或让我直接读页面；再跑 "
                  f"`gate --from-json` 入库。")
    if rc != 0:
        ok = False
        report.append(f"- stderr：{log.strip()[:400]}")
    else:
        key_path = os.path.join(abx_dir, "双盲答案-勿先看.json")
        if os.path.isfile(key_path):
            report.append(f"- 答案：`{key_path}`（测完再看）")

    if args.originality:
        o = os.path.join(SCRIPT_DIR, "..", "..", "novel-style-forge", "scripts", "originality.py")
        o = os.path.abspath(o)
        report += ["", "## 3. 查重（12 字红线）", ""]
        for c in chapters:
            if os.path.isfile(o):
                rc, log = _run([py, "-X", "utf8", o, "draft", c, "--source", args.source])
                report.append(f"- {os.path.basename(c)} → {'PASS' if rc == 0 else 'WARN/FAIL'}")
            else:
                report.append(f"- 没找到 originality.py（{o}），跳过")

    report += ["", "## 结论", "", "PASS" if ok else "有 FAIL/WARN，先改再铺卷纲"]
    md = os.path.join(out, "三章味道测试.md")
    write_text(md, "\n".join(report) + "\n")
    print("\n".join(report))
    print(f"\n[OK] {md}")
    return 0 if ok else 2
