#!/usr/bin/env bash
# Measure the fixed context floor every session starts with.
#
# Wraps the vendored overhead.js from claude-context-optimizer (MIT).
# See ~/.claude/vendor/cco/README.md for provenance and known caveats --
# notably its model table is a generation behind (reports opus-4.8 / 200K),
# so trust the token counts and ignore its $ and % columns.
#
# Filters the upstream crypto-donation footer out of routine output.
set -uo pipefail

SCRIPT="${HOME}/.claude/vendor/cco/src/overhead.js"

if [ ! -r "$SCRIPT" ]; then
  echo "context-floor: missing $SCRIPT" >&2
  echo "Re-vendor src/overhead.js + src/utils.js from" >&2
  echo "https://github.com/egorfedorov/claude-context-optimizer" >&2
  exit 1
fi

node "$SCRIPT" "$@" 2>&1 | sed '/Like saving tokens/,/^ *─\{10,\} *$/d' | sed '/^ *\(BTC\|ETH\|SOL\):/d'
