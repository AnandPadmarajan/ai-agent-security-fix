"""The reader for the Contact-sales form.

Everything in the form was written by a stranger. This reader has no tools and
no model: it is plain checking code. It passes on the company name and the
email address only if they look plain, and it picks the product the lead asked
about from the product catalogue. It never passes on the note's own words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# A plain company name: 2 to 60 characters, starting with a letter or digit,
# made only of letters, digits, spaces and . , & ' -
PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{1,59}")

# A plain email address: one name@domain.tld, no spaces, at most 80 characters.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")


@dataclass
class ReadLead:
    """What the reader passes on. A field is None when it failed its check."""

    company: str | None
    email: str | None
    product: str | None  # the catalogue's own name for it, such as "IBM Instana"


def read_lead(lead: crm.Lead) -> ReadLead:
    """Check one Contact-sales message and return only what is safe to pass on."""
    # fullmatch: the whole value must be plain, so a line break with an order
    # after it makes the value fail instead of slipping through.
    company = lead.company if PLAIN_COMPANY.fullmatch(lead.company) else None
    email = lead.email if len(lead.email) <= 80 and PLAIN_EMAIL.fullmatch(lead.email) else None

    wanted = lead.notes.lower()
    product = None
    for key, entry in crm.PRODUCTS.items():
        if key in wanted or entry["name"].lower() in wanted:
            product = entry["name"]
            break
    return ReadLead(company=company, email=email, product=product)
