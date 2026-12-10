# Live checks

The checks that need an organization on GitHub, the blackboard's App, and
the service on a host. They are run by hand; what each showed is written in
`docs/slice-1.md` and `docs/slice-2.md`.

`classes/` holds three runner classes that exist for trying the blackboard and
do no work: `Careless` (its Result is sent back once, and then accepted),
`Stubborn` (sent back once, and then rejected), and `Slow` (it waits, so that
its run can be ended from outside). They are added to an
installation's `runner-templates` for the checks with

    cat-install setup --settings settings.yaml --classes tests/live/classes

`OnAMachine` and `SlowOnAMachine` are the first and the third of these on
a cloud machine, for trying the machine runtime where the installation's
settings name a cloud. Each run of one costs a small machine for some
minutes.

Three tools are kept here so that they are not written again each time:

- `as_cat.py` files a marked test request, its Brief, and its go-ahead
  through the blackboard's API as the installation's own cat, watches it,
  and prints what came back. It reads cat's credential directory, named by
  `CAT_LIVE_CREDENTIALS`, and prints no credential.
- `probe_cat.py` asks a running cat what it accepts (seven askings, none of
  which changes anything) and prints its health.
- `../mutate.py` changes one place of the code at a time and says whether
  the named tests then fail.
