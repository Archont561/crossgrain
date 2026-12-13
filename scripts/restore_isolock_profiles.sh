#!/bin/sh
# Restore every supported Linux development profile; transport is Git-only.
set -eu

root=$(CDPATH='' cd -P "$(dirname "$0")/.." && pwd -P)
cd "$root"
platform=linux-64
mode=${1:---remote}
case "$mode" in
    --remote|--offline) ;;
    *) printf '%s\n' 'Usage: sh scripts/restore_isolock_profiles.sh [--remote|--offline]' >&2; exit 2 ;;
esac

# The committed bootstrap script verifies the published Isolock and Pixi seeds before use.
# --remote fetches only the configured Git storage ref; --offline requires the full CAS locally.
if [ "$mode" = "--remote" ]; then
    sh .isolock/bootstrap.sh --profile default --platform "$platform" --remote
else
    sh .isolock/bootstrap.sh --profile default --platform "$platform" --offline
fi
isolock="$root/.isolock/bin/isolock"
[ -x "$isolock" ] || { printf '%s\n' 'Isolock seed launcher was not provisioned.' >&2; exit 1; }

# Profile bootstrap fetches the default closure over Git (when requested), then syncs offline.

for profile in docs release gherkin jinja; do
    if [ "$mode" = "--remote" ]; then
        "$isolock" fetch --profile "$profile" --platform "$platform"
    fi
    "$isolock" sync --profile "$profile" --platform "$platform" --locked --offline
done

cat <<'EOF'
All five Pixi profiles were restored for linux-64. Isolock used the Git storage ref for
transport; profile materialization ran offline. The docs profile currently restores its
Pixi tool environment only: the repository's Bun lockfile is rejected by Isolock 0.2.2,
so npm packages are not yet covered by this offline restore.

To run Crossgrain from this checkout without installing its editable package:
  . .isolock/activate/default-linux-64
  PYTHONPATH="$PWD/crossgrain/src" "$(readlink -f .pixi/envs/default/bin/python)" -m crossgrain validate
EOF
