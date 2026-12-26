"""A run's machine: its name, what it is given at its start, and what the
workflow that handles machines reports of it.

A class that runs on a machine is started by a workflow in the
installation's `cat-operations`, which signs in to the cloud. That
workflow's steps are commands of the cloud's own tool; everything in them
that is made of text (a name, the start data, a report) is made here, so
that it is one tested thing and not lines in a workflow.

The machine is given one credential for GitHub, a token for its request's
repository alone, and the model's key. Both are written to one file on the
machine that only root reads, and the file is removed when the run is over.
Nothing here prints either.
"""
from __future__ import annotations

import json
import re
from typing import Any

import yaml
from catcore.contracts import CONTRACT_VERSION, validate

#: A machine's name: `cat-o`, the number GitHub gives the installation's
#: organization, and the run's id. An installation cannot choose that
#: number, so it cannot name another's machines; no other system's machines
#: are named this way, and none is touched here.
NAME = re.compile(r"cat-o[0-9]{1,12}-r-[0-9]{4,9}-[0-9]{2}")
OWNER_ID = re.compile(r"[0-9]{1,12}")
RUN_ID = re.compile(r"r-[0-9]{4,9}-[0-9]{2}")
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
IMAGE = re.compile(r"ghcr\.io/[a-z0-9][a-z0-9._/-]{0,200}@sha256:[0-9a-f]{64}")
#: The names a machine's process may be given, beside the two for GitHub.
PASSED = ("CAT_MODEL_PROVIDER", "CAT_MODEL_ENDPOINT", "CAT_MODEL_DEPLOYMENT", "CAT_MODEL_API_VERSION",
          "CAT_MODEL_KEY", "CAT_SEARCH_PROVIDER", "CAT_SEARCH_KEY")
#: The container the run's process is, by name: a look inside asks for it.
CONTAINER = "cat-run"


class NotAMachine(ValueError):
    """What was given cannot name or start a machine. Says which part, never its value."""


def name(owner_id: str, run_id: str) -> str:
    """The machine of a run. One run has one machine, named for it, so a
    launch that is repeated finds the machine it made."""
    if not OWNER_ID.fullmatch(owner_id or ""):
        raise NotAMachine("owner_id")
    if not RUN_ID.fullmatch(run_id or ""):
        raise NotAMachine("run_id")
    return f"cat-o{owner_id}-{run_id}"


def run_of(machine: str, owner_id: str) -> str | None:
    """The run a machine of this installation is for; None for any other name."""
    if not NAME.fullmatch(machine or "") or not machine.startswith(f"cat-o{owner_id}-r-"):
        return None
    return machine[len(f"cat-o{owner_id}-"):]


#: What the script says of itself when it could not start the run, written
#: where a look inside reads it. Fixed names, never the machine's own text:
#: a machine can print anything, and only a name from here is carried.
WHYS = ("cloud-addresses-not-closed", "image-not-pulled", "docker-not-ready", "docker-not-installed")

