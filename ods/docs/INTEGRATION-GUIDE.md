# ODS Integration Guide

Connect applications through the authenticated ODS gateway. This preserves the
selected local, native, vLLM or remote model route across model changes. Direct
engine endpoints vary by platform and bypass that routing contract.

## 1. OpenAI SDK Compatibility

For a default loopback install, use these client settings:

| Client setting | Value |
|---|---|
| Base URL | `http://localhost:4000/v1` (or the installed `LITELLM_PORT`) |
| API key | The installation's `LITELLM_KEY`; keep it out of source control and logs |
| Model | `ods/current` where offered, or an exact ID returned by `GET /v1/models` |

The generated gateway configuration determines available aliases. Cloud-only
configurations may expose different IDs; query the running gateway rather than
copying a model filename from a hardware table. See
[swap-safe extensions](development/SWAP-SAFE-EXTENSIONS.md).

For the examples below, set your client's `OPENAI_API_KEY` to the gateway key,
`OPENAI_BASE_URL` to that base URL and `ODS_MODEL` to a returned model ID. These
are client process variables, not additional installer settings. Do not load
`.env` as shell code or publish its contents.

### Python

With the OpenAI Python client installed:

```python
import os
from openai import OpenAI

client = OpenAI(
    base_url=os.environ["OPENAI_BASE_URL"],
    api_key=os.environ["OPENAI_API_KEY"],
)
response = client.chat.completions.create(
    model=os.environ["ODS_MODEL"],
    messages=[{"role": "user", "content": "Hello!"}],
)
print(response.choices[0].message.content)
```

### Node.js / TypeScript

With the OpenAI JavaScript client installed:

```javascript
import OpenAI from 'openai';

const client = new OpenAI({
  baseURL: process.env.OPENAI_BASE_URL,
  apiKey: process.env.OPENAI_API_KEY,
});
const response = await client.chat.completions.create({
  model: process.env.ODS_MODEL,
  messages: [{ role: 'user', content: 'Hello!' }],
});
console.log(response.choices[0].message.content);
```

### curl

List the gateway's model IDs first:

```bash
curl --fail --silent --show-error "$OPENAI_BASE_URL/models" \
  -H "Authorization: Bearer $OPENAI_API_KEY"
```

For an installation exposing `ods/current`:

```bash
curl --fail --silent --show-error "$OPENAI_BASE_URL/chat/completions" \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"ods/current","messages":[{"role":"user","content":"Hello!"}]}'
```

## 2. LangChain Integration

Configure an OpenAI-compatible chat client with the same base URL, key and
returned model ID. Retrieval is a separate service contract: Qdrant and embeddings
must be enabled and healthy, and the application's collection, embedding model
and credentials must match them. ODS does not create an arbitrary application's
`documents` collection just by enabling RAG.

## 3. Continue.dev Setup

Use the extension's OpenAI-compatible provider configuration with the gateway
settings above. The format of a third-party editor's configuration is not owned
by this repository; the old hard-coded `config.json` example is not a maintained
ODS contract.

## 4. Cursor IDE Integration

Where the installed editor supports a custom OpenAI-compatible endpoint, supply
the gateway settings above. A local URL must be reachable from the process
making the request; an external service cannot reach your machine's `localhost`.
Do not expose the gateway publicly merely to make an editor connection work.

## 5. n8n Workflow Examples

Enable n8n before using its default `http://localhost:5678` interface. Use the
installed port and owner setup described in the
[n8n guide](../extensions/services/n8n/README.md).

An n8n workflow running on the ODS Compose network can call
`http://litellm:4000/v1/chat/completions` with a bearer credential and the selected
gateway model ID. Store the key in n8n credentials, not in exported workflow JSON.
This keeps workflows independent of the current engine's container name or port.

Document Q&A, speech and image workflows require their corresponding enabled
services and API contracts; a model gateway alone does not provide those services.

## 6. REST API Reference

| Gateway endpoint | Purpose |
|---|---|
| `GET /v1/models` | Discover configured model IDs |
| `POST /v1/chat/completions` | Chat; `stream: true` requests streaming where the selected route supports it |

Model capability and provider behavior still apply. This guide does not claim
that every OpenAI API or optional modality is implemented by every route.
Dashboard lifecycle APIs on 3002 use a separate owner credential and must not be
substituted for the model API.

## 7. Environment Variables

| Installer variable | Role |
|---|---|
| `LITELLM_PORT` | Published gateway port; default 4000 |
| `LITELLM_KEY` | Gateway bearer credential |
| `OLLAMA_PORT` | Container llama-server host port; default 11434, not an Ollama service |
| `LLM_MODEL`, `GGUF_FILE`, `CTX_SIZE` | Saved selection/context, not a live readiness probe |
| `N8N_PORT`, `WEBUI_PORT` | Optional application port overrides |

See [`.env.example`](../.env.example). Native macOS and Windows AMD inference
use their own endpoint; Windows native inference uses `LLAMA_SERVER_API_KEY`.
The managed vLLM engine has no public host port. Prefer the gateway for clients.

## 8. Authentication Options

LiteLLM uses the generated `LITELLM_KEY`. Loopback binding does not remove the
credential requirement. The former `LLM_API_KEY` example was not an ODS engine
configuration contract. Follow the specific service's authentication settings;
Open WebUI accounts and the dashboard owner key serve different purposes.

For the Docker llama.cpp engine only, the direct host address defaults to
`http://localhost:11434` (`OLLAMA_PORT`). This is separate from the authenticated
gateway and from Windows-native AMD inference.

## Common Issues

### "Model not found"

Query `/v1/models` with the gateway credential and use a returned ID. Check the
active route in Models; a saved `.env` model name does not prove it is running.

### Connection refused

Use `ods status` and `ods logs litellm` from the installed environment. Verify the
gateway port and selected engine's readiness. On Windows, run `ods` inside the
Ubuntu installation. See [model management](MODEL-MANAGEMENT.md) and
[troubleshooting](TROUBLESHOOTING.md).

### Slow first response

Inspect model loading and runtime status. Startup and response times depend on
the model, hardware and context; there is no fixed warm-up time guaranteed by ODS.
