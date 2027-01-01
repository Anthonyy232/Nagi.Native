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
gh release create "$tag" libmpv-*.zip sources.tar SHA256SUMS \
    --draft --repo "$repo" --target "$commit" --title "Nagi.Native $tag" \
    --notes "Audio-only libmpv. Choose the archive for your runtime identifier. Each ZIP includes licenses and third-party notices. See sources.tar for matching sources including FFmpeg, toolchain, patches and build instructions. [Build recipe](https://github.com/$repo/blob/$commit/build.sh) and [pinned dependencies](https://github.com/$repo/blob/$commit/dependencies.lock). [Build and audio checks](https://github.com/$repo/actions/runs/$run)."
