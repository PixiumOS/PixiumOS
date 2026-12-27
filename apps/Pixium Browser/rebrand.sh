#!/bin/sh
# rename the engine to Pixium Browser and give it the Pixium icon: rebrand.sh ENGINE_DIR ICON
set -e
J="$(readlink -f "$1")/browser/omni.ja"; I="$(readlink -f "$2")"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
unzip -qo "$J" -d "$T/x" >/dev/null 2>&1 || [ -d "$T/x/chrome" ]
find "$T/x" \( -name brand.ftl -o -name brand.properties \) -exec sed -i -E '/^[^#]*=/s/(Mozilla )?Firefox( Nightly)?/Pixium Browser/g' {} +
find "$T/x/chrome/browser/content/branding" -name '*.png' -exec cp "$I" {} \;
# About window and Settings show the Pixium version
find "$T/x" -name aboutDialog.js -exec sed -i 's/version: AppConstants\.MOZ_APP_VERSION_DISPLAY,/version: "1.0",/' {} +
find "$T/x" -name about-firefox.mjs -exec sed -i 's/let version = AppConstants\.MOZ_APP_VERSION_DISPLAY;/let version = "1.0";/' {} +
(cd "$T/x" && zip -qr9XD "$T/o.ja" .); cp "$T/o.ja" "$J"
for f in "$1"/browser/chrome/icons/default/*.png; do cp "$I" "$f"; done
