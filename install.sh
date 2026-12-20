#!/bin/sh
# Copies every skill into ~/.claude/skills/ (overwrites older copies of the same skills).
set -e
cd "$(dirname "$0")"
mkdir -p "$HOME/.claude/skills"
for d in skills/*/; do
  cp -r "$d" "$HOME/.claude/skills/"
  echo "installed $(basename "$d")"
done
