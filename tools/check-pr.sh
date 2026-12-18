#!/bin/sh
# Pass the event title as data, never as a shell expression.
set -eu
title=${1:?expected a PR title}
base=${2:?expected the base commit}
head=${3:?expected the head commit}
if ! printf '%s\n' "$title" | grep -Eq '^[a-z][a-z0-9-]*(\([a-zA-Z0-9._/-]+\))?!?: [^[:space:]]'; then
    echo 'Use a Conventional Commit title such as feat(profiles): save a profile' >&2
    exit 1
fi

if ! git rev-parse --verify --quiet "$base^{commit}" >/dev/null ||
   ! git rev-parse --verify --quiet "$head^{commit}" >/dev/null; then
    echo 'PR revision unavailable. Verify the current PR head and checkout history.' >&2
    exit 1
fi
git diff --check "$base...$head"
if ! git diff --name-only --diff-filter=AM "$base...$head" -- CHANGELOG.md | grep -Fxq CHANGELOG.md; then
    echo 'Document the change under Unreleased in CHANGELOG.md.' >&2
    exit 1
fi
if ! git show "$head:CHANGELOG.md" | grep -Fxq '## Unreleased'; then
    echo 'Keep the Unreleased heading in CHANGELOG.md.' >&2
    exit 1
fi

# Exclude only repository prose. Packaged Markdown and moved code still need tests.
if git diff --quiet --no-renames "$base...$head" -- . \
    ':(exclude)CHANGELOG.md' ':(exclude)README.md' ':(exclude)CONTRIBUTING.md' \
    ':(exclude)DESIGN.md' ':(exclude,glob)docs/**/*.md'; then
    echo 'full=false'
else
    status=$?
    [ "$status" -eq 1 ] || exit "$status"
    echo 'full=true'
fi
