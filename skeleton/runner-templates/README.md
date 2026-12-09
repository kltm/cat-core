# runner-templates

The runner classes this installation can launch. Each file under `classes/`
is one class: what comes back from a run of that class, how it is checked,
and what does the work. A Brief names a class by the name in its file.

The group may edit these files. The blackboard reads them again each minute;
a file that is not a valid definition is left out, and a Brief that names its
class is then refused as naming no known class.
