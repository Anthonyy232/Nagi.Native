import io
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from update import candidate, native_updates, python_updates, revision, update


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.pin = Path(folder.name) / "mpv.lock"
        self.original = "v0.9.0 previous\n"
        self.pin.write_text(self.original)

    def check(self, tag, *, prerelease=False):
        release = {"tag_name": tag, "draft": False, "prerelease": prerelease}
        with patch("urllib.request.urlopen", side_effect=[io.StringIO(json.dumps(release)), io.BytesIO(b"abc")]):
            return update(self.pin)

    def test_upgrades_numerically_and_pins_archive_bytes(self):
        self.check("v0.10.0")
        self.assertEqual(
            self.pin.read_text(), "v0.10.0 ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n"
        )

    @patch.dict("os.environ", GH_TOKEN="workflow-token")
    def test_authenticates_only_the_release_lookup(self):
        def serve(request, timeout):
            if isinstance(request, str):
                request = urllib.request.Request(request)
            if request.host == "api.github.com":
                self.assertEqual(request.get_header("Authorization"), "Bearer workflow-token")
                return io.StringIO('{"tag_name":"v0.10.0","draft":false,"prerelease":false}')
            self.assertIsNone(request.get_header("Authorization"))
            return io.BytesIO(b"abc")

        with patch("urllib.request.urlopen", serve):
            update(self.pin)

    def test_ignores_older_release(self):
        self.check("v0.8.0")
        self.assertEqual(self.pin.read_text(), self.original)

    def test_skips_preview(self):
        self.check("v0.10.0", prerelease=True)
        self.assertEqual(self.pin.read_text(), self.original)

    def test_retries_an_unpublished_pin_after_verifying_the_archive(self):
        self.check("v0.10.0")
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b"abc")):
            self.assertEqual(revision(self.pin, "v0.9.0-7", True), "v0.10.0-1")

    def test_rejects_changed_archive_during_recovery(self):
        with (
            patch("urllib.request.urlopen", return_value=io.BytesIO(b"abc")),
            self.assertRaisesRegex(ValueError, "checksum"),
        ):
            revision(self.pin, "v0.8.0-1", True)
        self.assertEqual(self.pin.read_text(), self.original)

    def test_does_not_republish_a_revised_release(self):
        self.assertIsNone(revision(self.pin, "v0.9.0-2", False))

    def test_rejects_invalid_native_revision(self):
        with self.assertRaises(ValueError):
            revision(self.pin, "v0.8.0-preview", True)

    def test_rejects_unexpected_tag_before_writing_pin(self):
        with self.assertRaises(ValueError):
            self.check("v0.10.0/other")
        self.assertEqual(self.pin.read_text(), self.original)

    def test_batches_dependency_changes_into_one_new_revision(self):
        self.check("v0.10.0")
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b"abc")):
            self.assertEqual(revision(self.pin, "v0.10.0-9", True), "v0.10.0-10")

    def test_cannot_downgrade_a_newer_release(self):
        with self.assertRaisesRegex(ValueError, "roll back"):
            revision(self.pin, "v0.10.0-1", True)


class DependencyTests(unittest.TestCase):
    def test_ffmpeg_tracks_stable_patches_separately(self):
        tags = ["n9.0.9", "n9.1", "n9.1.3", "n9.1.10", "n9.2-dev", "n9.2", "n10.0-rc1"]
        self.assertEqual(candidate("n9.1", tags, False), "n9.1.10")
        self.assertEqual(candidate("n9.1", tags, True), "n9.2")

    def test_freetype_uses_its_own_tag_format(self):
        tags = ["VER-2-13-3", "VER-2-14-0", "VER-2-14-1-rc1", "3.0.0"]
        self.assertIsNone(candidate("VER-2-13-3", tags, False))
        self.assertEqual(candidate("VER-2-13-3", tags, True), "VER-2-14-0")

    def test_patched_library_and_its_submodules_move_together_only_on_review(self):
        original = (
            "all placebo/3rdparty/fast_float old https://github.com/fastfloat/fast_float/archive/aaa.tar.gz\n"
            "all placebo old https://github.com/haasn/libplacebo/archive/refs/tags/v7.387.0.tar.gz\n"
        )
        tags = [{"ref": "refs/tags/v7.387.1"}]
        tree = {"tree": [{"type": "commit", "path": "3rdparty/fast_float", "sha": "bbb"}]}
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / "dependencies.lock"
            lock.write_text(original)
            with (
                patch("update.github", side_effect=[tags, tags, tree]),
                patch("update.digest", side_effect=lambda url: "two" if url.endswith("bbb.tar.gz") else "one"),
            ):
                native_updates(lock, False, False)
                self.assertEqual(lock.read_text(), original)
                native_updates(lock, True, False)
            self.assertIn(
                "placebo one https://github.com/haasn/libplacebo/archive/refs/tags/v7.387.1.tar.gz", lock.read_text()
            )
            self.assertIn("fast_float two https://github.com/fastfloat/fast_float/archive/bbb.tar.gz", lock.read_text())

    def test_monthly_toolchain_is_review_only(self):
        url = "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz"
        updated = url.replace("20261215", "20270101")
        release = {"tag_name": "20270101", "assets": [{"browser_download_url": updated}]}
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("update.github", return_value=release),
            patch("update.digest", return_value="new"),
        ):
            lock = Path(folder) / "dependencies.lock"
            lock.write_text(f"windows llvm old {url}\n")
            native_updates(lock, False, True)
            native_updates(lock, True, False)
            self.assertIn(url, lock.read_text())
            native_updates(lock, True, True)
            self.assertEqual(lock.read_text(), f"windows llvm new {updated}\n")

    def test_python_patch_pins_only_a_non_yanked_wheel(self):
        def download(args, check):
            (Path(args[args.index("--dest") + 1]) / "tool.whl").write_bytes(b"abc")

        data = {"releases": {v: [{"yanked": v == "1.2.5"}] for v in ("1.2.4", "1.2.5", "1.3.0")}}
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("urllib.request.urlopen", return_value=io.StringIO(json.dumps(data))),
            patch("subprocess.run", download),
        ):
            lock = Path(folder) / "requirements.txt"
            lock.write_text("tool==1.2.3 --hash=sha256:old\n")
            python_updates(lock, False)
            self.assertEqual(
                lock.read_text(),
                "tool==1.2.4 --hash=sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n",
            )
