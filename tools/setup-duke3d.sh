#!/usr/bin/env bash
#
# setup-duke3d.sh - fetch the pinned upstream chocolate_duke3D C engine source (GPLv2)
# and (optionally, with --grp) Shareware DUKE3D.GRP v1.3D into build/, which is
# gitignored and spared by `make clean`.
#
# Nothing from upstream chocolate_duke3D or any GRP is committed in this repository
# (SPEC.md 144.1). What is committed is the pinned commit hash and SHA-256
# below, plus the os8088 host package and platform backend under apps/duke3d/.
#
# Usage:
#   tools/setup-duke3d.sh                   fetch chocolate_duke3D into build/duke3d-src
#   tools/setup-duke3d.sh --grp             also fetch Shareware DUKE3D.GRP v1.3D
#   tools/setup-duke3d.sh --build-dir DIR   use DIR instead of build/
#   tools/setup-duke3d.sh --check           report what is there, change nothing
#
set -euo pipefail

DUKE3D_REPO="https://github.com/fabiensanglard/chocolate_duke3D.git"
DUKE3D_PIN="1cfa1909aa1f5a5ab159301044ca499673bc2283"

GRP_SHA="f943d0c2e2a0803a644a2107c81ea897dec87596d9dd1a6a432131ad6f5818d6"
GRP_URLS=(
    "https://archive.org/download/3dduke13/3dduke13.zip"
)

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/build"
MODE=setup
WANT_GRP=0

while [ $# -gt 0 ]; do
    case "$1" in
        --build-dir) BUILD="$2"; shift 2 ;;
        --grp) WANT_GRP=1; shift ;;
        --check) MODE=check; shift ;;
        *) echo "setup-duke3d.sh: unknown argument $1" >&2; exit 2 ;;
    esac
done

SRC="$BUILD/duke3d-src"
GRPDIR="$BUILD/duke3d-grp"
GRP="$GRPDIR/DUKE3D.GRP"

sha256_file() {
    if command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        sha256sum "$1" | awk '{print $1}'
    fi
}

if [ "$MODE" = check ]; then
    ok=0
    if [ -d "$SRC/.git" ] && [ "$(git -C "$SRC" rev-parse HEAD 2>/dev/null)" = "$DUKE3D_PIN" ]; then
        echo "setup-duke3d: source ready at $SRC ($DUKE3D_PIN)"
    else
        echo "setup-duke3d: source not installed (run tools/setup-duke3d.sh)"
        ok=1
    fi
    if [ "$WANT_GRP" = 1 ]; then
        if [ -f "$GRP" ] && [ "$(sha256_file "$GRP")" = "$GRP_SHA" ]; then
            echo "setup-duke3d: Shareware DUKE3D.GRP v1.3D ready at $GRP"
        else
            echo "setup-duke3d: DUKE3D.GRP not installed (run tools/setup-duke3d.sh --grp)"
            ok=1
        fi
    fi
    exit "$ok"
fi

# --- 1. Fetch pinned chocolate_duke3D source ---------------------------------
if [ ! -d "$SRC/.git" ] || [ "$(git -C "$SRC" rev-parse HEAD 2>/dev/null)" != "$DUKE3D_PIN" ]; then
    rm -rf "$SRC"
    mkdir -p "$SRC"
    echo "setup-duke3d: fetching chocolate_duke3D ($DUKE3D_PIN) into $SRC"
    git init -q "$SRC"
    git -C "$SRC" remote add origin "$DUKE3D_REPO"
    git -C "$SRC" fetch --depth 1 origin "$DUKE3D_PIN"
    git -C "$SRC" checkout -q FETCH_HEAD
fi
echo "setup-duke3d: chocolate_duke3D ready at $SRC ($DUKE3D_PIN)"

# --- 2. Optionally fetch Shareware DUKE3D.GRP v1.3D --------------------------
if [ "$WANT_GRP" = 1 ]; then
    if [ -f "$GRP" ] && [ "$(sha256_file "$GRP")" = "$GRP_SHA" ]; then
        echo "setup-duke3d: Shareware DUKE3D.GRP v1.3D ready at $GRP"
        exit 0
    fi
    command -v unzip >/dev/null 2>&1 || { echo "setup-duke3d: needs unzip" >&2; exit 1; }
    mkdir -p "$GRPDIR"
    tmp="$GRPDIR/.duke3d.tmp"
    shr="$GRPDIR/.dn3dsw13.shr"
    rm -f "$tmp" "$shr" "$GRP"
    fetched=0
    for url in "${GRP_URLS[@]}"; do
        echo "setup-duke3d: trying $url"
        if curl -fsSL --retry 2 -o "$tmp" "$url"; then
            unzip -o -j -q "$tmp" '*DN3DSW13.SHR' '*dn3dsw13.shr' -d "$GRPDIR" 2>/dev/null || true
            if [ -f "$GRPDIR/DN3DSW13.SHR" ]; then
                mv "$GRPDIR/DN3DSW13.SHR" "$shr"
            elif [ -f "$GRPDIR/dn3dsw13.shr" ]; then
                mv "$GRPDIR/dn3dsw13.shr" "$shr"
            fi
            if [ -f "$shr" ]; then
                unzip -o -j -q "$shr" '*DUKE3D.GRP' '*duke3d.grp' -d "$GRPDIR" 2>/dev/null || true
                [ -f "$GRPDIR/duke3d.grp" ] && mv "$GRPDIR/duke3d.grp" "$GRP"
            fi
            rm -f "$tmp" "$shr"
            if [ -f "$GRP" ] && [ "$(sha256_file "$GRP")" = "$GRP_SHA" ]; then
                fetched=1
                break
            fi
            echo "setup-duke3d: checksum mismatch from $url, trying next mirror" >&2
            rm -f "$GRP"
        fi
    done
    if [ "$fetched" != 1 ]; then
        echo "setup-duke3d: could not fetch verified Shareware DUKE3D.GRP v1.3D ($GRP_SHA)" >&2
        exit 1
    fi
    echo "setup-duke3d: Shareware DUKE3D.GRP v1.3D verified at $GRP"
fi
