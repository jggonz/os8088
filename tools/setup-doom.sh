#!/usr/bin/env bash
#
# setup-doom.sh - fetch the pinned upstream doomgeneric C engine source (GPLv2)
# and (optionally, with --wad) Shareware DOOM1.WAD v1.9 into build/, which is
# gitignored and spared by `make clean`.
#
# Nothing from upstream DOOM or any WAD is committed in this repository
# (SPEC.md 141.1). What is committed is the pinned commit hash and SHA-256
# below, plus the os8088 host package and platform backend under apps/doom/.
#
# Usage:
#   tools/setup-doom.sh                     fetch doomgeneric into build/doom-src
#   tools/setup-doom.sh --wad               also fetch Shareware DOOM1.WAD v1.9
#   tools/setup-doom.sh --build-dir DIR     use DIR instead of build/
#   tools/setup-doom.sh --check             report what is there, change nothing
#
set -euo pipefail

DOOM_REPO="https://github.com/ozkl/doomgeneric.git"
DOOM_PIN="e257a09527062bfb986b6e5e0780839b6cbd5b71"

WAD_SHA="1d7d43be501e67d927e415e0b8f3e29c3bf33075e859721816f652a526cac771"
WAD_URLS=(
    "https://archive.org/download/DoomsharewareEpisode/doom.ZIP"
)

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/build"
MODE=setup
WANT_WAD=0

while [ $# -gt 0 ]; do
    case "$1" in
        --build-dir) BUILD="$2"; shift 2 ;;
        --wad) WANT_WAD=1; shift ;;
        --check) MODE=check; shift ;;
        *) echo "setup-doom.sh: unknown argument $1" >&2; exit 2 ;;
    esac
done

SRC="$BUILD/doom-src"
WADDIR="$BUILD/doom-wad"
WAD="$WADDIR/DOOM1.WAD"

sha256_file() {
    if command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        sha256sum "$1" | awk '{print $1}'
    fi
}

if [ "$MODE" = check ]; then
    ok=0
    if [ -d "$SRC/.git" ] && [ "$(git -C "$SRC" rev-parse HEAD 2>/dev/null)" = "$DOOM_PIN" ]; then
        echo "setup-doom: source ready at $SRC ($DOOM_PIN)"
    else
        echo "setup-doom: source not installed (run tools/setup-doom.sh)"
        ok=1
    fi
    if [ "$WANT_WAD" = 1 ]; then
        if [ -f "$WAD" ] && [ "$(sha256_file "$WAD")" = "$WAD_SHA" ]; then
            echo "setup-doom: Shareware DOOM1.WAD v1.9 ready at $WAD"
        else
            echo "setup-doom: DOOM1.WAD not installed (run tools/setup-doom.sh --wad)"
            ok=1
        fi
    fi
    exit "$ok"
fi

# --- 1. Fetch pinned doomgeneric source --------------------------------------
if [ ! -d "$SRC/.git" ] || [ "$(git -C "$SRC" rev-parse HEAD 2>/dev/null)" != "$DOOM_PIN" ]; then
    rm -rf "$SRC"
    mkdir -p "$SRC"
    echo "setup-doom: fetching doomgeneric ($DOOM_PIN) into $SRC"
    git init -q "$SRC"
    git -C "$SRC" remote add origin "$DOOM_REPO"
    git -C "$SRC" fetch --depth 1 origin "$DOOM_PIN"
    git -C "$SRC" checkout -q FETCH_HEAD
fi
echo "setup-doom: doomgeneric ready at $SRC ($DOOM_PIN)"

# --- 2. Optionally fetch Shareware DOOM1.WAD v1.9 ----------------------------
if [ "$WANT_WAD" = 1 ]; then
    if [ -f "$WAD" ] && [ "$(sha256_file "$WAD")" = "$WAD_SHA" ]; then
        echo "setup-doom: Shareware DOOM1.WAD v1.9 ready at $WAD"
        exit 0
    fi
    mkdir -p "$WADDIR"
    tmp="$WADDIR/.doom1.tmp"
    rm -f "$tmp" "$WAD"
    fetched=0
    for url in "${WAD_URLS[@]}"; do
        echo "setup-doom: trying $url"
        if curl -fsSL --retry 2 -o "$tmp" "$url"; then
            if [[ "$url" == *.ZIP || "$url" == *.zip ]]; then
                unzip -o -j -q "$tmp" '*DOOM1.WAD' '*doom1.wad' -d "$WADDIR" 2>/dev/null || true
                [ -f "$WADDIR/doom1.wad" ] && mv "$WADDIR/doom1.wad" "$WAD"
                rm -f "$tmp"
            else
                mv "$tmp" "$WAD"
            fi
            if [ -f "$WAD" ] && [ "$(sha256_file "$WAD")" = "$WAD_SHA" ]; then
                fetched=1
                break
            fi
            echo "setup-doom: checksum mismatch from $url, trying next mirror" >&2
            rm -f "$WAD"
        fi
    done
    if [ "$fetched" != 1 ]; then
        echo "setup-doom: could not fetch verified Shareware DOOM1.WAD v1.9 ($WAD_SHA)" >&2
        exit 1
    fi
    echo "setup-doom: Shareware DOOM1.WAD v1.9 verified at $WAD"
fi
