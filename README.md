# Nagi.Native

[![Build libmpv](https://github.com/Anthonyy232/Nagi.Native/actions/workflows/build.yml/badge.svg)](https://github.com/Anthonyy232/Nagi.Native/actions/workflows/build.yml)

Audio-only libmpv builds for [Nagi](https://github.com/Anthonyy232/Nagi).
Each [release](https://github.com/Anthonyy232/Nagi.Native/releases/latest)
includes a library, licenses and notices per runtime identifier, plus the
matching source archives, build scripts and checksums. Nagi owns its C# bindings.

The current targets are `win-x64` and `win-arm64`. [windows.sh](windows.sh)
configures LLVM-MinGW, WASAPI and Schannel. The shared
[audio profile](audio.conf) selects demuxers, codecs, protocols and filters.
[mpv.lock](mpv.lock) pins the official mpv tag and archive checksum.
[build.sh](build.sh) pins FFmpeg and the remaining dependencies. mpv still
uses libass, swscale and libplacebo. The [libplacebo patch](libplacebo.patch)
uses its existing floating-point conversion fallbacks to avoid linking a
C++ exception runtime.

## Updates

Each Tuesday, CI checks the latest stable release from
[mpv-player/mpv](https://github.com/mpv-player/mpv/releases). A newer tag and
its SHA-256 must pass both builds and both Windows audio tests before CI
commits the pin. CI rebuilds the exact main commit, repeats the tests,
attests the packages and publishes revision 1. Regular pushes and pull
requests never publish. Run **Build libmpv** with **update** checked to
perform the same check on demand.

If the candidate fails, fix the recipe and rerun the check. If publication
fails after the pin advances, the next check verifies the upstream archive
against the committed digest and repeats both builds and tests. An existing
tag or draft stops publication for inspection. Never replace published tags
or assets.

For later revisions of the same mpv version, run `bash release.sh RUN_ID VERSION`
from the tested commit with an authenticated GitHub CLI. Use a tag such as
`v0.42.0-2`.
The script verifies the attestations and prepares a draft for review.

From a Nagi checkout, `python .github/update-libmpv.py` verifies and applies
the latest published packages. Use `--verify-current` to check an existing pin.

## Build

Use x86-64 Ubuntu 24.04 or WSL with Python 3.12. Run in the checkout or
in the extracted `sources` directory from a release. Archives found beside
the script are reused after SHA-256 verification. Missing archives and
the pinned Python build tools require internet access.

```sh
sudo apt-get install build-essential curl nasm patch pkg-config python3-venv xz-utils
bash build.sh win-x64
bash build.sh win-arm64
```

Each run creates a fresh temporary build tree, then writes the DLL and
notices under `bin/<rid>` and a flat `bin/libmpv-<rid>.zip`.
The win-x64 job also bundles the source archives, toolchain, patch and
build recipe in `bin/sources.tar`.

## Checks

Run `prek run --all-files`, `ruby .github/check-workflows.rb` and
`python3 -m unittest test_update`. Use `prek install` to enable the
formatting and commit hooks. Keep commit subjects under 73 characters.

On Windows, run the smoke test with a Python interpreter matching the target.

```powershell
python test.py bin/win-x64/libmpv-2.dll --output wasapi
```

The test checks the client API, audio output registration and codecs, then
decodes and analyzes a generated tone through null output. Use Nagi's
`benchmarks/Nagi.Audio.Benchmarks` for device output, streaming and transitions.

## Licensing

The build scripts and tests use [GPL-3.0](LICENSE). The libplacebo patch
follows upstream's LGPL-2.1-or-later license. The bundled third-party
components retain their own licenses. See `LICENSE.LGPL` and `NOTICE.txt`
inside each Windows archive, and `sources.tar` in the same release.
