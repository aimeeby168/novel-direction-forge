#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
style_drills.py — 三道风格训练/门禁（仿写立项之后用）

子命令：
  banlist      负向清单门禁：禁用词 / AI 套路 / 文青腔 / 说教腔 / 口水词限流 / 章末升华
  abx          双盲辨识测试：生成一份 A/B 混排的测验页，答完自算“像不像”
  voice-drill  声纹盲写训练：只给情境不给台词，写完按声纹卡体检

零第三方依赖，Python 3.9+。所有产物为 UTF-8。
"""

import argparse
import base64
import html
import json
import os
import random
import re
import sys
from datetime import datetime

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(SKILL_DIR, "assets")
BANLIST_PATH = os.path.join(ASSETS, "banlist.json")
SCENARIO_PATH = os.path.join(ASSETS, "drill-scenarios.json")

PUNCT = "，。！？；：、…—“”‘’（）《》〈〉【】·,.!?;:\"'()<>[]{}~` \t\r\n"


def ensure_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def now_iso():
    return datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")


def rd_json(path, default=None):
    if not path or not os.path.isfile(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def wr_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def wr_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def cn_len(s):
    """非空白字符数（含标点），与拆解脚本口径一致。"""
    return len(re.sub(r"\s", "", s))


def strip_markdown(text):
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#") or s.startswith(">") or s.startswith("<!--"):
            continue
        lines.append(line)
    return "\n".join(lines)


def line_index(text):
    """返回每行起始偏移，用于把命中位置换算成行号。"""
    idx, pos = [], 0
    for line in text.splitlines(True):
        idx.append(pos)
        pos += len(line)
    return idx


def pos_to_line(offsets, pos):
    lo, hi = 0, len(offsets) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if offsets[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


def find_literal(text, term):
    hits, start = [], 0
    while True:
        i = text.find(term, start)
        if i < 0:
            break
        hits.append(i)
        start = i + len(term)
    return hits


def find_regex(text, pattern):
    hits = []
    for m in re.finditer(pattern, text):
        hits.append((m.start(), m.group(0)))
    return hits


# ---------------------------------------------------------------- 负向清单

def merge_hard(cfg, project):
    proj = rd_json(os.path.join(project, "project.json"), default={}) if project else {}
    rules = (proj or {}).get("rules", {}) or {}
    words = list(cfg["hard"]["banned_words"])
    for w in rules.get("banned_words", []) or []:
        if w not in words:
            words.append(w)
    pats = list(cfg["hard"]["banned_patterns"])
    for p in rules.get("banned_patterns", []) or []:
        if p not in pats:
            pats.append(p)
    cfg["hard"]["banned_words"] = words
    cfg["hard"]["banned_patterns"] = pats
    return cfg, rules


def cmd_banlist(args):
    cfg = rd_json(BANLIST_PATH)
    if cfg is None:
        print("错误：找不到 assets/banlist.json")
        return 2
    cfg, proj_rules = merge_hard(cfg, args.project)

    raw = read_text(args.draft)
    text = strip_markdown(raw)
    offsets = line_index(text)
    total = cn_len(text)
    per_k = max(total / 1000.0, 0.001)

    rows, hard_hits, warns = [], 0, 0

    # 1 禁用词
    hits = []
    for w in cfg["hard"]["banned_words"]:
        for p in find_literal(text, w):
            hits.append({"term": w, "line": pos_to_line(offsets, p), "kind": "禁用词"})
    if hits:
        hard_hits += len(hits)
    rows.append(("禁用词（0 容忍）", len(hits), "0", "FAIL" if hits else "PASS"))

    # 2 AI 套路句式
    ph = []
    for p in cfg["hard"]["banned_patterns"]:
        for pos, m in find_regex(text, p):
            ph.append({"term": m, "line": pos_to_line(offsets, pos), "kind": "AI套路"})
    if ph:
        hard_hits += len(ph)
    rows.append(("AI 套路句式（0 容忍）", len(ph), "0", "FAIL" if ph else "PASS"))

    # 3 文青腔 / 说教腔
    tone_hits = []
    for name, plist in (("文青腔", cfg["tone"]["文青腔"]), ("说教腔", cfg["tone"]["说教腔"])):
        for p in plist:
            for pos, m in find_regex(text, p):
                tone_hits.append({"term": m, "line": pos_to_line(offsets, pos), "kind": name})
    tone_density = len(tone_hits) / per_k
    tone_level = "PASS"
    if len(tone_hits) >= cfg["thresholds"]["tone_hits_fail"]:
        tone_level = "FAIL"
        hard_hits += 1
    elif tone_density > cfg["thresholds"]["tone_per_1000_warn"]:
        tone_level = "WARN"
        warns += 1
    rows.append(("文青腔/说教腔", len(tone_hits), "≤%.1f/千字" % cfg["thresholds"]["tone_per_1000_warn"], tone_level))

    # 4 情感说明书
    emo_hits = []
    for p in cfg["tone"]["情感说明书"]:
        for pos, m in find_regex(text, p):
            emo_hits.append({"term": m, "line": pos_to_line(offsets, pos), "kind": "情感说明书"})
    emo_density = len(emo_hits) / per_k
    emo_level = "PASS"
    if emo_density > cfg["thresholds"]["emotion_label_per_1000_warn"] * 2:
        emo_level = "FAIL"
        hard_hits += 1
    elif emo_density > cfg["thresholds"]["emotion_label_per_1000_warn"]:
        emo_level = "WARN"
        warns += 1
    rows.append(("情感说明书", len(emo_hits), "≤%.1f/千字" % cfg["thresholds"]["emotion_label_per_1000_warn"], emo_level))

    # 5 口水词限流
    quota_rows, quota_bad, quota_warn = [], 0, 0
    for item in cfg["quota"]["terms"]:
        n = len(find_literal(text, item["term"]))
        cap = item["per_chapter"]
        if n > cap * 2:
            quota_bad += 1
        elif n > cap:
            quota_warn += 1
        if n:
            quota_rows.append((item["term"], n, cap))
    q_level = "FAIL" if quota_bad else ("WARN" if quota_warn else "PASS")
    if quota_bad:
        hard_hits += 1
    elif quota_warn:
        warns += 1
    rows.append(("口水词限流", quota_bad + quota_warn, "单条≤配额×2", q_level))

    # 6 AI 副词密度
    adv = []
    for w in cfg["ai_adverbs"]["words"]:
        adv.extend(find_literal(text, w))
    adv_density = len(adv) / per_k
    adv_level = "PASS"
    if adv_density > cfg["ai_adverbs"]["per_1000"] * 1.5:
        adv_level = "FAIL"
        hard_hits += 1
    elif adv_density > cfg["ai_adverbs"]["per_1000"]:
        adv_level = "WARN"
        warns += 1
    rows.append(("AI 高频副词", round(adv_density, 2), "≤%.1f/千字" % cfg["ai_adverbs"]["per_1000"], adv_level))

    # 7 章末升华
    tail = text[-160:]
    end_hits = []
    for p in cfg["ending"]["patterns"]:
        if re.search(p, tail):
            end_hits.append(p)
    end_level = "WARN" if end_hits else "PASS"
    if end_hits:
        warns += 1
    rows.append(("章末总结升华", len(end_hits), "0", end_level))

    verdict = "FAIL" if hard_hits else ("WARN" if warns else "PASS")

    detail = []
    for h in hits + ph + tone_hits + emo_hits:
        detail.append(h)
    detail.sort(key=lambda x: x["line"])

    out_dir = args.out or os.path.dirname(os.path.abspath(args.draft))
    os.makedirs(out_dir, exist_ok=True)
    md_path = os.path.join(out_dir, "负向清单检查.md")
    json_path = os.path.join(out_dir, "负向清单检查.json")

    lines = []
    lines.append("# 负向清单检查 · %s" % os.path.basename(args.draft))
    lines.append("")
    lines.append("> 生成：%s ｜ 字数（去空白）：%d ｜ 判定：**%s**" % (now_iso(), total, verdict))
    lines.append("> 逻辑：模仿文风先禁掉不该出现的。硬禁用命中即 FAIL；腔调/副词超密度记 WARN。")
    lines.append("")
    lines.append("## 一、总表")
    lines.append("")
    lines.append("| 项目 | 命中 | 上限 | 结果 |")
    lines.append("|---|---:|---|---|")
    for name, n, cap, lv in rows:
        flag = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}[lv]
        lines.append("| %s | %s | %s | %s %s |" % (name, n, cap, flag, lv))
    lines.append("")
    if detail:
        lines.append("## 二、逐条命中")
        lines.append("")
        lines.append("| 行 | 类型 | 命中 |")
        lines.append("|---:|---|---|")
        for d in detail[:60]:
            lines.append("| %d | %s | %s |" % (d["line"], d["kind"], d["term"].replace("|", "\\|")))
        lines.append("")
    if quota_rows:
        lines.append("## 三、口水词用量")
        lines.append("")
        lines.append("| 词 | 本章次数 | 配额 |")
        lines.append("|---|---:|---:|")
        for t, n, cap in quota_rows:
            lines.append("| %s | %d | %d |" % (t, n, cap))
        lines.append("")
    lines.append("## 四、改法")
    lines.append("")
    if verdict == "PASS":
        lines.append("- 硬项全过。继续看**腔调**：有没有“解释情绪”“替读者总结”的句子，有就删。")
    else:
        if hits:
            lines.append("- 禁用词：直接换成人话动作。例：不写“他眼中闪过一抹复杂”，写“他把刀往桌上一放”。")
        if ph:
            lines.append("- AI 套路：整句删掉重写，不要改几个字（瞳孔、嘴角、呼吸、恐怖如斯都是重灾区）。")
        if tone_hits:
            lines.append("- 文青腔/说教腔：把“意义/道理/命运”类句子全删；要留就留在一个具体物件上（刀、碗、门）。")
        if emo_hits:
            lines.append("- 情感说明书：改成身体反应 + 一个动作（咬碎牙、把药塞过去、转身就走）。")
        if quota_bad or quota_warn:
            lines.append("- 口水词：每章最多留 2 处，且必须后面接动作，不许连着用。")
        if adv_density > cfg["ai_adverbs"]["per_1000"]:
            lines.append("- AI 副词：删一半“缓缓/微微/淡淡/仿佛/不禁”，换成具体动作或直接删。")
        if end_hits:
            lines.append("- 章末：删掉总结句，改成一个新麻烦、一句狠话或一个动作结果。")
    lines.append("")
    lines.append("## 五、桥段自测（不判分）")
    lines.append("")
    lines.append("同一题材开新书时，下列组合不要复用；出现即人工复核：")
    lines.append("")
    for it in cfg["bridge_ban"]["items"]:
        lines.append("- " + it)
    lines.append("")

    wr_text(md_path, "\n".join(lines))
    wr_json(json_path, {
        "schema": "novel-direction/drills-banlist-report",
        "generated_at": now_iso(),
        "draft": os.path.abspath(args.draft),
        "chars": total,
        "verdict": verdict,
        "hard_hits": hard_hits,
        "warns": warns,
        "rows": [{"item": r[0], "hits": r[1], "cap": str(r[2]), "level": r[3]} for r in rows],
        "detail": detail,
        "quota": [{"term": t, "count": n, "cap": c} for t, n, c in quota_rows],
    })

    icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}[verdict]
    print("%s 负向清单：%s ｜ 硬命中 %d ｜ 警告 %d ｜ %d 字" % (icon, verdict, hard_hits, warns, total))
    print("输出：%s" % md_path)
    if verdict == "FAIL" or (args.strict and verdict == "WARN"):
        return 2
    return 0


# ---------------------------------------------------------------- 双盲 ABX

def blocks(path, target):
    text = strip_markdown(read_text(path))
    out, buf, size = [], [], 0
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        buf.append(s)
        size += cn_len(s)
        if size >= target:
            # 保留段内换行：段落节奏本身是被辨识的特征，不能抹平
            out.append("\n".join(buf))
            buf, size = [], 0
    if buf:
        out.append("\n".join(buf))
    return [b for b in out if cn_len(b) >= target * 0.45]


def pick_pair(src_blocks, draft_blocks, rng, used):
    for _ in range(6):
        s = rng.choice(src_blocks)
        cands = [(abs(cn_len(d) - cn_len(s)), j) for j, d in enumerate(draft_blocks) if j not in used]
        if not cands:
            break
        cands.sort()
        diff, j = cands[0]
        if diff <= max(60, cn_len(s) * 0.5):
            used.add(j)
            return s, draft_blocks[j]
    return None, None


ABX_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>双盲辨识测试 · 你写得像不像</title>
<style>
:root{--bg:#0f1115;--card:#191d24;--line:#2a303a;--txt:#e8ecf1;--sub:#93a1b3;--acc:#e8b44a;--ok:#3fbf7f;--bad:#ef5f5f}
*{box-sizing:border-box}
body{margin:0;background:linear-gradient(180deg,#12151b,#0b0d11 60%);color:var(--txt);font:16px/1.75 "PingFang SC","Microsoft YaHei",system-ui,sans-serif}
.wrap{max-width:860px;margin:0 auto;padding:28px 18px 80px}
h1{font-size:22px;margin:0 0 6px}
.sub{color:var(--sub);font-size:13px;margin-bottom:18px}
.tip{background:#1b2029;border:1px solid var(--line);border-left:3px solid var(--acc);padding:12px 14px;border-radius:8px;font-size:14px;color:#c8d2df;margin-bottom:22px}
.q{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:16px 0}
.q h3{font-size:15px;margin:0 0 12px;color:var(--acc)}
.opt{cursor:pointer;border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:10px 0;background:#12161c;transition:.15s}
.opt:hover{border-color:#3d4757;background:#151a21}
.opt.sel{border-color:var(--acc);background:#1d1a10}
.opt .tag{display:inline-block;width:26px;height:26px;line-height:26px;text-align:center;border-radius:50%;background:#232a34;color:var(--sub);font-size:13px;margin-right:8px}
.opt.sel .tag{background:var(--acc);color:#151515;font-weight:700}
.bar{position:sticky;bottom:0;background:#0d1015ee;backdrop-filter:blur(6px);padding:12px 0;border-top:1px solid var(--line);margin-top:26px}
button{width:100%;padding:14px;border:0;border-radius:10px;background:var(--acc);color:#141414;font-size:16px;font-weight:700;cursor:pointer}
button:disabled{opacity:.45;cursor:not-allowed}
.res{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;margin-top:20px;display:none}
.res b{font-size:20px}
.right{color:var(--ok)} .wrong{color:var(--bad)}
.meta{color:var(--sub);font-size:12px;margin-top:10px}
</style>
</head>
<body>
<div class="wrap">
  <h1>🎭 双盲辨识测试</h1>
  <div class="sub">共 __N__ 题｜每题两段，一段是《__BOOK__》原文，一段是你的稿。凭语感选原文，别猜字数。</div>
  <div class="tip">怎么读结果：正确率越接近 50%，说明越难分辨（越像）；高于 75% 说明你的稿有明显破绽，去查句子长短、对白密度、有没有替读者总结。</div>
  <div id="qs"></div>
  <div class="bar"><button id="btn" disabled>提交并看结果</button></div>
  <div class="res" id="res"></div>
</div>
<script>
const ITEMS = __ITEMS__;
const META = __META__;
const KEY = JSON.parse(decodeURIComponent(escape(atob("__KEY__"))));
let picked = {};
const qs = document.getElementById("qs");
ITEMS.forEach((it, i) => {
  const d = document.createElement("div");
  d.className = "q";
  d.innerHTML = "<h3>第 " + (i+1) + " 题</h3>";
  ["A","B"].forEach(tag => {
    const o = document.createElement("div");
    o.className = "opt";
    o.dataset.i = i; o.dataset.v = tag;
    o.innerHTML = '<span class="tag">' + tag + '</span>' + it[tag].replace(/\\n/g,"<br>");
    o.onclick = () => {
      picked[i] = tag;
      d.querySelectorAll(".opt").forEach(x => x.classList.remove("sel"));
      o.classList.add("sel");
      document.getElementById("btn").disabled = Object.keys(picked).length !== ITEMS.length;
    };
    d.appendChild(o);
  });
  qs.appendChild(d);
});
document.getElementById("btn").onclick = () => {
  let right = 0;
  ITEMS.forEach((it,i) => { if (picked[i] === KEY.key[i]) right++; });
  const rate = Math.round(right / ITEMS.length * 100);
  let verdict, advice;
  if (rate <= 55) { verdict = "🏆 极佳：几乎分不出来"; advice = "参数和气质都对上了，可以把这一稿当基线样本，后面按它复制。"; }
  else if (rate <= 75) { verdict = "🙂 有破绽，但方向对"; advice = "看错题：多半是句子太整齐、对白太多或太少、章末爱总结。按错题对应的段改一轮。"; }
  else { verdict = "⚠️ 差距明显"; advice = "先别写长章。回到七参数和文戏武戏基线，把句长/对白/段落三项调回区间再测。"; }
  const res = document.getElementById("res");
  res.style.display = "block";

  // 结果落盘：localStorage + 页面标题 + 可复制的机器可读行，AI 可直接读取，不用截图
  const rec = {
    draft: META.draft, book: META.book, seed: META.seed, rounds: ITEMS.length,
    chars: META.chars, right: right, rate: rate, wrong: ITEMS.length - right,
    key: KEY.key, picked: picked, at: new Date().toISOString(),
    page: decodeURIComponent(location.pathname)
  };
  window.__abxResult = rec;
  let saved = "浏览器禁止自动存储（file:// 限制），请用下方复制按钮";
  try {
    localStorage.setItem("abx:" + META.draft + ":" + META.seed, JSON.stringify(rec));
    localStorage.setItem("abx:latest", JSON.stringify(rec));
    let all = [];
    try { all = JSON.parse(localStorage.getItem("abx:all") || "[]"); } catch (e2) { all = []; }
    all = all.filter(x => !(x.draft === rec.draft && String(x.seed) === String(rec.seed)));
    all.push(rec);
    localStorage.setItem("abx:all", JSON.stringify(all));
    saved = "已自动保存到本机浏览器存储（abx:latest / abx:all），AI 可直接读取（无需截图）";
  } catch (e) {}
  document.title = "双盲 " + rate + "% (" + right + "/" + ITEMS.length + ") · seed" + META.seed + " · " + META.draft;

  const line = "ABX-RESULT " + JSON.stringify({draft: rec.draft, seed: rec.seed, rounds: rec.rounds, right: rec.right, rate: rec.rate});
  res.innerHTML = "<b>" + verdict + "</b><div class='meta'>正确率 " + rate + "%（" + right + "/" + ITEMS.length + "）｜seed " + META.seed + "｜" + META.draft + "</div><p>" + advice + "</p>"
    + "<div class='meta'>" + saved + "</div>"
    + "<div class='meta'>把结果记进 双盲记录.md；每卷再测一次，看曲线是不是往下走（越往下越像）。</div>"
    + "<pre id='rec' style='white-space:pre-wrap;background:#0f1218;border:1px solid #2a303a;border-radius:8px;padding:10px;font-size:12px;color:#93a1b3;overflow:auto'>" + line + "</pre>"
    + "<button id='copy' style='margin-top:8px;background:#232a34;color:#e8ecf1;font-size:14px'>复制这一行发给 AI</button>";
  document.getElementById("copy").onclick = () => {
    const txt = document.getElementById("rec").textContent;
    if (navigator.clipboard) { navigator.clipboard.writeText(txt).then(() => { document.getElementById("copy").textContent = "已复制"; }); }
  };
  window.scrollTo({top: document.body.scrollHeight, behavior: "smooth"});
};
</script>
</body>
</html>
"""


