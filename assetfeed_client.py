"""HTTP helper for the AssetFeed API (standard library only)."""

import json
import os
import urllib.error
import urllib.request

API_BASE_URL = "https://api.assetfeed.com"
CHAT_URL = f"{API_BASE_URL}/api/v1/models/chat/completions"
DETECTOR_URL = f"{API_BASE_URL}/api/v1/ai-detector/checks"
KEY_ENV = "ASSETFEED_API_KEY"
TIMEOUT_SECONDS = 60
_DETAIL_LIMIT = 300
_STATUS_LABELS = {
    401: "AssetFeed rejected the API key (401)",
    402: "Not enough AssetFeed credits (402)",
    429: "AssetFeed rate limit exceeded (429)",
}


class AssetFeedError(Exception):
    """A request failed; the message is safe to show in the ComfyUI error dialog."""


def _detail(body):
    if not isinstance(body, dict):
        return ""
    error = body.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error.get("code") or error.get("type") or "")
    return str(body.get("message") or body.get("detail") or error or "")


def post_json(url, payload):
    key = (os.environ.get(KEY_ENV) or "").strip()
    if not key:
        raise AssetFeedError(f"Set the {KEY_ENV} environment variable to an AssetFeed API key (https://assetfeed.com/api-keys).")
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 (fixed https host)
            body = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            detail = _detail(json.loads(raw))
        except ValueError:
            detail = raw.strip()
        # Redact before truncating so a key cut at the limit cannot leak in part.
        detail = detail.replace(key, "***")[:_DETAIL_LIMIT]
        label = _STATUS_LABELS.get(exc.code, f"AssetFeed API error ({exc.code})")
        raise AssetFeedError(f"{label}: {detail}" if detail else label) from exc
    except TimeoutError as exc:
        raise AssetFeedError(f"AssetFeed request timed out after {TIMEOUT_SECONDS} seconds.") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise AssetFeedError(f"Could not reach the AssetFeed API: {type(exc).__name__}.") from exc
    except ValueError as exc:
        raise AssetFeedError("AssetFeed API returned a response that is not JSON.") from exc
    if not isinstance(body, dict):
        raise AssetFeedError("AssetFeed API returned an unexpected response shape.")
    return body
