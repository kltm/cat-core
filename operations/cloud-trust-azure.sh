#!/usr/bin/env bash
# Tells the cloud's directory (Microsoft Entra) to trust an installation's
# machines workflow, so that the workflow's jobs can sign in to the cloud.
# Run by a person signed in there (`az login`) and to GitHub (`gh auth
# login`), after `cat-install setup` has been run for the installation.
#
#   operations/cloud-trust-azure.sh SETTINGS            shows what is trusted now and what would be
#                                                       added. It changes nothing.
#   operations/cloud-trust-azure.sh SETTINGS --apply    adds one federated credential to the
#                                                       application the sign-in uses. Nothing else
#                                                       is changed, and nothing is removed.
#
# It reads the organization's variable AZURE_CLIENT_ID (which application),
# and what `cat-install cloud-trust` prints (what to trust). The
# application's id is never printed.
#
# To undo: az ad app federated-credential delete --id <the application> \
#            --federated-credential-id cat-machines-<organization>
set -euo pipefail
[ "$#" -ge 1 ] || { echo "usage: $0 SETTINGS [--apply]" >&2; exit 2; }
settings="$(realpath "$1")"
apply="${2:-}"
[ -z "$apply" ] || [ "$apply" = "--apply" ] || { echo "usage: $0 SETTINGS [--apply]" >&2; exit 2; }
core="$(cd "$(dirname "$0")/.." && pwd)"
cd "$core"

organization="$(uv run python -c 'import sys, yaml; print(yaml.safe_load(open(sys.argv[1]))["organization"])' "$settings")"
[[ "$organization" =~ ^[A-Za-z0-9][A-Za-z0-9-]{0,38}$ ]] || { echo "the settings name no organization" >&2; exit 1; }
said="$(uv run cat-install cloud-trust --settings "$settings")"
issuer="$(sed -n 's/^issuer: //p' <<<"$said")"
subject="$(sed -n 's/^subject: //p' <<<"$said")"
audience="$(sed -n 's/^audience: //p' <<<"$said")"
[ -n "$issuer" ] && [ -n "$subject" ] && [ -n "$audience" ] || { echo "cat-install did not say what to trust" >&2; exit 1; }
app="$(gh variable get AZURE_CLIENT_ID --org "$organization")"
[[ "$app" =~ ^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$ ]] || { echo "the organization has no usable AZURE_CLIENT_ID" >&2; exit 1; }
name="cat-machines-$organization"

echo "To be trusted, for $organization:"
echo "  name:     $name"
echo "  issuer:   $issuer"
echo "  subject:  $subject"
echo "  audience: $audience"
echo "Trusted now by the application:"
now="$(az ad app federated-credential list --id "$app" --query "[].[name, subject]" -o tsv)"
sed 's/^/  /' <<<"${now:-(nothing)}"
if cut -f2 <<<"$now" | grep -qxF -- "$subject"; then
  echo "This subject is trusted already. Nothing to add."
  exit 0
fi
if [ "$apply" != "--apply" ]; then
  echo "Nothing was changed. Run again with --apply to add it."
  exit 0
fi
parameters="$(mktemp)"
trap 'rm -f -- "$parameters"' EXIT
NAME="$name" ISSUER="$issuer" SUBJECT="$subject" AUDIENCE="$audience" python3 - > "$parameters" <<'PY'
import json, os
print(json.dumps({
    "name": os.environ["NAME"],
    "issuer": os.environ["ISSUER"],
    "subject": os.environ["SUBJECT"],
    "description": "The CAT System's machines workflow, as this organization's cat-operations calls it.",
    "audiences": [os.environ["AUDIENCE"]],
}))
PY
az ad app federated-credential create --id "$app" --parameters "$parameters" \
  --query "{name: name, issuer: issuer, subject: subject}" -o json
echo "Added."
