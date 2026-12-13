#!/bin/sh
# Lefthook supplies the original Git hook argument as one positional argument.
set -eu
if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
  echo 'commit-msg requires a readable Git commit message file' >&2
  exit 2
fi
exec pixi run --locked crossgrain run lint-commit-message < "$1"
