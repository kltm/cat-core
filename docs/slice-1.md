# Slice 1: what it must show, and what has been shown

The first slice ends when each line below has been observed. "Local" means
the test suite, with no network. "Live" means in a test organization, with
the blackboard's App registered and the service running on a host; none of
the live lines has been run yet.

| # | What | Where it is shown | State |
|---|---|---|---|
| 1 | The validator passes and fails the right examples | Local: `contracts/tests` (15 examples that pass, 25 that fail as each says) | Shown |
| 2 | An issue event reaches the service | Live: open an issue on the ledger; `cat-blackboard listed` or the journal | Not run |
| 3 | A push to a request repository reaches the service | Live: `cat-blackboard try dispatch`, whose run writes a status record | Not run |
| 4 | A push to a repository created after the App was installed reaches it too | Live: the same; the repository is new | Not run |
| 5 | An event sent while the service was stopped is listed when it starts, an issue closed meanwhile included | Live: stop the service, comment and close, start it, `cat-blackboard listed` | Not run |
| 6 | A private repository created seconds earlier is sent a dispatch that GitHub accepts after the wait, and runs the reusable workflow and the image | Live: `cat-blackboard try dispatch` prints the attempts and the seconds | Not run |
| 7 | Whether the App receives the events its own writes cause | Live: the journal's entries marked `own` after step 6 | Not run |
| 8 | The App creates a repository with the permissions it was given | Live: step 6 | Not run |
| 9 | The earlier text of an edited comment is read back | Live: edit a comment; `cat-blackboard try revisions NODE_ID` | Not run |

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