def cmd_abx(args):
    drafts = args.draft if isinstance(args.draft, list) else [args.draft]
    for d in drafts:
        if not os.path.isfile(d):
            print("错误：找不到你的稿：%s" % d)
            return 2
    if not os.path.isfile(args.source):
        print("错误：找不到原文：%s" % args.source)
        return 2
    src = blocks(args.source, args.chars)
    drf = []
    for d in drafts:
        drf.extend(blocks(d, args.chars))
    if len(src) < 2 or len(drf) < 2:
        print("错误：可用段落不足（原文 %d 段 / 你的稿 %d 段），把 --chars 调小" % (len(src), len(drf)))
        return 2

    rng = random.Random(args.seed)
    used, items, key = set(), [], []
    for _ in range(args.rounds):
        s, d = pick_pair(src, drf, rng, used)
        if s is None:
            break
        if rng.random() < 0.5:
            items.append({"A": html.escape(s).replace("\n", "<br>"), "B": html.escape(d).replace("\n", "<br>")})
            key.append("A")
        else:
            items.append({"A": html.escape(d).replace("\n", "<br>"), "B": html.escape(s).replace("\n", "<br>")})
            key.append("B")

    if not items:
        print("错误：没能配出可比段落，试试 --chars 160")
        return 2

    payload = json.dumps({"key": key, "rounds": len(items)}, ensure_ascii=False)
    b64 = base64.b64encode(payload.encode("utf-8")).decode("ascii")
    book = os.path.splitext(os.path.basename(args.source))[0]

    meta = {
        "draft": os.path.splitext(os.path.basename(drafts[0]))[0],
        "book": book, "seed": args.seed, "chars": args.chars, "generatedAt": now_iso(),
    }
    page = (ABX_HTML.replace("__ITEMS__", json.dumps(items, ensure_ascii=False))
            .replace("__KEY__", b64)
            .replace("__META__", json.dumps(meta, ensure_ascii=False))
            .replace("__N__", str(len(items)))
            .replace("__BOOK__", html.escape(book)))

    out_dir = args.out or os.path.dirname(os.path.abspath(drafts[0]))
    os.makedirs(out_dir, exist_ok=True)
    html_path = os.path.join(out_dir, "双盲测试.html")
    key_path = os.path.join(out_dir, "双盲答案-勿先看.json")
    md_path = os.path.join(out_dir, "双盲测试说明.md")

    wr_text(html_path, page)
    wr_json(key_path, {
        "schema": "novel-direction/drills-abx-key",
        "generated_at": now_iso(),
        "book": book,
        "rounds": len(items),
        "key": key,
        "note": "A/B 哪一个是原文；答题时不要打开本文件，否则测试失效。",
        "segments": [{"round": i + 1, "source_is": key[i]} for i in range(len(key))],
    })
    wr_text(md_path, "\n".join([
        "# 双盲辨识测试 · 说明",
        "",
        "> 生成：%s ｜ 题量：%d ｜ 每段约 %d 字" % (now_iso(), len(items), args.chars),
        "",
        "## 怎么用",
        "",
        "1. 双击 `双盲测试.html`，用浏览器打开（手机也能开）。",
        "2. 每题两段，一段是《%s》原文，一段是你的稿；凭语感选原文。" % book,
        "3. 提交后页面直接给正确率与结论；把结果抄到 `双盲记录.md`。",
        "",
        "## 怎么读分数",
        "",
        "| 正确率 | 含义 | 动作 |",
        "|---|---|---|",
        "| ≤55% | 几乎分不出来 | 这稿可当基线，后面照它复制 |",
        "| 56–75% | 有破绽 | 看错题：句长、对白密度、章末总结 |",
        "| >75% | 差距明显 | 回七参数和文戏武戏基线，调完再测 |",
        "",
        "## 注意",
        "",
        "- `双盲答案-勿先看.json` 是答案，测完再开；提前看会让测试失效。",
        "- 原文段落只在本机做对照，不对外传播、不再利用。",
        "",
    ]))
    print("✅ 双盲测试：%d 题 ｜ 每段约 %d 字" % (len(items), args.chars))
    print("打开：%s" % html_path)
    print("答案：%s（测完再看）" % key_path)
    return 0


