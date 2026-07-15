#!/usr/bin/env python3
"""Structural lint for Claude Code skills.

Checks every <root>/<skill>/SKILL.md (and bare <root>/<name>.md command files):
frontmatter parses, name/description present, name matches directory,
description length sane, trigger cue present, no placeholder markers.

Usage: skill_lint.py [root ...]   (default: ~/.claude/skills)
Exit code 1 if any ERROR-level finding.
"""

import re
import sys
from pathlib import Path

REQUIRED_KEYS = ("name", "description")
TRIGGER_CUES = ("use when", "use for", "use whenever", "use this", "trigger", "use it when", "use as", "use on")
PLACEHOLDER = re.compile(r"\b(TODO|FIXME|XXX|TBD)\b|lorem ipsum|<placeholder>", re.I)


def parse_frontmatter(text):
    if not text.startswith("---"):
        return None, None, "missing frontmatter opening '---'"
    end = text.find("\n---", 3)
    if end == -1:
        return None, None, "unterminated frontmatter"
    meta = {}
    last_key = None
    for line in text[3:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")) and last_key:
            # continuation of a folded/multi-line value
            meta[last_key] = (meta[last_key] + " " + line.strip()).strip()
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            last_key = m.group(1).lower()
            val = m.group(2).strip().strip("\"'")
            meta[last_key] = "" if val in (">", ">-", "|", "|-") else val
    return meta, text[end + 4:], None


def lint_file(path: Path, expected_name: str | None):
    findings = []
    text = path.read_text(encoding="utf-8", errors="replace")
    meta, body, err = parse_frontmatter(text)
    if err:
        return [("ERROR", err)]
    for key in REQUIRED_KEYS:
        if not meta.get(key):
            # command files (.md in commands/) only need description
            if key == "name" and expected_name is None:
                continue
            findings.append(("ERROR", f"frontmatter missing '{key}'"))
    name = meta.get("name")
    if name and expected_name and name != expected_name:
        findings.append(("ERROR", f"name '{name}' != directory '{expected_name}'"))
    user_invoked = meta.get("disable-model-invocation", "").lower() == "true"
    desc = meta.get("description", "")
    if desc and not user_invoked:
        # user-invoked skills don't route; their description is human-facing
        if len(desc) < 30:
            findings.append(("WARN", f"description very short ({len(desc)} chars) — weak routing signal"))
        if len(desc) > 1500:
            findings.append(("WARN", f"description very long ({len(desc)} chars)"))
        if not any(cue in desc.lower() for cue in TRIGGER_CUES):
            findings.append(("WARN", "description has no trigger cue ('Use when ...') — routing relies on topic words only"))
    if body is not None and len(body.strip()) < 40 and not (user_invoked and "/" in body):
        # a user-invoked stub that delegates ("Run a /grilling session.") is legitimate
        findings.append(("ERROR", "skill body is (nearly) empty"))
    m = PLACEHOLDER.search(text)
    if m:
        findings.append(("WARN", f"placeholder marker '{m.group(0)}' present"))
    return findings


def main(roots):
    total_err = 0
    targets = []  # (label, path, expected_name)
    for root in roots:
        root = Path(root).expanduser()
        if not root.is_dir():
            print(f"[skip] {root} (not a directory)")
            continue
        for child in sorted(root.iterdir()):
            if child.is_dir() and (child / "SKILL.md").is_file():
                targets.append((child.name, child / "SKILL.md", child.name))
            elif child.suffix == ".md" and child.is_file() and child.name != "README.md":
                targets.append((child.stem, child, None))
    for label, path, expected in targets:
        findings = lint_file(path, expected)
        if not findings:
            print(f"  OK    {label}")
            continue
        for level, msg in findings:
            print(f"  {level:5s} {label}: {msg}")
            if level == "ERROR":
                total_err += 1
    print(f"\n{len(targets)} skill(s) checked, {total_err} error(s).")
    return 1 if total_err else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["~/.claude/skills"]))
