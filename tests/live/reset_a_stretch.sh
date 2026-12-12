#!/usr/bin/env bash
# Reset an installation to a clean stretch of autonomous mode, so that a
# test begins from a known state and not from whatever the last one left.
#
#     bash tests/live/reset_a_stretch.sh SETTINGS DIRECTION_FILE [--apply]
#
# Without --apply it says what it would do and changes nothing.
#
# Written 2026-12-12. kltm, of a "reset" that only turned the mode off and
# on: "when ... I say to 'reset' things, I would hope for things to be
# 'reset'". What was left behind that time was a one-word direction given at
# an earlier meeting, which cat was still obeying two stretches later.
#
# What it resets, in order:
#   1. The mode to event-driven, so cat starts nothing while the rest moves.
#   2. Every request a person left waiting for a Brief that is a test of the
#      system's own: closed, not merely marked, so it leaves the dashboard.
#   3. The mode to autonomous, with DIRECTION_FILE as the comment. Its words
#      are the direction for the new stretch (v0.1.0-rc41 and after), and
#      nothing said before this stretch is carried into it.
# It does not touch a person's real requests, cat's store, or the records of
# earlier stretches: those are the group's history.
set -uo pipefail

SETTINGS="${1:?usage: reset_a_stretch.sh SETTINGS DIRECTION_FILE [--apply]}"
DIRECTION="${2:?a file holding what cat is to do next; its words become the direction}"
APPLY="${3:-}"
[ -s "$DIRECTION" ] || { echo "the direction file is empty: $DIRECTION" >&2; exit 2; }

ORG=$(python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1]))['organization'])" "$SETTINGS")
NAME=$(python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1]))['ledger'])" "$SETTINGS")
LEDGER="$ORG/$NAME"
MODE=$(gh issue list -R "$LEDGER" --label kind:mode --state all --json number --jq '.[0].number')
[ -n "$MODE" ] || { echo "no issue holds the mode on $LEDGER" >&2; exit 1; }

# A test of the system's own, by the title it was filed under. A real
# request of the group's never carries these.
mapfile -t STALE < <(gh issue list -R "$LEDGER" --state open --limit 200 --json number,title \
  --jq '.[] | select(.title | test("TEST:|First sentence of example")) | .number' | sort -n)

echo "ledger:    $LEDGER"
echo "mode held: #$MODE"
echo "stale test requests still open: ${#STALE[@]}${STALE[*]+ (${STALE[*]})}"
echo "direction: $(head -c 120 "$DIRECTION" | tr '\n' ' ')..."
if [ "$APPLY" != "--apply" ]; then
  echo
  echo "this would: set the mode to event-driven; close ${#STALE[@]} test request(s);"
  echo "            set the mode to autonomous with that direction."
  echo "nothing was changed. pass --apply to do it."
  exit 0
fi

waits() { sleep "${1:-12}"; }

echo "-> event-driven"
printf '[bot] Posted by a Claude Code agent on behalf of @kltm.\n\n/event-driven\n\nResetting to a clean stretch.\n\n_— Posted by a Claude Code agent on behalf of @kltm._\n' \
  | gh issue comment "$MODE" -R "$LEDGER" --body-file - >/dev/null
waits 15

for number in ${STALE[*]+"${STALE[@]}"}; do
  echo "-> closing #$number (a test of the system's own)"
  gh issue close "$number" -R "$LEDGER" \
    --comment "[bot] Posted by a Claude Code agent on behalf of @kltm.

Closed as part of a reset: this was a test of the system itself, not the
group's work, and it was holding a place on the dashboard and in cat's view.

_— Posted by a Claude Code agent on behalf of @kltm._" >/dev/null || echo "   (could not close #$number)"
done
[ "${#STALE[@]}" -gt 0 ] && waits 20

echo "-> autonomous, with the direction"
{ printf '[bot] Posted by a Claude Code agent on behalf of @kltm.\n\n/autonomous\n\n'
  cat "$DIRECTION"
  printf '\n\n_— Posted by a Claude Code agent on behalf of @kltm._\n'
} | gh issue comment "$MODE" -R "$LEDGER" --body-file - >/dev/null
waits 20

echo
echo "now read it back with where_are_we.sh: the mode should be autonomous and"
echo "the newest word from a person should be the direction above."
