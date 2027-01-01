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

The test checks the client API, audio output registration and codecs, then
decodes and analyzes a generated tone through null output. Use Nagi's
`benchmarks/Nagi.Audio.Benchmarks` for device output, streaming and transitions.

## Updates and releases

Every Tuesday, [Build libmpv](https://github.com/Anthonyy232/Nagi.Native/actions/workflows/build.yml)
checks the latest stable mpv release. Run it on `main` with **update** selected
to check on demand. A new [mpv pin](mpv.lock) builds on its own branch.
After both Windows targets pass, the updater opens and merges a pin-only
pull request. It rebuilds and tests the merged commit, attests the artifacts
and publishes revision 1. Ordinary pushes and pull requests never publish.

If the candidate fails, fix the recipe and rerun the update on `main`.
If publication fails after the merge, the next check verifies the upstream
archive against the committed digest before rebuilding. An existing tag or
draft stops publication for inspection. Never replace published tags or assets.

For another revision of the same mpv version, check out the tested commit on
`main`. Run `bash release.sh RUN_ID VERSION` with the ID of its attested build
and an authenticated GitHub CLI. Use a tag such as
`v0.42.0-2`. The script verifies the attestations and prepares a draft for review.

### Maintaining dependencies

[dependencies.lock](dependencies.lock) pins each toolchain and library archive
by scope, extraction directory, SHA-256 and URL. To update FFmpeg or another
dependency, verify the upstream revision and digest, update its entry, check
[notices](notices.sh) and test both targets. The [libplacebo patch](patches/libplacebo.patch)
uses upstream floating-point conversion fallbacks to avoid a C++ exception runtime.
Dependabot handles GitHub Actions separately. Only grouped minor and patch updates
are eligible for automatic merge after checks.

In a Nagi checkout with the [libmpv updater](https://github.com/Anthonyy232/Nagi/blob/90f9f2cae08b06d8a22fd34e569956f293483d2b/.github/update-libmpv.py),
run `python .github/update-libmpv.py --verify-current` to verify the pinned packages.
Omit `--verify-current` to apply a newer release.

## Licensing

The build scripts and tests use [GPL-3.0](LICENSE). The libplacebo patch
follows upstream's LGPL-2.1-or-later license. The bundled third-party
components retain their own licenses. See `LICENSE.LGPL` and `NOTICE.txt`
inside each binary archive, and `sources.tar` in the same release.
