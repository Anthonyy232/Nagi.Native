import io
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from update import update


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.pin = Path(folder.name) / "mpv.lock"
        self.original = "v0.9.0 previous\n"
        self.pin.write_text(self.original)

    def check(self, tag, *, prerelease=False, published=None):
        release = {"tag_name": tag, "draft": False, "prerelease": prerelease}
        with patch("urllib.request.urlopen", side_effect=[io.StringIO(json.dumps(release)), io.BytesIO(b"abc")]):
            return update(self.pin, published)

    def test_upgrades_numerically_and_pins_archive_bytes(self):
        self.assertEqual(self.check("v0.10.0", published="v0.9.0-1"), "upgrade")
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
            self.assertEqual(update(self.pin), "upgrade")

    def test_ignores_older_release(self):
        self.assertEqual(self.check("v0.8.0"), "skip")
        self.assertEqual(self.pin.read_text(), self.original)

    def test_skips_preview(self):
        self.assertEqual(self.check("v0.10.0", prerelease=True), "skip")
        self.assertEqual(self.pin.read_text(), self.original)

    def test_retries_an_unpublished_pin_after_verifying_the_archive(self):
        self.check("v0.10.0")
        self.assertEqual(self.check("v0.10.0", published="v0.9.0-1"), "publish")

    def test_rejects_changed_archive_during_recovery(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.check("v0.9.0", published="v0.8.0-1")
        self.assertEqual(self.pin.read_text(), self.original)

    def test_does_not_republish_a_revised_release(self):
        self.assertEqual(self.check("v0.9.0", published="v0.9.0-2"), "skip")

    def test_rejects_invalid_native_revision(self):
        with self.assertRaises(ValueError):
            self.check("v0.9.0", published="v0.8.0-preview")

    def test_rejects_unexpected_tag_before_writing_pin(self):
        with self.assertRaises(ValueError):
            self.check("v0.10.0/other")
        self.assertEqual(self.pin.read_text(), self.original)
