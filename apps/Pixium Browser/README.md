# Pixium Browser

Source files recovered from pixium-browser 4.0.2 (amd64).

| Repo path | Installed path |
|---|---|
| bin/pixium-browser | /usr/bin/pixium-browser |
| lib/ | /usr/lib/pixium-browser/ |
| share/ | /usr/share/ |
| assets/pixium.png | /usr/lib/pixium-browser/pixium.png, /usr/share/pixmaps/pixium-browser.png, /usr/share/icons/hicolor/512x512/apps/pixium-browser.png |
| packaging/DEBIAN/ | package control files |

Not committed: the Firefox 162.0 engine (/usr/lib/pixium-browser/engine) and uBlock Origin 1.78.2 (/usr/lib/pixium-browser/ubo.xpi). A build script must fetch both.

The package build also copies lib/gecko/autoconfig.js to engine/defaults/pref/, pixium.cfg to engine/ and policies.json to engine/distribution/.
