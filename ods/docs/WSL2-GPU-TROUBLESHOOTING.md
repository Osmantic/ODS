# WSL2 GPU Troubleshooting

Use the maintained [Windows GPU guide](setup/WINDOWS-WSL2-GPU-GUIDE.md#common-issues)
and [Windows troubleshooting](WINDOWS-TROUBLESHOOTING-GUIDE.md). This compatibility
page retains the old documentation path; setup and recovery steps live there.

For the Docker llama.cpp engine only, the direct host address defaults to
`http://localhost:11434` (`OLLAMA_PORT`). Use the authenticated gateway for
[application integration](INTEGRATION-GUIDE.md); Windows AMD uses a separate
managed host runtime.
