"""Run the original benchmark with an identified HTTP client and provider pacing."""
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run


CAP = 1000
MODEL = "qwen/qwen3.8-27b"
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"


class SubsetComplete(Exception):
    """The prospectively selected scenario boundary has been reached."""


class CappedAPI(run.API):
    def call(self, messages):
        if self.model != MODEL or self.url != ENDPOINT:
            raise ValueError("The Qwen completion ceiling applies only to the configured Groq model.")
        message, usage, provider = super().call(messages)
        return message, usage, {**provider, "request_max_tokens": CAP}


class GroqRequestTiming(urllib.request.HTTPSHandler):
    def __init__(self):
        super().__init__()
        self.last_started = float("-inf")

    def https_open(self, request):
        if request.full_url != ENDPOINT or request.get_method() != "POST":
            raise ValueError("Unexpected request in the Qwen subset runner.")
        payload = json.loads(request.data)
        if payload.get("model") != MODEL or payload.get("max_tokens") != 1024:
            raise ValueError("Unexpected original request parameters.")
        payload["max_tokens"] = CAP
        request.data = json.dumps(payload).encode("utf-8")
        request.remove_header("Content-Length")
        request.add_unredirected_header("Content-Length", str(len(request.data)))
        self.last_started = time.monotonic()
        return super().https_open(request)


def main():
    run.API = CappedAPI
    folder = Path(__file__).resolve().parent
    subset = json.loads((folder / "subset_plan.json").read_text(encoding="utf-8"))
    selected = set(subset["scenario_ids"])
    timing = GroqRequestTiming()
    opener = urllib.request.build_opener(timing)
    opener.addheaders = [("User-Agent", "SynMem-E9-Agent/1.0")]
    urllib.request.install_opener(opener)

    original_trial = run.trial

    def paced_trial(path, basefile, scenario, *args, **kwargs):
        if scenario["id"] not in selected:
            raise SubsetComplete
        # Keep provider pacing outside recovery, model and end-to-end timers.
        remaining = timing.last_started + 10.25 - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        return original_trial(path, basefile, scenario, *args, **kwargs)

    run.trial = paced_trial
    try:
        run.main()
    except SubsetComplete:
        meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        if meta["completed"] != subset["planned_subset_trials"]:
            raise RuntimeError("The run stopped before the selected trial count.")
        print("SUBSET COMPLETE:", meta["completed"], "trials", flush=True)
        return 0
    except urllib.error.HTTPError as error:
        print("Provider HTTP", error.code, "Retry-After", error.headers.get("Retry-After"), flush=True)
        details = {}
        try:
            details = json.load(error).get("error", {})
            secret = os.getenv("SYNMEM_API_KEY") or os.getenv("GROQ_API_KEY")
            for field in ("code", "type", "message"):
                value = details.get(field)
                if isinstance(value, str):
                    print(field, (value.replace(secret, "[redacted]") if secret else value)[:650], flush=True)
        except (ValueError, AttributeError):
            pass
        message = str(details.get('message', '')).lower()
        if error.code == 429 and 'per minute' in message and 'used 0,' not in message and 'request too large' not in message and 'exceed the enforced limit' not in message:
            try:
                time.sleep(max(11, float(error.headers.get('Retry-After') or 0) + 1))
            except ValueError:
                time.sleep(12)
            return 75
        return 1
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        print('Transient provider connection error:', type(error).__name__, flush=True)
        return 75
    return 0


if __name__ == "__main__":
    sys.exit(main())