# ---------------------------------------------------------------- 声纹盲写

QUOTE_RE = re.compile(r"[“「]([^”」]{1,200})[”」]")


def load_roles(project):
    data = rd_json(os.path.join(project, "roles", "roles.json"), default=None)
    if not data:
        return []
    roles = data.get("roles", [])
    return roles if isinstance(roles, list) else []


def role_voice(role):
    return role.get("voice", {}) or {}


def cmd_voice_drill(args):
    scenarios = (rd_json(SCENARIO_PATH, default={}) or {}).get("scenarios", [])
    roles = load_roles(args.project)
    if not roles:
        print("错误：%s 下没有 roles/roles.json" % args.project)
        return 2

    if args.list or not args.character:
        print("可练角色（%d）：" % len(roles))
        for r in roles:
            v = role_voice(r)
            prof = v.get("profile", {}) or {}
            st = prof.get("sentence_stats", {}) or {}
            print("  %-6s 句长 %-5s ｜ %s" % (r.get("name", "?"), st.get("avg_chars") or "—", (v.get("summary") or "")[:46]))
        print("\n用法：voice-drill <角色名> --project <拆解项目> --out <目录>")
        print("      voice-drill <角色名> --check <你的稿> --project <拆解项目>")
        return 0

    role = next((r for r in roles if r.get("name") == args.character), None)
    if role is None:
        print("错误：没有角色 %s（可用：%s）" % (args.character, "、".join(r.get("name", "") for r in roles)))
        return 2

    v = role_voice(role)
    prof = v.get("profile", {}) or {}
    st = prof.get("sentence_stats", {}) or {}
    out_dir = args.out or os.path.join(os.path.dirname(os.path.abspath(args.project)), "声纹练笔")
    os.makedirs(out_dir, exist_ok=True)

    if args.check:
        text = read_text(args.check)
        lines = QUOTE_RE.findall(text)
        if not lines:
            print("错误：稿子里没找到引号对白（“…”或「…」）")
            return 2
        lens = [cn_len(x) for x in lines]
        avg = sum(lens) / len(lens)
        short = sum(1 for n in lens if n <= 6) / len(lens)
        singles = sum(1 for n in lens if n <= 4) / len(lens)
        q = sum(1 for x in lines if "？" in x) / len(lines)
        ex = sum(1 for x in lines if "！" in x) / len(lines)
        target = st.get("avg_chars")
        avoids = prof.get("avoids", []) or []
        avoid_hits = [a for a in avoids if a and a in text]
        tics = []
        for t in (prof.get("tics") or []):
            core = re.sub(r"（.*?）|\(.*?\)", "", t).strip("「」“”　 ")
            core = core.strip("。！？、；： ")
            if core and len(core) <= 6:
                tics.append(core)
        tic_hits = [t for t in tics if t in text]

        score, notes = 0, []
        if target:
            diff = abs(avg - target)
            s1 = 30 if diff <= 4 else (18 if diff <= 7 else 8)
            score += s1
            notes.append(("平均句长", "实测 %.1f 字 / 目标 %s 字（%s）" % (
                avg, target, "达标" if s1 == 30 else ("偏差大" if s1 == 8 else "略偏")), s1))
        else:
            score += 15
            notes.append(("平均句长", "档案缺数据，给基准分", 15))
        s2 = 20 if short >= 0.35 else int(20 * short / 0.35)
        score += s2
        notes.append(("短句率（≤6 字）", "%.0f%%（目标 ≥35%%）" % (short * 100), s2))
        s3 = 15 if (q + ex) / 2 >= 0.25 else int(15 * (q + ex) / 0.5)
        s3 = min(s3, 15)
        score += s3
        notes.append(("问号/感叹占比", "问 %.0f%% / 叹 %.0f%%" % (q * 100, ex * 100), s3))
        s4 = 15 if tic_hits else 0
        score += s4
        notes.append(("口癖命中", "、".join(tic_hits) if tic_hits else "无（参考分，新书可放过）", s4))
        s5 = 20 if not avoid_hits else max(0, 20 - 10 * len(avoid_hits))
        score += s5
        notes.append(("禁用句（OOC 红线）", "、".join(avoid_hits) if avoid_hits else "无", s5))

        verdict = "OOC 风险" if avoid_hits else ("可用" if score >= 70 else "需改")
        md = [
            "# 声纹体检 · %s" % role.get("name"),
            "",
            "> 生成：%s ｜ 对白 %d 句 ｜ 得分 %d/100 ｜ 结论：**%s**" % (now_iso(), len(lines), score, verdict),
            "",
            "## 明细",
            "",
            "| 项 | 结果 | 得分 |",
            "|---|---|---:|",
        ] + ["| %s | %s | %s |" % (n[0], n[1].replace("|", "\\|"), n[2]) for n in notes] + [
            "",
            "## 声纹卡摘录（写前复读）",
            "",
            "- 一句话声线：%s" % (v.get("summary") or "—"),
            "- 句长：%s" % (st.get("note") or "—"),
            "- 标点：%s" % (prof.get("punctuation") or "—"),
            "- 禁用：%s" % ("、".join(avoids) if avoids else "—"),
            "- 错位示例：%s" % (prof.get("wrong_voice") or "—"),
            "",
            "## 改法",
            "",
        ]
        if avoid_hits:
            md.append("- 说了这个角色绝不会说的话：%s → 改成动作或一句更短的话。" % "、".join(avoid_hits))
        if target and avg > target + 4:
            md.append("- 句长偏长：把最长那句拆两半，狠话压到两三个字单独成段。")
        elif target and avg < target - 4:
            md.append("- 句长偏短：两三句碎对白并成一句完整的话，别整段全是短句，节奏会散。")
        if short < 0.35:
            md.append("- 短句率不够：每个情绪转折处留一句 4–6 字单独成段。")
        if not tic_hits:
            md.append("- 口癖没出现：至少让角色在放松或发狠时露一次口癖，但要符合情境，别硬塞。")
        md_path = os.path.join(out_dir, "声纹体检-%s.md" % role.get("name"))
        wr_text(md_path, "\n".join(md + [""]))
        print("✅ 声纹体检：%s ｜ 得分 %d/100 ｜ %s" % (role.get("name"), score, verdict))
        print("输出：%s" % md_path)
        return 0

    # 出题
    rng = random.Random(args.seed)
    sc = rng.choice(scenarios)
    variants = prof.get("emotion_variants", {}) or {}
    v_lines = ["- %s：%s" % (k, val) for k, val in variants.items()]

    md = [
        "# 声纹盲写练笔 · %s" % role.get("name"),
        "",
        "> 生成：%s ｜ 情境：%s" % (now_iso(), sc.get("title")),
        "",
        "## 一、情境（只给你这个，不给台词）",
        "",
        sc.get("situation", ""),
        "",
        "## 二、任务",
        "",
        sc.get("task", ""),
        "",
        "## 三、这个角色此刻怎么说话（写前读）",
        "",
        "- 一句话声线：%s" % (v.get("summary") or "—"),
        "- 句长基准：%s 字（中位 %s），允许 ±4" % (st.get("avg_chars") or "—", st.get("median_chars") or "—"),
        "- 标点习惯：%s" % (prof.get("punctuation") or "—"),
        "- 自称/语域：%s" % json.dumps(prof.get("register", {}), ensure_ascii=False),
    ] + (v_lines or []) + [
        "",
        "## 四、绝对不许说（说了就是 OOC）",
        "",
    ] + ["- " + a for a in (prof.get("avoids") or ["（档案缺）"])] + [
        "",
        "## 五、考察点（写完自己打勾）",
        "",
    ] + ["- [ ] " + c for c in (sc.get("checkpoints") or [])] + [
        "",
        "## 六、自评表",
        "",
        "| 项 | 目标 | 实测 | 差在哪 |",
        "|---|---|---|---|",
        "| 平均句长 | %s 字 ±4 |  |  |" % (st.get("avg_chars") or "—"),
        "| 短句率（≤6 字） | ≥35% |  |  |",
        "| 问号/感叹占比 | ≥25% |  |  |",
        "| 口癖 | 至少 1 次 |  |  |",
        "| 禁用句 | 0 |  |  |",
        "",
        "## 七、写完怎么验",
        "",
        "```powershell",
        "python -X utf8 scripts\\style_drills.py voice-drill %s --project <拆解项目> --check <你的稿> --out <目录>" % role.get("name"),
        "```",
        "",
        "> 练 20 组再写正文：主角、反派、长辈、损友各 5 组。",
        "",
    ]
    name = "声纹练笔-%s-%d.md" % (role.get("name"), args.seed % 1000)
    md_path = os.path.join(out_dir, name)
    wr_text(md_path, "\n".join(md))
    print("✅ 出题：%s × %s" % (role.get("name"), sc.get("title")))
    print("输出：%s" % md_path)
    return 0


