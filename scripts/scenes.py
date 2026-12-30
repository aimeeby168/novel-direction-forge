# -*- coding: utf-8 -*-
"""文戏 / 武戏采样器：从原作 txt 里切场景、分类、量指纹，产出可照抄的两张基线卡。

用法：
    python -X utf8 scenes.py --txt "原作.txt" --out "立项目录" [--chars 400000] [--top 6]
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime

QUOTE_RE = re.compile(r'[“"]([^”"]{0,200})[”"]')
SENT_RE = re.compile(r'[^。！？!?…\n]{1,120}[。！？!?…]+')
H2 = re.compile(r'^\s*(第[0-9零一二三四五六七八九十百千]+[章节回]|序章|楔子)')

FIGHT_VERBS = ("劈", "斩", "砍", "轰", "撞", "踢", "拳", "掌", "刀", "剑", "枪", "闪", "扑", "抓",
               "撕", "崩", "炸", "爆", "吐血", "倒飞", "闷哼", "格挡", "横扫", "贯穿", "掐", "掐住",
               "踹", "撞飞", "劈下", "刺", "挑", "震", "碎", "血")
MIND_WORDS = ("心里", "心想", "觉得", "忽然明白", "沉默", "笑", "点头", "摇头", "皱眉", "叹气",
              "盯", "看", "问", "说", "道：", "道“")


def read_text(path, limit_chars):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read(limit_chars)


def paragraphs(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or H2.match(line):
            continue
        out.append(line)
    return out


def build_scenes(paras, target=900):
    scenes, buf, size = [], [], 0
    for p in paras:
        buf.append(p)
        size += len(p)
        if size >= target:
            scenes.append(buf)
            buf, size = [], 0
    if len(buf) > 3:
        scenes.append(buf)
    return scenes


def finger(scene):
    text = "\n".join(scene)
    total = len(text) or 1
    dlg = sum(len(m) for m in QUOTE_RE.findall(text))
    sents = SENT_RE.findall(text)
    slens = [len(s) for s in sents] or [0]
    verbs = sum(text.count(v) for v in FIGHT_VERBS)
    minds = sum(text.count(w) for w in MIND_WORDS)
    short = sum(1 for s in slens if s <= 8)
    return {
        "chars": len(text),
        "paras": len(scene),
        "para_mean": round(len(text) / max(len(scene), 1), 1),
        "sent_mean": round(sum(slens) / max(len(slens), 1), 1),
        "sent_min": min(slens),
        "short_ratio": round(short / max(len(slens), 1), 3),
        "dialogue_ratio": round(dlg / total, 3),
        "fight_density": round(verbs / total * 1000, 1),
        "mind_density": round(minds / total * 1000, 1),
        "excl_ratio": round((text.count("！") + text.count("？")) / max(len(sents), 1), 3),
        "_text": text,
    }


def pct(values, q):
    if not values:
        return 0
    vals = sorted(values)
    k = min(int(len(vals) * q), len(vals) - 1)
    return vals[k]


def classify_all(scored):
    """阈值按本书自己的分布定，不用绝对值——每本书的动词密度差很多。"""
    fd = [x["f"]["fight_density"] for x in scored]
    dr = [x["f"]["dialogue_ratio"] for x in scored]
    fight_cut = pct(fd, 0.80)
    talk_cut = pct(dr, 0.65)
    for x in scored:
        f = x["f"]
        if f["fight_density"] >= fight_cut and f["dialogue_ratio"] < 0.40:
            x["kind"], x["score"] = "武戏", round(f["fight_density"] * 1.0 + f["short_ratio"] * 30, 1)
        elif f["dialogue_ratio"] >= talk_cut:
            x["kind"], x["score"] = "文戏", round(f["dialogue_ratio"] * 100 + f["mind_density"] * 0.4, 1)
        else:
            x["kind"], x["score"] = "叙述", 0.0
    return scored


def beats(text, n=5):
    """把一段戏按字数均分 n 拍，返回每拍字数与末句。"""
    size = max(len(text) // n, 1)
    out = []
    for i in range(n):
        chunk = text[i * size:(i + 1) * size] if i < n - 1 else text[i * size:]
        tail = SENT_RE.findall(chunk)
        out.append({"chars": len(chunk), "tail": (tail[-1][:40] if tail else "")})
    return out


def summarize(items, label):
    if not items:
        return None
    keys = ("chars", "paras", "para_mean", "sent_mean", "sent_min",
            "short_ratio", "dialogue_ratio", "fight_density", "mind_density", "excl_ratio")
    out = {k: round(sum(i["f"][k] for i in items) / len(items), 3) for k in keys}
    out["label"] = label
    out["samples"] = len(items)
    return out


def main():
    ap = argparse.ArgumentParser(description="文戏/武戏采样")
    ap.add_argument("--txt", required=True, help="原作全文 txt")
    ap.add_argument("--out", required=True, help="输出目录（通常填立项目录）")
    ap.add_argument("--chars", type=int, default=400000, help="只读前面多少字，默认 40 万")
    ap.add_argument("--top", type=int, default=6, help="每类保留几段样本")
    args = ap.parse_args()

    text = read_text(args.txt, args.chars)
    scenes = [s for s in build_scenes(paragraphs(text)) if len("\n".join(s)) >= 300]
    if not scenes:
        print("[FAIL] 没切出场景，检查 txt 是否是纯文本正文")
        return 2

    scored = []
    for s in scenes:
        scored.append({"kind": "", "score": 0.0, "f": finger(s), "scene": s})
    scored = classify_all(scored)

    fight = sorted([x for x in scored if x["kind"] == "武戏"], key=lambda x: -x["score"])[: args.top]
    talk = sorted([x for x in scored if x["kind"] == "文戏"], key=lambda x: -x["score"])[: args.top]
    narr = [x for x in scored if x["kind"] == "叙述"]

    os.makedirs(args.out, exist_ok=True)
    samples_dir = os.path.join(args.out, "scene-samples")
    os.makedirs(samples_dir, exist_ok=True)

    def dump(items, tag):
        for i, it in enumerate(items, 1):
            path = os.path.join(samples_dir, f"{tag}-{i:02d}.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(f"> 原文样本 · 仅供结构与节奏参考，不许抄句\n\n")
                fh.write(it["f"]["_text"] + "\n")
        return [os.path.join("scene-samples", f"{tag}-{i:02d}.md") for i in range(1, len(items) + 1)]

    fight_files = dump(fight, "武戏")
    talk_files = dump(talk, "文戏")

    fight_sum = summarize(fight, "武戏")
    talk_sum = summarize(talk, "文戏")
    narr_sum = summarize(narr, "叙述")

    fight_beats = [beats(x["f"]["_text"]) for x in fight[:3]]
    talk_beats = [beats(x["f"]["_text"], 4) for x in talk[:3]]

    data = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_txt": os.path.abspath(args.txt),
        "scanned_chars": min(len(text), args.chars),
        "scenes": len(scenes),
        "counts": {"武戏": len([x for x in scored if x["kind"] == "武戏"]),
                   "文戏": len([x for x in scored if x["kind"] == "文戏"]),
                   "叙述": len(narr)},
        "summary": {"fight": fight_sum, "talk": talk_sum, "narr": narr_sum},
        "samples": {"fight": fight_files, "talk": talk_files},
        "beats": {"fight": fight_beats, "talk": talk_beats},
    }
    with open(os.path.join(args.out, "scenes.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)

    def row(label, s):
        if not s:
            return f"| {label} | — | — | — | — | — | — | — |"
        return (f"| {label} | {s['chars']:.0f} | {s['para_mean']} | {s['sent_mean']} | "
                f"{s['dialogue_ratio']*100:.0f}% | {s['fight_density']} | {s['mind_density']} | {s['short_ratio']*100:.0f}% |")

    md = ["# 文戏 / 武戏基线卡", "",
          f"> 采样：{os.path.basename(args.txt)} ｜ 扫描 {data['scanned_chars']} 字 ｜ 切出 {data['scenes']} 场 ｜ {data['generated_at']}", "",
          "## 1. 三类场景的指纹对照", "",
          "| 类型 | 均字数 | 均段长 | 均句长 | 对白比 | 动作词/千字 | 心理词/千字 | 短句比 |",
          "|---|---|---|---|---|---|---|---|",
          row("武戏", fight_sum), row("文戏", talk_sum), row("叙述", narr_sum), "",
          "## 2. 打法（照着做，不要照着抄）", "",
          "1. **看骨架**：先读样本的拍子，不看词。武戏五拍＝起势 / 第一次交换 / 吃亏 / 翻盘手段 / 结算；文戏四拍＝试探 / 加压 / 亮底 / 留钩。",
          "2. **对指标**：写完一段，用本卡片自查——武戏句长要明显低于全书均值、短句比高；文戏对白比要够、心理词别堆。",
          "3. **只改一处**：同一段写两版，只改一个变量（比如把句长压 30%），比两版的打击感，选强的。",
          "4. **不许抄句**：连续 12 字相同即红线，`originality.py` 会扫；学的是拍子和密度，不是词。", "",
          "## 3. 样本索引", "",
          "**武戏**：" + "、".join(f"[{i}]({p})" for i, p in enumerate(fight_files, 1)),
          "",
          "**文戏**：" + "、".join(f"[{i}]({p})" for i, p in enumerate(talk_files, 1)), "",
          "## 4. 拍子实测（前 3 段）", "",
          "| 段 | 一拍 | 二拍 | 三拍 | 四拍 | 五拍 |",
          "|---|---|---|---|---|---|"]
    for i, b in enumerate(fight_beats, 1):
        cells = " | ".join(str(x["chars"]) for x in b)
        md.append(f"| 武戏{i} | {cells} |")
    for i, b in enumerate(talk_beats, 1):
        cells = " | ".join(str(x["chars"]) for x in b) + " | —"
        md.append(f"| 文戏{i}（4 拍） | {cells} |")
    md += ["", "> 拍子字数告诉你在原文里哪一拍最长——那通常就是爽点所在，不能压。", ""]

    with open(os.path.join(args.out, "两场戏基线.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))

    print(f"[OK] 场景 {data['scenes']} 场：武戏 {data['counts']['武戏']} / 文戏 {data['counts']['文戏']} / 叙述 {data['counts']['叙述']}")
    for label, s in (("武戏", fight_sum), ("文戏", talk_sum), ("叙述", narr_sum)):
        if s:
            print(f"     {label}：均句长 {s['sent_mean']} ｜ 对白比 {s['dialogue_ratio']*100:.0f}% ｜ "
                  f"动作词 {s['fight_density']}/千字 ｜ 短句比 {s['short_ratio']*100:.0f}%")
    print(f"[OK] {os.path.join(args.out, '两场戏基线.md')}")
    print(f"[OK] {os.path.join(args.out, 'scenes.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
