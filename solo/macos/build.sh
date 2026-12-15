set -euo pipefail
cd "$(dirname "$0")"
build="$1"
dest="$build/Ire Solo.app/Contents"
mkdir -p "$dest"/{MacOS,Resources/Source}
args=(-swift-version 5)
if test "$build" = test;then
 args+=(-D MAC_TEST QA.swift)
 test -L "$build/Ire Solo Edition" || ln -s "$E" "$build/Ire Solo Edition"
fi
swiftc -O -target arm64-apple-macos13.0 -o "$dest/MacOS/IreSolo" main.swift Controls.swift Connection.swift Shell.swift renderer/GameScreen.swift "${args[@]}"
cp Info.plist "$dest/"
cp Ire.icns bridge.py "$dest/Resources/"
cp Connection.swift Controls.swift Shell.swift renderer/GameScreen.swift main.swift "$dest/Resources/Source/"
plutil -lint "$dest/Info.plist"
codesign --force --sign - "$build/Ire Solo.app"
codesign -vv --strict "$build/Ire Solo.app"