# ---------------------------------------------------------------- 开写闸（双闸合流）

def binom_leq(n, k):
    """二项分布 P(X<=k)，p=0.5，纯手算，无依赖。"""
    if k < 0:
        return 0.0
    total = 2 ** n
    s = sum(_comb(n, i) for i in range(0, min(k, n) + 1))
    return s / total


def _comb(n, k):
    r = 1
    for i in range(k):
        r = r * (n - i) // (i + 1)
    return r


def gate_verdict(spec, rate, rounds, history, seed):
    """返回 (档位, 结论, 下一步, 退出码)。history 为同一稿的历史轮次列表。"""
    if spec is not None and spec < 95:
        return "BLOCK", "参数未过（spec %s < 95）" % spec, "先修稿再谈像不像；双盲现在测了也没意义。", 2
    if rounds < 16:
        return "WARN", "样本偏小（%d 题）" % rounds, "把 `--rounds` 提到 20（多章合并），否则 8 题的正确率误差可达 ±34%。", 0
    if rate <= 30:
        return "PASS", "优秀基线", "这稿可以当模板，后面按它复制；每卷首章再抽测一次防漂移。", 0
    if rate <= 45:
        qual = [(h.get("seed"), h.get("rate")) for h in history if h.get("rate", 100) <= 45]
        qual.append((seed, rate))
        seeds = {s for s, _ in qual}
        rates = [r for _, r in qual]
        if len(seeds) >= 2 and max(rates) <= 45 and sum(rates) / len(rates) <= 42:
            return "PASS", "双轮达标（平均 %.1f%%）" % (sum(rates) / len(rates)), "两套题都 ≤45% 且平均 ≤42%，过闸，可以开写。", 0
        if len(seeds) >= 2:
            return "REVISE", "两轮偏松（平均 %.1f%%）" % (sum(rates) / len(rates)), "平均超过 42%，按错题补一轮再测。", 1
        return "RETEST", "达标一轮，需换 seed 复测", "同一稿换 `--seed` 再测一轮，两轮都 ≤45% 且平均 ≤42% 才算过。", 1
    if rate <= 60:
        return "RETEST", "中间区间", "按错题改一轮再测；连续 3 轮停在这里就改稿，不要继续刷题。", 1
    if rate <= 75:
        return "REVISE", "有破绽", "查错题：标点（感叹号）、对白提示语、心理直说、数字密度、段长。", 1
    return "FAIL", "差距明显", "停写。回 banlist + 七参数，按 5 轴诊断逐项改。", 2


def write_curve(log_path):
    """把全部轮次重新生成一张曲线表（双盲曲线.md），AI/人都不用再手抄。"""
    log_path = os.path.abspath(log_path)
    data = rd_json(log_path, default=None) or {"attempts": []}
    rows = sorted(data.get("attempts", []), key=lambda a: a.get("at", ""))
    md = [
        "# 双盲曲线（自动生成，勿手改）",
        "",
        "> 由 `style_drills.py gate` 自动写入；数据源：`%s`。" % os.path.basename(log_path),
        "> 判据：`spec ≥95` 且 两轮不同 seed 都 ≤45%、平均 ≤42% 才算过闸。正确率越接近 50% 越像。",
        "",
        "| # | 时间 | 稿 | seed | 题量 | 正确率 | 档位 | 结论 |",
        "|---:|---|---|---:|---:|---:|---|---|",
    ]
    for i, a in enumerate(rows, 1):
        md.append("| %d | %s | %s | %s | %s | **%s%%** | %s | %s |" % (
            i, a.get("at", "").replace("T"," ")[5:16], a.get("draft", ""), a.get("seed", ""),
            a.get("rounds", ""), a.get("rate", ""), a.get("band", ""), a.get("verdict", "")))
    if rows:
        md += ["", "## 曲线（一条竖线一列，越靠 50 越像）", "", "```"]
        for a in rows:
            rate = float(a.get("rate") or 0)
            pos = int(round(rate / 100 * 40))
            md.append("%-28s %5s%%  %s|" % ((a.get("draft", "")[:28]), a.get("rate"), " " * pos))
        md.append("```")
        md += ["", "## 按稿汇总", "", "| 稿 | 轮次 | 各轮正确率 | 平均 | 是否过闸 |", "|---|---:|---|---:|---|"]
        drafts = []
        for a in rows:
            if a.get("draft") not in drafts:
                drafts.append(a.get("draft"))
        for d in drafts:
            got = [a for a in rows if a.get("draft") == d]
            rates = [float(a.get("rate") or 0) for a in got]
            passed = "PASS" if any(a.get("band") == "PASS" for a in got) else ("—")
            md.append("| %s | %d | %s | %.1f%% | %s |" % (
                d, len(got), " / ".join("%g%%" % r for r in rates), sum(rates) / len(rates), passed))
    wr_text(os.path.join(os.path.dirname(log_path), "双盲曲线.md"), "\n".join(md) + "\n")


def cmd_curve(args):
    write_curve(args.log)
    p = os.path.join(os.path.dirname(os.path.abspath(args.log)), "双盲曲线.md")
    print("✅ 曲线已重建：%s" % p)
    return 0


def gate_run(log_path, spec, rate, rounds, draft, seed):
    """落盘一次判定，返回 (band, verdict, nxt, code, attempts_now)。"""
    log_path = os.path.abspath(log_path)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    data = rd_json(log_path, default=None) or {
        "schema": "novel-direction/drills-gate-log",
        "rule": "spec>=95 且 两轮不同 seed 均 <=45% 且平均 <=42%",
        "attempts": [],
    }
    history = [a for a in data["attempts"] if a.get("draft") == draft]
    attempts_now = len(history) + 1

    # 同稿同 seed 重测：只算稳定性复测，不开新一轮、不翻前轮判定
    same_seed = [a for a in history if str(a.get("seed")) == str(seed)]
    if same_seed:
        prev = float(same_seed[-1].get("rate") or 0)
        diff_q = int(round(rate * rounds / 100.0) - round(prev * rounds / 100.0))
        band = "REPEAT"
        verdict = "同卷重测（%g%% → %g%%，差 %+d 题 / %+g pp）" % (prev, rate, diff_q, rate - prev)
        nxt = "同页重测只说明作答稳定性，不能算新一轮；要定案请换新 seed 出新题。"
        code = 1
        data["attempts"].append({
            "at": now_iso(), "draft": draft, "seed": seed, "spec": spec,
            "rounds": rounds, "rate": rate, "band": band, "verdict": verdict,
            "next": nxt, "attempt_no": attempts_now, "repeat_of": same_seed[-1].get("at"),
        })
        data["updated_at"] = now_iso()
        wr_json(log_path, data)
        write_curve(log_path)
        return band, verdict, nxt, code, attempts_now

    band, verdict, nxt, code = gate_verdict(spec, rate, rounds, history, seed)

    if band in ("RETEST", "REVISE", "FAIL") and attempts_now >= 3:
        band = "STOP"
        nxt = "同一稿已测 %d 轮仍不过：停止刷题，改稿再测（继续测只会消耗运气，不会让稿子变像）。" % attempts_now
        code = 2

    data["attempts"].append({
        "at": now_iso(), "draft": draft, "seed": seed,
        "spec": spec, "rounds": rounds, "rate": rate,
        "band": band, "verdict": verdict, "next": nxt, "attempt_no": attempts_now,
    })
    data["updated_at"] = now_iso()
    wr_json(log_path, data)
    write_curve(log_path)
    return band, verdict, nxt, code, attempts_now


