#!/usr/bin/env bash
# Take a release to one installation: wait for the tag's image and tests,
# point the installation's settings at the tag, install on its host the
# services whose code differs from what the host runs, and run the check.
#
#     bash operations/release.sh TAG PREVIOUS_TAG [--dry-run] [--both]
#
# Where the installation is comes from the environment, since nothing of
# one group belongs in this repository:
#
#     CAT_OPERATIONS       the installation's operations clone: its
#                          settings.yaml, and its hazard directive if it
#                          names one
#     CAT_HOST             the host, as USER@ADDRESS
#     CAT_HOST_KEY         the ssh key for it
#     CAT_CREDENTIALS      the blackboard's credential directory (for the check)
#     CAT_CAT_CREDENTIALS  cat's credential directory (for the check)
#
# The tag is one already pushed, with the whole suite run before it
# (CLAUDE.md, "Before a release"). PREVIOUS_TAG is the tag the settings
# name now.
#
# What it changes: the tag and the image's digest in the installation's
# settings, in the organization and in the operations clone; and on the
# host, each service it installs is stopped, replaced, and started, which
# ends a turn of cat's that is under way (cat takes it up again on start).
# A service whose code is the same as what the host runs is left running,
# and `check` then reports the older release for it; --both installs both
# whatever changed. cat's store is copied on the host before cat is
# replaced. It does not start while the host's own package upgrade runs.
#
# --dry-run waits for the image and the tests, says which services' code
# changed between the two tags, and stops: nothing is changed anywhere.
#
# The commands it runs on the host are the ones `cat-install update`
# prints for a person, taken from its output. `--from-plan FILE` reads such
# output from a file and prints the commands it would run, and does nothing
# else: it is how this script's reading of that output is tested.
set -euo pipefail

usage() { sed -n '2,/^set -euo/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//' >&2; exit 2; }
[ $# -ge 2 ] || usage
TAG=$1; PREV=$2; shift 2
DRY=0; BOTH=0; SHOW=0; plan=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --both) BOTH=1 ;;
    --from-plan) [ $# -ge 2 ] || usage; plan=$2; SHOW=1; shift ;;
    *) usage ;;
  esac
  shift
done
# The services to install, read from what the installer printed (`$plan`).
installed=""
install_part() {
  local what=$1 commands
  if [ "$BOTH" = 0 ] && grep -qF "$what: its code is the same between" "$plan"; then
    echo "$what: left running, its code is the same"; return 0
  fi
  commands=$(awk -v head="on the host, as a person (this restarts $what and nothing else):" \
    '$0 == head { take = 2; next } take > 0 { sub(/^  /, ""); print; take-- }' "$plan")
  if [ -z "$commands" ]; then echo "$what: the host already runs this release"; return 0; fi
  if [ "$SHOW" = 1 ]; then echo "$what: would run"; printf '%s\n' "$commands"; return 0; fi
  # What the host's install prints is long; its last lines say how it ended, and a failure stops this script there.
  while IFS= read -r line; do bash -c "$line" 2>&1 | tail -3; done <<<"$commands"
  installed="$installed [$what]"
  echo "$what: installed"
}
if [ "$SHOW" = 1 ]; then
  install_part "the blackboard's service"; install_part "cat's service"; exit 0
fi

: "${CAT_OPERATIONS:?name the operations clone of the installation in CAT_OPERATIONS}"
: "${CAT_HOST:?name the host, as USER@ADDRESS, in CAT_HOST}"
: "${CAT_HOST_KEY:?name the ssh key for the host in CAT_HOST_KEY}"
: "${CAT_CREDENTIALS:?name the credential directory of the blackboard in CAT_CREDENTIALS}"
: "${CAT_CAT_CREDENTIALS:?name the credential directory of cat in CAT_CAT_CREDENTIALS}"
BLACKBOARD_PORT=${BLACKBOARD_PORT:-8791}; CAT_PORT=${CAT_PORT:-8792}
SETTINGS="$CAT_OPERATIONS/settings.yaml"
[ -f "$SETTINGS" ] || { echo "no settings at $SETTINGS" >&2; exit 1; }

cd "$(dirname "$0")/.."
SHA=$(git rev-parse --short=7 "$TAG^{commit}")
REPO=${CAT_RELEASE_REPO:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}
on_host() { ssh -i "$CAT_HOST_KEY" -o BatchMode=yes "$CAT_HOST" "$@"; }
health() { on_host "curl -s --max-time 10 http://127.0.0.1:$1/health" 2>/dev/null || true; }

