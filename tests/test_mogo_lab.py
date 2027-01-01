import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import mogo_lab as hub


@patch.object(hub, "CAR_HASH", hashlib.sha256(b"fixture").hexdigest())
class MogoLabTests(unittest.TestCase):
    def test_offline_genesis(self):
        manifest = hub.snapshot(False, b"fixture", self.fail)
        self.assertEqual(len(manifest["projects"]), 5)
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "snapshot"
            hub.record(target, manifest, b"fixture")
            check = json.loads((target / "verification.json").read_text())
            self.assertTrue(check["valid"])
            self.assertEqual(check["checked"], 2)
            with self.assertRaises(FileExistsError):
                hub.record(target, manifest, b"fixture")

    def test_reject_changed_archive_before_network(self):
        with self.assertRaises(ValueError):
            hub.snapshot(True, b"changed", self.fail)

    def test_refresh(self):
        def get(url):
            if url.endswith("/commits/main"):
                return json.dumps({"sha": "a" * 40})
            name = url.split("/")[-1]
            return json.dumps(dict(id=hub.REPOS[name][0], full_name="QSTARMIGI/" + name,
                                   private=False, default_branch="main"))

        result = hub.snapshot(True, b"fixture", get)
        self.assertEqual([p["revision"] for p in result["projects"]], ["a" * 40] * 5)
        with self.assertRaises(ValueError):
            hub.snapshot(True, b"fixture", lambda url: get(url).replace("QSTARMIGI/", "other/"))
