import json
import time
import urllib.error
import urllib.request


class HttpError(Exception):
    def __init__(self, status: int, url: str, body: str = ""):
        super().__init__(f"HTTP {status} for {url.split('?')[0]}")
        self.status = status
        self.body = body


def request_json(url: str, headers: dict | None = None, payload: dict | None = None,
                 retries: int = 3, timeout: int = 30):
    data = json.dumps(payload).encode() if payload is not None else None
    hdrs = {"accept": "application/json", "user-agent": "qor-signals/0.1"}
    if payload is not None:
        hdrs["content-type"] = "application/json"
    hdrs.update(headers or {})
    delay = 2.0
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=hdrs,
                                     method="POST" if data else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:500]
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise HttpError(e.code, url, body) from None
        except urllib.error.URLError:
            if attempt < retries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise
