# Nagi.Native

Windows libmpv builds for [Nagi](https://github.com/Anthonyy232/Nagi). Each
[runtime identifier](https://learn.microsoft.com/dotnet/core/rid-catalog) has one self-contained DLL, the mpv license and third-party
notices. Nagi owns its C# bindings. The Windows packages use WASAPI and
Schannel, keep FFmpeg's assembly optimizations, and omit video decoders,
graphics backends and scripting.

The recipe pins [mpv 0.42.0](https://github.com/mpv-player/mpv/tree/v0.42.0)
and [FFmpeg baa68e6](https://github.com/FFmpeg/FFmpeg/tree/baa68e68b34e2de912eb7e94342cebd2545f05ed).
See [build.sh](build.sh) for source URLs, checksums and the precise subset
of audio decoders, demuxers, protocols and filters. mpv still uses libass,
swscale and libplacebo. The [libplacebo patch](libplacebo.patch) selects
its existing floating-point conversion fallbacks to avoid linking a C++
exception runtime.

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
The win-x64 job also bundles the common source archives, toolchain, patch and
build recipe in `bin/sources.tar`.

## Verify and release

CI builds both targets and runs the following check with matching Windows
Python on x64 and ARM64. It decodes a generated tone with null output,
checks the client API and WASAPI registration, and measures loudness and
peak after applying an equalizer and gain. Test actual device output,
streaming and transitions with Nagi's `benchmarks/Nagi.Audio.Benchmarks` suite.

```powershell
python test.py bin/win-x64/libmpv-2.dll
```

Only successful main builds receive GitHub artifact attestations. From a
checkout of the tested commit, run `bash release.sh RUN_ID v0.42.0-1`
with the GitHub CLI authenticated. Use a new revision for each release.
The script verifies the artifacts and creates a draft. Inspect the draft
before publishing, then pin both ZIP and extracted file hashes in Nagi.
Never replace a published asset.

## Licensing

The build scripts and tests use [GPL-3.0](LICENSE). The libplacebo patch
follows upstream's LGPL-2.1-or-later license. The bundled third-party
components retain their own licenses. See `LICENSE.LGPL` and `NOTICE.txt`
inside each Windows archive, and `sources.tar` in the same release.
