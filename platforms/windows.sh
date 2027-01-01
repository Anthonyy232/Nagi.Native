#!/usr/bin/env bash
set -euo pipefail

case $1 in
x64) arch=x86_64 ;;
arm64) arch=aarch64 ;;
*) exit 2 ;;
esac
library=$2
root=$PWD
export PATH="$root/llvm/bin:$PATH"
script_dir=$(cd "$(dirname "$0")/.." && pwd)
mapfile -t audio <"$script_dir/audio.conf"
target=$arch-w64-mingw32
mkdir -p "$arch"
cd "$arch"
prefix=$PWD/install
export PKG_CONFIG_LIBDIR=$prefix/lib/pkgconfig
flags="-ffunction-sections -fdata-sections -flto=thin"

mkdir -p ff
(
    cd ff
    ../../ffmpeg/configure --prefix="$prefix" --target-os=mingw32 --arch="$arch" \
        --enable-cross-compile --cross-prefix="$target-" --cc="$target-clang" --cxx="$target-clang++" \
        --disable-autodetect --disable-debug --disable-doc \
        --disable-programs --disable-avdevice --disable-everything \
        --extra-cflags="$flags" --enable-schannel \
        "${audio[@]}"
    make -j10 install
)

link_flags="-Wl,--gc-sections,--icf=all,--no-insert-timestamp,--build-id=none"
cat >cross.ini <<EOF
[binaries]
c = '$target-clang'
cpp = '$target-clang++'
ar = '$target-ar'
strip = '$target-strip'
windres = '$target-windres'
pkg-config = 'pkg-config'
[host_machine]
system = 'windows'
cpu_family = '$arch'
cpu = '$arch'
endian = 'little'
[built-in options]
c_args = ['-Oz','-ffunction-sections','-fdata-sections','-flto=thin']
cpp_args = ['-Oz','-ffunction-sections','-fdata-sections','-flto=thin']
c_link_args = ['-static','$link_flags','-flto=thin','-lc++']
cpp_link_args = ['-static','$link_flags','-flto=thin']
EOF

build() {
    local name=$1
    shift
    meson setup "$name" "../$name" --cross-file=cross.ini --prefix="$prefix" \
        --libdir=lib --default-library=static --buildtype=minsize -Db_ndebug=true \
        -Dauto_features=disabled --wrap-mode=nodownload "$@"
    ninja -C "$name" -j6 install
}

build bidi -Ddocs=false -Dbin=false -Dtests=false
build ft -Dzlib=none
build hb -Dtests=disabled -Dutilities=disabled -Dfreetype=enabled
build ass -Drequire-system-font-provider=false
build placebo -Ddemos=false -Dcpp_eh=none -Dcpp_rtti=false

meson setup mpv ../mpv --cross-file=cross.ini --prefix=/usr --prefer-static \
    --buildtype=minsize --strip --wrap-mode=nodownload -Db_ndebug=true -Dauto_features=disabled \
    -Dgpl=false -Dgl=disabled -Dlua=disabled -Dlibmpv=true -Dcplayer=false -Dwin32-threads=enabled -Dwasapi=enabled -Dbuild-date=false
DESTDIR="$prefix" ninja -C mpv -j8 install
dll=$prefix/usr/bin/$library
llvm-objdump -p "$dll" | grep 'DLL Name'
cp "$dll" "$root/package/"

cd "$root"
{
    printf '\nLLVM\n\n'
    cat llvm/LICENSE.TXT
    sed -n '/UNICODE, INC. LICENSE AGREEMENT/,/written authorization of the copyright holder/p' \
        llvm/generic-w64-mingw32/include/c++/v1/__format/width_estimation_table.h
    printf '\nMinGW-w64 runtime\n\n'
    cat llvm/x86_64-w64-mingw32/share/mingw32/COPYING.{MinGW-w64-runtime,winpthreads}.txt
} >>package/NOTICE.txt
