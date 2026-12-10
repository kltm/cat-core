# Runbook

Each step a script cannot do. `cat-install check` verifies every one
afterwards, and names the step when it is not done.

| # | Step | Done by | Verified by |
|---|---|---|---|
| 1 | The organization exists, and the operator is an owner of it | A person, on github.com | `check`: the organization can be read |
| 2 | The blackboard's GitHub App is registered in the organization | `cat-install app register`, which opens the browser for one confirmation | `check`: the App answers with the permissions and events the settings require |
| 3 | The App is installed on all repositories of the organization | A person, at the address `app register` prints | `check`: the installation covers all repositories |
| 4 | The host has a name, and ports 80 and 443 open | A person | `check`: the health address answers over HTTPS |
| 5 | The App's credentials and the settings are on the host, readable by the blackboard's user only | `cat-install host` writes the script; a person runs it | `check`: the service's health answer; the App's last deliveries were accepted |

## When something is contained

The blackboard contains an item it finds hazardous, or that a person
reports, and opens an incident: an issue labelled `kind:incident`. Nothing
is removed until a person answers on that issue.

| A person writes, on a line by itself | Then |
|---|---|
| `/dismiss` | The item is not hazardous. Containment is lifted and the item is handled as if it had just arrived |
| `/remove` | The removal is confirmed. Code clears what it can reach, and the incident lists what is left |

What a removal leaves, which no script can do:

| Left for a person | Done by |
|---|---|
| The earlier title and text of an issue, in its edit history | An organization's admin deletes the issue, where the organization allows it |
| Commits a rewrite replaced, still reachable by their ids | A request to GitHub Support, naming the repository and the commits the incident lists |
| E-mail GitHub already sent to people watching the issue | Each person, in their own mail |
| What a model's provider retains | The provider's own process, where it has one |

Close the incident when those are done. The issue that held the item keeps
its `contained` label until then.

## What cat keeps, across an update

cat keeps its conversations, its queue, and what it has seen in one file on
its host, `/var/lib/cat-cat/cat.db`. An update leaves the file where it is,
and the new release carries it forward.

Before an update switches the release, it copies the file as it then stands
into `/var/lib/cat-cat/copies/`, named for the release about to be
installed and the time. If the copy cannot be made, nothing is switched and
the earlier release keeps running. Copies are not removed by anything: a
person removes old ones.

To go back to a copy, on the host, as a person:

1. `sudo systemctl stop cat-cat`
2. Put the copy in the file's place:
   `sudo install -m 0600 -o cat-cat -g cat-cat /var/lib/cat-cat/copies/<the copy> /var/lib/cat-cat/cat.db`
3. Point `/opt/cat-core/cat/current` at the release the copy was taken
   under, and `sudo systemctl start cat-cat`.

What cat heard between the copy and the update is then not in what it
keeps. A release does not open a file that a later release has kept: its
health then says `StoreIsNewer`, and the file is left as it was.
