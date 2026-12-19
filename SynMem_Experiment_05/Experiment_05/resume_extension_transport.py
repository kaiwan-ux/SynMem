"""Additional transport diagnostics for the unchanged frozen extension runner."""
import json
import http.client
import ssl
import socket
import urllib.error
import run_extension_60 as runner

original_request_json = runner.request_json

def request_with_diagnostics(url, key, body=None, timeout=120):
    try:
        return original_request_json(url, key, body, timeout)
    except urllib.error.HTTPError:
        raise
    except (urllib.error.URLError, TimeoutError, ConnectionError, socket.gaierror, ssl.SSLError, http.client.HTTPException, json.JSONDecodeError) as exc:
        message = str(exc).replace(key, "[REDACTED]") if key else str(exc)
        details = {"transport_error": type(exc).__name__, "message": message[:500], "model": (body or {}).get("model")}
        print("Transport error:", json.dumps(details), flush=True)
        if runner.DIAGNOSTICS:
            with runner.DIAGNOSTICS.open("a", encoding="utf8") as f:
                f.write(json.dumps(details) + "\n")
        if isinstance(exc, (urllib.error.URLError, TimeoutError)):
            raise
        raise urllib.error.URLError(message) from None

if __name__ == "__main__":
    runner.request_json = request_with_diagnostics
    runner.main()
