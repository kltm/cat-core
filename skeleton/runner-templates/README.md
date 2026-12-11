# runner-templates

The runner classes this installation can launch. Each file under `classes/`
is one class: what comes back from a run of that class, how it is checked,
and what does the work. A Brief names a class by the name in its file.

The group may edit these files. The blackboard reads them again each minute;
a file that is not a valid definition is left out, and a Brief that names its
class is then refused as naming no known class.

A class that names a `service` sends its work to an outside service and
returns that service's report. It can be launched only where the
installation's settings (`services` in `cat-operations/settings.yaml`) name
that service: its address, and the organization secret that holds its key.
A run of such a class costs whatever the service charges for one job.

A class that says `builds: true` returns something a run built, with the
tests it was built to. It runs on a cloud machine, and can be launched
only where the settings name a cloud (`cloud`). The blackboard has a
product's tests run again before it accepts it.
