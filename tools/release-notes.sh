#!/bin/sh
# Prints the release notes for one version from CHANGELOG.md (and CHANGELOG.de.md, if present,
# folded into a <details> block). Fails when CHANGELOG.md has no section "## [<version>]".
# Usage: tools/release-notes.sh 1.2.0 > notes.md
set -eu
version="$1"
section() {
  awk -v v="$version" '
    index($0, "## [" v "]") == 1 { on = 1; next }
    on && /^## \[/ { exit }
    on && !/^\[[^]]*\]: / && (started || NF) { started = 1; print }
  ' "$1"
}
en="$(section CHANGELOG.md)"
if [ -z "$(printf '%s' "$en" | tr -d '[:space:]')" ]; then
  echo "CHANGELOG.md has no section for $version" >&2
  exit 1
fi
printf '%s\n' "$en"
de="$( [ -f CHANGELOG.de.md ] && section CHANGELOG.de.md || true)"
if [ -n "$(printf '%s' "$de" | tr -d '[:space:]')" ]; then
  printf '\n<details>\n<summary>Deutsch</summary>\n\n%s\n\n</details>\n' "$de"
fi
