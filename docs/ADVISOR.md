# Advisor setup and privacy

Run the advisor on the operator workstation. Choose **Advisor**, an existing connected process and a provider. Ask a short diagnostic question and select **Analyze process**. Each analysis takes a fresh snapshot from the portal cache even if the browser display is paused. The checks use up to 60 measurements and a subset of outstanding blocks.

## Provider recipes

| Mode | Setup on the operator host |
|---|---|
| Built-in | Available without a model. Runs numerical checks only |
| Offline Qwen | Extract the full package with tar and run `python3 run.py --local-model` or `python3 portal.py --local-model`. Requires x86-64 Linux, libcurl.so.4, libstdc++, and about 1 GiB free RAM. Uses a private Unix socket |
| Ollama | Start local Ollama, install an instruction model and enter its exact name from `ollama list`. Default URL http://127.0.0.1:11434. Set STRATA_OLLAMA_URL before startup for a different loopback URL. Requires /api/chat with structured outputs |
| Claude CLI | Install Claude Code, sign in as the portal user and verify `claude --version`. Choose Claude CLI and enter a supported model such as sonnet. Uses --print with empty tools, strict MCP settings and no saved conversation. With ANTHROPIC_API_KEY set, the CLI uses --bare. The CLI is a separate trusted program governed by its own account and organizational settings |
| Anthropic | Enter a supported Claude model ID and a one-time key, or set ANTHROPIC_API_KEY in the host's secret environment. Uses POST https://api.anthropic.com/v1/messages |
| OpenAI | Enter a Chat Completions model ID and a one-time key, or configure OPENAI_API_KEY. Uses POST https://api.openai.com/v1/chat/completions |
| Compatible | Configure STRATA_COMPATIBLE_URL on the host, then enter the same base URL, model name and key in the UI. COMPATIBLE_API_KEY supplies an optional host key. Use STRATA_COMPATIBLE_SCHEMA=1 for servers supporting strict JSON schema output |

Example for an approved endpoint:

```sh
STRATA_COMPATIBLE_URL=https://inference.example.org/v1 python3 portal.py
```

Strata appends /chat/completions unless already present. External URLs require HTTPS. Credentials and query strings in the URL are rejected. Custom endpoints must match the host-approved URL. Redirects are not followed. The URL and endpoint set are controlled by the portal operator. An OpenAI-compatible deployment must support chat completions, system messages, max_tokens, nonstreaming text and JSON selection. Enter real credentials only over localhost or an authenticated encrypted tunnel. Never put keys in questions, profiles, command arguments or version control.

## What leaves the machine

Only an explicit request uses a model. The remote provider and CLI options require confirmation for each run. Up to two requests are made. The first carries the question and available tool names. The second carries the question, selected tool's calculated summary and reviewed action choices. IPs, process names, thread names, IDs, raw traces, memory content and source files are excluded from the constructed prompts. Your question is forwarded as entered. The provider may retain requests under its terms.

The model selects a diagnostic and ranks the allowed actions. Strata renders only recognized selections and locally calculated evidence. The application has no model-controlled shell, arbitrary URL, build, firmware or process control action. A human must review recommendations and make changes. Numerical thresholds are starting points, including the 85% capacity warning and 80% trial occupancy. They are not guarantees of fit. Unavailable models, malformed selections, HTTP errors and timeouts produce visibly labeled built-in checks. The portal permits one analysis at a time. The report contains the question and metrics, excluding key and provider URL. Treat it as operational data.

## Service testing

See [verification](VERIFICATION.md). Use synthetic data for the first test of any paid provider. Select the intended model, request a CPU check, verify the displayed engine, evidence and selected action, then inspect the downloaded JSON. A warning and built-in label mean a live model was not used. Check model support, provider quotas, TLS trust and connectivity on the operator host. Restart the portal after changing environment variables.