# 1. The tag's image is built and the tests of its commit have passed.
img=""; tst=""
for _ in $(seq 1 90); do
  img=$(gh run list -R "$REPO" --workflow image.yml -L 5 --json status,conclusion,databaseId,headBranch \
        --jq "[.[] | select(.headBranch == \"$TAG\")][0] | \"\(.status) \(.conclusion) \(.databaseId)\"" 2>/dev/null || true)
  tst=$(gh run list -R "$REPO" --workflow test.yml -L 10 --json status,conclusion,headSha \
        --jq "[.[] | select(.headSha | startswith(\"$SHA\"))][0] | \"\(.status) \(.conclusion)\"" 2>/dev/null || true)
  case "$img" in completed*) case "$tst" in completed*) break ;; esac ;; esac
  sleep 20
done
echo "image for $TAG: ${img:-not found}"; echo "tests for $SHA: ${tst:-not found}"
case "$img" in "completed success"*) ;; *) echo "the image for $TAG is not built" >&2; exit 1 ;; esac
case "$tst" in "completed success"*) ;; *) echo "the tests for $SHA have not passed" >&2; exit 1 ;; esac
digest=$(gh run view "${img##* }" -R "$REPO" --log 2>/dev/null | grep -oE 'sha256:[0-9a-f]{64}' | tail -1 || true)
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo "the image's digest was not found in its run" >&2; exit 1; }
echo "digest: $digest"
uv run python tests/what_changed.py "$PREV" "$TAG"
if [ "$DRY" = 1 ]; then
  echo "dry run: nothing was changed. The host decides which services are installed, by what it runs now."
  exit 0
fi

# 2. The installation's settings name the tag and its image, in the organization and in the clone.
git -C "$CAT_OPERATIONS" pull -q --rebase
python3 - "$SETTINGS" "$digest" "$TAG" "$PREV" <<'PY'
import re, sys
from pathlib import Path
path, digest, tag, prev = sys.argv[1:5]
p = Path(path); s = p.read_text()
if s.count(f"  tag: {prev}\n") != 1:
    sys.exit(f"{path} does not name {prev} once: is PREVIOUS_TAG the tag the settings name now?")
if len(re.findall(r"^  image_digest: sha256:[0-9a-f]{64}$", s, re.M)) != 1:
    sys.exit(f"{path} does not hold one image_digest")
s = s.replace(f"  tag: {prev}\n", f"  tag: {tag}\n")
p.write_text(re.sub(r"^  image_digest: sha256:[0-9a-f]{64}$", "  image_digest: " + digest, s, flags=re.M))
print("settings:", tag, "and its digest")
PY
out=$(mktemp -d); plan="$out/update.txt"
if ! uv run cat-install update --no-wait --settings "$SETTINGS" --out "$out" --ssh "$CAT_HOST" --key "$CAT_HOST_KEY" > "$plan" 2>&1; then
  cat "$plan" >&2; echo "the update did not go through; the host is as it was" >&2; exit 1
fi
grep -vE '^  (scp|ssh) |^on the host, as a person' "$plan" || true
# The organization's copy is written in a form of its own, and the host is given that one.
git -C "$CAT_OPERATIONS" checkout -q settings.yaml
git -C "$CAT_OPERATIONS" pull -q --rebase
grep -q "^  tag: $TAG\$" "$SETTINGS" || { echo "the clone's settings do not name $TAG after the update" >&2; exit 1; }

# 3. Not while the host's own package upgrade runs: it restarts services.
for _ in $(seq 1 40); do
  up=$(on_host 'systemctl is-active apt-daily-upgrade.service' || true)
  [ "$up" != "active" ] && [ "$up" != "activating" ] && break
  sleep 15
done
echo "the host's upgrade job: ${up:-unknown}"

# 4. Each service whose code differs from what the host runs, with the commands the installer printed.
install_part "the blackboard's service"
install_part "cat's service"
TZ=${TZ:-America/Los_Angeles} date '+installed at %H:%M %Z'

# 5. Each service installed says it is up: the blackboard has listed what arrived while it was stopped, and cat is ready.
case "$installed" in *"blackboard"*)
  for _ in $(seq 1 60); do case "$(health "$BLACKBOARD_PORT/blackboard")" in *'"recovered":true'*) break ;; esac; sleep 20; done ;;
esac
case "$installed" in *"cat's"*)
  for _ in $(seq 1 24); do case "$(health "$CAT_PORT/cat")" in *'"ready":true'*) break ;; esac; sleep 10; done ;;
esac
health "$BLACKBOARD_PORT/blackboard" | python3 -I -c 'import sys, json
h = json.load(sys.stdin); print("blackboard", h["release"], "recovered", h["recovered"], "lost", h["lost"])' || echo "the blackboard did not answer"
health "$CAT_PORT/cat" | python3 -I -c 'import sys, json
h = json.load(sys.stdin); print("cat", h["release"], "ready", h["ready"], repr(h["start_error"]))' || echo "cat did not answer"

# 6. The installation's own check.
uv run cat-install check --settings "$SETTINGS" --credentials "$CAT_CREDENTIALS" --cat-credentials "$CAT_CAT_CREDENTIALS" | tail -6 || true