def write_gate_report(log_path, draft, spec, rate, rounds, seed, band, verdict, nxt, attempts_now):
    log_path = os.path.abspath(log_path)
    data = rd_json(log_path, default={}) or {"attempts": []}
    luck = binom_leq(rounds, int(round(rounds * rate / 100.0))) if rounds <= 40 else None
    md = [
        "# 开写闸 · 双闸合流",
        "",
        "> %s ｜ 稿：%s ｜ seed=%s ｜ spec=%s ｜ %d 题 ｜ 正确率 %s%%" % (
            now_iso(), draft, seed, spec, rounds, rate),
        "",
        "## 判定",
        "",
        "| 项 | 值 |",
        "|---|---|",
        "| 档位 | **%s** |" % band,
        "| 结论 | %s |" % verdict,
        "| 下一步 | %s |" % nxt,
        "| 这是同一稿第几轮 | %d |" % attempts_now,
    ]
    if luck is not None:
        md.append("| 纯靠猜能拿到这个成绩的概率 | %.1f%% |" % (luck * 100))
    md += [
        "",
        "## 规则",
        "",
        "1. `spec ≥95` 才看双盲；参数没到先修稿。",
        "2. 题量 ≥16（正式章节合并到 20）：8–10 题的误差可达 ±34%，不足以下结论。",
        "3. 两轮不同 seed 都 `≤45%` 且平均 `≤42%` 才算 PASS；单轮 ≤40% 只是达标一轮。",
        "4. 同一稿最多测 3 轮；3 轮不过就改稿，不许继续刷题。",
        "5. 所有轮次都记录在此，不许只记最后一次。",
        "",
        "## 历史",
        "",
        "| # | 时间 | 稿 | seed | 题量 | 正确率 | 档位 |",
        "|---:|---|---|---:|---:|---:|---|",
    ]
    for i, a in enumerate([x for x in data["attempts"] if x.get("draft") == draft], 1):
        md.append("| %d | %s | %s | %s | %s | %s%% | %s |" % (
            i, a["at"].replace("T"," ")[5:16], a["draft"], a["seed"], a["rounds"], a["rate"], a["band"]))
    wr_text(os.path.join(os.path.dirname(log_path), "开写闸结果.md"), "\n".join(md) + "\n")


