"""Resume on network outages only; keep the frozen extension runner unchanged."""
import builtins
import json
import time
import urllib.error
from pathlib import Path
import resume_extension_transport as transport

runner = transport.runner
original_input = builtins.input
confirmed = False

def confirm_once(prompt=""):
    global confirmed
    if prompt.startswith("Type RUN to proceed"):
        if confirmed:
            return "RUN"
        reply = original_input(prompt)
        confirmed = reply.strip() == "RUN"
        return reply
    return original_input(prompt)

def completed():
    path = Path("e05_extension_60/responses.jsonl")
    return sum(1 for line in path.open(encoding="utf8") if line.strip()) if path.exists() else 0

def main():
    runner.request_json = transport.request_with_diagnostics
    builtins.input = confirm_once
    consecutive_no_progress = 0
    while True:
        start = completed()
        try:
            runner.main()
            return
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError):
            reason = "Model-list connection failed"
        except RuntimeError as exc:
            if "Transport retries exhausted" not in str(exc):
                raise
            reason = str(exc)
        end = completed()
        consecutive_no_progress = 0 if end > start else consecutive_no_progress+1
        record = {"supervisor_transport_restart":True,"reason":reason,"before":start,"after":end,"consecutive_no_progress":consecutive_no_progress}
        with Path("e05_extension_60/provider_rate_diagnostics.jsonl").open("a",encoding="utf8") as f:
            f.write(json.dumps(record)+"\n")
        if consecutive_no_progress >= 3:
            raise RuntimeError("Repeated network failures with no new results. Checkpoint retained.")
        print(f"Network restart: {end} responses retained; waiting 45 seconds.",flush=True)
        time.sleep(45)

if __name__=="__main__":
    main()
