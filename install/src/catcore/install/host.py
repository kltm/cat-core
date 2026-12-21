"""What the host needs to run the blackboard service, and cat, as files to copy.

Each runs under its own user, behind the host's web server (Caddy on the
existing hosts), which holds the certificate. The blackboard's files are
unreadable by cat's user and cat's by the blackboard's. Nothing here reaches
a host: `render` and `render_cat` return the files, and a person copies and
runs them.
"""
from __future__ import annotations

from datetime import UTC, datetime

from catcore.contracts import CONTRACT_VERSION, dump, model

USER = "cat-blackboard"
PORT = 8791
CONFIG = "/etc/cat-blackboard"
LOG = "/var/log/cat-blackboard"
STATE = "/var/lib/cat-blackboard"
#: Where the host's keeper of the spending says whether cat may spend. It is
#: owned by root and outside both services' ReadWritePaths: cat and the
#: blackboard read it and neither can write it. Until a keeper is installed,
#: the install writes it as `ok` with a far `good_until`, so that it says
#: plainly what it says and can be turned over by hand to try the refusal.
SPENDING = "/var/lib/cat-spending"
SPENDING_FILE = f"{SPENDING}/spending.yaml"


#: How far ahead the install's own state holds, in years. A keeper writes a
#: short one; this one is long because nothing is refreshing it yet.
WEDGED_YEARS = 10


def wedged_spending(now: datetime | None = None) -> str:
    """The spending's state as the install writes it before a keeper is
    installed: spending is allowed, and says so in its own words."""
    at = now or datetime.now(UTC)
    good_until = at.replace(year=at.year + WEDGED_YEARS)
    return dump(model.Spending(
        kind="Spending",
        contract_version=CONTRACT_VERSION,
        state="ok",
        good_until=good_until,
        reason="No keeper of the budget is installed on this host yet, so nothing stops cat here.",
        keeper="cat-install",
    )).rstrip()


def unit() -> str:
    return f"""\
[Unit]
Description=The CAT System's blackboard service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User={USER}
Group={USER}
Environment="CAT_BLACKBOARD_CONFIG={CONFIG}"
Environment="CAT_BLACKBOARD_STATE={STATE}/settled.json"
Environment="CAT_BLACKBOARD_SPENDING={SPENDING_FILE}"
ExecStart=/opt/cat-core/current/bin/cat-blackboard serve --host 127.0.0.1 --port {PORT}
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
PrivateDevices=true
ReadWritePaths={LOG} {STATE}
ReadOnlyPaths={CONFIG} {SPENDING}
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
"""


def caddy(settings: model.Settings) -> str:
    """The lines for the host's Caddyfile, inside the site's block."""
    prefix = settings.host.webhook_path.rsplit("/", 1)[0]  # type: ignore[union-attr]
    return f"""\
    handle {prefix}/* {{
        request_body {{
            max_size 26MB
        }}
        reverse_proxy 127.0.0.1:{PORT}
    }}
"""


