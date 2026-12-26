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


class GroqRequestTiming(urllib.request.HTTPSHandler):
    def __init__(self):
        super().__init__()
        self.last_started = float("-inf")

    def https_open(self, request):
        self.last_started = time.monotonic()
        return super().https_open(request)


def main():
    timing = GroqRequestTiming()
    opener = urllib.request.build_opener(timing)
    opener.addheaders = [("User-Agent", "SynMem-E9-Agent/1.0")]
    urllib.request.install_opener(opener)

    original_trial = run.trial

    def paced_trial(*args, **kwargs):
        # Keep provider pacing outside recovery, model and end-to-end timers.
        remaining = timing.last_started + 10.25 - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        return original_trial(*args, **kwargs)

    run.trial = paced_trial
    try:
        run.main()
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



