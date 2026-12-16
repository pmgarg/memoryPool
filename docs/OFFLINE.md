# Offline advisor for an x86-64 Linux checkout

The standard checkout runs without a model. To reproduce the offline demo, download the two optional third-party components below on a connected machine. The operator workstation runs the model. The target process does not need it.

Use a fresh checkout with no existing `local-ai` directory. These commands require curl, sha256sum and unzip. Allow about 1 GiB of free RAM, plus disk space for the model and runtime. The runtime requires libcurl.so.4 and libstdc++.

```sh
(
  set -eu
  mkdir local-ai
  cd local-ai
  curl -fL -o qwen.gguf https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf
  curl -fL -o llama.zip https://github.com/ggml-org/llama.cpp/releases/download/b6000/llama-b6000-bin-ubuntu-x64.zip
  echo '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db  qwen.gguf' | sha256sum -c -
  echo '66244356dd242ae3a2510929ec4a840db65a3f9e7ad712918dbf02a266badfa5  llama.zip' | sha256sum -c -
  unzip -j llama.zip 'build/bin/llama-server' 'build/bin/libggml*.so' 'build/bin/libllama.so' 'build/bin/libmtmd.so' 'build/bin/LICENSE*' -d bin
  chmod +x bin/llama-server
)
```

After both checksums pass and extraction finishes, run `python3 run.py --local-model` from the repository root. Open the Advisor tab and select **Offline Qwen**. See [Advisor setup](ADVISOR.md) for the connection and privacy options.

The [Qwen model](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) uses Apache 2.0. [llama.cpp b6000](https://github.com/ggml-org/llama.cpp/releases/tag/b6000) uses MIT. Review upstream licenses and bundled notices before redistribution.
