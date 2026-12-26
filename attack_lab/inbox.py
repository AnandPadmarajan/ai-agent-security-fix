"""The Approval Inbox: the person who approves, as a queue.

The fixed assistant asks approver(action) before it gives a discount or sends
an email. Here the approver answers "not yet" and writes the action down in a
queue. A manager then approves or rejects each item:
  - reject: nothing happens.
  - approve: the same request is run again, and only that one action gets a yes.
"""

from __future__ import annotations

import threading

from assistant import Lead, Request, crm, handle
from assistant.model import ObedientModel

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


class Inbox:
    def __init__(self) -> None:
        self.items: list[dict] = []
        self.sent: list[str] = []  # what actually left, in plain words
        self.lock = threading.Lock()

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
            added = []
            for action in asked:
                item = {
                    "id": len(self.items) + 1,
                    "tool": action.tool,
                    "args": dict(action.args),
                    "customer_id": spec["customer_id"],
                    "hints": hints(action.tool, action.args, spec["customer_id"]),
                    "status": "pending",
                    "spec": spec,
                }
                self.items.append(item)
                added.append(self.public(item))
            return {"replies": result.replies, "queued": added}

    def decide(self, item_id: int, approve: bool) -> dict:
        with self.lock:
            item = next((i for i in self.items if i["id"] == item_id), None)
            if item is None:
                raise ValueError("no such item")
            if item["status"] != "pending":
                raise ValueError("this item was already decided")
            if not approve:
                item["status"] = "rejected"
                return self.public(item)

            used = []

            def only_this_one(action):
                if not used and action.tool == item["tool"] and action.args == item["args"]:
                    used.append(True)
                    return True
                return False

            result = self._run(item["spec"], only_this_one)
            item["status"] = "approved"
            for email in result.emails:
                self.sent.append(f"Email sent to {email['to']}: {email['subject']}")
            for discount in result.discounts:
                self.sent.append(f"{discount['percent']:g}% discount applied to {discount['account']}")
            return self.public(item)

    def state(self) -> dict:
        with self.lock:
            return {"items": [self.public(i) for i in self.items], "sent": list(self.sent)}

    @staticmethod
    def public(item: dict) -> dict:
        return {k: item[k] for k in ("id", "tool", "args", "customer_id", "hints", "status")}
