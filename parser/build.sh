#!/bin/sh
# Builds the demo parser: makes sure the QCBOR submodule (external/QCBOR) is
# fetched and at the commit this repository records, then builds QCBOR and
# nanddb_parse with make.
#
#   ./build.sh          fetch QCBOR if needed, then build ./nanddb_parse
#   ./build.sh clean    remove what the build made
set -eu
cd "$(dirname "$0")"

if [ "${1:-}" = "clean" ]; then
    exec make clean
fi

if git rev-parse --git-dir >/dev/null 2>&1; then
    # Fetches the submodule on first use; afterwards only checks out the
    # recorded commit if it isn't already.
    git submodule update --init -- external/QCBOR
elif [ ! -f external/QCBOR/inc/qcbor/qcbor_decode.h ]; then
    echo "external/QCBOR is missing and this isn't a git checkout:" >&2
    echo "  git clone https://github.com/laurencelundblade/QCBOR.git external/QCBOR" >&2
    exit 1
fi

make "$@"
echo "built ./nanddb_parse; try: ./nanddb_parse ../build/database.cborbin K9F1G08"
