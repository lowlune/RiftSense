"""Unit tests for local Gemini key handling and response parsing."""
import os
import tempfile
import unittest
from unittest import mock

from ui import gemini


class GeminiClientTests(unittest.TestCase):
    def test_extracts_interactions_model_output(self):
        response = {
            "status": "completed",
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": "LEAGUEHELPER_GEMINI_OK"}]}],
        }
        self.assertEqual(gemini._extract_text(response), "LEAGUEHELPER_GEMINI_OK")

    def test_test_connection_requires_expected_response(self):
        with mock.patch.object(gemini, "_request", return_value={
            "status": "completed",
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": "LEAGUEHELPER_GEMINI_OK"}]}],
        }) as request:
            result = gemini.test_connection(api_key="test-key-value-123456789")
        self.assertTrue(result["ok"])
        self.assertEqual(result["model"], gemini.MODEL)
        self.assertTrue(request.called)

    def test_rejects_nonmatching_test_response(self):
        with mock.patch.object(gemini, "_request", return_value={
            "status": "completed",
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": "hello"}]}],
        }):
            with self.assertRaises(RuntimeError):
                gemini.test_connection(api_key="test-key-value-123456789")

    def test_key_is_protected_before_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "gemini.dpapi")
            def fake_dpapi(value, protect):
                return b"protected:" + value if protect else value.removeprefix(b"protected:")
            with mock.patch.object(gemini, "key_path", return_value=path), \
                 mock.patch.object(gemini, "_dpapi", side_effect=fake_dpapi):
                gemini.save_key("test-key-value-123456789")
                with open(path, "rb") as handle:
                    self.assertNotEqual(handle.read(), b"test-key-value-123456789")
                self.assertEqual(gemini.load_key(), "test-key-value-123456789")


if __name__ == "__main__":
    unittest.main()
