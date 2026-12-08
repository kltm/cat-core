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
