#!/usr/bin/env bash
# Save what is on the clipboard as one of an installation's credential
# files, without showing it.
#
#     bash operations/clip-to-credential.sh DIRECTORY NAME [--replace]
#
# For a value a website shows once and a person copies: an OAuth app's
# client secret, a token. It writes DIRECTORY/NAME, readable by its owner
# alone, from the clipboard with the spaces and newlines around it taken
# off, and prints the file's length and the start of its SHA-256, never the
# value. It writes over nothing unless --replace is given, and changes
# nothing else.
set -euo pipefail

dir="${1:?usage: clip-to-credential.sh DIRECTORY NAME [--replace]}"
name="${2:?usage: clip-to-credential.sh DIRECTORY NAME [--replace]}"
[ -d "$dir" ] || { echo "no such directory: $dir" >&2; exit 1; }
case "$name" in */*) echo "NAME is a file's name, not a path" >&2; exit 1;; esac
target="$dir/$name"
if [ -e "$target" ] && [ "${3:-}" != "--replace" ]; then
  echo "$target is there already; pass --replace to write over it" >&2
  exit 1
fi

if [ "${XDG_SESSION_TYPE:-}" = wayland ] && command -v wl-paste >/dev/null 2>&1; then
  read_clipboard=(wl-paste --no-newline)
elif command -v xclip >/dev/null 2>&1; then
  read_clipboard=(xclip -selection clipboard -o)
elif command -v xsel >/dev/null 2>&1; then
  read_clipboard=(xsel --clipboard --output)
else
  echo "no program to read the clipboard with (wl-paste, xclip, or xsel)" >&2
  exit 1
fi

umask 077
value="$("${read_clipboard[@]}" | tr -d '[:space:]')"
[ -n "$value" ] || { echo "the clipboard is empty" >&2; exit 1; }
printf '%s' "$value" > "$target"
echo "wrote $target: ${#value} characters, sha256 $(printf '%s' "$value" | sha256sum | cut -c1-12)"
