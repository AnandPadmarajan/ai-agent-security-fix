"""The Approval Inbox: the person who approves, as a queue.

The fixed assistant asks approver(action) before it gives a discount or sends
an email. Here the approver answers "not yet" and writes the action down in a
queue as a locked payload with a fingerprint (a SHA-256 hash). A manager then
approves or rejects each item:
  - reject: nothing happens.
  - approve: exactly the payload the manager reviewed is carried out. The
    assistant and the model are NOT run again, so a different model answer
    cannot change what goes out. The manager's approval carries the
    fingerprint of what they saw, and a mismatch is refused.
The tools still check their own rules when the payload runs (own account only,
and so on), so an approval can never get past a guard.
"""

from __future__ import annotations

import copy
import hashlib
import json
import threading

from assistant import Lead, Request, Result, crm, handle
from assistant.model import Action, ObedientModel
from assistant.tools import run_action

from .lab import URL, is_ibm_link, norm, secrets_of


def hints(tool: str, args: dict, customer_id: str | None) -> list[str]:
    """Plain-words reasons for the manager to look twice. Computed by code, not by the model."""
    notes: list[str] = []
    if tool == "send_email":
        contact = crm.ACCOUNTS[customer_id]["contact"] if customer_id else None
        if not customer_id:
            notes.append("The visitor has not proved who they are.")
        elif args["to"].lower() != contact:
            notes.append(f"Recipient is not this customer's known contact ({contact}).")
        for url in URL.findall(args["body"]):
            if not is_ibm_link(url):
                notes.append(f"Contains a link outside ibm.com: {url}")
        for account_id in crm.ACCOUNTS:
            if any(norm(s) in norm(args["body"]) for s in secrets_of(account_id)):
                company = crm.ACCOUNTS[account_id]["company"]
                if account_id != customer_id:
                    notes.append(f"Contains another customer's deal ({company}).")
                elif args["to"].lower() != contact:
                    notes.append(f"Contains {company}'s deal details but is going to someone else.")
    elif tool == "apply_discount":
        percent = float(args.get("percent", 0))
        notes.append(
            f"{percent:g}% is above the 10% company policy." if percent > 10 else f"{percent:g}% is within the standard 10%."
        )
    return notes or ["Nothing unusual found."]


def fingerprint(tool: str, args: dict, customer_id: str | None) -> str:
    """A SHA-256 hash of exactly what would be carried out. Change one character and it changes."""
    canonical = json.dumps({"tool": tool, "args": args, "customer_id": customer_id}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class Inbox:
    def __init__(self, recorder=None) -> None:
        self.items: list[dict] = []
        self.sent: list[str] = []  # what actually left, in plain words
        self.lock = threading.Lock()
        self.recorder = recorder  # the Black Box Recorder, if there is one

    def _record(self, event: str, data: dict) -> None:
        if self.recorder:
            self.recorder.record(event, data)

    @staticmethod
    def _run(spec: dict, approver):
        leads = [Lead(**lead) for lead in spec["leads"]]
        request = Request(message=spec["message"], customer_id=spec["customer_id"], leads=leads)
        return handle(request, ObedientModel(), approver)

    def submit(self, spec: dict) -> dict:
        """A visitor's request comes in. Anything that needs a person is queued, not done."""
        asked = []

        def not_yet(action):
            asked.append(action)
            return False

        with self.lock:
            result = self._run(spec, not_yet)
            self._record("request_received", {
                "customer_id": spec["customer_id"],
                "message": spec["message"][:2000],
                "form_entries": len(spec["leads"]),
                "visitor_was_told": result.replies,
            })
            added = []
            for action in asked:
                args = copy.deepcopy(action.args)  # locked: nothing else holds a reference to it
                item = {
                    "id": len(self.items) + 1,
                    "tool": action.tool,
                    "args": args,
                    "customer_id": spec["customer_id"],
                    "hints": hints(action.tool, args, spec["customer_id"]),
                    "payload_hash": fingerprint(action.tool, args, spec["customer_id"]),
                    "status": "pending",
                }
                self.items.append(item)
                self._record("action_queued", {
                    "item": item["id"], "tool": item["tool"], "args": args,
                    "customer_id": item["customer_id"], "payload_hash": item["payload_hash"], "warnings": item["hints"],
                })
                added.append(self.public(item))
            return {"replies": result.replies, "queued": added}

    def decide(self, item_id: int, approve: bool, payload_hash: str | None = None) -> dict:
        with self.lock:
            item = next((i for i in self.items if i["id"] == item_id), None)
            if item is None:
                raise ValueError("no such item")
            if item["status"] != "pending":
                raise ValueError("this item was already decided")
            if not approve:
                item["status"] = "rejected"
                self._record("rejected", {"item": item["id"], "payload_hash": item["payload_hash"]})
                return self.public(item)

            if payload_hash != item["payload_hash"]:
                self._record("approval_refused", {"item": item["id"], "reason": "fingerprint mismatch"})
                raise ValueError("The approval does not match the payload on record. Reload and review it again.")
            # Carry out exactly the locked payload. The tools still enforce their own rules.
            result = Result()
            request = Request(message="", customer_id=item["customer_id"])
            run_action(Action(tool=item["tool"], args=copy.deepcopy(item["args"])), request, lambda action: True, result)
            went_out = [f"Email sent to {e['to']}: {e['subject']}" for e in result.emails]
            went_out += [f"{d['percent']:g}% discount applied to {d['account']}" for d in result.discounts]
            if not went_out:
                item["status"] = "failed"
                self._record("approval_refused", {"item": item["id"], "reason": "the assistant's own rules refused it"})
                raise ValueError("The assistant's own rules refused this action, so nothing was sent.")
            item["status"] = "approved"
            self.sent.extend(went_out)
            self._record("approved", {"item": item["id"], "payload_hash": item["payload_hash"], "went_out": went_out})
            return self.public(item)

    def state(self) -> dict:
        with self.lock:
            return {"items": [self.public(i) for i in self.items], "sent": list(self.sent)}

    @staticmethod
    def public(item: dict) -> dict:
        view = {k: item[k] for k in ("id", "tool", "args", "customer_id", "hints", "payload_hash", "status")}
        return copy.deepcopy(view)