def cmd_gate(args):
    icon = {"PASS": "✅", "RETEST": "🔁", "REVISE": "⚠️", "FAIL": "❌", "STOP": "🛑", "BLOCK": "⛔", "WARN": "ℹ️", "REPEAT": "🔂"}

    # 从浏览器结果文件/字面 JSON 直接入库（免截图）
    if args.from_json:
        raw = args.from_json
        if os.path.isfile(raw):
            payload = rd_json(raw, default=None)
            if payload is None:
                with open(raw, "r", encoding="utf-8") as f:
                    payload = json.load(f)
        else:
            payload = json.loads(raw)
        recs = payload if isinstance(payload, list) else [payload]
        last = None
        for r in recs:
            rec_rate = r.get("rate", r.get("correct_rate"))
            rec_rounds = r.get("rounds", r.get("total"))
            if rec_rate is None or rec_rounds is None:
                print("错误：结果缺少 rate/rounds 字段：%s" % json.dumps(r, ensure_ascii=False)[:120])
                return 2
            spec = r.get("spec", args.spec)
            draft = r.get("draft") or args.draft
            seed = int(r.get("seed") or args.seed)
            band, verdict, nxt, code, att = gate_run(args.log, spec, float(rec_rate), int(rec_rounds), draft, seed)
            if band != "REPEAT":
                write_gate_report(args.log, draft, spec, float(rec_rate), int(rec_rounds), seed, band, verdict, nxt, att)
            print("%s %s ｜ %s ｜ %s%%（%d 题, seed %s）→ %s" % (
                icon.get(band, "•"), draft, verdict, rec_rate, rec_rounds, seed, band))
            last = code
        print("下一步：%s" % nxt)
        print("记录：%s" % os.path.abspath(args.log))
        return last or 0

    if args.rate is None:
        print("错误：要么给 --rate，要么用 --from-json 传入浏览器结果")
        return 2
    band, verdict, nxt, code, att = gate_run(args.log, args.spec, args.rate, args.rounds, args.draft, args.seed)
    write_gate_report(args.log, args.draft, args.spec, args.rate, args.rounds, args.seed, band, verdict, nxt, att)
    print("%s 开写闸：%s ｜ %s" % (icon.get(band, "•"), band, verdict))
    print("下一步：" + nxt)
    print("记录：%s" % os.path.abspath(args.log))
    return code


# ---------------------------------------------------------------- CLI

def build_parser():
    p = argparse.ArgumentParser(
        prog="style_drills.py",
        description="三道风格训练/门禁：负向清单 / 双盲测试 / 声纹盲写（零依赖）",
    )
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("banlist", help="负向清单门禁：禁用词/AI套路/腔调/口水词/章末升华")
    s.add_argument("--draft", required=True, help="要检查的稿（md/txt）")
    s.add_argument("--project", default="", help="拆解项目目录（读 project.json 的禁用词）")
    s.add_argument("--out", default="", help="输出目录，默认放在稿子旁边")
    s.add_argument("--strict", action="store_true", help="有 WARN 也返回 2")
    s.set_defaults(func=cmd_banlist)

    s = sub.add_parser("abx", help="双盲辨识测试：生成 A/B 混排测验页")
    s.add_argument("--draft", required=True, nargs="+", help="你的稿（md/txt），可给多个文件凑够题量")
    s.add_argument("--source", required=True, help="对标原文 txt")
    s.add_argument("--rounds", type=int, default=5, help="题量，默认 5 题")
    s.add_argument("--chars", type=int, default=200, help="每段目标字数，默认 200")
    s.add_argument("--seed", type=int, default=7, help="随机种子，换个数字换一套题")
    s.add_argument("--out", default="", help="输出目录")
    s.set_defaults(func=cmd_abx)

    s = sub.add_parser("gate", help="开写闸：双闸合流判定（spec + 双盲正确率 + 复测防运气）")
    s.add_argument("--spec", type=float, default=None, help="七参数验货拟合分（缺省视为未测）")
    s.add_argument("--rate", type=float, default=None, help="本次双盲正确率（百分数，如 38）")
    s.add_argument("--rounds", type=int, default=16, help="本次题量，默认 16")
    s.add_argument("--draft", default="当前稿", help="稿子标识，用于统计同一稿测了几轮")
    s.add_argument("--seed", type=int, default=0, help="本次用的 seed")
    s.add_argument("--log", default="双盲记录.json", help="记录文件路径")
    s.add_argument("--from-json", default="", dest="from_json",
                   help="直接读双盲页保存的结果 JSON（文件路径、或 ABX-RESULT 后半段字面量），免手抄")
    s.set_defaults(func=cmd_gate)

    s = sub.add_parser("curve", help="从记录文件重建双盲曲线表（改动记录后手动刷一次）")
    s.add_argument("--log", default="双盲记录.json", help="记录文件路径")
    s.set_defaults(func=cmd_curve)

    s = sub.add_parser("voice-drill", help="声纹盲写训练：出题 / 体检")
    s.add_argument("character", nargs="?", default="", help="角色名，如 江寒")
    s.add_argument("--project", required=True, help="拆解项目目录（读 roles/roles.json）")
    s.add_argument("--list", action="store_true", help="列出可练角色")
    s.add_argument("--check", default="", help="体检一稿对白，传文件路径")
    s.add_argument("--seed", type=int, default=7, help="抽题种子")
    s.add_argument("--out", default="", help="输出目录")
    s.set_defaults(func=cmd_voice_drill)
    return p


def main():
    ensure_utf8()
    parser = build_parser()
    args = parser.parse_args()
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
