#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd "$(dirname "$0")" && pwd)
target=$(python3 "$script_dir/targets.py" -- "$@")
read -r rid recipe library <<<"$target"
root=$(mktemp -d)
trap 'rm -rf -- "${root:?}"' EXIT
export SOURCE_DATE_EPOCH=1798675200 TZ=UTC
sources=$root/sources
mkdir "$sources"
cd "$root"
echo "Building in $root"
export PATH="$root/env/bin:$PATH"
export TMPDIR=$root XDG_CACHE_HOME=$root/cache
python3 -m venv --without-pip env
wheel=pip-26.3.1-py3-none-any.whl
curl -fsSL "https://files.pythonhosted.org/packages/81/58/267b69da183283de67d6f1567dca30b7725f556a5a96451a096e426097e4/$wheel" -o "$wheel"
echo "5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb  $wheel" | sha256sum -c -
PYTHONPATH="$root/$wheel" env/bin/python -m pip install --disable-pip-version-check --require-hashes --only-binary=:all: -r "$script_dir/requirements.txt"

bundle_sources=${BUNDLE_SOURCES:-true}
fetch() {
    local scope=$1 name=$2 hash=$3 url=$4
    local archive=$sources/${url##*/}
    if [[ $scope != all && $scope != "$recipe" && $bundle_sources != true ]]; then return; fi
    if [[ -f $script_dir/${url##*/} ]]; then
        cp "$script_dir/${url##*/}" "$archive"
    else
        curl -fLsS "$url" -o "$archive"
    fi
    echo "$hash  $archive" | sha256sum -c -
    if [[ $scope == all || $scope == "$recipe" ]]; then
        mkdir -p "$name"
        tar xf "$archive" --strip-components=1 -C "$name"
    fi
}

while read -r scope name digest url; do
    fetch "$scope" "$name" "$digest" "$url"
done <"$script_dir/dependencies.lock"
read -r version digest <"$script_dir/mpv.lock"
fetch all mpv "$digest" "https://github.com/mpv-player/mpv/archive/refs/tags/$version.tar.gz"
patch -d placebo -p1 <"$script_dir/patches/libplacebo.patch"

mkdir package
cp mpv/LICENSE.LGPL package/
bash "$script_dir/notices.sh" "$root" "$library" >package/NOTICE.txt
bash "$script_dir/platforms/$recipe.sh" "${rid##*-}" "$library"
output=$script_dir/bin
mkdir -p "$output/$rid"
(
    cd package
    files=(LICENSE.LGPL NOTICE.txt "$library")
    touch -c -d "@$SOURCE_DATE_EPOCH" "${files[@]}"
    cp "${files[@]}" "$output/$rid/"
    python3 -m zipfile -c "$output/libmpv-$rid.zip" "${files[@]}"
)
if [[ $bundle_sources == true ]]; then
    cp "$script_dir"/{build.sh,targets.py,test.py,fixtures.py,dependencies.lock,mpv.lock,audio.conf,notices.sh,requirements.txt,LICENSE,README.md} "$sources/"
    cp -R "$script_dir"/{platforms,patches} "$sources/"
    tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner \
        -cf "$output/sources.tar" -C "$root" sources
fi
