#!/usr/bin/env bash
# Pipeline state between runs (decision D13): data/raw (downloaded files, manifests and the VHR
# snapshots, which the source no longer publishes) and data/landing (Parquet), packed into one file
# and kept as an asset of the GitHub Release "pipeline-state". The DuckDB file is not kept: dbt rebuilds it.
#
#   scripts/state.sh download   fetch state.tar.gz (no-op if the release does not exist yet)
#   scripts/state.sh unpack     extract it into data/ and record a baseline for the upload check
#   scripts/state.sh pack       write state.tar.gz from data/raw and data/landing
#   scripts/state.sh upload     upload state.tar.gz + a dated copy, keep the newest KEEP dated copies
#
# Needs the GitHub CLI (gh) logged in, or GH_TOKEN set (GitHub Actions). Run from the repo root.
set -euo pipefail

TAG="pipeline-state"
FILE="state.tar.gz"
KEEP="${KEEP:-6}"
BASELINE=".state_baseline"   # VHR snapshot count after unpack; upload refuses to go below it

vhr_snapshots() { ls data/raw/s12_vhr/*.html 2>/dev/null | wc -l | tr -d ' '; }

case "${1:-}" in
  download)
    if ! gh release view "$TAG" >/dev/null 2>&1; then
      echo "No release '$TAG' yet: starting without saved state."
      exit 0
    fi
    if gh release view "$TAG" --json assets -q '.assets[].name' | grep -qx "$FILE"; then
      gh release download "$TAG" --pattern "$FILE" --clobber   # fails the run if the download breaks
      echo "Downloaded $FILE ($(du -h "$FILE" | cut -f1))."
    else
      echo "Release '$TAG' has no $FILE yet: starting without saved state."
    fi
    ;;
  unpack)
    if [ -f "$FILE" ]; then
      tar -xzf "$FILE"
      find data -name '._*' -type f -delete   # macOS metadata files from older archives
      echo "Unpacked $FILE: $(vhr_snapshots) VHR snapshot(s)."
    fi
    vhr_snapshots > "$BASELINE"
    ;;
  pack)
    # COPYFILE_DISABLE stops macOS tar adding '._*' metadata files (they look like broken Parquet on Linux)
    COPYFILE_DISABLE=1 tar -czf "$FILE" --exclude='.gitkeep' --exclude='._*' --exclude='.DS_Store' data/raw data/landing
    echo "Packed $FILE ($(du -h "$FILE" | cut -f1)), $(vhr_snapshots) VHR snapshot(s)."
    ;;
  upload)
    [ -f "$FILE" ] || { echo "No $FILE to upload; run pack first." >&2; exit 1; }
    before=$(cat "$BASELINE" 2>/dev/null || echo 0)
    now=$(tar -tzf "$FILE" | grep -c '^data/raw/s12_vhr/.*\.html$' || true)
    if [ "$now" -lt "$before" ]; then
      echo "Refusing to upload: $now VHR snapshots, fewer than the $before restored. History would be lost." >&2
      exit 1
    fi
    if ! gh release view "$TAG" >/dev/null 2>&1; then
      gh release create "$TAG" --title "Pipeline state" --latest=false \
        --notes "Data files kept between pipeline runs (decision D13). Public open data, CC BY 4.0. Not a software release."
    fi
    dated="state-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
    cp "$FILE" "$dated"
    gh release upload "$TAG" "$FILE" "$dated" --clobber
    rm -f "$dated"
    gh release view "$TAG" --json assets -q '.assets[].name' | grep '^state-.*\.tar\.gz$' | sort -r \
      | tail -n +"$((KEEP + 1))" | while read -r old; do
          gh release delete-asset "$TAG" "$old" -y
          echo "Deleted old copy $old."
        done
    echo "Uploaded $FILE and $dated to release '$TAG'."
    ;;
  *)
    echo "Usage: $0 {download|unpack|pack|upload}" >&2
    exit 2
    ;;
esac
