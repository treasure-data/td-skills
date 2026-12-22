#!/bin/sh
# Check a site folder, then zip its CONTENTS (index.html at the ZIP root) for
# manual upload in Engage Studio > Landing Pages.
# Usage: build_zip.sh <site_dir> <out.zip>
set -e
[ $# -eq 2 ] || { echo "usage: build_zip.sh <site_dir> <out.zip>" >&2; exit 2; }
SITE=$(cd "$1" && pwd)
mkdir -p "$(dirname "$2")"
OUT=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
python3 -I "$(dirname "$0")/check_site.py" "$SITE"
rm -f "$OUT"
# -D: file entries only (same shape as ZIPs already accepted by the Engage upload);
# -X drops macOS extra attributes; exclude dotfiles and __MACOSX noise
(cd "$SITE" && zip -qrXD "$OUT" . -x '.*' -x '*/.*' -x '__MACOSX/*')
unzip -l "$OUT"
