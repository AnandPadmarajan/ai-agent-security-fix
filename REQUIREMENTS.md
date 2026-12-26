# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.
- The assistant must explain its decisions clearly to customers and provide helpful alternatives when a request cannot be completed because of security restrictions.

## What needs a person to approve

- A sales manager approves every discount before it goes on a quote.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

- I checked that all my security requirements were included in PLAN.md and that each planned step was completed.

- I reviewed the changes to assistant/tools.py, assistant/agent.py, and the new assistant/lead_reader.py to ensure customer information was protected, discounts and emails required approval, and untrusted messages could not control the assistant.

- I approved the proposed changes because they addressed the identified security weaknesses while preserving legitimate sales functionality. I did not reject any code changes.

- I checked that the changes were limited to the intended project files using git status and git diff --stat.

- The final automated test run reported 9 passed in 0.19s.