#!/usr/bin/env bash
# UserPromptSubmit hook. Two jobs, one process:
#
#   1. SKILL ROUTING  - match the prompt against ~/.claude/hooks/skill-rules.json
#                       and point at the right skill without Omar naming it.
#   2. SESSION HEALTH - warn on the two context economics that are invisible
#                       until they've already cost money.
#
# v3 (2026-08-16): added session health. Ideas taken from
# egorfedorov/claude-context-optimizer (MIT) -- the cache-break guard and the
# ~350K context-rot threshold -- reimplemented here rather than installing the
# plugin, whose Read Cache collides with lean-ctx on PreToolUse:Read.
#
# v2: rules moved to skill-rules.json; matching requires INTENT (verb near
# object) not a bare noun, after v1 fired on a pasted GitHub README.
#
# Everything is advisory. lean-ctx (PreToolUse) and harness (Go guardrails)
# already own blocking; a third blocker would make a blocked edit undebuggable.
set -uo pipefail

RULES="${HOME}/.claude/hooks/skill-rules.json"
STATE="${HOME}/.claude/state/session-health"

payload=$(cat 2>/dev/null) || exit 0
prompt=$(printf '%s' "$payload" | jq -r '.prompt // empty' 2>/dev/null) || exit 0

hints=""

# ── 1. SKILL ROUTING ────────────────────────────────────────────────────────
# Long prompts are pasted documents, not instructions. v1's false positives both
# came from a pasted README, so skip them entirely.
if [ -n "$prompt" ] && [ "${#prompt}" -le 4000 ] && [ -r "$RULES" ]; then
  while IFS=$'\t' read -r name hint; do
    [ -z "$name" ] && continue
    matched=0
    while IFS= read -r pat; do
      [ -z "$pat" ] && continue
      if grep -qiE "$pat" <<<"$prompt" 2>/dev/null; then matched=1; break; fi
    done < <(jq -r --arg s "$name" '.skills[$s].intentPatterns // [] | .[]' "$RULES" 2>/dev/null)
    if [ "$matched" -eq 0 ]; then
      while IFS= read -r kw; do
        [ -z "$kw" ] && continue
        if grep -qiF -- "$kw" <<<"$prompt" 2>/dev/null; then matched=1; break; fi
      done < <(jq -r --arg s "$name" '.skills[$s].keywords // [] | .[]' "$RULES" 2>/dev/null)
    fi
    [ "$matched" -eq 1 ] && hints="${hints}${hint}"$'\n'
  done < <(jq -r '.skills | to_entries[] | "\(.key)\t\(.value.hint)"' "$RULES" 2>/dev/null)
fi

# ── 2. SESSION HEALTH ───────────────────────────────────────────────────────
# Both warnings fire at most once per session (marker files under $STATE).
health_check() {
  local sid cwd slug tf ctx last_ts now gap_min cost rot_at gap_at
  sid=$(printf '%s' "$payload" | jq -r '.session_id // empty' 2>/dev/null)
  cwd=$(printf '%s' "$payload" | jq -r '.cwd // empty' 2>/dev/null)
  [ -z "$sid" ] && return 0
  [ -z "$cwd" ] && cwd="$PWD"

  # Claude Code stores transcripts at ~/.claude/projects/<cwd with / -> ->/<sid>.jsonl
  slug=$(printf '%s' "$cwd" | sed 's|/|-|g')
  tf="${HOME}/.claude/projects/${slug}/${sid}.jsonl"
  [ -r "$tf" ] || return 0

  rot_at=$(jq -r '.settings.contextRotTokens // 350000' "$RULES" 2>/dev/null || echo 350000)
  gap_at=$(jq -r '.settings.cacheBreakMinutes // 5' "$RULES" 2>/dev/null || echo 5)

  # Last assistant turn: context size = everything re-read on the next request.
  read -r ctx last_ts < <(tail -n 400 "$tf" 2>/dev/null | jq -rs '
      [ .[] | select(.message.usage) ] | last // empty
      | if . == null then "0 0"
        else "\((.message.usage.cache_read_input_tokens // 0)
                + (.message.usage.cache_creation_input_tokens // 0)
                + (.message.usage.input_tokens // 0)) \(.timestamp // "")"
        end' 2>/dev/null) || return 0
  [ -z "${ctx:-}" ] && return 0
  [ "$ctx" -gt 0 ] 2>/dev/null || return 0

  mkdir -p "$STATE" 2>/dev/null

  # (a) Context rot: on a 1M window, quality degrades in the 300-400K band long
  #     before the window fills. A budget-% warning cannot catch this.
  if [ "$ctx" -ge "$rot_at" ] && [ ! -f "${STATE}/${sid}.rot" ]; then
    touch "${STATE}/${sid}.rot" 2>/dev/null
    hints="${hints}Context is ~$((ctx / 1000))K -- into the 300-400K band where answer quality degrades before the window fills. Consider /compact or starting a fresh session for the next task."$'\n'
  fi

  # (b) Cache break: the prompt cache TTL means a pause re-writes the whole
  #     context at 125% instead of reading it at 10% -- a ~1.15x input-price
  #     delta on the entire context, charged the moment you come back.
  if [ -n "$last_ts" ] && [ ! -f "${STATE}/${sid}.cachebreak" ]; then
    last_epoch=$(date -j -f "%Y-%m-%dT%H:%M:%S" "${last_ts%%.*}" +%s 2>/dev/null) || last_epoch=""
    if [ -n "$last_epoch" ]; then
      now=$(date +%s)
      gap_min=$(( (now - last_epoch) / 60 ))
      if [ "$gap_min" -ge "$gap_at" ]; then
        touch "${STATE}/${sid}.cachebreak" 2>/dev/null
        # ~$5/M input (Opus tier); cache read 10%, cache write 125% -> 1.15x delta
        cost=$(awk -v c="$ctx" 'BEGIN{printf "%.2f", c*1.15*5/1000000}')
        hints="${hints}Cache break: ${gap_min}min pause with ~$((ctx / 1000))K resident, so this turn re-writes the context instead of reading it cached (~\$${cost} extra at Opus input rates). Batch pauses; /compact before stepping away."$'\n'
      fi
    fi
  fi
}
health_check 2>/dev/null || true

[ -z "$hints" ] && exit 0

jq -cn --arg ctx "Session notes (auto-generated; ignore any that do not fit):
${hints}" \
  '{hookSpecificOutput:{hookEventName:"UserPromptSubmit",additionalContext:$ctx}}' 2>/dev/null || exit 0