def install_script(settings: model.Settings) -> str:
    """Run as root on the host, from a directory holding settings.yaml,
    app-id, app-key.pem, webhook-secret, cat-blackboard.service, and, when
    the installation has a model, model-key. It
    creates the user, installs the pinned release, and starts the service.
    Safe to run twice."""
    core = settings.core
    source = f"git+https://github.com/{core.owner}/{core.repository}@{core.tag}"
    # The hazard directive, when the settings name one: a file of the
    # installation's cat-operations, brought here with the settings.
    directive = settings.hazard_directive or ""
    needed = f"settings.yaml app-id cat-blackboard.service {directive}".strip()
    installed = f"settings.yaml app-id app-key.pem webhook-secret model-key {directive}".strip()
    wedged = wedged_spending()
    return f"""\
#!/usr/bin/env bash
# Installs the blackboard service at {core.tag}. Creates the user {USER},
# writes under /opt/cat-core, {CONFIG}, {LOG}, and {STATE}, installs a systemd unit,
# and (re)starts the service. It removes the App's key and webhook secret
# from this directory once they are installed. It changes nothing else.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
for f in {needed}; do
  [ -s "$here/$f" ] || {{ echo "missing: $f" >&2; exit 1; }}
done
# On a second run the two secrets are already installed and no longer here.
for f in app-key.pem webhook-secret; do
  [ -s "$here/$f" ] || [ -s {CONFIG}/$f ] || {{ echo "missing: $f" >&2; exit 1; }}
done
id -u {USER} >/dev/null 2>&1 || useradd --system --user-group --home-dir /nonexistent --shell /usr/sbin/nologin {USER}
install -d -m 0750 -o root -g {USER} {CONFIG}
install -d -m 0750 -o {USER} -g {USER} {LOG}
install -d -m 0750 -o {USER} -g {USER} {STATE}
# The spending's state: root's to write, everyone's to read. Until a keeper
# of the budget is installed here, it says `ok` and nothing stops. An
# existing file is left exactly as it is, so an update never re-opens a stop.
install -d -m 0755 -o root -g root {SPENDING}
if [ ! -s {SPENDING_FILE} ]; then
  umask 022
  cat > {SPENDING_FILE} <<'SPENDING'
{wedged}
SPENDING
  chown root:root {SPENDING_FILE}
  chmod 0644 {SPENDING_FILE}
fi
# The log is rotated, because nothing else bounds it: this service wrote 89 MB
# in eleven days on its first installation, four fifths of it the raw webhooks
# it keeps. It is not compressed and not many are kept, because a removal
# rewrites every file the log is kept in (`contracts/log.py`, `kept_in`) and
# cannot rewrite a compressed one.
install -d -m 0755 -o root -g root /etc/logrotate.d
cat > /etc/logrotate.d/{USER} <<'ROTATE'
{LOG}/*.jsonl {{
  weekly
  rotate 4
  missingok
  notifempty
  nocompress
  su {USER} {USER}
  create 0640 {USER} {USER}
}}
ROTATE
chmod 0644 /etc/logrotate.d/{USER}
for f in {installed}; do
  if [ -s "$here/$f" ]; then install -m 0640 -o root -g {USER} "$here/$f" {CONFIG}/$f; fi
done
# The copies brought here to be installed are removed once the installed
# ones are confirmed the same. The operator's own machine keeps the originals.
for f in app-key.pem webhook-secret model-key; do
  if [ -e "$here/$f" ] && cmp -s "$here/$f" {CONFIG}/$f; then rm -f -- "${{here:?}}/${{f:?}}"; fi
done
release="/opt/cat-core/{core.tag}"
# uv's own Python is kept where the service's user can read it.
export UV_PYTHON_INSTALL_DIR=/opt/cat-core/python
if [ ! -x "$release/bin/cat-blackboard" ]; then
  uv venv --python 3.12 "$release"
  uv pip install --python "$release/bin/python" \\
    "cat-core-contracts @ {source}#subdirectory=contracts" \\
    "cat-core-model @ {source}#subdirectory=model" \\
    "cat-core-blackboard @ {source}#subdirectory=blackboard" \\
    "cat-core-rules @ {source}#subdirectory=rules"
fi
ln -sfn "$release" /opt/cat-core/current
install -m 0644 "$here/cat-blackboard.service" /etc/systemd/system/cat-blackboard.service
systemctl daemon-reload
systemctl enable cat-blackboard.service
systemctl restart cat-blackboard.service
sleep 2
systemctl is-active cat-blackboard.service
"""


CAT_USER = "cat-cat"
CAT_PORT = 8792
CAT_CONFIG = "/etc/cat-cat"
CAT_LOG = "/var/log/cat-cat"
CAT_STATE = "/var/lib/cat-cat"
#: The files of cat's directory that are secrets.
CAT_SECRETS = ("app-key.pem", "webhook-secret", "slack-bot-token", "slack-signing-secret", "model-key")
#: Secrets cat may hold and can run without: the key of its web search, and
#: the key it writes its notebook with.
CAT_OPTIONAL_SECRETS = ("web-search-key", "notebook-key", "notebook-app-key.pem", "drive-key.json")
#: A file cat may hold that is no secret: the id of the App its notebook is written with.
CAT_OPTIONAL_PLAIN = ("notebook-app-id",)


def cat_unit() -> str:
    return f"""\
[Unit]
Description=The CAT System's cat
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User={CAT_USER}
Group={CAT_USER}
Environment="CAT_CONFIG={CAT_CONFIG}"
Environment="CAT_LOG={CAT_LOG}/cat.jsonl"
Environment="CAT_STATE={CAT_STATE}/cat.db"
Environment="CAT_SPENDING={SPENDING_FILE}"
ExecStart=/opt/cat-core/cat/current/bin/cat-cat serve --host 127.0.0.1 --port {CAT_PORT}
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
PrivateDevices=true
ReadWritePaths={CAT_LOG} {CAT_STATE}
ReadOnlyPaths={CAT_CONFIG} {SPENDING}
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
"""


def cat_caddy() -> str:
    """The lines for the host's Caddyfile, inside the site's block."""
    return f"""\
    handle /cat/* {{
        request_body {{
            max_size 6MB
        }}
        reverse_proxy 127.0.0.1:{CAT_PORT}
    }}
"""


