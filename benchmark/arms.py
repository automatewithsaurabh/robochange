"""Model client for benchmark/rcgen.py: any OpenAI compatible chat completions endpoint,
with the on-disk reply cache used for the paper (benchmark/cache/rcgen/<model>/<key>.json).

A reply is looked up by sha256(model, system prompt, user prompt) before any network call,
so re-running the paper's models replays the cached replies and makes no request.
To evaluate a new model, point the client at an endpoint:

    set ROBOCHANGE_BASE_URL=https://<your endpoint>/v1/chat/completions
    set ROBOCHANGE_API_KEY=<your key>
    python -m benchmark.rcgen --llm openai_compatible --model <model id>

Decoding follows the paper: greedy (temperature 0) unless --temperature is given.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

PROVIDERS: dict[str, dict[str, Any]] = {
    "openai_compatible": {"url_env": "ROBOCHANGE_BASE_URL", "key_env": "ROBOCHANGE_API_KEY",
                          "params": {"temperature": 0.0, "max_tokens": 16384}},
}
MAX_RETRIES = 8


class LLMClient:
    def __init__(self, provider: str, model: str | None, cache_dir: Path, run_index: int = 0,
                 temperature: float | None = None):
        if not model:
            raise SystemExit("--model is required")
        cfg = PROVIDERS[provider]
        self.provider, self.cfg, self.model = provider, cfg, model
        self.params = dict(cfg["params"])
        self._temp_override = temperature
        if temperature is not None:
            self.params["temperature"] = temperature
        base = cache_dir / model.replace("/", "__")
        self.cache_dir = base if run_index == 0 else base / f"r{run_index + 1}"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.calls = 0

    def complete(self, system: str, user: str) -> str:
        salt = "" if self._temp_override is None else f"|temp={self._temp_override}"
        key = hashlib.sha256(f"{self.model}\0{system}\0{user}{salt}".encode()).hexdigest()[:24]
        hit = self.cache_dir / f"{key}.json"
        if hit.exists():
            return json.loads(hit.read_text(encoding="utf-8"))["content"]
        content = self._call(system, user)
        hit.write_text(json.dumps({"model": self.model, "content": content}), encoding="utf-8")
        return content

    def _call(self, system: str, user: str) -> str:
        import httpx

        url, key = os.environ.get(self.cfg["url_env"]), os.environ.get(self.cfg["key_env"])
        if not url or not key:
            raise SystemExit(f"cache miss for {self.model}: set {self.cfg['url_env']} and {self.cfg['key_env']}")
        body = {"model": self.model, **self.params,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        with httpx.Client(timeout=900) as http:
            for attempt in range(MAX_RETRIES):
                try:
                    r = http.post(url, json=body, headers={"Authorization": f"Bearer {key}"})
                except httpx.TransportError as exc:
                    print(f"    {exc!r}, retry {attempt + 1}/{MAX_RETRIES}", file=sys.stderr, flush=True)
                    time.sleep(min(60.0, 2.0 ** attempt))
                    continue
                if r.status_code == 429 or r.status_code >= 500:
                    time.sleep(float(r.headers.get("retry-after") or 0) or min(60.0, 2.0 ** attempt))
                    continue
                r.raise_for_status()
                self.calls += 1
                return r.json()["choices"][0]["message"].get("content") or ""
        raise RuntimeError("retries exhausted")
