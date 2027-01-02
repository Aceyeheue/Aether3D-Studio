#!/usr/bin/env bash
# Put ./result into the studio-results branch under the given folder.
set -euo pipefail
folder="$1"
sha="$(git rev-parse HEAD)"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
rm -rf "$RUNNER_TEMP/result" && cp -r result "$RUNNER_TEMP/result"
if git fetch --depth 1 origin studio-results; then
  git checkout -f -B studio-results FETCH_HEAD
else
  git checkout -f --orphan studio-results
  git rm -rfq .
fi
rm -rf "$folder"
cp -r "$RUNNER_TEMP/result" "$folder"
echo "$sha" > "$folder/commit.txt"
git add -f "$folder"
git commit -qm "Studio $folder result for $sha"
git push origin studio-results
