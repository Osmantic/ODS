# ODS Hardware and Model Reuse FAQ

Use this page for model fit, capacity and an existing inference server. The
[installation and operations FAQ](../FAQ.md) owns setup, privacy, backup and
update answers; [Quick Start](../QUICKSTART.md) owns installation steps.

## Hardware

### What hardware do I need?

ODS measures memory and selects a catalog model/context for the backend,
architecture and memory class. The [README catalog targets](../../README.md#hardware-and-model-selection)
are not fixed assignments to a GPU or RAM size. Unified-memory hosts reserve
room for the OS and services; context and runtime overhead affect fit.

Eligible native Linux NVIDIA installs can select [vLLM](setup/VLLM-SETUP.md) on one
supported GPU. Other managed local paths use GGUF with llama.cpp. Intel Arc
remains experimental and AMD discrete GPUs require validation.

See [Hardware Sizing](setup/HARDWARE-GUIDE.md) for disk/RAM checks and driver notes,
and [Support Matrix](SUPPORT-MATRIX.md) for platform classifications.

### How fast is it, and how many users can it serve?

A hardware tier does not guarantee throughput or a concurrent-user count. The default
llama.cpp configuration has one parallel slot; vLLM has separate scheduling. See
[Multi-User Setup](MULTI-USER-SETUP.md) and run `ods benchmark` on your own
hardware.

## Existing model servers

### Can ODS reuse a model already running in Ollama or LM Studio?

ODS can reuse an owner-run text/chat model instead of
downloading and starting a duplicate GGUF with ODS's llama-server.

Interactive installs discover matching local services and ask before adopting
one. Non-interactive installs require an explicit decision:

```bash
./install.sh --reuse-external-llm --non-interactive
```

Or configure the endpoint and exact provider model directly:

```bash
./install.sh \
  --external-llm-url http://127.0.0.1:11434 \
  --external-llm-provider ollama \
  --external-llm-model qwen3.5:9b
```

The installer verifies the model and a real completion before changing the
Compose topology. Open WebUI, ODS Talk, Hermes, Perplexica, Privacy Shield, and
Token Spy then use the container-safe external endpoint. ODS does not stop the
external process and does not activate local catalog models while that backend
is selected.

To return an existing installation to ODS-managed llama-server:

```bash
./install.sh --no-external-llm
```

For another OpenAI-compatible server, such as a Lemonade Server you run
yourself, use `--external-llm-provider openai-compatible` with the server's URL
and exact model id.

This integration routes text/chat inference; it does not import or synchronize
Ollama/LM Studio model files, VLMs, embedding models, or rerankers. The
examples above use shell flags. macOS accepts the external-provider options;
the Windows entry point uses `-ExternalLlmUrl`, `-ExternalLlmModel` and
`-ExternalLlmProvider`. See [Engine Provider Modes](architecture/ENGINE-PROVIDER-MODES.md)
and the platform quickstarts for placement and lifecycle constraints.

## Installation and operations

These answers are maintained in one place:

| Question | Current guidance |
|---|---|
| What can ODS do? | [Product overview](../../README.md#whats-in-the-box) |
| How do I install? | [Quick Start](../QUICKSTART.md), [Windows PowerShell path](WINDOWS-QUICKSTART.md) |
| Is my data private? | [Privacy FAQ](../FAQ.md#is-my-data-private), [security guide](../SECURITY.md) |
| How do I update? | [Source update limits](operations/SOURCE-UPDATES.md) |
| How do I back up or restore? | [Backup FAQ](../FAQ.md#how-do-i-back-up-my-data) |
| What are service templates? | [Service templates](PROFILES.md#service-templates) |
| Can I chat during model downloads? | [Bootstrap behavior](../../README.md#bootstrap-mode) |
| Where do I get help? | [Support](../FAQ.md#getting-help) |
