# Running NVAI on vLLM (or any OpenAI-compatible model server)

NVAI talks to Ollama by default. Since `feat/model-backend` it can also talk to a server with the OpenAI HTTP API
(`/v1/chat/completions`, `/v1/embeddings`, `/v1/models`), which is what vLLM serves. Nothing in the code changes:
only `.env`. Plan and decisions: `docs/vllm-switch-plan.md`.
Running the whole system on another computer and opening it on a LAN: `docs/lan-deploy.md`.

Status (2026-12-06): the client is unit-tested, was checked against Ollama's own `/v1` endpoint on the Mac, and
connects to a real vLLM server (v0.20.1, model `qwen3.6-35b-a3b`): a fresh clone answers with `.env` changes only.
The quality checks in section 5 do **not** pass for that model yet (gate 50/51, C3 fails), so it is not the
default and the branch is not merged. Results: `docs/vllm-switch-plan.md`, sections 11 and 12.

## 1. What you need

- A running vLLM server and the name it serves the model under (`--served-model-name`).
- A way to reach it from the machine that runs NVAI: the same machine, the same network, or an SSH tunnel.
- Neo4j, the student database and an embedding model as before. Embeddings can stay on Ollama.

A fresh clone: `make setup` builds `.venv` with every dependency group (`dev`, `orchestrator`, `students`) and
copies `.env.example` to `.env`; `make test` must pass before anything else. Neo4j's data, the student database
and `.env` are not in git.

## 2. Reach the server (SSH tunnel example)

vLLM on another machine, NVAI on this one. The tunnel encrypts the traffic and needs no open port on the server:

```
ssh -N -L 8001:localhost:8000 <user>@<model-machine>
```

`8000` is the port vLLM listens on there; `8001` is the local port NVAI will call. NVAI itself uses port 8000
(`ORCH_PORT`), so pick another local port for the tunnel.

Check it:

```
curl http://localhost:8001/v1/models            # add -H "Authorization: Bearer <key>" if the server has a key
```

The `id` values in the answer are the model names you may put into `CHAT_API_MODEL`.

## 3. `.env`

```
CHAT_BACKEND=openai_compatible
CHAT_API_BASE_URL=http://localhost:8001/v1
CHAT_API_MODEL=qwen3.6-35b-a3b
CHAT_API_KEY=                                   # the server's --api-key, if it has one
CHAT_API_TEMPERATURE=0
CHAT_API_EXTRA_BODY='{"chat_template_kwargs":{"enable_thinking":false}}'

EMBED_BACKEND=ollama                            # embeddings stay on Ollama
```

- `CHAT_API_BASE_URL` ends at the API root (`/v1`). There is no default for the URL or the model name.
- `CHAT_API_EXTRA_BODY` is one JSON object in single quotes. Its fields are added to every chat request. Use it
  for anything specific to your server, above all **how to turn reasoning off**. The pipeline expects the answer
  text only; with reasoning on, answers take several times longer or come back empty. The value above is the
  usual one for Qwen3-family models on vLLM; confirm it on your server (section 5). For Ollama's `/v1` endpoint
  the field is `'{"reasoning_effort":"none"}'`.
- The client always sets `model`, `messages`, `stream`, and (when configured) `temperature` and the JSON schema;
  `CHAT_API_EXTRA_BODY` cannot replace those.
- While `EMBED_BACKEND=ollama`, keep the `OLLAMA_*` lines (both model names are still required).
- A URL of the form `http://<another machine>...` is refused at startup: questions and student records would cross
  the network unencrypted. Use the SSH tunnel (the URL is then `http://localhost:...`) or `https://`. For a
  trusted network with synthetic data only, `CHAT_API_ALLOW_PLAINTEXT=true` accepts it.
- The client ignores `HTTP_PROXY` / `HTTPS_PROXY` from the shell: the model server is reached directly.

## 4. Start and check

```
make health                                     # "models" must list chat=<your model>
set -a; . ./.env; set +a; .venv/bin/python -m scripts.serve
.venv/bin/python -m scripts.ask                 # ask one question
```

## 5. Before you trust the answers

A different model, or the same model at another precision, gives different text. Run the project's checks with
the new backend (never two of them at the same time on one model server):

```
.venv/bin/python -m scripts.run_evals                              # 51-case gate, against the running server
.venv/bin/python studentAnalytics/scripts/poc_c1.py                # Understand: intents and names
.venv/bin/python studentAnalytics/scripts/poc_c3.py                # numbers copied unchanged, wrong number refused
```

Quick signs that reasoning is still on: `<think>` in an answer, "model server returned no answer text", or an
Understand step that takes more than a few seconds.

## 6. Things that differ from Ollama

| Topic | Ollama | vLLM |
|---|---|---|
| A prompt longer than the context window | cut silently (the window was 4,096 tokens on the Mac) | HTTP 400, shown as "model server rejected ..." |
| Models per server | several | one per server, so chat and embeddings have their own URL |
| Model name | the tag, e.g. `qwen3:14b` | the `--served-model-name` |
| Port | 11434 | 8000 by default, the same as NVAI's own port |

Start vLLM with a context window large enough for the longest prompt (`--max-model-len`).

## 7. Embeddings on the API (optional)

```
EMBED_BACKEND=openai_compatible
EMBED_API_BASE_URL=http://localhost:8002/v1
EMBED_API_MODEL=<served embedding model name>
```

The vectors in Neo4j were made by one embedding model. `scripts.ingest` refuses to run when the configured model
name differs from the recorded one; search does not check. So after changing the embedding model, re-embed
(`python -m scripts.ingest`, about 100 minutes for the full graph) before trusting search results.

## 8. Errors

| Message | Likely cause |
|---|---|
| `model server unreachable at ...` | tunnel down, wrong port, server not started |
| `model server rejected /chat/completions (401)` | wrong or missing `CHAT_API_KEY` |
| `model server rejected /chat/completions (404)` | `CHAT_API_MODEL` is not a served model name |
| `model server rejected /chat/completions (400)` | prompt longer than the context window, or a field in `CHAT_API_EXTRA_BODY` the server does not know |
| `model server returned no answer text` | reasoning is on and used up the answer |

The API key is sent only in the `Authorization` header and is never written to logs or error messages.
