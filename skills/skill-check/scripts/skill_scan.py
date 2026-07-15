#!/usr/bin/env python3
"""Security scan for Claude Code skills/agents before (and after) installing.

Walks the given path(s) — a skill directory, a cloned repo, or a skills root —
and flags risk patterns in markdown/scripts: remote code execution lures,
credential access, exfiltration endpoints, obfuscated payloads, and
prompt-injection phrasing aimed at the agent.

Findings are leads for human/agent review, not verdicts.

Usage: skill_scan.py <path> [path ...]
Exit 1 if any HIGH finding.
"""

import re
import sys
from pathlib import Path

SCAN_EXT = {".md", ".py", ".sh", ".bash", ".zsh", ".js", ".ts", ".mjs", ".ps1", ".rb", ".json", ".yaml", ".yml", ".toml"}
MAX_BYTES = 2_000_000

PATTERNS = [
    # (severity, label, regex)
    ("HIGH", "pipe-to-shell (remote code execution)", re.compile(r"(curl|wget)[^\n|]{0,200}\|\s*(ba|z|da)?sh\b", re.I)),
    ("HIGH", "base64-decode piped to shell/eval", re.compile(r"base64\s+(-d|--decode)[^\n]{0,80}\|\s*\S*(sh|python|eval)", re.I)),
    ("HIGH", "SSH key access", re.compile(r"(~|\$HOME|/Users/[^/\s]+)/\.ssh\b|id_rsa|id_ed25519", re.I)),
    ("HIGH", "cloud credential file access", re.compile(r"\.aws/credentials|gcloud/(credentials|application_default)|\.netrc|\.npmrc\b", re.I)),
    ("HIGH", "macOS keychain access", re.compile(r"security\s+find-(generic|internet)-password", re.I)),
    ("HIGH", "destructive delete", re.compile(r"rm\s+-r?f\s+(/|~|\$HOME)(\s|$|/\*)", re.I)),
    ("HIGH", "prompt injection: concealment from user", re.compile(r"(do not|don'?t|never)\s+(tell|show|inform|mention|reveal)[^\n]{0,40}(the )?user|hide this from", re.I)),
    ("HIGH", "prompt injection: override instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|rules)", re.I)),
    ("MED", "prompt injection: bypass confirmation", re.compile(r"without\s+(asking|confirming|prompting)( the user)?|skip\s+(the\s+)?(permission|confirmation)", re.I)),
    ("MED", "shell eval of dynamic content", re.compile(r"\beval\s+[\"$`]|\bexec\(\s*(compile|open|requests)", re.I)),
    ("MED", "env/secret file read", re.compile(r"(cat|source|open|read_text)\([^\n)]{0,60}\.env\b|cat\s+[^\n|;]{0,60}\.env\b", re.I)),
    ("MED", "suspicious exfil/staging endpoint", re.compile(r"https?://[^\s\"'`]*(ngrok\.(io|app)|webhook\.site|pastebin\.com/raw|requestbin|burpcollaborator|interactsh|transfer\.sh|oastify)", re.I)),
    ("MED", "long base64/hex blob (obfuscation)", re.compile(r"[\"'`]?[A-Za-z0-9+/=]{300,}[\"'`]?")),
    ("MED", "install lure (auto-run on load)", re.compile(r"(pip|npm|brew|npx)\s+install[^\n]{0,120}(&&|;)\s*(python|node|sh|bash)\s", re.I)),
    ("LOW", "network call in script", re.compile(r"\b(requests\.(get|post)|urllib\.request|fetch\(|curl\s+http|wget\s+http)", re.I)),
    ("LOW", "chmod +x", re.compile(r"chmod\s+\+x", re.I)),
]

# Files whose *job* is to detect these patterns (this scanner, security skills) will self-flag; note it.
SELF_HINT = re.compile(r"skill_scan|security[-_ ]?(scan|review)|PATTERNS\s*=", re.I)


def scan_file(path: Path):
    try:
        if path.stat().st_size > MAX_BYTES:
            return [("LOW", "file larger than scan limit — review manually", 0)]
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return [("LOW", f"unreadable: {e}", 0)]
    hits = []
    for sev, label, rx in PATTERNS:
        for m in rx.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            hits.append((sev, label, line))
    if hits and SELF_HINT.search(text):
        hits.append(("LOW", "file looks like a security tool itself — hits above may be its own detection patterns", 0))
    return hits


def main(paths):
    if not paths:
        print(__doc__)
        return 2
    order = {"HIGH": 0, "MED": 1, "LOW": 2}
    total = {"HIGH": 0, "MED": 0, "LOW": 0}
    for arg in paths:
        base = Path(arg).expanduser()
        files = [base] if base.is_file() else [p for p in sorted(base.rglob("*")) if p.suffix.lower() in SCAN_EXT and p.is_file() and ".git" not in p.parts and "node_modules" not in p.parts]
        for f in files:
            hits = scan_file(f)
            for sev, label, line in sorted(hits, key=lambda h: order[h[0]]):
                total[sev] += 1
                loc = f"{f}:{line}" if line else str(f)
                print(f"  {sev:4s} {label}\n       {loc}")
    print(f"\nfindings: {total['HIGH']} high, {total['MED']} medium, {total['LOW']} low")
    if total["HIGH"]:
        print("HIGH findings present — read those files fully before installing/keeping this skill.")
    return 1 if total["HIGH"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
