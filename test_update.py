import io
import json
import tempfile
import unittest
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

    def check(self, tag, *, prerelease=False, download=b"abc"):
        release = {"tag_name": tag, "draft": False, "prerelease": prerelease}
        with patch("urllib.request.urlopen", side_effect=[io.StringIO(json.dumps(release)), io.BytesIO(download)]):
            update(self.pin)
        return self.pin.read_text()

    def test_upgrades_numerically_and_pins_archive_bytes(self):
        self.assertEqual(
            self.check("v0.10.0"), "v0.10.0 ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n"
        )

    def test_ignores_older_release(self):
        self.assertEqual(self.check("v0.8.0"), self.original)

    def test_skips_preview(self):
        self.assertEqual(self.check("v0.10.0", prerelease=True), self.original)

    def test_rejects_unexpected_tag_before_writing_pin(self):
        with self.assertRaises(ValueError):
            self.check("v0.10.0/other")
        self.assertEqual(self.pin.read_text(), self.original)
