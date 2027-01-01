# Nagi.Native

Keep the audio formats in `audio.conf` and target-specific compiler and
output choices in the platform build recipe. Preserve the archive names
and top-level library, license and notice files consumed by Nagi.

Use conventional commit titles under 73 characters. Run `prek run --all-files`,
`ruby .github/check-workflows.rb` and `python3 -m unittest test_update`.
Run the native workflow for build changes. Check both Windows architectures.

Keep installer inputs pinned by digest. Run candidate code with read-only
repository permissions. Only the stable mpv upgrade workflow publishes
automatically after checks. Ask before publishing other releases.
