# The procedures cat-core ships

A procedure is the steps of one piece of a group's business, each with how
to do it and what it rests on. It is for cat: cat keeps the record and tells
a person what to do next. It is not a kit, which is for a runner.

These are the built-in ones, which every installation has. A group keeps its
own in `procedures/` of its `cat-operations`, where it may also write over
one of these by giving a procedure the same name. cat drafts one in its
notebook, and a person approves it by moving it there.

Each is a `Procedure` record: a name, what it is for, what cat cannot do in
it, and the steps. A step's `sources` name the pages it rests on; a built-in
procedure names none, since a page that is right for one laboratory is wrong
for another. A group's own procedure should name them, and cat reads them in
its corpus where the installation has one.
