"""`cat-install`: set up an installation, and check one.

    cat-install app register --settings settings.yaml --credentials DIR --name NAME
    cat-install setup --settings settings.yaml
    cat-install host --settings settings.yaml --out DIR [--role cat]
    cat-install slack manifest --settings settings.yaml --out FILE [--name NAME]
    cat-install check --settings settings.yaml [--credentials DIR] [--cat-credentials DIR]
    cat-install cloud-trust --settings settings.yaml
"""
from __future__ import annotations

import hashlib
import webbrowser
from pathlib import Path
from typing import Annotated

import typer
from catcore.contracts import model, parse

from . import check as check_module
from . import host as host_module
from . import manifest
from . import notebook as notebook_module
from . import setup as setup_module
from . import slack as slack_module
from . import update as update_module
from .organization import GitHubOrganization

app = typer.Typer(add_completion=False, no_args_is_help=True, help=__doc__)
app_commands = typer.Typer(no_args_is_help=True, help="The blackboard's GitHub App.")
app.add_typer(app_commands, name="app")
slack_commands = typer.Typer(no_args_is_help=True, help="The Slack app cat is reached through.")
app.add_typer(slack_commands, name="slack")

SettingsFile = Annotated[Path, typer.Option("--settings", exists=True, dir_okay=False)]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _settings(path: Path) -> model.Settings:
    try:
        return parse(path.read_text(), "Settings")  # type: ignore[return-value]
    except ValueError as err:
        typer.echo(f"{path}: {err}", err=True)
        raise typer.Exit(2) from None


@app_commands.command("register")
def register(
    settings: SettingsFile,
    credentials: Annotated[Path, typer.Option(help="The directory the App's id and secrets are written to.")],
    name: Annotated[str, typer.Option(help="The App's name on GitHub; it must be unused there.")],
    role: Annotated[str, typer.Option(help="Whose App it is: blackboard, cat, or notebook.")] = "blackboard",
    port: int = 8792,
) -> None:
    """Register the App. Opens the browser for one confirmation; writes the
    App's id and secrets to files and prints none of them."""
    typer.echo("Opening the browser. Confirm with 'Create GitHub App' there.")
    try:
        done = manifest.register(
            _settings(settings), credentials, name=name, port=port, open_page=webbrowser.open, role=role
        )
    except FileExistsError as err:
        typer.echo(f"Nothing was registered: {err}", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"Registered {done['slug']}. Its id and secrets are in {credentials}.")
    if role == "notebook":
        typer.echo(f"Install it on the repository cat-notebook only, at:\n  {done['install_at']}")
        typer.echo("Then give cat its id and key: in cat's directory of credentials, notebook-app-id and "
                   "notebook-app-key.pem, as links to app-id and app-key.pem here.")
    else:
        typer.echo(f"Install it on all repositories of the organization at:\n  {done['install_at']}")


@app_commands.command("redeliver")
def redeliver(
    credentials: Annotated[Path, typer.Option(help="The App's directory.")],
) -> None:
    """Ask GitHub to send again each recent delivery the service did not accept."""
    count = check_module.redeliver(
        (credentials / "app-id").read_text().strip(), (credentials / "app-key.pem").read_text()
    )
    typer.echo(f"asked GitHub to send {count} delivery(ies) again")


@app.command()
def setup(
    settings: SettingsFile,
    note: Annotated[str, typer.Option(help="Added to the description of each repository created.")] = "",
    classes: Annotated[Path | None, typer.Option(
        help="A directory of class definitions of the installation's own, added to runner-templates.")] = None,
    refresh_classes: Annotated[bool, typer.Option(
        "--refresh-classes", help="Write the classes as this release ships them over what is there.")] = False,
) -> None:
    """Create the installation's repositories and what they hold."""
    conf = _settings(settings)
    extra = {p.name: p.read_text() for p in sorted(classes.glob("*.yaml"))} if classes else None
    did = setup_module.setup(conf, GitHubOrganization(conf.organization), note=note, extra_classes=extra,
                             refresh_classes=refresh_classes)
    for line in did:
        typer.echo(line)
    typer.echo(f"{len(did)} change(s)" if did else "nothing differed")


@app.command("notebook-key")
def notebook_key(
    settings: SettingsFile,
    cat_credentials: Annotated[Path, typer.Option(help="The directory of cat's own credentials.")],
) -> None:
    """Make the key cat writes its notebook with, and give it that right."""
    conf = _settings(settings)
    did = notebook_module.ensure(GitHubOrganization(conf.organization), cat_credentials)
    for line in did:
        typer.echo(line)
    typer.echo(f"{len(did)} change(s)" if did else "nothing differed")
    typer.echo(f"on the host, {notebook_module.KEY_FILE} goes with cat's other files: copy it to cat's staging "
               "directory and run cat's install script.")


