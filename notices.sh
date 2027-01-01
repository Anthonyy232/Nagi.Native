#!/usr/bin/env bash
set -euo pipefail
cd "$1"

cat <<'EOF'
Nagi.Native builds libmpv-2.dll from mpv and a subset of FFmpeg, with
libplacebo, FriBidi, libass, FreeType and HarfBuzz. This build disables
GPL-only features in mpv and FFmpeg. The GNU Lesser General Public License
version 2.1 or later applies to mpv, FFmpeg, FriBidi and libplacebo.
See the accompanying LICENSE.LGPL for the full license.

The matching source archives, build instructions and patches are available
with the binary release at https://github.com/Anthonyy232/Nagi.Native/releases
The build recipe lists the upstream URLs and checksums.

Nagi.Native modified libplacebo's src/convert.cc on 2026-12-31 to select
its floating-point conversion fallbacks. FFmpeg is built from unmodified
source. This software is based in part on the work of the Independent JPEG
Group. Portions of this software are copyright © 2024 The FreeType Project
(www.freetype.org). All rights reserved.
EOF

notice() {
    printf '\n%s\n\n' "$1"
    shift
    cat "$@"
}

headers() {
    for file in "$@"; do
        printf '\n%s\n\n' "$file"
        sed '/^#/,$d' "$file"
    done
}

notice mpv mpv/Copyright
headers mpv/include/mpv/client.h mpv/misc/thread_pool.c mpv/audio/filter/af_scaletempo2_internals.h

notice FFmpeg ffmpeg/LICENSE.md
headers ffmpeg/libavutil/{avsscanf,fixed_dsp,uuid}.c ffmpeg/libavcodec/aacsbr_fixed.c \
    ffmpeg/libavformat/{aadec,oggparsevorbis,oggparsespeex,oggparsetheora}.c ffmpeg/libavfilter/ebur128.c

printf '\nFriBidi\n\n'
sed -n 's/^  "\(Copyright.*\)\\n"$/\1/p' bidi/lib/fribidi.c
notice 'Unicode Character Database' bidi/gen.tab/unidata/ReadMe.txt
cat <<'EOF'

UNICODE LICENSE V3

COPYRIGHT AND PERMISSION NOTICE

Copyright © 1991-2026 Unicode, Inc.

NOTICE TO USER: Carefully read the following legal agreement. BY
DOWNLOADING, INSTALLING, COPYING OR OTHERWISE USING DATA FILES, AND/OR
SOFTWARE, YOU UNEQUIVOCALLY ACCEPT, AND AGREE TO BE BOUND BY, ALL OF THE
TERMS AND CONDITIONS OF THIS AGREEMENT. IF YOU DO NOT AGREE, DO NOT
DOWNLOAD, INSTALL, COPY, DISTRIBUTE OR USE THE DATA FILES OR SOFTWARE.

Permission is hereby granted, free of charge, to any person obtaining a
copy of data files and any associated documentation (the "Data Files") or
software and any associated documentation (the "Software") to deal in the
Data Files or Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, and/or sell
copies of the Data Files or Software, and to permit persons to whom the
Data Files or Software are furnished to do so, provided that either (a)
this copyright and permission notice appear with all copies of the Data
Files or Software, or (b) this copyright and permission notice appear in
associated Documentation.

THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
THIRD PARTY RIGHTS.

IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE
BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION,
ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA
FILES OR SOFTWARE.

Except as contained in this notice, the name of a copyright holder shall
not be used in advertising or otherwise to promote the sale, use or other
dealings in these Data Files or Software without prior written
authorization of the copyright holder.
EOF

notice libass ass/COPYING
notice HarfBuzz hb/COPYING hb/src/ms-use/COPYING
notice FreeType ft/docs/FTL.TXT
for driver in bdf pcf; do
    printf '\nFreeType %s\n\n' "$driver"
    sed -n '/^License$/,/^Credits$/{ /^Credits$/!p; }' "ft/src/$driver/README"
done
headers ft/src/base/fthash.c ft/src/autofit/ft-hb.c ft/src/gzip/zlib.h

printf '\nlibplacebo floating-point conversion\n\n'
sed -n '/Copyright (c) 2007-2016 Alexis Naveros/,/\*\//p' placebo/src/convert.cc
notice fast_float placebo/3rdparty/fast_float/LICENSE-MIT
printf '\nCopyright 2015-2026 The Khronos Group Inc.\n'
notice 'Vulkan headers' placebo/3rdparty/Vulkan-Headers/LICENSE.md \
    placebo/3rdparty/Vulkan-Headers/LICENSES/{Apache-2.0,MIT}.txt

notice LLVM llvm/LICENSE.TXT
sed -n '/UNICODE, INC. LICENSE AGREEMENT/,/written authorization of the copyright holder/p' \
    llvm/generic-w64-mingw32/include/c++/v1/__format/width_estimation_table.h
notice 'MinGW-w64 runtime' llvm/x86_64-w64-mingw32/share/mingw32/COPYING.{MinGW-w64-runtime,winpthreads}.txt
