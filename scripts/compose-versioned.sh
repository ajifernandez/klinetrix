#!/bin/sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo_root=$(git -C "$script_dir/.." rev-parse --show-toplevel)
cd "$repo_root"

commit=${APP_COMMIT:-$(git rev-parse --short=12 HEAD)}
tag=$(git describe --tags --exact-match HEAD 2>/dev/null || true)
dirty=$(git status --porcelain)

if [ -n "${APP_VERSION:-}" ]; then
  version=$APP_VERSION
elif [ -n "$tag" ] && [ -z "$dirty" ]; then
  version=$tag
else
  version="dev-$commit"
  if [ -n "$dirty" ]; then
    version="$version-dirty"
  fi
fi

export APP_VERSION=$version
export APP_COMMIT=$commit
export APP_BUILD_DATE=${APP_BUILD_DATE:-$(date -u +'%Y-%m-%dT%H:%M:%SZ')}

exec docker compose "$@"