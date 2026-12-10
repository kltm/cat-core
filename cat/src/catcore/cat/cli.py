"""`cat-cat`: run cat's service.

    cat-cat serve          # listen for Slack and for the blackboard, and work the queue
"""
from __future__ import annotations

import argparse
import sys
from typing import Any

from . import config as config_module


def _classes(cat, organization: str, services: frozenset[str] = frozenset()) -> dict[str, str]:
    """The runner classes a Brief may name here, each with what it is for.
    A class that sends its work to an outside service is one of them only
    where the installation's settings name that service."""
    return {name: (one.description or "") for name, one in cat.client.classes(organization).items()
            if one.service is None or one.service in services}


def _places(organization: str, ledger: str) -> dict[str, str]:
    """Where the installation's own repositories are, for a person who
    reads cat's health. They are private: an address opens for a member
    of the organization."""
    from catcore.blackboard import classes, documents

    at = f"https://github.com/{organization}"
    return {"ledger": f"{at}/{ledger}/issues", "lab_and_intent": f"{at}/{documents.REPOSITORY}",
            "runner_classes": f"{at}/{classes.REPOSITORY}", "installation": f"{at}/cat-operations"}


def _notebook(cfg: Any, organization: str) -> Any:
    """cat's notebook, by what the installation gave cat to write it with:
    an App installed on that repository, or a key for it. None with neither."""
    from .notebook import AppNotebook, Notebook

    if cfg.notebook_app is not None:
        return AppNotebook(organization, *cfg.notebook_app)
    if cfg.notebook_key is not None:
        return Notebook(organization, cfg.notebook_key, cfg.state.parent / "notebook")
    return None


def _serve(args: argparse.Namespace) -> int:
    import uvicorn
    from catcore.blackboard.client import Client
    from catcore.blackboard.ledger import GitHubLedger
    from catcore.contracts.log import Log
    from catcore.model import make

    from .cat import Cat
    from .drive import GoogleDrive
    from .service import create_app
    from .store import Store
    from .web import WebSlack
    from .web_search import make as make_search

    cfg = config_module.load(args.config)
    settings = cfg.settings
    organization = settings.organization
    services = frozenset(one.name for one in settings.services or [])

    def factory() -> Cat:
        ledger = GitHubLedger(app_id=cfg.app_id, private_key=cfg.private_key, organization=organization,
                              ledger=settings.ledger)
        client = Client(ledger, blackboard=settings.blackboard.account)
        cat = Cat(client, WebSlack(cfg.slack_token), make(cfg.model, cfg.model_key, timeout_s=120, retries=1),
                  Store(cfg.state), account=settings.cat.account, ledger=cfg.ledger, classes={},
                  group=settings.cat.group or organization, directive=cfg.directive,
                  log=Log(cfg.log, "cat"), zone=settings.cat.zone or "America/Los_Angeles",
                  search=make_search(cfg.web_search_key) if cfg.web_search_key else None,
                  notebook=_notebook(cfg, organization),
                  drive=GoogleDrive(cfg.drive_key) if cfg.drive_key is not None else None,
                  kit_repositories=tuple(settings.kit_repositories or ()))
        cat.knows(_classes(cat, organization, services))
        try:
            cat.reads(client.documents(organization))
        except Exception as err:  # noqa: BLE001 -- cat starts without them, and asks again later
            cat.log.write("documents not read", error_class=type(err).__name__)
        return cat

    app = create_app(cat_factory=factory, webhook_secret=cfg.webhook_secret,
                     signing_secret=cfg.slack_signing_secret, ledger=cfg.ledger, workers=args.workers,
                     release=settings.core.tag, credentials=cfg.credentials, settings_sha256=cfg.settings_sha256,
                     classes=lambda cat: _classes(cat, organization, services),
                     documents=lambda cat: cat.client.documents(organization),
                     places=_places(organization, settings.ledger))
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cat-cat", description=__doc__.splitlines()[0])
    parser.add_argument("--config", help="the directory of cat's settings and credentials")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="run the service")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8792)
    serve.add_argument("--workers", type=int, default=2)
    args = parser.parse_args(argv)
    try:
        return _serve(args)
    except config_module.ConfigError as err:
        print(f"cat-cat: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
