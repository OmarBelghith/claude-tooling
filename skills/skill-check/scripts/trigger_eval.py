#!/usr/bin/env python3
"""Lexical trigger-routing eval for Claude Code skills.

Loads trigger cases (JSON) and scores each prompt against every skill
description using IDF-weighted token overlap — a cheap, deterministic proxy
for description-based routing. Cases whose lexical result is wrong or
ambiguous should be model-graded (see skill-check SKILL.md --deep mode).

Case file schema (one per skill, in trigger-cases/<skill>.json):
{
  "skill": "cognna-celery",
  "cases": [
    {"prompt": "...", "expect": "trigger"},
    {"prompt": "...", "expect": "no_trigger", "better": "cognna-postgres"}
  ]
}

Usage: trigger_eval.py [--cases DIR] [root ...]
Default cases dir: <script>/../trigger-cases; default root: ~/.claude/skills
Exit 1 if any FAIL.
"""

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

STOP = set(
    "a an and are as at be by for from has have how i in is it its me my of on or that the this to use used when "
    "whenever with your you we our should while what which will can may do does etc into over via any all also "
    "please need want add new make write".split()
)


def tokens(text):
    return [t for t in re.findall(r"[a-z][a-z0-9_+-]{1,}", text.lower()) if t not in STOP]


def load_descriptions(roots):
    descs = {}
    for root in roots:
        root = Path(root).expanduser()
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            sk = child / "SKILL.md" if child.is_dir() else (child if child.suffix == ".md" else None)
            if not sk or not sk.is_file() or sk.name == "README.md":
                continue
            text = sk.read_text(encoding="utf-8", errors="replace")
            desc = extract_description(text)
            if desc:
                descs[child.name if child.is_dir() else child.stem] = desc
    return descs


def extract_description(text):
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    capturing, parts = False, []
    for line in text[3:end].splitlines():
        if line.startswith((" ", "\t")) and capturing:
            parts.append(line.strip())
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            key = m.group(1).lower()
            if key == "disable-model-invocation" and m.group(2).strip().lower() == "true":
                return None  # user-invoked skills don't route
            capturing = key == "description"
            if capturing:
                val = m.group(2).strip().strip("\"'")
                parts = [] if val in (">", ">-", "|", "|-") else [val]
    return " ".join(p for p in parts if p) or None


def main(argv):
    cases_dir = Path(__file__).resolve().parent.parent / "trigger-cases"
    roots = []
    it = iter(argv)
    for a in it:
        if a == "--cases":
            cases_dir = Path(next(it)).expanduser()
        else:
            roots.append(a)
    roots = roots or ["~/.claude/skills"]

    descs = load_descriptions(roots)
    if not descs:
        print("no skill descriptions found")
        return 2

    tfs = {n: Counter(tokens(d)) for n, d in descs.items()}
    df = Counter()
    for tf in tfs.values():
        df.update(tf.keys())
    n_docs = len(tfs)
    idf = {t: math.log((n_docs + 1) / (c + 0.5)) for t, c in df.items()}

    def score(prompt_toks, name):
        tf = tfs[name]
        s = sum(idf.get(t, 0.0) for t in set(prompt_toks) if t in tf)
        return s / math.sqrt(len(tf) or 1)

    fails, ambiguous, passes = [], [], 0
    case_files = sorted(cases_dir.glob("*.json"))
    if not case_files:
        print(f"no case files in {cases_dir}")
        return 2

    for cf in case_files:
        data = json.loads(cf.read_text())
        target = data["skill"]
        if target not in descs:
            print(f"  SKIP {cf.name}: skill '{target}' not found in roots")
            continue
        for case in data["cases"]:
            ptoks = tokens(case["prompt"])
            ranking = sorted(descs, key=lambda n: -score(ptoks, n))
            top, rank = ranking[0], ranking.index(target) + 1
            if case["expect"] == "trigger":
                if rank == 1:
                    passes += 1
                elif rank == 2:
                    ambiguous.append((target, case["prompt"], f"ranked #2 behind {top}"))
                else:
                    fails.append((target, case["prompt"], f"ranked #{rank}, top was {top}"))
            else:  # no_trigger
                if top != target:
                    passes += 1
                else:
                    better = case.get("better")
                    fails.append((target, case["prompt"], f"target wrongly ranked #1{f' (should be {better})' if better else ''}"))

    print(f"PASS {passes}  AMBIGUOUS {len(ambiguous)}  FAIL {len(fails)}\n")
    for bucket, label in ((fails, "FAIL"), (ambiguous, "AMBIGUOUS")):
        for target, prompt, why in bucket:
            print(f"  {label} [{target}] \"{prompt}\"\n        {why}")
    if ambiguous or fails:
        print("\nlexical ranking is a heuristic — model-grade FAIL/AMBIGUOUS cases before editing descriptions.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
