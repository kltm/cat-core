"""What the host needs to run the blackboard service, as files to copy.

The service runs under its own user, beside cat and unreadable by it, behind
the host's web server (Caddy on the existing hosts), which holds the
certificate. Nothing here reaches a host: `render` returns the files, and a
person copies and runs them.
"""
from __future__ import annotations

from catcore.contracts import model

USER = "cat-blackboard"
PORT = 8791
CONFIG = "/etc/cat-blackboard"
LOG = "/var/log/cat-blackboard"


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
ExecStart=/opt/cat-core/current/bin/cat-blackboard serve --host 127.0.0.1 --port {PORT}
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
PrivateDevices=true
ReadWritePaths={LOG}
ReadOnlyPaths={CONFIG}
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
    return f"""\
#!/usr/bin/env bash
# Installs the blackboard service at {core.tag}. Creates the user {USER},
# writes under /opt/cat-core, {CONFIG}, and {LOG}, installs a systemd unit,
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
for f in {installed}; do
  if [ -s "$here/$f" ]; then install -m 0640 -o root -g {USER} "$here/$f" {CONFIG}/$f; fi
done
# The copies brought here to be installed are removed once the installed
# ones are confirmed the same. The operator's own machine keeps the originals.
for f in app-key.pem webhook-secret model-key; do
  if [ -e "$here/$f" ] && cmp -s "$here/$f" {CONFIG}/$f; then rm -f "$here/$f"; fi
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


def render(settings: model.Settings) -> dict[str, str]:
    if settings.host is None:
        raise ValueError("the settings name no host")
    return {
        "cat-blackboard.service": unit(),
        "Caddyfile.lines": caddy(settings),
        "install-blackboard.sh": install_script(settings),
    }
