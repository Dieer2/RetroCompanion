#!/bin/sh
# Builds advent.wasm:  sh build.sh <folder of open-adventure 1.20> <command of the zig compiler>
# Source: https://gitlab.com/esr/open-adventure (BSD 2-Clause), tag 1.20, unchanged. Needs Python with PyYAML for its make_dungeon.py.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); cd "$1"; shift
[ -f dungeon.c ] || python make_dungeon.py
"$@" cc -target wasm32-wasi -Oz -s -std=c99 -w -D_DEFAULT_SOURCE -D_WASI_EMULATED_SIGNAL '-DVERSION="1.20"' -I"$HERE" -I. \
  -o "$HERE/../advent.wasm" main.c init.c actions.c score.c misc.c saveresume.c dungeon.c "$HERE/page.c" -lwasi-emulated-signal
