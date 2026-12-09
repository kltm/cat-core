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
