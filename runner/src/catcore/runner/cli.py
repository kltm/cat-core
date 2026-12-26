"""`cat-runner`: the harness's command.

    cat-runner run --run-id r-0012-01        # do the run's work, to the verdict
    cat-runner start --run-id r-0012-01      # only report that the run started
    cat-runner stop-outside --run-id r-0012-01   # after a person's stop: stop the outside job the run left
    cat-runner machine name|start-data|look-script|report ...   # for the workflow that handles run machines
    cat-runner replay --run-id r-0012-01 --commit <sha> --checkout DIR --out FILE   # run a product's tests again

It reads the repository from
GITHUB_REPOSITORY and the token from GITHUB_TOKEN, as a job on GitHub gives
them.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import status

#: Where a run whose work is done at an outside service leaves the job's
#: id while the job is under way, for the step that stops it. No key is in it.
OUTSIDE_JOB = Path(".cat-outside-job")


def _start(args: argparse.Namespace) -> int:
    repository = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repository or not token:
        print("cat-runner: GITHUB_REPOSITORY and GITHUB_TOKEN are needed", file=sys.stderr)
        return 15
    record = status.started(args.run_id, args.runtime)
    if not status.publish(status.github_api(token), repository, record):
        print("cat-runner: the status record could not be written", file=sys.stderr)
        return 15
    print(f"cat-runner: run {args.run_id} reported that it started, in {repository}")
    return 0


def _model():
    """The model the job was given, from its environment; None when it was
    given none. The key is read here and passed on, and printed nowhere."""
    if not os.environ.get("CAT_MODEL_PROVIDER") or not os.environ.get("CAT_MODEL_KEY"):
        return None
    from catcore.contracts import model as contracts
    from catcore.model import ModelError, make

    from .engines import RUN_RETRIES

    try:
        settings = contracts.ModelSettings(
            provider=os.environ["CAT_MODEL_PROVIDER"],
            endpoint=os.environ.get("CAT_MODEL_ENDPOINT", ""),
            deployment=os.environ.get("CAT_MODEL_DEPLOYMENT", ""),
            api_version=os.environ.get("CAT_MODEL_API_VERSION", ""),
            key_secret="GIVEN_TO_THE_JOB",
        )
        return make(settings, os.environ["CAT_MODEL_KEY"], retries=RUN_RETRIES)
    except (ValueError, ModelError):
        return None


def _run(args: argparse.Namespace) -> int:
    from .github import GitHubRepository
    from .harness import Run

    repository = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repository or not token:
        print("cat-runner: GITHUB_REPOSITORY and GITHUB_TOKEN are needed", file=sys.stderr)
        return 15
    api = status.github_api(token)
    reached: dict[str, str] = {}
    service_key = os.environ.get("CAT_SERVICE_KEY", "").strip()

    def reach(at):
        """The outside service, with the key the job was given; None when it was given none."""
        from . import service

        key = service_key
        if not key:
            return None
        reached.update(address=at.address, client_name=at.client_name or "")
        return service.http(at.address, key, at.client_name)

    def job_noted(job: str) -> None:
        """The outside job under way, by its id; with none, that it ended or was told to stop."""
        try:
            if job:
                OUTSIDE_JOB.write_text(json.dumps({"job": job, **reached}))
            else:
                OUTSIDE_JOB.unlink(missing_ok=True)
        except OSError:
            pass

    search = {}
    if os.environ.get("CAT_SEARCH_PROVIDER") == "tavily" and os.environ.get("CAT_SEARCH_KEY", "").strip():
        # The run was given a web search: the key is passed on to the one call that uses it.
        import functools

        from . import finders

        search = {"find": functools.partial(finders.find, post=finders.poster(os.environ["CAT_SEARCH_KEY"].strip())),
                  "searches_the_web": True}
    asked = _model()
    given = {name: os.environ.get(name, "") for name in ("CAT_MODEL_PROVIDER", "CAT_MODEL_ENDPOINT",
                                                         "CAT_MODEL_DEPLOYMENT", "CAT_MODEL_API_VERSION",
                                                         "CAT_MODEL_KEY")}

    def builds():
        """The workshop a builder's commands are run in, and the model its
        agent asks. Refused where a command could reach the cloud's address
        for this machine's own data, or could not be run apart from this
        process, which holds the run's token and the model's key."""
        from . import builder, workshop
        from .engines import EngineFailure

        if not workshop.metadata_closed():
            print("cat-runner: the cloud's address for this machine's data is open to this run: nothing is built",
                  file=sys.stderr)
            raise EngineFailure("setup")
        try:
            made = workshop.Workshop()
        except workshop.NotSeparate:
            print("cat-runner: a command cannot be run apart from the harness here: nothing is built", file=sys.stderr)
            raise EngineFailure("setup") from None
        return made, builder.chat_model(provider=given["CAT_MODEL_PROVIDER"], endpoint=given["CAT_MODEL_ENDPOINT"],
                                        deployment=given["CAT_MODEL_DEPLOYMENT"],
                                        api_version=given["CAT_MODEL_API_VERSION"], key=given["CAT_MODEL_KEY"])

    run = Run(
        run_id=args.run_id,
        repository=GitHubRepository(api, repository),
        publish=lambda record: status.publish(api, repository, record),
        asked=asked,
        reach=reach,
        job_noted=job_noted,
        builds=builds,
        **search,
    )
    # What the run was given is held by this process from here on, and is in no environment a
    # command it starts could be handed.
    for name in ("GITHUB_TOKEN", "CAT_MODEL_KEY", "CAT_SERVICE_KEY", "CAT_SEARCH_KEY"):
        os.environ.pop(name, None)
    code = run.go()
    print(f"cat-runner: run {args.run_id} ended with exit code {code}")
    return code


def _replay(args: argparse.Namespace) -> int:
    """Run a product's tests again, from a checkout of the run's
    repository, and leave the report as a file. The job this is run in
    holds no key; the product's commands are run apart from this process
    all the same, so that nothing they do can write the report."""
    from catcore.contracts import validate

    from . import acceptance, workshop

    try:
        made = workshop.Workshop()
    except workshop.NotSeparate:
        print("cat-runner: a command cannot be run apart from this process here", file=sys.stderr)
        return 2
    report = acceptance.replay(Path(args.checkout), args.run_id, args.commit, made)
    if not validate(report, kind="ReplayReport").ok:
        print("cat-runner: what the replay found does not make a report", file=sys.stderr)
        return 2
    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    ran = report.get("ran") or []
    print(f"cat-runner: replay of {args.run_id}: prepared={report['prepared']}, "
          f"{sum(1 for one in ran if one['passed'])} of {len(ran)} tests passed")
    return 0


#: Where the blackboard says, in the run's repository, that a person stopped the run.
def stopped_path(run_id: str) -> str:
    return f"blackboard/{run_id}/stopped"


def _stop_outside(args: argparse.Namespace) -> int:
    """Tell the outside service to stop the job this run left under way,
    when a person stopped the run. A run that was ended for any other
    reason (its time, a fault, a restart) leaves its job as it is: the run
    that follows asks after it. Always ends with 0: a job that could not
    be stopped is said, and is the service's to end."""
    from . import service

    try:
        left = json.loads(OUTSIDE_JOB.read_text())
    except (OSError, ValueError):
        print("cat-runner: no outside job was left under way")
        return 0
    if not _stopped_by_a_person(args):
        print("cat-runner: the run was not stopped by a person: its outside job is left as it is")
        return 0
    key = os.environ.get("CAT_SERVICE_KEY", "")
    if not key or not isinstance(left, dict) or not left.get("address"):
        print("cat-runner: an outside job was left, and there is no key to stop it with")
        return 0
    stopped = service.cancel(service.http(str(left["address"]), key, str(left.get("client_name") or "") or None),
                             str(left.get("job") or ""))
    print("cat-runner: the outside job was told to stop" if stopped
          else "cat-runner: the outside service did not take the stop (the job may have ended already)")
    return 0


