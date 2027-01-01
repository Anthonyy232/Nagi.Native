# Working on Nagi.Native

Build audio-only libmpv packages for applications including [Nagi](https://github.com/Anthonyy232/Nagi).
Nagi owns the C# bindings and application playback tests.

## Build and package

- Keep shared audio choices in `audio.conf`, platform-specific compiler options in `platforms/` and the supported runtime list in `targets.py`.
- Preserve the ZIP names, flat layout, library names and notices used by Nagi. Check its updater and bindings before changing that contract.
- Pin downloaded inputs by SHA-256. When changing a library or toolchain, check the upstream source, notices, patches and bundled sources together.

## Verification

- Run `prek run --all-files`, `ruby .github/check-workflows.rb` and `python3 -m unittest test_update`.
- For build changes, verify both Windows architectures in CI. Check the client API, decoded audio and package sizes. Investigate unexpected growth or differing hashes from identical inputs.
- Use lowercase conventional commit subjects of at most 72 characters.

## Releases

Keep candidate builds read-only. Only the routine updater may merge a tested batch automatically. Larger upgrades and patched dependencies need maintainer review. The daily workflow publishes merged dependency changes. Ask before publishing manually.
Never replace a published tag or asset. Follow the [release instructions](README.md#updates-and-releases) for a new revision.

Lead release notes with what changed for consumers. Include any required upgrade steps, links to sources and the tested build. Keep technical setup in the README.
