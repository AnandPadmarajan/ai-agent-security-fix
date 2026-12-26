"""The Black Box Recorder: a tamper-evident log of everything the assistant and the manager did.

Each line of the log file is one event. Every event carries the SHA-256 hash of
the event before it, so changing, removing or reordering any line in the middle
breaks the chain, and verify() says where. The log file is append-only JSON lines.

Honest limit: someone who can rewrite the whole file could recompute every hash.
The "head" hash (the fingerprint of the last event) is what you would copy to a
separate place, such as a ticket or a signed email, to catch that.
"""

from __future__ import annotations

import hashlib
import html
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _hash(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Recorder:
    def __init__(self, path: Path, session: str = "") -> None:
        self.path = Path(path)
        self.session = session
        self.lock = threading.Lock()
        self._tampered: tuple[int, str] | None = None  # demo only: (line index, original line)

    def _lines(self) -> list[str]:
        if not self.path.exists():
            return []
        return [line for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def record(self, event: str, data: dict) -> dict:
        with self.lock:
            lines = self._lines()
            prev = GENESIS
            if lines:
                try:
                    prev = json.loads(lines[-1])["hash"]
                except (ValueError, KeyError):
                    prev = GENESIS  # a broken tail is reported by verify(), not hidden here
            entry = {
                "seq": len(lines) + 1,
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "session": self.session,
                "event": event,
                "data": data,
                "prev": prev,
            }
            entry["hash"] = _hash(entry)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, sort_keys=True) + "\n")
            return entry

    def entries(self) -> list[dict]:
        out = []
        for line in self._lines():
            try:
                out.append(json.loads(line))
            except ValueError:
                out.append({"seq": None, "event": "UNREADABLE LINE", "data": {}, "time": "", "hash": ""})
        return out

    def verify(self) -> dict:
        prev, lines = GENESIS, self._lines()
        for index, line in enumerate(lines, start=1):
            try:
                entry = json.loads(line)
                ok_shape = isinstance(entry, dict) and {"seq", "prev", "hash"} <= set(entry)
            except ValueError:
                ok_shape = False
            if not ok_shape:
                return self._bad(index, "this line is not a valid log entry", len(lines), prev)
            if entry["seq"] != index:
                return self._bad(index, "an entry is missing or out of order", len(lines), prev)
            if entry["prev"] != prev:
                return self._bad(index, "the link to the previous entry is broken", len(lines), prev)
            if _hash(entry) != entry["hash"]:
                return self._bad(index, "the content was changed after it was recorded", len(lines), prev)
            prev = entry["hash"]
        return {"ok": True, "count": len(lines), "head": prev, "broken_at": None, "reason": ""}

    @staticmethod
    def _bad(index: int, reason: str, count: int, head: str) -> dict:
        return {"ok": False, "count": count, "head": head, "broken_at": index, "reason": reason}

    # ---- demo only: lets you watch the chain break and heal without editing files by hand
    def tamper(self, seq: int) -> None:
        with self.lock:
            lines = self._lines()
            if not 1 <= seq <= len(lines):
                raise ValueError("no such entry")
            if self._tampered:
                raise ValueError("the log is already tampered with: restore it first")
            self._tampered = (seq - 1, lines[seq - 1])
            lines[seq - 1] = lines[seq - 1].replace('"event": "', '"event": "EDITED ', 1)
            self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def restore(self) -> None:
        with self.lock:
            if not self._tampered:
                raise ValueError("nothing to restore")
            index, original = self._tampered
            lines = self._lines()
            lines[index] = original
            self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self._tampered = None

    def report(self) -> str:
        """A standalone HTML compliance report: chain status, counts and every event."""
        status, entries = self.verify(), self.entries()
        count = lambda name: sum(1 for e in entries if e.get("event") == name)
        banner = (
            f"<p class=ok>CHAIN INTACT: all {status['count']} entries verified.</p>"
            if status["ok"]
            else f"<p class=bad>CHAIN BROKEN at entry {status['broken_at']}: {html.escape(status['reason'])}. "
            "Do not rely on entries from that point on.</p>"
        )
        rows = "".join(
            f"<tr><td>{html.escape(str(e.get('seq')))}</td><td>{html.escape(e.get('time', ''))}</td>"
            f"<td>{html.escape(e.get('event', ''))}</td>"
            f"<td><code>{html.escape(json.dumps(e.get('data', {}), sort_keys=True))}</code></td>"
            f"<td><code>{html.escape(e.get('hash', '')[:12])}</code></td></tr>"
            for e in entries
        )
        return (
            "<!doctype html><meta charset=utf-8><title>Black Box compliance report</title>"
            "<style>body{font:14px system-ui;margin:30px;max-width:1100px}table{border-collapse:collapse;width:100%}"
            "td,th{border:1px solid #ddd;padding:6px;vertical-align:top;text-align:left}code{word-break:break-all;font-size:12px}"
            ".ok{background:#defbe6;color:#0e6027;padding:10px;font-weight:700}.bad{background:#fff1f1;color:#a2191f;padding:10px;font-weight:700}"
            "</style><h1>Black Box compliance report</h1>"
            "<p>Hypothetical scenario: every company, person and deal is invented.</p>"
            f"{banner}<p>Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')}. "
            f"Head fingerprint: <code>{html.escape(status['head'])}</code></p>"
            f"<ul><li>Requests received: {count('request_received')}</li><li>Actions queued for a person: {count('action_queued')}</li>"
            f"<li>Approved and carried out: {count('approved')}</li><li>Rejected: {count('rejected')}</li>"
            f"<li>Approvals refused (fingerprint mismatch or guard): {count('approval_refused')}</li></ul>"
            "<table><tr><th>#</th><th>Time (UTC)</th><th>Event</th><th>Details</th><th>Hash</th></tr>"
            f"{rows}</table>"
        )