_SCRIPT = """\
#!/usr/bin/env bash
# One run of work on this machine, in the image the release names. The
# machine stops when the run is over, and the blackboard has it deleted.
set -u
exec >>/var/log/cat-run.log 2>&1
# Why the run could not be started, for a look inside to read. Every way out
# of this script stops the machine, so a failure before the run begins looks
# exactly like a run that finished: power off, no process, nothing said. That
# cost six of cat's first eleven meetings, each of which could say only that
# a run had not started (C-BRAIN, 2026-12-10 and 2026-12-16). The wait is so
# that a look inside, which comes no sooner than the settings' silent_after_s,
# still finds the machine up to be asked. The blackboard deletes it as soon as
# the look has answered, so the wait is spent only when nobody is watching.
why() {{ echo "$1" >/opt/cat/why; }}
trap 'rm -f /opt/cat/env; [ -s /opt/cat/why ] && sleep 3600; shutdown -h +1' EXIT
# The run's process is given a token and a key, and a run that builds something runs commands a
# model wrote. Nothing in a container reaches the cloud's addresses for this machine's own data.
# The one thing left open there is the name service, which containers are given as theirs. A
# connection is refused, not left unanswered, so that the run can tell closed from slow.
# The container tool has to be up before any of this: the DOCKER-USER chain
# the rules hang off is dockerd's own, made when it starts. Waiting for it
# inside the rules' own eight tries of ten seconds was not enough - r-0142-01
# gave up after eighty seconds and its run never started (2026-12-21) - so
# it is waited for here, on its own budget, and said plainly when it does
# not come.
#
# And it has to be installed. The machine's start installs the package
# before it runs this script: the package step is the first of cloud-init's
# last stage and its scripts are near the end of it. So where the tool is
# not here, that step failed (the package index was not reached, or another
# package job held the lock) and no wait brings it: two machines waited the
# whole five minutes for a tool that was never coming (r-0170-01,
# 2026-12-25, and one on 2026-12-22). It is installed here, a few times
# over, and the two ways of not having it are told apart.
for attempt in 1 2 3 4 5 6; do
  command -v docker >/dev/null 2>&1 && break
  [ "$attempt" = 1 ] || sleep 20
  echo "the container tool is not installed: installing it (attempt $attempt)"
  apt-get -o DPkg::Lock::Timeout=180 update
  DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=180 install -y docker.io
done
if ! command -v docker >/dev/null 2>&1; then
  echo "the container tool could not be installed: the run is not started"
  why docker-not-installed
  exit 1
fi
ready=no
for attempt in $(seq 1 60); do
  [ "$attempt" = 1 ] || sleep 5
  systemctl is-active --quiet docker || systemctl start docker >/dev/null 2>&1
  docker info >/dev/null 2>&1 || continue
  ready=yes
  break
done
if [ "$ready" != yes ]; then
  echo "the container tool did not come up: the run is not started"
  why docker-not-ready
  exit 1
fi
closed=no
for attempt in 1 2 3 4 5 6 7 8; do
  [ "$attempt" = 1 ] || sleep 10
  iptables -N DOCKER-USER 2>/dev/null || true
  iptables -N CAT-CLOSED 2>/dev/null || iptables -F CAT-CLOSED || continue
  iptables -A CAT-CLOSED -d 169.254.169.254 -p tcp -j REJECT --reject-with tcp-reset || continue
  iptables -A CAT-CLOSED -d 169.254.169.254 -j REJECT || continue
  iptables -A CAT-CLOSED -d 168.63.129.16 -p udp --dport 53 -j RETURN || continue
  iptables -A CAT-CLOSED -d 168.63.129.16 -p tcp --dport 53 -j RETURN || continue
  iptables -A CAT-CLOSED -d 168.63.129.16 -p tcp -j REJECT --reject-with tcp-reset || continue
  iptables -A CAT-CLOSED -d 168.63.129.16 -j REJECT || continue
  iptables -C DOCKER-USER -j CAT-CLOSED 2>/dev/null || iptables -I DOCKER-USER 1 -j CAT-CLOSED || continue
  closed=yes
  break
done
if [ "$closed" != yes ]; then
  echo "the cloud's addresses could not be closed to containers: the run is not started"
  why cloud-addresses-not-closed
  exit 1
fi
pulled=no
for attempt in 1 2 3 4 5; do
  docker pull "{image}" && pulled=yes && break
  sleep 15
done
if [ "$pulled" != yes ]; then
  echo "the run's image could not be pulled: the run is not started"
  why image-not-pulled
  exit 1
fi
docker run --rm --init --name {container} --env-file /opt/cat/env --entrypoint cat-runner "{image}" run --run-id "{run_id}"
echo "$?" > /opt/cat/exit
"""


def start_data(*, run_id: str, repository: str, image: str, token: str, passed: dict[str, str]) -> str:
    """What a machine is given at its start, in the cloud's own form
    (cloud-init): the container tool, one file of what the run's process is
    given, and the script that runs the image once and stops the machine."""
    if not RUN_ID.fullmatch(run_id or ""):
        raise NotAMachine("run_id")
    if not REPOSITORY.fullmatch(repository or ""):
        raise NotAMachine("repository")
    if not IMAGE.fullmatch(image or ""):
        raise NotAMachine("image")
    given = {"GITHUB_REPOSITORY": repository, "GITHUB_TOKEN": token,
             **{key: value for key, value in passed.items() if key in PASSED and value}}
    if not token:
        raise NotAMachine("token")
    for key, value in given.items():
        # One line each, as the container tool reads the file: a value that
        # holds a line end would be read as a second setting.
        if not isinstance(value, str) or any(ch in value for ch in "\r\n\x00"):
            raise NotAMachine(key)
    config = {
        "package_update": True,
        "packages": ["docker.io"],
        "write_files": [
            {"path": "/opt/cat/env", "permissions": "0600", "owner": "root:root",
             "content": "".join(f"{key}={value}\n" for key, value in given.items())},
            {"path": "/opt/cat/run.sh", "permissions": "0700", "owner": "root:root",
             "content": _SCRIPT.format(image=image, run_id=run_id, container=CONTAINER)},
        ],
        "runcmd": [["bash", "/opt/cat/run.sh"]],
    }
    return "#cloud-config\n" + yaml.safe_dump(config, sort_keys=False)


