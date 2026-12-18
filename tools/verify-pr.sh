#!/bin/sh
# Run from a reviewed, clean checkout. Use Git Bash on Windows.
set -eu
title=${1:?expected the current PR title}
base=$(git rev-parse --verify "${2:-origin/main}^{commit}")
head=$(git rev-parse --verify HEAD)
python=${PYTHON:-python}

check_checkout() {
    changes=$(git status --porcelain)
    if [ -n "$changes" ] || [ "$(git rev-parse HEAD)" != "$head" ]; then
        echo 'A clean checkout of the same head is required.' >&2
        exit 1
    fi
}

check_checkout
scope=$(sh tools/check-pr.sh "$title" "$base" "$head")
case "$scope" in
    full=false) ;;
    full=true)
        topic='HEAD a refs/heads/topic b'
        main='HEAD a refs/heads/main b'
        printf '%s\n' "$topic" | sh tools/hooks/pre-push
        if printf '%s\n' "$topic" "$main" | sh tools/hooks/pre-push 2>/dev/null; then
            echo 'Direct push guard failed.' >&2
            exit 1
        fi
        node -e "if (process.versions.node.split('.')[0] !== '24') throw Error('Use Node 24')"
        node --test
        "$python" -B -m unittest discover -s tests
        for suite in S01 S02 S03 S04 S05 S06 S07 S08 S09 S10; do
            "$python" -B -m lts_research bench verify --suite "$suite" --offline
        done
        ;;
    *) echo 'Unknown PR scope.' >&2; exit 1 ;;
esac
check_checkout
printf 'Local checks passed. base=%s head=%s %s\n' "$base" "$head" "$scope"
