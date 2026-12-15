#!/bin/sh
set -eu
cd "$(dirname "$0")"
player='./Ire Solo.app/Contents/MacOS/IreSolo'
if [ ! -x "$player" ] || [ ! -d "Ire Solo Edition" ]; then
    echo 'Keep this launcher with Ire Solo.app and the Ire Solo Edition folder.'
    exit 1
fi
printf '%s\n' 'Opening Ire Solo. Leave this Terminal window open until you quit the game.'
exec "$player" "$@"