@slack_commands.command("manifest")
def slack_manifest(
    settings: SettingsFile,
    out: Annotated[Path, typer.Option(help="The file to write the manifest to.")],
    name: Annotated[str, typer.Option(help="The app's name, and what people call cat in Slack.")] = "cat",
) -> None:
    """Write the manifest a person creates cat's Slack app from. Nothing is sent anywhere."""
    out.write_text(slack_module.manifest(_settings(settings), name))
    typer.echo(str(out))
    typer.echo("Create the app from it at https://api.slack.com/apps?new_app=1 (\"From a manifest\").")
    typer.echo("Then two files in cat's directory of credentials, both from this app:")
    typer.echo("  slack-signing-secret  the Signing Secret, under Basic Information")
    typer.echo("  slack-bot-token       the Bot User OAuth Token (xoxb-), under OAuth & Permissions once installed")
    typer.echo("An app-level token (xapp-) is not used: cat is sent events over HTTPS, not through a socket.")


@app.command()
def host(
    settings: SettingsFile,
    out: Annotated[Path, typer.Option(help="Where to write the files.")],
    role: Annotated[str, typer.Option(help="Whose files: the blackboard's, cat's, or the dashboard's.")] = "blackboard",
) -> None:
    """Write the files the host needs: the unit, the web server's lines, and
    the script that installs the service. Nothing is sent anywhere."""
    out.mkdir(parents=True, exist_ok=True)
    render = {"cat": host_module.render_cat, "dashboard": host_module.render_dashboard}.get(role, host_module.render)
    for name, content in render(_settings(settings)).items():
        path = out / name
        path.write_text(content)
        if name.endswith(".sh"):
            path.chmod(0o755)
        typer.echo(str(path))


@app.command()
def update(
    settings: SettingsFile,
    out: Annotated[Path, typer.Option(help="Where to write the files for the host.")],
    no_wait: Annotated[bool, typer.Option(
        "--no-wait", help="Update while runs are out. Their Results are checked by the new release.")] = False,
    refresh_classes: Annotated[bool, typer.Option(
        "--refresh-classes", help="Write the classes as this release ships them over what is there.")] = False,
    ssh: Annotated[str, typer.Option(help="How the host is reached, as user@host: the commands are then printed whole.")] = "",
    key: Annotated[Path | None, typer.Option(help="The key the host is reached with.")] = None,
) -> None:
    """Bring an installation to the release its settings name: the
    organization now, and the files and commands for the host."""
    conf = _settings(settings)
    plan, did = update_module.update(conf, GitHubOrganization(conf.organization), wait=not no_wait,
                                     refresh_classes=refresh_classes, settings_sha256=_sha(settings))
    typer.echo(f"the settings name {plan.release}; the host runs {plan.host_release or 'a release it does not state'}")
    if plan.running:
        listed = ", ".join(f"#{number}" for number in plan.running)
        typer.echo(f"{len(plan.running)} run(s) in progress: {listed}")
    if did is None:
        typer.echo("nothing was changed. A run that is out is not harmed by an update: its Result is checked by "
                   "the new release when it arrives. Run this again when the runs have ended, or with --no-wait.")
        raise typer.Exit(3)
    for line in did:
        typer.echo(line)
    typer.echo(f"{len(did)} change(s) in the organization")
    # The organization's copy is written in a form of its own (the keys in
    # the contract's order). A file edited by hand is the same settings in
    # another form, and committing it over that copy, or on top of it, makes
    # two that differ: on 2026-12-21 a rebase of such a commit left a block
    # of the settings twice in the file.
    if settings.read_text() != setup_module.operations_files(conf)["settings.yaml"]:
        typer.echo(f"{settings} is not in the form written to the organization. Take that copy before committing "
                   "this file (in its clone: `git checkout settings.yaml && git pull`), and give the host that one.")
    out.mkdir(parents=True, exist_ok=True)
    cats = update_module.look_at_cat(conf, settings_sha256=_sha(settings))
    rendered = {**host_module.render(conf), **(host_module.render_cat(conf) if cats is not None else {})}
    for name, content in rendered.items():
        (out / name).write_text(content)
        if name.endswith(".sh"):
            (out / name).chmod(0o755)
    typer.echo(f"wrote the host's files to {out}")
    reach = f"-i {key} " if key else ""
    where = ssh or "USER@HOST"

    # The settings, and beside them the hazard directive where they name
    # one: it is a file of the installation's cat-operations rather than one
    # this writes, and both install scripts stop without it in the staging
    # directory. C-BRAIN had no directive until 2026-12-14, so this was
    # missing from the printed command until the first installation had one.
    beside = [settings.resolve()]
    if conf.hazard_directive:
        beside.append((settings.parent / conf.hazard_directive).resolve())

    def commands(what: str, stage: str, names: tuple[str, ...], script: str) -> None:
        files = " ".join([*(str(out / name) for name in names), *(str(one) for one in beside)])
        typer.echo(f"on the host, as a person (this restarts {what} and nothing else):")
        typer.echo(f"  scp {reach}-q {files} {where}:{stage}/")
        typer.echo(f"  ssh {reach}{where} 'sudo bash ~/{stage}/{script}'")

    # Which parts this release changes, where the host's release is a tag of this clone.
    from .parts import between

    changes = between(plan.host_release, conf.core.tag) if plan.host_release else None
    if changes is not None:
        for part in ("the blackboard's service", "cat's service"):
            if not changes[part]:
                typer.echo(f"{part}: its code is the same between {plan.host_release} and {conf.core.tag}. "
                           "It can be left as it is; `check` will then say it runs the older release.")
    if not plan.host_differs:
        typer.echo("the host already runs this release, with these settings")
    else:
        if plan.settings_differ:
            typer.echo("the host holds other settings than these")
        commands("the blackboard's service", "cat-blackboard-stage",
                 ("cat-blackboard.service", "install-blackboard.sh"), "install-blackboard.sh")
    if cats is not None:
        if cats.host_release is None:
            typer.echo("cat's service did not answer. If it is not installed yet, its first install also needs, in "
                       "~/cat-cat-stage on the host, cat's App id and its secrets (`cat-install host --role cat`).")
        elif not cats.host_differs:
            typer.echo("cat already runs this release, with these settings")
        else:
            typer.echo(f"cat runs {cats.host_release}" + ("; it holds other settings than these"
                                                          if cats.settings_differ else ""))
            commands("cat's service", "cat-cat-stage", ("cat-cat.service", "install-cat.sh"), "install-cat.sh")
    typer.echo(f"then: cat-install check --settings {settings}")


