#!/usr/bin/env bash
set -euo pipefail

EXCLUDES=(
  --exclude='node_modules/'
  --exclude='target/'
  --exclude='dist/'
  --exclude='build/'
  --exclude='.next/'
  --exclude='.cache/'
)

case "$(basename "$0")" in
  sync-to-host)
    rsync -av --delete "${EXCLUDES[@]}" /home/coder/workspace/ /home/coder/shared/
    ;;
  sync-from-host)
    rsync -av "${EXCLUDES[@]}" /home/coder/shared/ /home/coder/workspace/
    ;;
  *)
    echo "Usage: sync-to-host | sync-from-host" >&2
    exit 1
    ;;
esac
