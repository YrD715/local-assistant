# Model support and performance

## Supported deployment
External llama-server, discovered with PATH first then explicit path. No model bundled or automatically downloaded. Target CPU-only Windows laptop and GPU desktop; actual backend depends on the user's llama-server build and drivers. Optional existing/remote endpoint is user configured; only managed child may be stopped.

## Model selection
- Parse bounded GGUF headers/metadata without loading weights. Recognize split shards; validate complete set and select appropriate first shard for installed server.
- Scan same directory for projector candidates using filename and metadata; reject known mismatches, rank architecture/model identity, quantization clues and explicit known mapping. Generic mmproj filenames alone are insufficient.
- Auto-select only a unique strong candidate; show ambiguity and allow explicit override or text-only use. Persist by model/projector fingerprint, invalidate when changed. Start and probe actual vision capability; failure offers manual selection/text-only fallback.
- Missing or unplugged model drive gives actionable message. Never copy models into AppData.

## Server lifecycle
Use installed --help/version and capability probes, not hardcoded assumptions. Construct argv with explicit executable, selected model, projector if appropriate, loopback host, available port and supported settings. No shell. Capture bounded logs, poll health with timeout, inspect actual API behavior. Verify response stream and vision probe; detect cancellation semantics. Own process handle/job, stop only owned process. Handle port races, orphan recovery, crash and idle unload. PyInstaller external subprocess must receive appropriate restored DLL/search environment.
Use supported OpenAI-compatible chat endpoint where available; image content encoding and structured output vary by version/model. Separate capability flags and report unsupported controls.

## Defaults (starting points, not guarantees)
| Setting | Modest CPU | GPU/advanced |
|---|---|---|
| Preferred model class | 2–4B, optionally 1–2B | User-selected |
| Context | 4096, adjust after probe | User-selected within memory limits |
| GPU layers | 0 | Auto/max practical |
| Projector | CPU when supported | GPU if supported |
| Parallel generations | 1 | Configurable after validation |
| Reasoning | Off when supported | Configurable |
| Index priority | Low; yield to chat | Configurable |
| Image size | Adaptive, preserve detail for OCR | Configurable |

CPU threads based on actual hardware; reserve RAM for Windows and other apps. Expose batch, context, KV cache type, flash attention, mmap, GPU/device selection, offload, sampling, max tokens, reasoning, timeout and idle options only when supported; safe advanced argument validation. Profiles persist settings and capability results. Warn on excessive memory/context; do not silently launch a second model.

## Small model design
Python handles metadata, file discovery, deterministic routing, search, filtering, provenance, token budget and policy. Native function calling or JSON planning optional; validate outputs, limit retries, fall back to deterministic evidence. Small context receives ranked compact facts, chunk excerpts and history summary, not entire directories. Use server tokenizer if supported, conservative estimates otherwise. Reserve output budget and show truncation. Text-only model gets OCR/accessibility/metadata alternatives, never fabricated image understanding.

## Benchmarks and evaluation
Probe text, vision (if selected), structured JSON, optional tool calling, prompt and generation speed, image latency, RAM/VRAM when measurable, context limits. Report actual model/build/hardware and uncertainties. Size does not guarantee accuracy; test teaching, source grounding and refusal to invent evidence with small CPU models. Schedule one inference at a time by default and yield background work between units.

## Initial implementation

The first managed engine requires an installed build with --api-key, loopback host, port and model/context/thread options. It probes --help, uses an explicit argument array, removes server-controlled environment settings, uses a random local API key, checks health and authenticated models endpoint, and checks that anonymous access is rejected. Only its owned process is stopped. CPU projector offload is explicitly disabled when supported; otherwise startup fails rather than silently using GPU. Automatic projector selection is deliberately conservative (unique exact normalized identity), with manual override for ambiguous/generic names. The header reader is bounded and supports little-endian GGUF v2/v3. No image request/probe yet; successful loading is not proof of vision capability.

Text chat uses bounded streaming and a conservative byte-based budget; answers are saved only after a complete response, private answers stay in memory. Cancel currently unloads the model. Model startup and generation execute in background threads. Raw server logs are discarded; only fixed startup error categories are logged. Real server versions, model files and drivers have not been manually tested. Remaining phase 3 work is listed in ROADMAP.md.

## Vision and measurement follow-up

Manual Test vision sends two generated color swatches using the local chat image_url data URI format documented in [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md). Correct single-word identification of both is a conservative smoke check; other replies are inconclusive, not proof of incompatibility. No user images are used in this test. A passing check enables explicit single-turn image attachments. Qt decodes bounded PNG/JPEG/WebP/BMP inputs, resizes to 768 pixels maximum edge, converts to an in-memory JPEG and sends only to the authenticated loopback endpoint. No copy or image bytes are retained in the session or support report; the text answer follows normal session retention. Resizing can lose small text; OCR and detailed screenshots remain future work. Image token reserve is heuristic, not guaranteed. Do not claim to inspect other selected files.

Text benchmark uses a fixed nonpersonal prompt and reports time to first visible text, total latency, token count and generation rate only when server reports them. No fabricated token rates; metrics and probe result appear in support logs, not generated test text. Benchmark does not measure RAM/VRAM or prompt evaluation separately yet. Fake loopback HTTP tests exercise authentication error, streaming, metrics and pre-request cancellation; full process lifecycle and real model verification remain pending.

## Advanced configuration and existing local server

Settings now expose batch/microbatch, K/V cache types, flash attention, mmap, reasoning budget, sampling, max response and timeouts. Zero batch sizes and default cache/flash/mmap options defer to the server. CPU auto reasoning uses budget zero only if the flag is available. Explicit unsupported options fail with a useful error instead of silently changing behavior. Flag detection is based on installed help; actual supported values and model compatibility still require real hardware verification. Reference: [upstream server options](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

Projector mode can explicitly skip detection for text-only use; when supported, --no-mmproj suppresses server automatic projector loading. Explicit base-model metadata mismatches are rejected from automatic matching; a user override remains unverified. Folder enumeration is bounded.

Existing-local mode connects only to 127.0.0.1 and a user-selected port, verifies health and a single advertised model, and uses its actual ID. The user must run a trusted inference server; API key is optional and memory-only. Hardware launch preferences are not applied to an existing server. No process ownership or termination is assumed, and remote/TLS endpoints are not yet supported. Strict JSON probe uses a fixed synthetic instruction and validates exact types/keys; it does not imply native tools or guaranteed structured output.

Cancel answer shuts down the active client socket without intentionally unloading the model; whether the installed server immediately releases its generation slot must be tested. Unload/disconnect remains separate and only stops owned processes. External server workloads may continue after disconnect. A cancellation discards incomplete answer text; the saved question remains.
