#!/usr/bin/env bash
#
# check-build-rules.sh - fail when make cannot read the build rules of some
# suite, without building anything (CI: .github/workflows/ci.yml).
#
# It runs tools/dump-build-rules.sh (make -n all / install for every suite, and
# the styles with no SUITE) and looks in its output for what make prints when it
# stops or warns about the makefiles: "*** ..." errors ($(error ...), a missing
# rule, a bad MAPID_HEX) and "<makefile>:<line>: warning: ..." (an overriding
# recipe and the like). dump-build-rules.sh itself keeps going past such
# errors, so that a before/after comparison sees every suite.
#
# The output is kept in $1 (default: a temporary file), for a look after a
# failure.
#
#   tools/check-build-rules.sh [dump.txt]

set -euo pipefail
cd "$(dirname "$0")/.."

dump=${1:-$(mktemp)}
tools/dump-build-rules.sh > "$dump"

sections=$(grep -c '^##### ' "$dump" || true)
if [ "$sections" -eq 0 ]; then
    echo "check-build-rules.sh: dump-build-rules.sh printed nothing" >&2
    exit 1
fi

problems=$(grep -nE '\*\*\*|^[^[:space:]]*(Makefile|\.mk):[0-9]+: warning:' "$dump" || true)
if [ -n "$problems" ]; then
    echo "check-build-rules.sh: make reported errors or warnings ($dump):" >&2
    # the section each problem is in, then the problem
    awk -v lines="$(cut -d: -f1 <<< "$problems" | tr '\n' ' ')" '
        BEGIN { n = split(lines, l, " "); for (i = 1; i <= n; i++) want[l[i]] = 1 }
        /^##### / { section = $0 }
        want[NR] { print section ": " $0 }' "$dump" | sort -u | head -50 >&2
    exit 1
fi
echo "check-build-rules.sh: $sections sections, no make errors or warnings"
