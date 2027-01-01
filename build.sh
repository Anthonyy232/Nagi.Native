#!/usr/bin/env bash
set -euo pipefail

rid=${1:-win-x64}
case $rid in
win-x64) arch=x86_64 ;;
win-arm64) arch=aarch64 ;;
*)
    echo "Usage: $0 [win-x64|win-arm64]" >&2
    exit 2
    ;;
esac

script_dir=$(cd "$(dirname "$0")" && pwd)
root=$(mktemp -d)
trap 'rm -rf -- "${root:?}"' EXIT
export SOURCE_DATE_EPOCH=1798675200 TZ=UTC
sources=$root/sources
mkdir "$sources"
cd "$root"
echo "Building in $root"
export PATH="$root/llvm/bin:$root/env/bin:$PATH"
export TMPDIR=$root XDG_CACHE_HOME=$root/cache
python3 -m venv --without-pip env
wheel=pip-26.3.1-py3-none-any.whl
curl -fsSL "https://files.pythonhosted.org/packages/81/58/267b69da183283de67d6f1567dca30b7725f556a5a96451a096e426097e4/$wheel" -o "$wheel"
echo "5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb  $wheel" | sha256sum -c -
PYTHONPATH="$root/$wheel" env/bin/python -m pip install --disable-pip-version-check --require-hashes --only-binary=:all: -r "$script_dir/requirements.txt"

fetch() {
    local name=$1 url=$2 hash=$3
    mkdir -p "$name"
    local archive=$sources/${url##*/}
    if [[ -f $script_dir/${url##*/} ]]; then
        cp "$script_dir/${url##*/}" "$archive"
    else
        curl -fLsS "$url" -o "$archive"
    fi
    echo "$hash  $archive" | sha256sum -c -
    tar xf "$archive" --strip-components=1 -C "$name"
}

fetch llvm https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz \
    7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be
fetch ffmpeg https://github.com/FFmpeg/FFmpeg/archive/baa68e68b34e2de912eb7e94342cebd2545f05ed.tar.gz \
    a533cd8e097f2c65e8ebf523ab567817a79ecc9399c5bc5405be0aaf5b79a1f1
read -r version digest <"$script_dir/mpv.lock"
fetch mpv "https://github.com/mpv-player/mpv/archive/refs/tags/$version.tar.gz" "$digest"
fetch ass https://github.com/libass/libass/archive/refs/tags/0.17.4.tar.gz \
    c287d180d93dc9c9021872574b618ac49027e84cc90e1289318b1ee68bb42251
fetch ft https://github.com/freetype/freetype/archive/refs/tags/VER-2-13-3.tar.gz \
    bc5c898e4756d373e0d991bab053036c5eb2aa7c0d5c67e8662ddc6da40c4103
fetch hb https://github.com/harfbuzz/harfbuzz/archive/refs/tags/11.2.1.tar.gz \
    057d5754c3ac0c499bbf4d729d52acf134c7bb4ba8868ba22e84ae96bc272816
fetch bidi https://github.com/fribidi/fribidi/archive/refs/tags/v1.0.16.tar.gz \
    5a1d187a33daa58fcee2ad77f0eb9d136dd6fa4096239199ba31e850d397e8a8
fetch placebo https://github.com/haasn/libplacebo/archive/refs/tags/v7.387.0.tar.gz \
    f9e62d3774a9c4cfd198ec3abaa88294aaade2e31c04d5ab02bcf4abc98b1df5
fetch placebo/3rdparty/fast_float https://github.com/fastfloat/fast_float/archive/97b54ca9e75f5303507699d27c6b4f4efe4641a1.tar.gz \
    2b132274539286e41f37857cac22aa8441d21bd86d55de825a3342b149f66801
fetch placebo/3rdparty/Vulkan-Headers https://github.com/KhronosGroup/Vulkan-Headers/archive/74d8a6cb930c68ef617b202c3ff3c59d919e086b.tar.gz \
    75967a8288ff16044a86d1af462b96d2e75c435937efb75f2bb4102ab0382f29

patch -d placebo -p1 <"$script_dir/libplacebo.patch"

mkdir package
bash "$script_dir/windows.sh" "$arch"
cp mpv/LICENSE.LGPL package/
bash "$script_dir/notices.sh" "$root" >package/NOTICE.txt
output=$script_dir/bin
mkdir -p "$output/$rid"
(
    cd package
    touch -d "@$SOURCE_DATE_EPOCH" ./*
    cp ./* "$output/$rid/"
    python3 -m zipfile -c "$output/libmpv-$rid.zip" ./*
)
if [[ $rid == win-x64 ]]; then
    cp "$script_dir"/{build.sh,windows.sh,mpv.lock,audio.conf,notices.sh,libplacebo.patch,requirements.txt,LICENSE,README.md} "$sources/"
    tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner \
        -cf "$output/sources.tar" -C "$root" sources
fi
