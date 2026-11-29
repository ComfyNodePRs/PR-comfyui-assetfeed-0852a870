# ComfyUI AssetFeed

Two ComfyUI nodes that call the AssetFeed API.

| Node | Input | Output | Model page |
|---|---|---|---|
| AssetFeed OCR | `IMAGE` (a batch of up to 8) | `STRING`: the text in the images | https://assetfeed.com/models/ocr |
| AssetFeed AI Text Check | `STRING` (English, 50 words or more) | `FLOAT` AI-written share (0 to 1), `STRING` verdict | https://assetfeed.com/ai-content-detector |

The AI check is a probabilistic estimate, not proof. The models can be tried in the browser at https://assetfeed.com/models.

## Install

Clone into `ComfyUI/custom_nodes/` and restart ComfyUI:

```
git clone https://github.com/assetfeed/comfyui-assetfeed
```

Set `ASSETFEED_API_KEY` in the environment ComfyUI starts in. Get a key at https://assetfeed.com/api-keys. Free accounts get 100 credits a month; see https://assetfeed.com/pricing.

The key is read from the environment only and is never stored in the workflow.

## Network use

AssetFeed OCR sends the input images (as PNG) to `https://api.assetfeed.com`. AssetFeed AI Text Check sends the text. Nothing else is sent. Data handling follows https://assetfeed.com/inference-data-policy. OCR requests paid with free-plan credits may be stored for up to 24 months and used to train AssetFeed models (section 3). AI text checks made with an API key are not stored and not used for training (section 4). API errors (401 key rejected, 402 not enough credits, 429 rate limit) show up as the node error.

## Tests

```
python3 -m unittest discover -s tests
```

The tests mock the HTTP layer and make no network calls.

## License

MIT