def _machine(args: argparse.Namespace) -> int:
    """What the machines' workflow needs made of text: a machine's name,
    its start data, the look's script, and the report a use leaves. The
    token and the keys are read from the environment and written only into
    the start data's file."""
    from . import machine

    try:
        if args.what == "name":
            print(machine.name(args.owner_id, args.run_id))
        elif args.what == "look-script":
            print(machine.LOOK)
        elif args.what == "start-data":
            made = machine.start_data(run_id=args.run_id, repository=args.repository, image=args.image,
                                      token=os.environ.get("MACHINE_TOKEN", "").strip(),
                                      passed={key: os.environ.get(key, "").strip() for key in machine.PASSED})
            out = Path(args.out)
            out.touch(mode=0o600)
            out.write_text(made)
        else:
            fields: dict = {"run_id": args.run_id or None}
            if args.owner_id and args.run_id:
                fields["machine"] = machine.name(args.owner_id, args.run_id)
            if args.found:
                fields["found"] = args.found == "yes"
            if args.power:
                fields["power"] = machine._POWER.get(args.power, "unknown")
            if args.looked_file:
                fields.update(machine.looked(Path(args.looked_file).read_text(errors="replace")))
            if args.listed_file:
                fields["machines"] = machine.listed(json.loads(Path(args.listed_file).read_text()), args.owner_id)
            Path(args.out).write_text(machine.report(args.use, **fields))
    except (machine.NotAMachine, OSError, ValueError) as err:
        # The part that was not usable is named; its value never is.
        print(f"cat-runner: not usable for a machine: {err if isinstance(err, machine.NotAMachine) else type(err).__name__}",
              file=sys.stderr)
        return 2
    return 0