@app.command("cloud-trust")
def cloud_trust(settings: SettingsFile) -> None:
    """Print what the cloud's directory must be told to trust for this
    installation's run machines. It reads the organization and changes
    nothing; telling the cloud is done by a person signed in there."""
    from . import machines

    conf = _settings(settings)
    if conf.cloud is None:
        typer.echo("the settings name no cloud", err=True)
        raise typer.Exit(2)
    try:
        said = machines.trust(conf, GitHubOrganization(conf.organization).cloud_name(setup_module.OPERATIONS))
    except ValueError as err:
        typer.echo(f"{err}: run `cat-install setup` first", err=True)
        raise typer.Exit(1) from None
    for name, value in said.items():
        typer.echo(f"{name}: {value}")


@app.command()
def check(
    settings: SettingsFile,
    credentials: Annotated[Path | None, typer.Option(help="The App's directory; without it the App is not checked.")] = None,
    skip_host: Annotated[bool, typer.Option("--skip-host", help="Do not ask the service for its health.")] = False,
    cat_credentials: Annotated[Path | None, typer.Option(
        help="The directory of cat's own App; with it cat's App and cat's service are checked too.")] = None,
) -> None:
    """List where the organization, the App, and the host differ from the settings."""
    conf = _settings(settings)
    org = GitHubOrganization(conf.organization)
    differences = check_module.organization(conf, org)
    differences += check_module.credentials(conf, org, None if skip_host else check_module.health(conf))
    if credentials is not None:
        facts = check_module.app_facts(
            (credentials / "app-id").read_text().strip(),
            (credentials / "app-key.pem").read_text(),
            conf.organization,
        )
        differences += check_module.app(conf, facts)
    else:
        typer.echo("not checked: the App (no --credentials)")
    if skip_host:
        typer.echo("not checked: the host (--skip-host)")
    else:
        differences += check_module.host(conf, settings_sha256=_sha(settings))
    if cat_credentials is not None:
        facts = check_module.app_facts(
            (cat_credentials / "app-id").read_text().strip(),
            (cat_credentials / "app-key.pem").read_text(),
            conf.organization,
        )
        differences += check_module.app(conf, facts, role="cat",
                                        since="" if skip_host else check_module.cat_started(conf))
        token, secret = cat_credentials / "slack-bot-token", cat_credentials / "slack-signing-secret"
        if token.exists():
            differences += check_module.slack_token(
                check_module.slack_facts(token.read_text().strip()),
                secret.read_text().strip() if secret.exists() else "")
        else:
            typer.echo("not checked: cat's Slack app (no slack-bot-token)")
        differences += notebook_module.differences(org, cat_credentials)
        if (cat_credentials / "notebook-app-key.pem").exists():
            differences += check_module.notebook_app(check_module.app_facts(
                (cat_credentials / "notebook-app-id").read_text().strip(),
                (cat_credentials / "notebook-app-key.pem").read_text(), conf.organization, hook=False))
        if not skip_host:
            differences += check_module.cat_host(
                conf, settings_sha256=_sha(settings),
                inventory=org.read_file(setup_module.OPERATIONS, setup_module.INVENTORY))
    else:
        typer.echo("not checked: cat (no --cat-credentials)")
    for line in differences:
        typer.echo(f"differs: {line}")
    typer.echo(f"{len(differences)} difference(s)" if differences else "nothing differs")
    raise typer.Exit(1 if differences else 0)