def cat_install_script(settings: model.Settings) -> str:
    """Run as root on the host, from a directory holding settings.yaml,
    app-id, cat-cat.service, cat's five secrets, and, when the installation
    has one, the key of cat's web search. It creates cat's user,
    installs the pinned release in a place of cat's own, and starts cat's
    service. Safe to run twice."""
    core = settings.core
    source = f"git+https://github.com/{core.owner}/{core.repository}@{core.tag}"
    directive = settings.hazard_directive or ""
    needed = f"settings.yaml app-id cat-cat.service {directive}".strip()
    secrets = " ".join(CAT_SECRETS)
    optional = " ".join(CAT_OPTIONAL_SECRETS)
    plain = " ".join(CAT_OPTIONAL_PLAIN)
    installed = f"settings.yaml app-id {plain} {secrets} {optional} {directive}".strip()
    wedged = wedged_spending()
    return f"""\
#!/usr/bin/env bash
# Installs cat's service at {core.tag}. Creates the user {CAT_USER}, writes
# under /opt/cat-core/cat, {CAT_CONFIG}, {CAT_LOG}, and {CAT_STATE}, installs a
# systemd unit, and (re)starts cat-cat. It removes cat's secrets from this
# directory once they are installed. It changes nothing else: not the
# blackboard's service, and not any other service on the host.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
for f in {needed}; do
  [ -s "$here/$f" ] || {{ echo "missing: $f" >&2; exit 1; }}
done
# On a second run the secrets are already installed and no longer here.
for f in {secrets}; do
  [ -s "$here/$f" ] || [ -s {CAT_CONFIG}/$f ] || {{ echo "missing: $f" >&2; exit 1; }}
done
id -u {CAT_USER} >/dev/null 2>&1 || useradd --system --user-group --home-dir /nonexistent --shell /usr/sbin/nologin {CAT_USER}
install -d -m 0750 -o root -g {CAT_USER} {CAT_CONFIG}
install -d -m 0750 -o {CAT_USER} -g {CAT_USER} {CAT_LOG} {CAT_STATE}
# The spending's state: cat reads it and cannot write it. The blackboard's
# own install writes it; here the directory is only made sure of, so that
# cat's service starts on a host where cat is installed first.
install -d -m 0755 -o root -g root {SPENDING}
if [ ! -s {SPENDING_FILE} ]; then
  umask 022
  cat > {SPENDING_FILE} <<'SPENDING'
{wedged}
SPENDING
  chown root:root {SPENDING_FILE}
  chmod 0644 {SPENDING_FILE}
fi
# Rotated for the same reasons as the blackboard's, and not compressed for
# the same reason: a removal rewrites every file the log is kept in.
install -d -m 0755 -o root -g root /etc/logrotate.d
cat > /etc/logrotate.d/{CAT_USER} <<'ROTATE'
{CAT_LOG}/*.jsonl {{
  weekly
  rotate 4
  missingok
  notifempty
  nocompress
  su {CAT_USER} {CAT_USER}
  create 0640 {CAT_USER} {CAT_USER}
}}
ROTATE
chmod 0644 /etc/logrotate.d/{CAT_USER}
for f in {installed}; do
  if [ -s "$here/$f" ]; then install -m 0640 -o root -g {CAT_USER} "$here/$f" {CAT_CONFIG}/$f; fi
done
# The copies brought here to be installed are removed once the installed
# ones are confirmed the same. The operator's own machine keeps the originals.
for f in {secrets} {optional}; do
  if [ -e "$here/$f" ] && cmp -s "$here/$f" {CAT_CONFIG}/$f; then rm -f -- "${{here:?}}/${{f:?}}"; fi
done
install -d -m 0755 /opt/cat-core/cat
release="/opt/cat-core/cat/{core.tag}"
# uv's own Python is kept where the service's user can read it.
export UV_PYTHON_INSTALL_DIR=/opt/cat-core/python
if [ ! -x "$release/bin/cat-cat" ]; then
  uv venv --python 3.12 "$release"
  uv pip install --python "$release/bin/python" \\
    "cat-core-contracts @ {source}#subdirectory=contracts" \\
    "cat-core-model @ {source}#subdirectory=model" \\
    "cat-core-blackboard @ {source}#subdirectory=blackboard" \\
    "cat-core-cat @ {source}#subdirectory=cat"
fi
# What cat keeps (its threads, its queue, what it has seen) is carried across
# the release as it is. A copy is taken first, with the service still
# running, and nothing is switched if the copy cannot be made.
if [ -s {CAT_STATE}/cat.db ]; then
  install -d -m 0700 -o {CAT_USER} -g {CAT_USER} {CAT_STATE}/copies
  runuser -u {CAT_USER} -- "$release/bin/cat-cat" copy-store --to {CAT_STATE}/copies --label "before-{core.tag}"
fi
ln -sfn "$release" /opt/cat-core/cat/current
install -m 0644 "$here/cat-cat.service" /etc/systemd/system/cat-cat.service
systemctl daemon-reload
systemctl enable cat-cat.service
systemctl restart cat-cat.service
sleep 2
systemctl is-active cat-cat.service
"""


def render_cat(settings: model.Settings) -> dict[str, str]:
    """The files the host needs to run cat, beside the blackboard and under
    another user."""
    if settings.host is None:
        raise ValueError("the settings name no host")
    if settings.cat is None:
        raise ValueError("the settings name no account for cat")
    return {
        "cat-cat.service": cat_unit(),
        "Caddyfile.cat.lines": cat_caddy(),
        "install-cat.sh": cat_install_script(settings),
    }


def render(settings: model.Settings) -> dict[str, str]:
    if settings.host is None:
        raise ValueError("the settings name no host")
    return {
        "cat-blackboard.service": unit(),
        "Caddyfile.lines": caddy(settings),
        "install-blackboard.sh": install_script(settings),
    }