def _stopped_by_a_person(args: argparse.Namespace) -> bool:
    """Whether the blackboard recorded, in this run's repository, that a
    person stopped the run. False whenever that cannot be read."""
    from .github import GitHubRepository

    repository = args.repository or os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repository or not token or not args.run_id:
        return False
    said = GitHubRepository(status.github_api(token), repository).read(stopped_path(args.run_id))
    return said is not None and said.decode("utf-8", errors="replace").strip() == args.run_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-runner")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="do the run's work, push its Result, and wait for the verdict")
    run.add_argument("--run-id", required=True)
    run.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    run.set_defaults(fn=_run)
    stop = sub.add_parser("stop-outside", help="after a person's stop, stop the outside job the run left under way")
    stop.add_argument("--run-id", default="")
    stop.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    stop.set_defaults(fn=_stop_outside)
    made = sub.add_parser("machine", help="for the workflow that handles run machines")
    made.add_argument("what", choices=["name", "start-data", "look-script", "report"])
    made.add_argument("--owner-id", default="", help="the number GitHub gives the calling organization")
    made.add_argument("--run-id", default="")
    made.add_argument("--repository", default="")
    made.add_argument("--image", default="")
    made.add_argument("--use", default="")
    made.add_argument("--found", choices=["yes", "no"])
    made.add_argument("--power", default="")
    made.add_argument("--looked-file")
    made.add_argument("--listed-file")
    made.add_argument("--out", default="")
    made.set_defaults(fn=_machine)
    again = sub.add_parser("replay", help="run a product's tests again, from a checkout of the run's repository")
    again.add_argument("--run-id", required=True)
    again.add_argument("--commit", required=True)
    again.add_argument("--checkout", required=True)
    again.add_argument("--out", required=True)
    again.set_defaults(fn=_replay)
    start = sub.add_parser("start", help="report that the run started")
    start.add_argument("--run-id", required=True)
    start.add_argument("--runtime", default="actions-job")
    start.add_argument("--repository", help="owner/name (default: GITHUB_REPOSITORY)")
    start.set_defaults(fn=_start)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