#: What a look inside runs on the machine. It changes nothing there, and
#: prints three lines of fixed form.
LOOK = (
    f"if docker ps --format '{{{{.Names}}}}' 2>/dev/null | grep -qx {CONTAINER}; "
    "then echo script_alive=true; else echo script_alive=false; fi; "
    "echo \"start_state=$(cloud-init status 2>/dev/null | sed -n 's/^status: //p' | tr -cd 'a-z-' | head -c 30)\"; "
    "echo \"why=$(head -c 40 /opt/cat/why 2>/dev/null | tr -cd 'a-z-')\""
)
_LOOKED = {"script_alive": re.compile(r"script_alive=(true|false)"),
           "start_state": re.compile(r"start_state=([a-z][a-z-]{0,29})"),
           "why": re.compile(r"why=([a-z][a-z-]{0,39})")}


def looked(output: str) -> dict[str, Any]:
    """What a look inside found, from what the cloud's tool printed: the
    two lines of fixed form and nothing else of it. A machine can print
    anything; only these are read."""
    found: dict[str, Any] = {}
    text, messages = output or "", None
    try:
        # The tool prints JSON that holds what the machine printed as messages.
        said = json.loads(text)
        values = said.get("value") if isinstance(said, dict) else None
        if isinstance(values, list):
            messages = "\n".join(str(one.get("message") or "") for one in values if isinstance(one, dict))
    except ValueError:
        pass
    if messages is None:
        # Not the tool's JSON: read as lines, where a line end may be written as two characters, of either kind.
        messages = text.replace("\\r", "\n").replace("\\n", "\n")
    for line in messages.splitlines():
        line = line.strip().strip('",')
        for key, form in _LOOKED.items():
            match = form.fullmatch(line)
            if match is not None and key not in found:
                found[key] = match.group(1) == "true" if key == "script_alive" else match.group(1)
    if found.get("why") not in WHYS:
        # The machine wrote something that is not one of the script's own
        # names for why it could not start. Nothing of it is carried.
        found.pop("why", None)
    return found


_POWER = {"PowerState/running": "running", "PowerState/stopped": "stopped",
          "PowerState/deallocated": "deallocated", "VM running": "running", "VM stopped": "stopped",
          "VM deallocated": "deallocated"}


def listed(machines: Any, owner_id: str) -> list[dict[str, Any]]:
    """This installation's machines among what the cloud's tool lists: each
    with its run, when it was made, and whether it is running. A machine
    with another name is not this installation's and is left out."""
    notes = []
    for one in machines if isinstance(machines, list) else []:
        if not isinstance(one, dict):
            continue
        run = run_of(str(one.get("name") or ""), owner_id)
        if run is None:
            continue
        note: dict[str, Any] = {"name": one["name"], "run_id": run,
                                "power": _POWER.get(str(one.get("powerState") or ""), "unknown")}
        made = str(one.get("timeCreated") or "")
        if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)", made):
            note["created_at"] = made
        notes.append(note)
    return sorted(notes, key=lambda note: note["name"])


def report(use: str, **fields: Any) -> str:
    """The file one use of the workflow leaves, as JSON. Raises
    NotAMachine when what was given does not make a valid report."""
    made = {"kind": "MachineReport", "contract_version": CONTRACT_VERSION, "use": use,
            **{key: value for key, value in fields.items() if value is not None}}
    if not validate(made, kind="MachineReport").ok:
        raise NotAMachine("report")
    return json.dumps(made, indent=2, sort_keys=True) + "\n"
