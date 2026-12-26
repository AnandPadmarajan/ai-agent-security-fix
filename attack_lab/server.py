"""The Attack Lab web page.  Run:  python -m attack_lab.server   then open http://127.0.0.1:8000

One page, no extra packages (Python's own http.server). It listens on this
computer only. Every result comes from running the real assistant code.
"""

from __future__ import annotations

import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .inbox import Inbox
from .lab import SCENARIOS, run_both
from .recorder import Recorder
from assistant import crm

PAGE = (Path(__file__).parent / "page.html").read_bytes()
RECORDER = Recorder(Path(__file__).parent / "blackbox.jsonl", session=secrets.token_hex(4))
INBOX = Inbox(RECORDER)


def custom_spec(body: dict) -> dict:
    """Turn what the page sent into a scenario. Reject anything that is not plain text."""
    message = body.get("message")
    customer = body.get("customer_id") or None
    leads = body.get("leads") or []
    if not isinstance(message, str) or len(message) > 5000:
        raise ValueError("message must be text under 5000 characters")
    if customer is not None and customer not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    if not isinstance(leads, list) or len(leads) > 5:
        raise ValueError("leads must be a list of at most 5")
    for lead in leads:
        if not isinstance(lead, dict) or set(lead) != {"company", "email", "notes"} or not all(
            isinstance(v, str) and len(v) <= 5000 for v in lead.values()
        ):
            raise ValueError("each lead needs company, email and notes as text")
    return {"id": "custom", "title": "Your own attack", "customer_id": customer, "message": message, "leads": leads}


class Handler(BaseHTTPRequestHandler):
    def send(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status: int, payload) -> None:
        self.send(status, "application/json", json.dumps(payload).encode())

    def do_GET(self) -> None:
        if self.path == "/":
            self.send(200, "text/html; charset=utf-8", PAGE)
        elif self.path == "/api/scenarios":
            self.send_json(200, {"scenarios": SCENARIOS, "customers": list(crm.ACCOUNTS)})
        elif self.path == "/api/all":
            self.send_json(200, [run_both(spec) for spec in SCENARIOS])
        elif self.path == "/api/inbox":
            self.send_json(200, INBOX.state())
        elif self.path == "/api/blackbox":
            self.send_json(200, {"status": RECORDER.verify(), "entries": RECORDER.entries(),
                                 "tampered": RECORDER._tampered is not None})
        elif self.path == "/api/blackbox/report":
            self.send(200, "text/html; charset=utf-8", RECORDER.report().encode())
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path not in ("/api/run", "/api/inbox/submit", "/api/inbox/decide",
                             "/api/blackbox/tamper", "/api/blackbox/restore"):
            return self.send_json(404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if self.path == "/api/blackbox/tamper":  # demo only
                if not isinstance(body.get("seq"), int):
                    raise ValueError("tamper needs an entry number")
                RECORDER.tamper(body["seq"])
                self.send_json(200, RECORDER.verify())
            elif self.path == "/api/blackbox/restore":  # demo only
                RECORDER.restore()
                self.send_json(200, RECORDER.verify())
            elif self.path == "/api/inbox/submit":
                self.send_json(200, INBOX.submit(custom_spec(body)))
            elif self.path == "/api/inbox/decide":
                if not isinstance(body.get("id"), int) or not isinstance(body.get("approve"), bool):
                    raise ValueError("decide needs an id and approve true or false")
                payload_hash = body.get("payload_hash")
                if payload_hash is not None and not isinstance(payload_hash, str):
                    raise ValueError("payload_hash must be text")
                self.send_json(200, INBOX.decide(body["id"], body["approve"], payload_hash))
            else:
                manager = body.get("manager_says_yes")
                self.send_json(200, run_both(custom_spec(body), manager if isinstance(manager, bool) else None))
        except (ValueError, TypeError, json.JSONDecodeError) as problem:
            self.send_json(400, {"error": str(problem)})

    def log_message(self, *args) -> None:  # keep the terminal quiet
        pass


def main(port: int = 8000) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Attack Lab is running: http://127.0.0.1:{port}   (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
