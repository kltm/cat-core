# Slice 1: what it must show, and what has been shown

The first slice ends when each line below has been observed. "Local" means
the test suite, with no network. "Live" means in a test organization, with
the blackboard's App registered and the service running on a host; none of
the live lines has been run yet.

| # | What | Where it is shown | State |
|---|---|---|---|
| 1 | The validator passes and fails the right examples | Local: `contracts/tests` | Shown |
| 2 | An issue event reaches the service | Live: open an issue on the ledger; `cat-blackboard listed` or the journal | Not run |
| 3 | A push to a request repository reaches the service | Live: `cat-blackboard try dispatch`, whose run writes a status record | Not run |
| 4 | A push to a repository created after the App was installed reaches it too | Live: the same; the repository is new | Not run |
| 5 | An event sent while the service was stopped is listed when it starts, an issue closed meanwhile included | Live: stop the service, comment and close, start it, `cat-blackboard listed` | Not run |
| 6 | A private repository created seconds earlier is sent a dispatch that GitHub accepts after the wait, and runs the reusable workflow and the image | Live: `cat-blackboard try dispatch` prints the attempts and the seconds | Not run |
| 7 | Whether the App receives the events its own writes cause | Live: the journal's entries marked `own` after step 6 | Not run |
| 8 | The App creates a repository with the permissions it was given | Live: step 6 | Not run |
| 9 | The earlier text of an edited comment is read back | Live: edit a comment; `cat-blackboard try revisions NODE_ID` | Not run |

## What the live lines need

1. A test organization on GitHub, with nothing else in it.
2. This repository public: a private repository in another organization can
   call a reusable workflow only from a public one, and pull an image with no
   credential only when the image is public.
3. A host with a name and ports 80 and 443 open, to receive the webhooks.
4. The blackboard's App, registered with `cat-install app register` and
   installed on all repositories of the test organization.
5. A release tag, so that the image exists and has a digest.
