# Nagi.Native

[![Build libmpv](https://github.com/Anthonyy232/Nagi.Native/actions/workflows/build.yml/badge.svg)](https://github.com/Anthonyy232/Nagi.Native/actions/workflows/build.yml)
[![Latest release](https://img.shields.io/github/v/release/Anthonyy232/Nagi.Native)](https://github.com/Anthonyy232/Nagi.Native/releases/latest)

Audio-only builds of [libmpv](https://github.com/mpv-player/mpv) for Windows music players, including [Nagi](https://github.com/Anthonyy232/Nagi).

- Play local files and HTTP streams with WASAPI output and Schannel TLS.
- Apply equalization and measure EBU R128 loudness with the [audio profile](audio.conf).
- Download tested x64 and ARM64 libraries with matching sources, checksums and build attestations.

## Getting started

Choose the [release package](https://github.com/Anthonyy232/Nagi.Native/releases/latest) for your **application process**, even if the operating system uses a different architecture.

| Process | Download |
| --- | --- |
| Windows x64 | [libmpv-win-x64.zip](https://github.com/Anthonyy232/Nagi.Native/releases/latest/download/libmpv-win-x64.zip) |
| Windows ARM64 | [libmpv-win-arm64.zip](https://github.com/Anthonyy232/Nagi.Native/releases/latest/download/libmpv-win-arm64.zip) |

Verify the download, then extract `libmpv-2.dll` beside the executable and keep
`LICENSE.LGPL` and `NOTICE.txt` with the distribution. Supply your own bindings.
The native tests require libmpv client API 2.6 or later within major version 2.

## Verification

Download `SHA256SUMS` from the same release. In PowerShell, set the tag and package
name to match your download. With the [GitHub CLI](https://cli.github.com/) signed in, run the following commands.

```powershell
$repo = 'Anthonyy232/Nagi.Native'
$tag = 'v0.42.0-1'
$file = 'libmpv-win-x64.zip'
$commit = gh api "repos/$repo/commits/$tag" --jq .sha
if ($LASTEXITCODE) { throw 'Could not resolve the release tag' }
gh attestation verify $file -R $repo --source-ref refs/heads/main --source-digest $commit --signer-workflow "$repo/.github/workflows/build.yml" --deny-self-hosted-runners
if ($LASTEXITCODE) { throw 'Package verification failed' }
$hash = (Get-FileHash $file -Algorithm SHA256).Hash
if ((Get-Content SHA256SUMS) -notcontains "$hash  $file") { throw 'Checksum mismatch' }
```

Repeat with `sources.tar` to verify the source bundle. It contains the recipes,
patches and upstream archives used for that release.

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

Each run creates a fresh temporary build tree, then writes the library and
notices under `bin/<rid>` and a flat `bin/libmpv-<rid>.zip`. The source bundle
in `bin/sources.tar` includes the pinned archives and recipes for every target.
Set `BUNDLE_SOURCES=false` to build only the requested binary package.

[targets.py](targets.py) maps runtime identifiers to build recipes, library
names, audio backends and test runners. CI uses the same list to build,
test and checksum each package. A recipe in `platforms/` runs in the build
tree with the architecture and library filename as arguments. It writes
the library to `package/` and appends any toolchain notices to
`package/NOTICE.txt`.

## Checks

Run `prek run --all-files`, `ruby .github/check-workflows.rb` and
`python3 -m unittest test_update`. Use `prek install` to enable the
formatting and commit hooks. Keep commit subjects under 73 characters.

Use a Python interpreter matching the target architecture to check the
archive or a standalone library.

```powershell
python test.py bin/libmpv-win-x64.zip --rid win-x64
python test.py bin/win-x64/libmpv-2.dll --output wasapi
```

The smoke test checks the client API, audio output registration, protocols,
codecs and loudness of a generated WAV. For full coverage, install FFmpeg with
the MP3, Vorbis and Opus encoders and generate the reference tones.

```powershell
python fixtures.py tones
python test.py bin/libmpv-win-x64.zip --rid win-x64 --fixtures tones --baseline previous/libmpv-win-x64.zip
```

CI verifies the published baseline's attestation, then tests both packages on
the same Windows runner. The tests decode FLAC, MP3, AAC, Opus, Vorbis and ALAC,
seek to 15 seconds in a FLAC file and stream Opus over loopback HTTP. They use
null output. Nagi's audio benchmarks cover device output and transitions.

The job summary compares DLL size, median player initialization time and
30-second FLAC playback speed over five runs, including filtering and loudness
analysis. Timing changes are advisory because shared runners vary in speed.

## Updates and releases

[Update native dependencies](https://github.com/Anthonyy232/Nagi.Native/actions/workflows/updates.yml)
checks two batches each week. Run it on `main` with the desired track to check
on demand. The first scan of each month includes the monthly dependencies.

| Track | Weekly | Monthly |
| --- | --- | --- |
| Routine, Tuesday | Stable mpv releases and patch updates to FFmpeg, libass, FreeType, HarfBuzz and FriBidi | Python build tool patches |
| Review, Thursday | Larger library upgrades and all libplacebo upgrades | LLVM-MinGW and larger Python build tool upgrades |

Routine updates merge only after both Windows targets pass on the proposed
commit. Review batches require a maintainer to merge. An open batch pauses
further proposals on that track. Check [notices](notices.sh) and the
[libplacebo patch](patches/libplacebo.patch) before merging. The updater
takes fast_float and Vulkan-Headers from the selected libplacebo revision.

[Build libmpv](https://github.com/Anthonyy232/Nagi.Native/actions/workflows/build.yml)
checks for merged changes to `mpv.lock`, `dependencies.lock` and `requirements.txt`
daily at 17:41 UTC. A new mpv version starts at revision 1. Other pin changes
share the next revision, for example `v0.42.0-2`. Automatic publication runs
at most once per UTC day. Pushes and pull requests alone never publish.

The release job rebuilds and tests the current main commit, verifies the
attestations and publishes the packages. To retry, run **Build libmpv** on
`main` with **release** selected. An existing tag or draft stops publication
for inspection. Never replace a published tag or asset.

For a manual revision, check out the tested commit on `main` and run
`bash release.sh RUN_ID VERSION` with the ID of its attested build and an
authenticated GitHub CLI. This prepares a draft for review.

[dependencies.lock](dependencies.lock) records scope, extraction directory,
SHA-256 and URL. Dependabot handles GitHub Actions separately. Only grouped
minor and patch updates are eligible for automatic merge after checks.

In a Nagi checkout with the [libmpv updater](https://github.com/Anthonyy232/Nagi/blob/90f9f2cae08b06d8a22fd34e569956f293483d2b/.github/update-libmpv.py),
run `python .github/update-libmpv.py --verify-current` to verify the pinned packages.
Omit `--verify-current` to apply a newer release.

## Licensing

The build scripts and tests use [GPL-3.0](LICENSE). The libplacebo patch
follows upstream's LGPL-2.1-or-later license. The bundled third-party
components retain their own licenses. See `LICENSE.LGPL` and `NOTICE.txt`
inside each binary archive, and `sources.tar` in the same release.
