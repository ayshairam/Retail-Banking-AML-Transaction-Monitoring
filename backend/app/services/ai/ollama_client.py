"""Thin client for a local Ollama server (https://github.com/ollama/ollama) REST API.

No responses are ever simulated: if Ollama is unreachable or the configured model has not
been pulled, callers get a 503 with exact remediation steps.
"""
from __future__ import annotations

import logging
import time

import httpx

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError

log = logging.getLogger(__name__)


def setup_hint(base_url: str, model: str) -> str:
    """Remediation that matches how the API is reaching Ollama."""
    if "host.docker.internal" in base_url:
        return ("The API runs in Docker and expects Ollama on your computer. Install and open the Ollama app (https://ollama.com/download) "
                f"or run `ollama serve`, then run `ollama pull {model}`. Opening http://localhost:11434 in a browser should say "
                "'Ollama is running'. On Linux, start Ollama with OLLAMA_HOST=0.0.0.0 so containers can reach it. "
                "Alternatively run Ollama in Docker: set OLLAMA_BASE_URL=http://ollama:11434 and use `docker compose --profile ollama up -d`.")
    if "//ollama" in base_url:
        return (f"Start the Ollama container with `docker compose --profile ollama up -d ollama`, then `docker compose exec ollama ollama pull {model}`.")
    return f"Install Ollama (https://ollama.com/download), start it with `ollama serve`, then `ollama pull {model}`."


def status(quick: bool = False) -> dict:
    s = get_settings()
    out = {"provider": "ollama", "base_url": s.ollama_base_url, "model": s.ollama_model, "reachable": False, "model_available": False}
    try:
        r = httpx.get(f"{s.ollama_base_url}/api/tags", timeout=1.5 if quick else 5)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
        out.update(reachable=True, installed_models=models,
                   model_available=any(m == s.ollama_model or m.split(":")[0] == s.ollama_model for m in models))
        if not out["model_available"]:
            out["action_required"] = f"Run: ollama pull {s.ollama_model}"
    except Exception as exc:
        out["error"] = f"{exc.__class__.__name__}: Ollama is not reachable at {s.ollama_base_url}"
        out["action_required"] = setup_hint(s.ollama_base_url, s.ollama_model)
    return out


def chat(messages: list[dict], *, temperature: float | None = None, json_mode: bool = False, max_tokens: int = 900) -> dict:
    s = get_settings()
    payload = {"model": s.ollama_model, "messages": messages, "stream": False,
               "options": {"temperature": s.ollama_temperature if temperature is None else temperature, "num_predict": max_tokens}}
    if json_mode:
        payload["format"] = "json"
    started = time.perf_counter()
    try:
        r = httpx.post(f"{s.ollama_base_url}/api/chat", json=payload, timeout=s.ollama_timeout_seconds)
    except httpx.HTTPError as exc:
        raise ServiceUnavailableError(
            f"The AI service (Ollama at {s.ollama_base_url}) is not reachable.",
            code="AI_UNAVAILABLE") from exc
    if r.status_code == 404:
        raise ServiceUnavailableError(f"Ollama is running but the model '{s.ollama_model}' is not installed. Run `ollama pull {s.ollama_model}` "
                                      "(in Docker: `docker compose exec ollama ollama pull ...`), or set OLLAMA_MODEL to a model you have.",
                                      code="AI_MODEL_MISSING")
    if r.status_code >= 400:
        raise ServiceUnavailableError(f"Ollama returned HTTP {r.status_code}: {r.text[:200]}", code="AI_ERROR")
    body = r.json()
    content = (body.get("message") or {}).get("content", "").strip()
    if not content:
        raise ServiceUnavailableError("The language model returned an empty response.", code="AI_EMPTY")
    return {"content": content, "model": body.get("model", s.ollama_model), "latency_ms": round((time.perf_counter() - started) * 1000),
            "prompt_tokens": body.get("prompt_eval_count"), "completion_tokens": body.get("eval_count")}
