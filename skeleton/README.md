# cat-operations

This repository is one group's installation of the CAT System. It holds the
installation's settings and the steps a person does by hand. The code is in
`cat-core`, at the release `settings.yaml` names.

| File | What it is |
|---|---|
| `settings.yaml` | The installation's settings. `cat-install check` compares the organization and the host with it. |
| `RUNBOOK.md` | Each step a person does by hand, and the check that verifies it. |

To see where the installation differs from its settings:

    cat-install check --settings settings.yaml
