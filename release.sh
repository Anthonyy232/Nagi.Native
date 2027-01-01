#!/usr/bin/env bash
set -euo pipefail

repo=Anthonyy232/Nagi.Native
run=${1:?Usage: release.sh RUN_ID VERSION}
tag=${2:?Usage: release.sh RUN_ID VERSION}
[[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+-[0-9]+$ ]] || {
    echo "Expected vX.Y.Z-N" >&2
    exit 2
}
read -r version _ <"$(dirname "$0")/mpv.lock"
[[ $tag == "$version"-* ]] || {
    echo "Expected $version revision" >&2
    exit 2
}
commit=$(git rev-parse HEAD)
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
    --notes "Audio-only libmpv for Nagi. Choose the archive for your runtime identifier. Each ZIP includes licenses and third-party notices. See sources.tar for matching sources including FFmpeg, toolchain, patches and build instructions. [Build recipe and upstream URLs](https://github.com/$repo/blob/$commit/build.sh). [Build and audio checks](https://github.com/$repo/actions/runs/$run)."
