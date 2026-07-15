#!/usr/bin/env python3
"""Description near-collision check for Claude Code skills.

Computes IDF-weighted cosine similarity between every pair of skill
descriptions across the given roots. High similarity means the router
has little signal to pick one skill over the other.

Usage: collision_check.py [--threshold 0.55] [root ...]
Default roots: ~/.claude/skills. Exit 1 if any pair >= threshold.
"""

import math
import re
import sys
from collections import Counter
from pathlib import Path

STOP = set(
    "a an and are as at be by for from has have how in is it its of on or that the this to use used when whenever "
    "with your you we our skill skills should while what which will can may etc into over via any all also".split()
)


def tokens(text):
    return [t for t in re.findall(r"[a-z][a-z0-9_+-]{1,}", text.lower()) if t not in STOP]


def collect(roots):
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
                name = child.name if child.is_dir() else child.stem
                descs[name] = desc
    return descs


def extract_description(text):
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    lines, capturing, parts = text[3:end].splitlines(), False, []
    for line in lines:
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
    threshold = 0.55
    roots = []
    it = iter(argv)
    for a in it:
        if a == "--threshold":
            threshold = float(next(it))
        else:
            roots.append(a)
    roots = roots or ["~/.claude/skills"]

    descs = collect(roots)
    if len(descs) < 2:
        print("fewer than 2 skills found; nothing to compare")
        return 0

    tfs = {n: Counter(tokens(d)) for n, d in descs.items()}
    df = Counter()
    for tf in tfs.values():
        df.update(tf.keys())
    n_docs = len(tfs)
    idf = {t: math.log((n_docs + 1) / (c + 0.5)) for t, c in df.items()}

    def vec(tf):
        return {t: (1 + math.log(c)) * idf[t] for t, c in tf.items()}

    vecs = {n: vec(tf) for n, tf in tfs.items()}

    def cos(a, b):
        common = set(a) & set(b)
        num = sum(a[t] * b[t] for t in common)
        den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
        return num / den if den else 0.0

    names = sorted(vecs)
    pairs = []
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            pairs.append((cos(vecs[x], vecs[y]), x, y))
    pairs.sort(reverse=True)

    flagged = 0
    print(f"{n_docs} descriptions compared (threshold {threshold}):\n")
    for score, x, y in pairs[:15]:
        mark = "COLLISION" if score >= threshold else "ok"
        if score >= threshold:
            flagged += 1
        print(f"  {score:.2f}  {mark:9s} {x} <-> {y}")
    if flagged:
        print(f"\n{flagged} pair(s) at/above threshold — sharpen the distinguishing words in those descriptions.")
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
