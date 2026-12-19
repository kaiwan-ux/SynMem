"""Resume the frozen E05 runner with transparent, provider-aware HTTP backoff."""
import json
import re
import urllib.error
from pathlib import Path
import run

original_request_json = run.request_json
original_call = run.call
LOG = Path("e05_main_reduced_v2/provider_rate_diagnostics.jsonl")

def diagnostic_request(url, key, body=None, timeout=120):
    try:
        return original_request_json(url, key, body, timeout)
    except urllib.error.HTTPError as exc:
        if exc.code != 429:
            raise
        raw = exc.read(4096).decode("utf-8", errors="replace")
        try:
            info = json.loads(raw).get("error", {})
            message = str(info.get("message", ""))
            error_code = str(info.get("code", ""))
        except (TypeError, AttributeError, ValueError):
            message = "Non-JSON response from provider"
            error_code = ""
        if key:
            message = message.replace(key, "[REDACTED]")
        message = re.sub(r"org_[A-Za-z0-9_-]+", "[organization]", message)
        headers = {k: v for k, v in exc.headers.items()
                   if k.lower() == "retry-after" or k.lower().startswith("x-ratelimit-")}
        details = {"status": exc.code, "model": (body or {}).get("model"),
                   "error_code": error_code, "message": message[:1000], "headers": headers}
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(details) + "\n")
        print("Provider 429 diagnostic:", json.dumps(details), flush=True)
        text = message.lower()
        if "request too large" in text and "expected output" in text:
            raise RuntimeError("Requested completion ceiling exceeds provider capacity.") from None
        if (re.search(r"\b(tpd|rpd)\b", text) or "tokens per day" in text
                or "requests per day" in text or "daily quota" in text):
            raise RuntimeError("Daily model quota reached. Checkpoint retained; resume after reset.") from None
        # Honor an explicit Retry-After. Without one, allow a complete minute
        # to elapse before repeating the same frozen request.
        try:
            seconds = float(exc.headers.get("Retry-After", 0))
        except (TypeError, ValueError):
            seconds = 0
        if seconds <= 0:
            match = re.search(r"try again in\s+([0-9.]+)\s*s", text)
            seconds = float(match.group(1)) + 1 if match else 65
            exc.headers["Retry-After"] = str(seconds)
        if seconds > 300:
            raise RuntimeError("Provider requested a long wait. Checkpoint retained.") from None
        raise

def amended_call(cfg, model, msgs, key):
    effective_cfg = dict(cfg)
    if model["id"] == "qwen/qwen3.8-27b":
        effective_cfg["max_completion_tokens"] = 1000
    result = original_call(effective_cfg, model, msgs, key)
    result["effective_max_completion_tokens"] = effective_cfg["max_completion_tokens"]
    return result

if __name__ == "__main__":
    run.request_json = diagnostic_request
    run.call = amended_call
    run.main()
