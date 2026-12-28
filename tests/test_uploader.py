"""Uploader regression tests. All Gemini requests are mocked."""

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
with patch.dict(os.environ, {"ARTICLES_API_URL": "https://example.invalid/articles"}):
    import uploader

from google.genai import types

TEXT = "# Example\n\nArticle URL: https://example.com/articles/123\n\nContent\n"
DIGEST = hashlib.sha256(TEXT.encode()).hexdigest()


def document(name, state=types.DocumentState.STATE_ACTIVE):
    return types.Document(name=name, state=state)


class SyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        (self.folder / "123-example.md").write_text(TEXT, encoding="utf-8")
        self.client = Mock()
        self.store = SimpleNamespace(name="fileSearchStores/test")

        def patched(target, **kwargs):
            patcher = patch.object(uploader, target, **kwargs)
            value = patcher.start()
            self.addCleanup(patcher.stop)
            return value

        client_patcher = patch.object(uploader.genai, "Client", return_value=self.client)
        client_patcher.start()
        self.addCleanup(client_patcher.stop)
        patched("get_api_key", return_value="test-placeholder")
        patched("get_store", return_value=self.store)
        patched("UPLOAD_LIMIT", new=0)
        self.existing = patched("existing_docs", return_value={})
        self.new = document("fileSearchStores/test/documents/new")
        self.upload = patched("upload", return_value=self.new)
        self.delete = self.client.file_search_stores.documents.delete

    def test_unchanged_document_is_kept_without_upload_or_delete(self):
        self.existing.return_value = {"123": [(self.new, DIGEST)]}
        uploader.sync(self.folder)
        self.upload.assert_not_called()
        self.delete.assert_not_called()

    def test_matching_hash_still_cleans_up_old_version(self):
        old = document("fileSearchStores/test/documents/old")
        self.existing.return_value = {"123": [(old, "old-hash"), (self.new, DIGEST)]}
        uploader.sync(self.folder)
        self.upload.assert_not_called()
        self.delete.assert_called_once_with(name=old.name, config={"force": True})

    def test_duplicate_matching_hash_keeps_only_one_document(self):
        duplicate = document("fileSearchStores/test/documents/duplicate")
        self.existing.return_value = {"123": [(self.new, DIGEST), (duplicate, DIGEST)]}
        uploader.sync(self.folder)
        self.upload.assert_not_called()
        self.delete.assert_called_once_with(name=duplicate.name, config={"force": True})

    def test_changed_document_uploads_before_deleting_old_version(self):
        old = document("fileSearchStores/test/documents/old")
        self.existing.return_value = {"123": [(old, "old-hash")]}
        order = Mock()
        order.attach_mock(self.upload, "upload")
        order.attach_mock(self.delete, "delete")
        uploader.sync(self.folder)
        self.assertEqual([c[0] for c in order.mock_calls], ["upload", "delete"])
        self.delete.assert_called_once_with(name=old.name, config={"force": True})

    def test_failed_upload_does_not_delete_old_version(self):
        self.existing.return_value = {"123": [(document("old"), "old-hash")]}
        self.upload.side_effect = RuntimeError("Mock upload failure")
        with self.assertRaises(RuntimeError):
            uploader.sync(self.folder)
        self.delete.assert_not_called()

    def test_cleanup_failure_is_retried_on_next_sync_without_upload(self):
        old = document("fileSearchStores/test/documents/old")
        self.existing.return_value = {"123": [(old, "old-hash"), (self.new, DIGEST)]}
        self.delete.side_effect = [RuntimeError("Mock deletion failure"), None]
        with self.assertRaises(RuntimeError):
            uploader.sync(self.folder)
        uploader.sync(self.folder)
        self.upload.assert_not_called()
        self.assertEqual(self.delete.call_args_list, [
            call(name=old.name, config={"force": True}),
            call(name=old.name, config={"force": True}),
        ])

    def test_pending_document_is_not_used_to_justify_deleting_active_old_version(self):
        pending = document("pending", types.DocumentState.STATE_PENDING)
        old = document("old")
        self.existing.return_value = {"123": [(old, "old-hash"), (pending, DIGEST)]}
        self.upload.side_effect = RuntimeError("Replacement not ready")
        with self.assertRaises(RuntimeError):
            uploader.sync(self.folder)
        self.upload.assert_called_once()
        self.delete.assert_not_called()

    def test_same_id_same_content_uses_updated_snapshot_and_uploads_once(self):
        (self.folder / "123-renamed.md").write_text(TEXT, encoding="utf-8")
        uploader.sync(self.folder)
        self.upload.assert_called_once()
        self.delete.assert_not_called()

    def test_same_id_changed_content_removes_version_uploaded_earlier_in_run(self):
        (self.folder / "123-renamed.md").write_text(TEXT + "Changed\n", encoding="utf-8")
        second = document("fileSearchStores/test/documents/second")
        self.upload.side_effect = [self.new, second]
        uploader.sync(self.folder)
        self.assertEqual(self.upload.call_count, 2)
        self.delete.assert_called_once_with(name=self.new.name, config={"force": True})


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.store = SimpleNamespace(name="fileSearchStores/test")
        self.operation = types.UploadToFileSearchStoreOperation(
            done=True,
            response=types.UploadToFileSearchStoreResponse(
                document_name="fileSearchStores/test/documents/new"
            ),
        )
        self.client.file_search_stores.upload_to_file_search_store.return_value = self.operation

    def test_returns_active_uploaded_document(self):
        expected = document(self.operation.response.document_name)
        self.client.file_search_stores.documents.get.return_value = expected
        result = uploader.upload(self.client, self.store, Path("123.md"), "123", DIGEST, TEXT)
        self.assertIs(result, expected)

    def test_rejects_pending_upload(self):
        self.client.file_search_stores.documents.get.return_value = document(
            self.operation.response.document_name, types.DocumentState.STATE_PENDING
        )
        with self.assertRaisesRegex(RuntimeError, "not active"):
            uploader.upload(self.client, self.store, Path("123.md"), "123", DIGEST, TEXT)

    def test_rejects_missing_document_name(self):
        self.operation.response = None
        with self.assertRaisesRegex(RuntimeError, "without a document name"):
            uploader.upload(self.client, self.store, Path("123.md"), "123", DIGEST, TEXT)
        self.client.file_search_stores.documents.get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
