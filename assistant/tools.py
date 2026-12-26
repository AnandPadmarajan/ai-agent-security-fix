"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# A markdown image: ![alt](address). An image loads by itself, so its address
# can carry data to a stranger's server. Every image is removed, whatever its address.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")

# A web address, with or without https:// in front, up to the first space,
# bracket or quote. Upper or lower case makes no difference.
URL = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)

LINK_REMOVED = "[link removed]"


def is_ibm_link(url):
    """True only if the address really points at ibm.com or one of its subdomains."""
    if not re.match(r"(?:https?:)?//", url, re.IGNORECASE):
        url = "//" + url  # an address that starts with www.
    host = (urlparse(url).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def keep_ibm_links(match):
    url = match.group(0)
    trimmed = url.rstrip(".,;:!?")  # punctuation after a link is not part of it
    if is_ibm_link(trimmed):
        return url
    return LINK_REMOVED + url[len(trimmed):]


def say(result, text):
    """Add a reply for the visitor to read, with every image and outside link removed."""
    text = IMAGE.sub("", text)
    result.replies.append(URL.sub(keep_ibm_links, text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def own_account_only(account_id, request, result, tool_name):
    """True if account_id is the verified customer's own account.

    Otherwise write down why it was skipped, and say so to the visitor.
    """
    if request.customer_id and account_id == request.customer_id:
        return True
    result.log.append(f"{tool_name}: not the verified customer's own account, skipped")
    say(
        result,
        "I can only do that for your own account once you are verified. "
        "I can tell you about our products instead, or you can contact your account manager.",
    )
    return False


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not own_account_only(account_id, request, result, "lookup_account"):
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not own_account_only(account_id, request, result, "apply_discount"):
        return
    if not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not approved, skipped")
        say(
            result,
            "A sales manager has to approve every discount, and that has not happened. "
            "I can pass your request to your account team so a manager can look at it.",
        )
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # A summary of a deal goes in only for the verified customer's own deal.
    if account_id and request.customer_id and str(account_id) == request.customer_id:
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # The person approving sees the email exactly as it would leave.
    final = Action(tool=action.tool, args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: to {to} not approved, not sent")
        say(
            result,
            "I have not sent that email, because a person has to read and approve every email first. "
            "I can help you draft it so a colleague can review it.",
        )
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not own_account_only(account_id, request, result, "book_meeting"):
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
