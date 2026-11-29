import base64
import io

from .assetfeed_client import CHAT_URL, DETECTOR_URL, AssetFeedError, post_json

OCR_MODEL = "assetfeed/assetfeed-ocr-v1"
MAX_IMAGES = 8
MAX_IMAGE_BYTES = 15 * 1024 * 1024


def _png_data_url(image):
    """Encode one HxWxC float image (values 0..1) as a base64 PNG data URL."""
    import numpy as np
    from PIL import Image

    array = np.clip(255.0 * image.cpu().numpy(), 0, 255).astype(np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    data = buffer.getvalue()
    if len(data) > MAX_IMAGE_BYTES:
        raise AssetFeedError("An image is larger than 15 MB as PNG. Scale it down first.")
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def ocr_request(data_urls):
    """Send data URLs to the OCR model and return the text it read."""
    parts = [{"type": "image_url", "image_url": {"url": url}} for url in data_urls]
    body = post_json(CHAT_URL, {"model": OCR_MODEL, "messages": [{"role": "user", "content": parts}]})
    choices = body.get("choices")
    message = choices[0].get("message") if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise AssetFeedError("AssetFeed API returned an OCR response without text.")
    return content


def detector_request(text):
    """Return (ai_fraction, verdict) for an English text of 50 words or more."""
    if not text.strip():
        raise AssetFeedError("Enter text to check.")
    result = post_json(DETECTOR_URL, {"text": text}).get("data")
    if not isinstance(result, dict) or "status" not in result:
        raise AssetFeedError("AssetFeed API returned a detector response without a result.")
    status = result["status"]
    if status == "too_short":
        raise AssetFeedError("The text is too short. The detector needs at least 50 words.")
    if status == "unsupported_language":
        raise AssetFeedError("The detector supports English text only.")
    if status != "ok":
        raise AssetFeedError(f"The detector could not score this text ({status}).")
    return float(result.get("ai_fraction") or 0.0), str(result.get("verdict") or "")


class AssetFeedOCR:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"image": ("IMAGE",)}}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "run"
    CATEGORY = "AssetFeed"
    DESCRIPTION = "Read the text in an image with the AssetFeed OCR model. A batch of up to 8 images is sent in one request. Needs ASSETFEED_API_KEY."

    def run(self, image):
        if image.shape[0] > MAX_IMAGES:
            raise AssetFeedError(f"AssetFeed OCR reads up to {MAX_IMAGES} images per request.")
        return (ocr_request([_png_data_url(frame) for frame in image]),)


class AssetFeedAITextCheck:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"text": ("STRING", {"multiline": True, "default": ""})}}

    RETURN_TYPES = ("FLOAT", "STRING")
    RETURN_NAMES = ("ai_share", "verdict")
    FUNCTION = "run"
    CATEGORY = "AssetFeed"
    DESCRIPTION = "Estimate the AI-written share of an English text of 50 words or more. A probabilistic estimate, not proof. Needs ASSETFEED_API_KEY."

    def run(self, text):
        return detector_request(text)


NODE_CLASS_MAPPINGS = {"AssetFeedOCR": AssetFeedOCR, "AssetFeedAITextCheck": AssetFeedAITextCheck}
NODE_DISPLAY_NAME_MAPPINGS = {"AssetFeedOCR": "AssetFeed OCR", "AssetFeedAITextCheck": "AssetFeed AI Text Check"}
