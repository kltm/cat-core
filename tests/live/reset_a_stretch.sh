#!/usr/bin/env bash
# Clear the ledger of the system's own test requests, so that a test of a
# stretch begins from a known state and not from whatever the last one left.
#
#     bash tests/live/reset_a_stretch.sh SETTINGS [--apply]
#
# Without --apply it says what it would do and changes nothing.
#
# Written 2026-12-12. kltm, of a "reset" that only turned the mode off and
# on: "when ... I say to 'reset' things, I would hope for things to be
# 'reset'". What was left behind that time was a one-word direction given at
# an earlier meeting, which cat was still obeying two stretches later.
#
# Since v0.1.0-rc51 the mode is not on the ledger: whether cat works by
# itself is cat's own state, and a person changes it by telling cat so in a
# channel thread. So this script no longer touches the mode. The stretch is
# reset by telling cat, in the group's channel, to stop and then to start
# again, and the words of that second message are the new stretch's
# direction; nothing said before it is carried into the stretch.
#
# What it resets: every request a person left waiting for a Brief that is a
# test of the system's own, closed rather than merely marked, so it leaves
# the dashboard and cat's view. It does not touch a person's real requests,
# cat's store, or the records of earlier stretches: those are the group's
# history.
set -uo pipefail

SETTINGS="${1:?usage: reset_a_stretch.sh SETTINGS [--apply]}"
APPLY="${2:-}"

ORG=$(python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1]))['organization'])" "$SETTINGS")
NAME=$(python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1]))['ledger'])" "$SETTINGS")
LEDGER="$ORG/$NAME"

# A test of the system's own, by the title it was filed under. A real
# request of the group's never carries these.
mapfile -t STALE < <(gh issue list -R "$LEDGER" --state open --limit 200 --json number,title \
  --jq '.[] | select(.title | test("TEST:|First sentence of example")) | .number' | sort -n)

echo "ledger: $LEDGER"
echo "stale test requests still open: ${#STALE[@]}${STALE[*]+ (${STALE[*]})}"
if [ "$APPLY" != "--apply" ]; then
  echo
  echo "this would close ${#STALE[@]} test request(s)."
  echo "nothing was changed. pass --apply to do it."
  exit 0
fi

for number in ${STALE[*]+"${STALE[@]}"}; do
  echo "-> closing #$number (a test of the system's own)"
  gh issue close "$number" -R "$LEDGER" \
    --comment "[bot] Posted by a Claude Code agent on behalf of @kltm.

Closed as part of a reset: this was a test of the system itself, not the
group's work, and it was holding a place on the dashboard and in cat's view.

_— Posted by a Claude Code agent on behalf of @kltm._" >/dev/null || echo "   (could not close #$number)"
done
[ "${#STALE[@]}" -gt 0 ] && sleep 20

echo
echo "the ledger is clear of the system's own tests. To begin the stretch,"
echo "tell cat in the group's channel to stop working by itself and then to"
echo "start again; the words of that second message are the new direction."
echo "Then read it back with where_are_we.sh."
