"""`cat-install`: set up an installation, and check one.

    cat-install app register --settings settings.yaml --credentials DIR --name NAME
    cat-install setup --settings settings.yaml
    cat-install host --settings settings.yaml --out DIR
    cat-install check --settings settings.yaml [--credentials DIR]
"""
from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Annotated

import typer
from catcore.contracts import model, parse

from . import check as check_module
from . import host as host_module
from . import manifest
from . import setup as setup_module
from .organization import GitHubOrganization

app = typer.Typer(add_completion=False, no_args_is_help=True, help=__doc__)
app_commands = typer.Typer(no_args_is_help=True, help="The blackboard's GitHub App.")
app.add_typer(app_commands, name="app")

SettingsFile = Annotated[Path, typer.Option("--settings", exists=True, dir_okay=False)]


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
    port: int = 8792,
) -> None:
    """Register the App. Opens the browser for one confirmation; writes the
    App's id and secrets to files and prints none of them."""
    typer.echo("Opening the browser. Confirm with 'Create GitHub App' there.")
    try:
        done = manifest.register(
            _settings(settings), credentials, name=name, port=port, open_page=webbrowser.open
        )
    except FileExistsError as err:
        typer.echo(f"Nothing was registered: {err}", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"Registered {done['slug']}. Its id and secrets are in {credentials}.")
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


@app.command()
def host(settings: SettingsFile, out: Annotated[Path, typer.Option(help="Where to write the files.")]) -> None:
    """Write the files the host needs: the unit, the web server's lines, and
    the script that installs the service. Nothing is sent anywhere."""
    out.mkdir(parents=True, exist_ok=True)
    for name, content in host_module.render(_settings(settings)).items():
        path = out / name
        path.write_text(content)
        if name.endswith(".sh"):
            path.chmod(0o755)
        typer.echo(str(path))


@app.command()
def check(
    settings: SettingsFile,
    credentials: Annotated[Path | None, typer.Option(help="The App's directory; without it the App is not checked.")] = None,
    skip_host: Annotated[bool, typer.Option("--skip-host", help="Do not ask the service for its health.")] = False,
) -> None:
    """List where the organization, the App, and the host differ from the settings."""
    conf = _settings(settings)
    differences = check_module.organization(conf, GitHubOrganization(conf.organization))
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
        differences += check_module.host(conf)
    for line in differences:
        typer.echo(f"differs: {line}")
    typer.echo(f"{len(differences)} difference(s)" if differences else "nothing differs")
    raise typer.Exit(1 if differences else 0)
