#!/bin/sh
# Builds the NVAI icon and logo files for Open WebUI from the SVGs in svg/ (branding plan step 1).
# svg/nvai-logo.svg is a copy of the owner's source/NVAILogo.svg; nvai-logo-dark.svg and nvai-mark-tile.svg are
# hand-made variants of it. Needs only Google Chrome (headless render) and macOS sips; the .ico is a PNG inside an
# ICO header (valid since Windows Vista and in every current browser).
# Usage: sh branding/assets/build.sh   (writes into branding/assets/out/)
set -eu
cd "$(dirname "$0")"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p out

# render <svg> <width> <height> <out.png>: the SVG is fitted (aspect kept) into a transparent canvas
render() {
  printf '<html><body style="margin:0;background:transparent"><img src="file://%s" style="width:%spx;height:%spx;object-fit:contain;display:block"></body></html>' \
    "$PWD/$1" "$2" "$3" > "$TMP/page.html"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --default-background-color=00000000 \
    --window-size="$2,$3" --screenshot="$TMP/shot.png" "file://$TMP/page.html" >/dev/null 2>&1
  mv "$TMP/shot.png" "$4"
}

# square icons: the mark on a white rounded tile (readable on light and dark tabs)
render svg/nvai-mark-tile.svg 512 512 out/favicon.png
render svg/nvai-mark-tile.svg 96 96 out/favicon-96x96.png
render svg/nvai-mark-tile.svg 180 180 out/apple-touch-icon.png
render svg/nvai-mark-tile.svg 192 192 out/web-app-manifest-192x192.png
render svg/nvai-mark-tile.svg 512 512 out/web-app-manifest-512x512.png
render svg/nvai-mark-tile.svg 256 256 out/nvai-avatar.png
render svg/nvai-mark-tile.svg 32 32 "$TMP/fav32.png"
cp svg/nvai-mark-tile.svg out/favicon.svg

# full logo (mark + NVAI): loading splash in light and dark mode, and logo.png
render svg/nvai-logo.svg 500 500 out/splash.png
render svg/nvai-logo-dark.svg 500 500 out/splash-dark.png
render svg/nvai-logo.svg 500 500 out/logo.png

# favicon.ico = 6-byte header + one 16-byte directory entry + the 32px PNG
/usr/bin/python3 - "$TMP/fav32.png" out/favicon.ico <<'EOF'
import struct, sys
png = open(sys.argv[1], "rb").read()
head = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 32, 32, 0, 0, 1, 32, len(png), 22)
open(sys.argv[2], "wb").write(head + png)
EOF

for f in out/*.png; do printf '%s %s\n' "$f" "$(sips -g pixelWidth -g pixelHeight "$f" | awk '/pixel/{printf "%s ", $2}')"; done
