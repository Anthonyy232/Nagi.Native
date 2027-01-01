#!/usr/bin/env bash
set -euo pipefail

repo=Anthonyy232/Nagi.Native
run=${1:?Usage: release.sh RUN_ID VERSION}
tag=${2:?Usage: release.sh RUN_ID VERSION}
[[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+-[0-9]+$ ]] || {
    echo "Expected vX.Y.Z-N" >&2
    exit 2
}
commit=$(git rev-parse HEAD)
read -r version _ < <(git show "$commit:mpv.lock")
[[ $tag == "$version"-* ]] || {
    echo "Expected $version revision" >&2
    exit 2
}
tags=$(git ls-remote --refs --tags "https://github.com/$repo.git" "refs/tags/$tag")
releases=$(gh api --paginate "repos/$repo/releases" --jq '.[].tag_name')
if [[ -n $tags ]] || grep -Fxq "$tag" <<<"$releases"; then
    echo "Tag or release $tag already exists" >&2
    exit 1
fi

directory=$(mktemp -d)
trap 'rm -rf -- "${directory:?}"' EXIT
cd "$directory"
gh run download "$run" --repo "$repo" --pattern '*' --dir .
assets=(libmpv-*/*.zip sources/sources.tar checksums/SHA256SUMS)
for asset in "${assets[@]}"; do
    gh attestation verify "$asset" --repo "$repo" --source-digest "$commit" \
        --source-ref refs/heads/main --signer-workflow "$repo/.github/workflows/build.yml" --deny-self-hosted-runners
    mv "$asset" .
done
sha256sum -c SHA256SUMS
cat >notes.md <<EOF
Audio-only libmpv [$version](https://github.com/mpv-player/mpv/releases/tag/$version) for Windows, revision ${tag##*-}.

Choose the ZIP that matches the **host process**. Extract the DLL alongside your application and keep the included license and notices.

| Package | Download size |
| --- | ---: |
$(for file in libmpv-*.zip; do printf '| %s | %s bytes |\n' "$file" "$(wc -c <"$file")"; done)

[Verify the packages](https://github.com/$repo/blob/$commit/README.md#verification) using the attestations and SHA256SUMS.
The sources.tar archive includes matching sources, patches and build instructions.

[Windows audio tests](https://github.com/$repo/actions/runs/$run) / [Build recipe](https://github.com/$repo/blob/$commit/build.sh) / [Dependencies](https://github.com/$repo/blob/$commit/dependencies.lock)
EOF
gh release create "$tag" libmpv-*.zip sources.tar SHA256SUMS \
    --draft --repo "$repo" --target "$commit" --title "Nagi.Native $tag" --notes-file notes.md
