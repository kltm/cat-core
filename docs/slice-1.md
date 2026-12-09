# Slice 1: what it must show, and what has been shown

The first slice ends when each line below has been observed. "Local" means
the test suite, with no network. "Live" means in an organization on GitHub,
with the blackboard's App registered and installed and the service running
on a host. The live lines were run on 2026-12-08 (2026-12-09 UTC) at the
release candidate `v0.1.0-rc1`, in the organization of the first group to
try the system, beside its present system.

| # | What | State | What was seen |
|---|---|---|---|
| 1 | The validator passes and fails the right examples | Shown, local | 15 examples that pass, 25 that fail as each says |
| 2 | An issue event reaches the service | Shown | An issue opened by a person on the ledger was received one second later, and so were its comment and the comment's edit |
| 3 | A push to a request repository reaches the service | Shown | The run's two pushes to `run-status` (the branch, then the status record), by `github-actions[bot]`, were received 2 and 4 seconds after the job wrote them |
| 4 | A push to a repository created after the App was installed reaches it too | Shown | The repository was created by the App after its installation. GitHub sent `installation_repositories added` for it within a second, and every later event of that repository arrived |
| 5 | An event sent while the service was stopped is listed when it starts, an issue closed meanwhile included | Shown | With the service stopped, the issue was commented on and closed. On start the service listed both, in the order they happened, with everything else since the point it reads back to (26 in all) |
| 6 | A private repository created seconds earlier is sent a dispatch that GitHub accepts after the wait, and runs the reusable workflow and the image | Shown | The dispatch was accepted at the first attempt, 3.8 seconds after the commit that added the workflow: no wait was needed this once. The job called the reusable workflow at the pinned commit, pulled the image by digest, and ended in 23 seconds |
| 7 | Whether the App receives the events its own writes cause | Shown: it does | Its own first commit came back as a `push`, marked `own`. **The run it dispatched came back as three `workflow_run` events whose sender is the App**, so they are marked `own` too (below) |
| 8 | The App creates a repository with the permissions it was given | Shown | A private repository, its first commit holding a workflow file, and a dispatch: administration, contents, workflows, and actions were each used |
| 9 | The earlier text of an edited comment is read back | Shown | As the App, through GitHub's GraphQL interface: two texts for a comment edited once, the present one and the one first written, each whole |

All nine lines are shown. Two of them say less than they might:

- **Line 6** saw no refusal, so the repeated dispatch has only run in the
  tests. One repository is one sample; the wait stays.
- **Line 5** lists everything since a set time back, what the service had
  already received included, because it writes no replies yet from which to
  take the point to read from. A comment written and then edited while it was
  stopped is one line, not two: the listing reads what is there now.

Also seen:

- **`setup` and `check` against a real organization.** `setup` made the two
  repositories, the labels, and the form; a second run changed nothing.
  `check` first reported that the App was not installed, then that two
  deliveries had not been accepted (GitHub had sent them before the service
  was there), and after `cat-install app redeliver` that nothing differs.
- **The App's registration from a manifest** worked from a page that is a
  private file and is not served.
- **An unsigned request to the webhook's address** is answered 401, and any
  other path under the prefix 404.

## What line 7 means for the next slice

"The service takes no action on an event its own account caused" cannot be
decided by the sender alone. GitHub names as the sender of a `workflow_run`
event whoever started the run, and the blackboard starts every run: so the
news that a run it dispatched has ended arrives marked as its own. Slice 2
has to decide by the kind of event: its own comments, labels, and pushes are
not acted on; a `workflow_run` event is read whoever its sender is.

## What the live lines need

Items 2 and 6 are done (2026-12-07): the repository is public, and the image
built from `main` is `sha256:61d302a9b866ddff771189c37e70c1c62616918cb914fcae23de626bb0e2f18f`.

1. A test organization on GitHub, with nothing else in it.
2. This repository public: a private repository in another organization can
   call a reusable workflow only from a public one, and pull an image with no
   credential only when the image is public.
3. A host with a name and ports 80 and 443 open, to receive the webhooks.
4. The blackboard's App, registered with `cat-install app register` and
   installed on all repositories of the test organization.
5. A release tag, so that the image exists and has a digest.
6. The image readable with no credential. GitHub's documentation says a
   package owned by a personal account starts private and does not take its
   repository's visibility ("Configuring a package's access control and
   visibility", read 2026-12-07). What was observed that day differs: the
   image first pushed by this repository's workflow, after the repository was
   made public, could be read with no credential at once
   (`ghcr.io/kltm/cat-core-runner`, by tag and by digest). Check it again
   after the move to another owner; if it is private there, it is changed on
   the package's page (Package settings, "Change visibility"), and a public
   package cannot be made private again.

## How the live lines are run

`ORG` is the test organization, `HOST` the host's name, `CRED` a directory
outside every checkout that only the operator can read, and `settings.yaml`
a `Settings` file for the test installation (see
`contracts/examples/valid/settings.yaml`).

    # Once: the App, the repositories, the host's files.
    cat-install app register --settings settings.yaml --credentials CRED --name ORG-blackboard
    #   ... then install the App on all repositories, at the address it prints
    cat-install setup --settings settings.yaml
    cat-install host --settings settings.yaml --out host-files/
    #   ... copy host-files/, settings.yaml, and the App's three files to the host;
    #       run install-blackboard.sh there as root (it removes the key and the
    #       webhook secret from that directory once they are installed);
    #       add Caddyfile.lines to the site
    cat-install check --settings settings.yaml --credentials CRED

    # Lines 2 and 5, on the host:
    sudo journalctl -u cat-blackboard -n 20
    sudo -u cat-blackboard env CAT_BLACKBOARD_CONFIG=/etc/cat-blackboard \
        /opt/cat-core/current/bin/cat-blackboard listed

    # Lines 3, 4, 6, 7, 8, on the host, as the service's user:
    cat-blackboard try dispatch r-try-0001 --run-id r-try-0001-01 --ref COMMIT

    # Line 9:
    cat-blackboard try revisions NODE_ID

What each showed, with the numbers (attempts and seconds for line 6, whether
`own` entries appear for line 7), is written into the table above when it is
run.
