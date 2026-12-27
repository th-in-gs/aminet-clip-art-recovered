#!/bin/sh
# Download the archives from Aminet and rebuild everything in this repository.
# Needs: python3 with Pillow + numpy + skia-pathops, 7zz (7-Zip), potrace, pstoedit, ghostscript, librsvg, curl.
# Working files go to build/ (ignored by git).
set -eu
cd "$(dirname "$0")/.."
PY="${PY:-python3}"
mkdir -p build/archives build/extracted build/manifests build/work/tmp
for path in pix/clip/Borders1 pix/clip/Borders2 pix/clip/Borders3 pix/clip/Borders4 \
            pix/clip/ChristmasClip1 pix/clip/ChristmasClip2 pix/clip/Holiday1 pix/clip/Holiday2 \
            pix/clip/Xmas1 pix/clip/Xmas2 pix/clip/Xmas3 pix/eps/borders pix/eps/holiday; do
  name="${path##*/}"
  [ -f "build/archives/$name.lha" ] || curl -fsSL -o "build/archives/$name.lha" "https://aminet.net/$path.lha"
done
(cd build && shasum -a 256 -c ../data/archives.sha256)
for a in build/archives/*.lha; do
  name="$(basename "$a" .lha)"
  # "borders" and "Borders1" etc. are different sets; each gets its own folder
  [ -d "build/extracted/$name" ] || 7zz x -y -o"build/extracted/$name" "$a" > /dev/null
done
"$PY" tools/inventory.py build > /dev/null
"$PY" tools/convert.py --workers "${WORKERS:-6}"
"$PY" tools/convert_eps.py
"$PY" tools/normalize_odd.py
"$PY" tools/verify.py
"$PY" tools/verify_eps.py
"$PY" tools/build_repo.py
