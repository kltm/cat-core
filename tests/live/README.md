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
