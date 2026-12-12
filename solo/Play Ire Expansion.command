#!/bin/sh
set -eu
folder=$(cd "$(dirname "$0")" && pwd)
cd "$folder/Ire Solo Edition/server"
export PATH="$HOME/.docker/bin:/usr/local/bin:/opt/homebrew/bin:$PATH"
runtime="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12"
if [ ! -x "$runtime" ]; then runtime=python3; fi
exec "$runtime" -B scripts/android_x86/solo.py "$@"
