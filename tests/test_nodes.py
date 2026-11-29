import importlib.util
import io
import json
import os
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "comfyui_assetfeed", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
)
pack = importlib.util.module_from_spec(spec)
sys.modules["comfyui_assetfeed"] = pack
spec.loader.exec_module(pack)
from comfyui_assetfeed import nodes  # noqa: E402


class FakeResponse:
    def __init__(self, body):
        self._raw = json.dumps(body).encode()

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Base(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"ASSETFEED_API_KEY": "sk-test-key"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, body=None, side_effect=None):
        return mock.patch("urllib.request.urlopen", side_effect=side_effect, return_value=FakeResponse(body))


class MappingTest(unittest.TestCase):
    def test_mappings(self):
        self.assertEqual(set(pack.NODE_CLASS_MAPPINGS), set(pack.NODE_DISPLAY_NAME_MAPPINGS))
        self.assertEqual(pack.NODE_DISPLAY_NAME_MAPPINGS["AssetFeedOCR"], "AssetFeed OCR")
        for cls in pack.NODE_CLASS_MAPPINGS.values():
            self.assertTrue(hasattr(cls, "INPUT_TYPES") and hasattr(cls, cls.FUNCTION))


class OcrTest(Base):
    def test_request_shape(self):
        body = {"choices": [{"message": {"content": "hello"}}]}
        with self.post(body) as m:
            text = nodes.ocr_request(["data:image/png;base64,AAAA"])
        self.assertEqual(text, "hello")
        req = m.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.assetfeed.com/api/v1/models/chat/completions")
        self.assertEqual(req.get_header("Authorization"), "Bearer sk-test-key")
        sent = json.loads(req.data)
        self.assertEqual(sent["model"], "assetfeed/assetfeed-ocr-v1")
        self.assertEqual(sent["messages"][0]["content"][0]["image_url"]["url"], "data:image/png;base64,AAAA")

    def test_missing_text(self):
        with self.post({"choices": []}), self.assertRaises(nodes.AssetFeedError):
            nodes.ocr_request(["x"])

    def test_png_encoding(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy not installed (ComfyUI provides it)")

        class Tensor:
            def __init__(self, array):
                self.array = array

            def cpu(self):
                return self

            def numpy(self):
                return self.array

        url = nodes._png_data_url(Tensor(np.zeros((4, 4, 3), dtype=np.float32)))
        self.assertTrue(url.startswith("data:image/png;base64,"))


class DetectorTest(Base):
    def test_ok(self):
        body = {"data": {"status": "ok", "ai_fraction": 0.75, "verdict": "mostly_ai"}}
        with self.post(body) as m:
            result = nodes.AssetFeedAITextCheck().run("word " * 60)
        self.assertEqual(result, (0.75, "mostly_ai"))
        self.assertEqual(m.call_args.args[0].full_url, "https://api.assetfeed.com/api/v1/ai-detector/checks")

    def test_statuses(self):
        for status, message in (("too_short", "50 words"), ("unsupported_language", "English")):
            with self.post({"data": {"status": status}}), self.assertRaisesRegex(nodes.AssetFeedError, message):
                nodes.detector_request("some text")

    def test_empty_makes_no_request(self):
        with self.post({}) as m, self.assertRaises(nodes.AssetFeedError):
            nodes.detector_request("  ")
        m.assert_not_called()


class ErrorTest(Base):
    def test_status_labels_and_redaction(self):
        for code, label in ((401, "rejected the API key"), (402, "Not enough"), (429, "rate limit")):
            err = urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(json.dumps({"error": {"message": "sk-test-key bad"}}).encode()))
            with self.post(side_effect=err), self.assertRaises(nodes.AssetFeedError) as ctx:
                nodes.detector_request("text")
            self.assertIn(label, str(ctx.exception))
            self.assertNotIn("sk-test-key", str(ctx.exception))

    def test_missing_key(self):
        with mock.patch.dict(os.environ, {"ASSETFEED_API_KEY": ""}), self.post({}) as m:
            with self.assertRaisesRegex(nodes.AssetFeedError, "ASSETFEED_API_KEY"):
                nodes.detector_request("text")
        m.assert_not_called()


if __name__ == "__main__":
    unittest.main()
