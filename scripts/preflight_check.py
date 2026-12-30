# -*- coding: utf-8 -*-
"""novel-direction-forge preflight check（零第三方依赖）

提交/发版前跑一遍：
    python -X utf8 scripts/preflight_check.py

检查项：
1. 必需文件存在（SKILL.md / README.md / VERSION / CHANGELOG.md / LICENSE 等）
2. VERSION 与 SKILL.md frontmatter、README.md 徽章一致
3. assets/*.json 全部可解析
4. scripts/*.py 全部可编译，且 `--help` 返回 0
"""

import json
import os
import re
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)

REQUIRED = [
    "SKILL.md", "README.md", "VERSION", "CHANGELOG.md", "LICENSE",
    "CONTRIBUTING.md", "SECURITY.md", "pyproject.toml",
    "assets/platform-profiles.json", "assets/question-bank.json",
    "assets/banlist.json", "assets/drill-scenarios.json",
    "assets/tomato-tags.json", "assets/writing-bible-manifest.json",
    "references/01-intake.md", "references/06-tomato-platform.md",
]


def fail(msg, errors):
    print("  [FAIL] " + msg)
    errors.append(msg)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    errors = []
    print("novel-direction-forge preflight check")

    # 1. required files
    for rel in REQUIRED:
        if not os.path.isfile(os.path.join(ROOT, rel)):
            fail("缺少必需文件: " + rel, errors)

    # 2. version consistency
    ver = ""
    vp = os.path.join(ROOT, "VERSION")
    if os.path.isfile(vp):
        with open(vp, "r", encoding="utf-8") as f:
            ver = f.read().strip()
        if not re.match(r"^\d+\.\d+\.\d+$", ver):
            fail("VERSION 不是 X.Y.Z: " + ver, errors)
    skill_p = os.path.join(ROOT, "SKILL.md")
    if ver and os.path.isfile(skill_p):
        with open(skill_p, "r", encoding="utf-8") as f:
            head = f.read(4000)
        m = re.search(r"v(\d+\.\d+\.\d+)", head)
        if not m:
            fail("SKILL.md 前 4000 字未找到 vX.Y.Z 版本号", errors)
        elif m.group(1) != ver:
            fail("SKILL.md 版本 %s 与 VERSION %s 不一致" % (m.group(1), ver), errors)
    readme_p = os.path.join(ROOT, "README.md")
    if ver and os.path.isfile(readme_p):
        with open(readme_p, "r", encoding="utf-8") as f:
            readme = f.read()
        if ("version-" + ver) not in readme and ("v" + ver) not in readme:
            fail("README.md 未出现版本号 " + ver, errors)
        if "版本亮点" in readme and ("v" + ver) not in readme.split("版本亮点", 1)[1][:600]:
            fail("README.md 版本亮点区顶部不是当前 VERSION", errors)

    # 3. asset JSON
    assets_dir = os.path.join(ROOT, "assets")
    if os.path.isdir(assets_dir):
        for name in sorted(os.listdir(assets_dir)):
            if name.endswith(".json"):
                p = os.path.join(assets_dir, name)
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        json.load(f)
                except Exception as e:
                    fail("JSON 无法解析: assets/%s (%s)" % (name, e), errors)

    # 4. compile + --help
    scripts_dir = os.path.join(ROOT, "scripts")
    scripts = sorted(n for n in os.listdir(scripts_dir) if n.endswith(".py"))
    if not scripts:
        fail("scripts/ 下没有 .py 文件", errors)
    for name in scripts:
        p = os.path.join(scripts_dir, name)
        r = subprocess.run([sys.executable, "-m", "py_compile", p],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0:
            fail("编译失败: %s (%s)" % (name, r.stderr.decode("utf-8", "replace").strip()[:200]), errors)
            continue
        if name == "preflight_check.py":
            continue  # 自身没有 argparse，避免递归调用
        try:
            r = subprocess.run([sys.executable, "-X", "utf8", p, "--help"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        except Exception as e:
            fail("--help 超时/异常: %s (%s)" % (name, e), errors)
            continue
        if r.returncode != 0:
            fail("--help 失败: %s (exit %d)" % (name, r.returncode), errors)

    if errors:
        print("FAIL: %d 项未通过" % len(errors))
        return 1
    print("PASS: 必需文件、版本号 %s、assets JSON、%d 个脚本全部通过" % (ver, len(scripts)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
