import hashlib
from http.client import IncompleteRead
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


WORKER_PATH = Path(__file__).resolve().parents[1] / 'qa' / 'run-cycle.py'
SPEC = importlib.util.spec_from_file_location('qa_worker', WORKER_PATH)
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


class InterruptedResponse(BytesIO):
    def __init__(self, data, error):
        super().__init__(data)
        self.error = error

    def read(self, size=-1):
        if chunk := super().read(size):
            return chunk
        raise self.error


class ReleaseDownloadTests(unittest.TestCase):
    def test_interrupted_body_can_be_downloaded_again(self):
        row = {'repo': 'owner/module', 'tag': 'v1.0.0', 'sha': 'target-sha'}
        payload = BytesIO()
        with ZipFile(payload, 'w') as archive:
            archive.writestr('module.json', '{"id":"module","version":"1.0.0"}')
        body = payload.getvalue()
        digest = hashlib.sha256(body).hexdigest()
        release = json.dumps({
            'draft': False, 'tag_name': row['tag'],
            'assets': [{'name': 'module.zip', 'size': len(body), 'digest': f'sha256:{digest}'}],
        }).encode()

        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            for error in (IncompleteRead(b''), ConnectionResetError(), TimeoutError()):
                with self.subTest(error=type(error).__name__):
                    with patch.object(worker, 'download', side_effect=[
                            BytesIO(release), InterruptedResponse(body[:12], error)]):
                        with self.assertRaisesRegex(worker.Retry, r'module \(v1\.0\.0\)'):
                            worker.release_zip(cache, row, 'module')
                    self.assertEqual(list(cache.iterdir()), [])

            with patch.object(worker, 'download', side_effect=[BytesIO(release), BytesIO(body)]):
                archive, evidence = worker.release_zip(cache, row, 'module')
            self.assertEqual(archive.read_bytes(), body)
            self.assertEqual(evidence['sha256'], digest)

            with patch.object(worker, 'download') as download:
                self.assertEqual(worker.release_zip(cache, row, 'module'), (archive, evidence))
                download.assert_not_called()
