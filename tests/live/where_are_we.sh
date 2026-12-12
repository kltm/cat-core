#!/usr/bin/env bash
# What an installation is actually running, read from the installation and
# not from anyone's recollection. Reads only; changes nothing.
#
#     bash tests/live/where_are_we.sh SETTINGS [USER@HOST] [SSH_KEY]
#
# Written on 2026-12-12 after four claims about live state turned out to be
# wrong in one session: a grant said to be live that was never committed, a
# direction said to have reached cat that never did, and work said to be
# under way that had not started. Every line below is a command's output.
set -uo pipefail

SETTINGS="${1:?usage: where_are_we.sh SETTINGS [USER@HOST] [SSH_KEY]}"
HOST="${2:-}"
KEY="${3:-}"
HERE="$(cd "$(dirname "$0")/../.." && pwd)"
say() { printf '\n== %s\n' "$1"; }
ssh_() { [ -n "$HOST" ] || return 1; ssh ${KEY:+-i "$KEY"} -o ConnectTimeout=10 "$HOST" "$@"; }

ORG=$(python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1]))['organization'])" "$SETTINGS")
LEDGER=$(python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1]))['ledger'])" "$SETTINGS")

say "this checkout"
git -C "$HERE" log --oneline -1
printf 'describe: %s\n' "$(git -C "$HERE" describe --tags --always 2>/dev/null)"
dirty=$(git -C "$HERE" status --porcelain | wc -l)
printf 'uncommitted files: %s\n' "$dirty"
[ "$dirty" -gt 0 ] && git -C "$HERE" status --short | head -10
printf 'unpushed commits: %s\n' "$(git -C "$HERE" log --oneline @{u}..HEAD 2>/dev/null | wc -l)"

say "the settings this run was given"
python3 - "$SETTINGS" <<'PY'
import sys, yaml
s = yaml.safe_load(open(sys.argv[1]))
print("tag:          ", s["core"]["tag"])
print("image_digest: ", s["core"]["image_digest"])
print("cycle_every_s:", (s.get("cat") or {}).get("cycle_every_s", "(the code's own)"))
print("channel:      ", (s.get("cat") or {}).get("channel", "(none: reports stay on the ledger)"))
print("runs_at_once: ", s["limits"]["runs_at_once"], "(everyone, people included)")
PY

say "RESOURCES, as the organization has it (not as any clone has it)"
gh api "repos/$ORG/lab-intent/contents/RESOURCES.md" --jq .content 2>/dev/null | base64 -d \
  | sed -n '/^---$/,/^---$/p' | grep -v '^#' | grep -v '^---$' || echo "(none: autonomous mode cannot be turned on)"

say "the mode, and the standing direction"
python3 - "$ORG/$LEDGER" <<'PY'
import json, re, subprocess, sys
ledger = sys.argv[1]
out = subprocess.run(["gh", "issue", "list", "-R", ledger, "--label", "kind:mode", "--state", "all",
                      "--json", "number"], capture_output=True, text=True).stdout
found = json.loads(out or "[]")
if not found:
    print("no issue holds the mode yet"); raise SystemExit
number = found[0]["number"]
body = subprocess.run(["gh", "issue", "view", str(number), "-R", ledger, "--json", "comments"],
                      capture_output=True, text=True).stdout
comments = json.loads(body)["comments"]
mode, when = "(unknown)", ""
for c in comments:
    for m in re.finditer(r"cat:reply (\{.*?\}) -->", c["body"], re.S):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        if d.get("enacted") and d.get("mode"):
            mode, when = d["mode"], c["createdAt"]
print(f"mode: {mode}  (set {when}, on #{number})")
# The direction is the newest thing a person said. A comment the system
# wrote carries one of its own markers; a person's carries none. The App's
# login does not end in "[bot]", so the author is not what to test.
for c in reversed(comments):
    if "cat:reply" in c["body"] or "cat:ask" in c["body"] or "cat:mode" in c["body"]:
        continue
    text = re.sub(r"<!--.*?-->", "", c["body"], flags=re.S).strip()
    if not text:
        continue
    print(f"newest word from a person ({c['author']['login']}, {c['createdAt']}):")
    print("  " + "\n  ".join(text.splitlines()[:8]))
    break
else:
    print("no person has said anything on that issue")
PY

say "what waits on a person"
gh api "repos/$ORG/$LEDGER/contents/DASHBOARD.md" --jq .content 2>/dev/null | base64 -d \
  | sed -n '/^## Waiting/,/^## /p' | head -14 || echo "(no dashboard)"

if [ -n "$HOST" ]; then
  say "the host"
  ssh_ 'for p in 8791:blackboard 8792:cat; do
          curl -s "http://127.0.0.1/${p%%:*}" >/dev/null 2>&1 || true
          curl -s "http://127.0.0.1:${p%%:*}/${p##*:}/health" |
            python3 -c "import json,sys
d=json.load(sys.stdin)
keep=(\"release\",\"ok\",\"ready\",\"recovered\",\"waiting\")
print({k:d[k] for k in keep if k in d})
if d.get(\"spending\") is not None: print(\"  spending:\", d[\"spending\"])"
        done' 2>/dev/null || echo "(host not reachable)"
  say "cat's newest cycles"
  ssh_ 'sudo grep -h "\"body\": \"cycle" /var/log/cat-cat/cat.jsonl 2>/dev/null | tail -5 |
          python3 -c "import json,sys
for l in sys.stdin:
    d=json.loads(l); a=d[\"attributes\"]
    print(d[\"timestamp\"][:19], \"cycle\", a.get(\"cycle\"), \"steps\", a.get(\"steps\"),
          \"in\", a.get(\"tokens_in\"), [w.get(\"operation\") for w in a.get(\"wrote\",[])])"' 2>/dev/null \
    || echo "(no cycles in the log)"
fi
printf '\n'
