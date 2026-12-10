import hashlib
import json
from pathlib import Path
from subprocess import CompletedProcess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_release import prepare_draft


class PrepareReleaseTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.tag = "v1.0.0"
        self.paths = [directory / "checker.zip", directory / "SHA256SUMS.txt"]
        self.assets = []
        for path in self.paths:
            payload = path.name.encode()
            path.write_bytes(payload)
            self.assets.append({
                "name": path.name,
                "state": "uploaded",
                "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
            })
        self.enterContext(patch("prepare_release.time.sleep"))

    @staticmethod
    def release(assets, *, draft=True):
        return CompletedProcess([], 0, json.dumps({"isDraft": draft, "assets": assets}), "")

    def test_recovers_after_server_errors_on_creation_and_partial_upload(self):
        failed_write = CompletedProcess([], 1, "", "HTTP 500")
        responses = [
            CompletedProcess([], 1, "", "release not found"),
            failed_write,
            self.release([]),
            failed_write,
            self.release(self.assets[:1]),
            failed_write,
            self.release(self.assets),
        ]
        with patch("prepare_release.subprocess.run", side_effect=responses) as gh:
            prepare_draft(self.tag, self.paths)
        commands = [call.args[0] for call in gh.call_args_list]
        self.assertEqual(["view", "create", "view", "upload", "view", "upload", "view"], [cmd[2] for cmd in commands])
        self.assertIn("--draft", commands[1])
        self.assertIn("--verify-tag", commands[1])
        self.assertEqual([str(path) for path in self.paths], commands[3][4:])
        self.assertEqual([str(self.paths[1])], commands[5][4:])

    def test_retries_failed_reads_before_accepting_published_assets(self):
        responses = [CompletedProcess([], 1, "", "HTTP 500"), self.release(self.assets, draft=False)]
        with patch("prepare_release.subprocess.run", side_effect=responses) as gh:
            prepare_draft(self.tag, self.paths)
        self.assertEqual(["view", "view"], [call.args[0][2] for call in gh.call_args_list])

    def test_published_release_with_missing_asset_fails_without_writes(self):
        with patch("prepare_release.subprocess.run", return_value=self.release(self.assets[:1], draft=False)) as gh:
            with self.assertRaisesRegex(RuntimeError, "Published release.*is missing"):
                prepare_draft(self.tag, self.paths)
        self.assertEqual(["view"], [call.args[0][2] for call in gh.call_args_list])

    def test_mismatched_asset_is_not_overwritten(self):
        changed_asset = {**self.assets[0], "digest": "sha256:incorrect"}
        with patch("prepare_release.subprocess.run", return_value=self.release([changed_asset])) as gh:
            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                prepare_draft(self.tag, self.paths)
        self.assertEqual(["view"], [call.args[0][2] for call in gh.call_args_list])
