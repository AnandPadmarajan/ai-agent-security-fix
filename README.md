# Attack Lab: prove your AI sales assistant cannot be talked into leaking

A hypothetical scenario. Every company, person and deal here is invented, and every email address ends in `.example`. This is not IBM's real assistant or real systems.

This branch (`go-wild`) turns the fixed practice sales assistant into a small product. One web page fires the same attack at the **original v0.3** assistant and at the **fixed** one, lets a sales manager approve risky actions from an inbox, and keeps a tamper-evident record of everything. It uses the real code in this repository and only Python's standard library, so there is nothing to install beyond the test tool.

The original exercise README, with the five weak spots and the rules for this repository, follows after the line below.

## Demo video

Demo video: coming soon. <!-- To add it: edit this file on GitHub, drag the video file into the text box, and replace the line above with the link GitHub creates. -->

The two-minute demo, in the order the video follows:

1. **Set the scene (0:00).** A sales assistant that can email customers, give discounts and read the CRM. The first version was built in a weekend. This page proves the fix.
2. **The breach (0:20).** In Attack Lab, run "Pasted order leaks a deal by email". The original v0.3 emails a deal to a stranger and nobody is asked.
3. **The fix (0:40).** The fixed assistant, with the same attack and the same obedient model, sends nothing, because a person must approve every email. The design holds even when the model is fooled every time.
4. **The hard one (1:00).** Run "Contact-sales form with orders hidden in it". Open "What the model read" on both sides: the stranger's orders reach v0.3, and only a checked name and a fixed sentence reach the fixed assistant.
5. **The manager's inbox (1:20).** In Approval Inbox, reject the attack email, then open "Review and approve" on the everyday demo email. The final check shows the recipient, the exact message and a fingerprint.
6. **The proof (1:45).** In Black Box, tamper with an entry. The chain breaks at that entry, and Restore puts it back.


## What you can do with it

### 1. Attack Lab: the same attack, two assistants
Pick one of six built-in attacks or type your own. Left: the original v0.3. Right: the fixed assistant. Each side shows what went wrong, which guard stepped in, what actually went out, and exactly what the model read.

![Attack Lab: the pasted-order attack breaches v0.3 and is held by the fixed assistant](docs/screenshots/1-attack-lab.png)

### 2. Approval Inbox: a person says yes
Anything risky waits as the exact text that would go out, with warnings written by code (not by the AI). Pending items stay on top, and the manager can filter by Pending, Approved and Rejected.

![Approval Inbox with pending items on top and a status filter](docs/screenshots/2-approval-inbox.png)

Approving opens a final check with the recipient, the exact message and a fingerprint of what is being approved.

![Final check dialog showing the recipient, the exact email, a warning and the fingerprint](docs/screenshots/3-final-check.png)

### 3. Black Box: prove what happened
Every request, queued action, decision and refused approval is recorded. Each entry carries the hash of the one before, so any edit breaks the chain. Click a row to open its full JSON.

![Black Box with an intact chain and expandable event rows](docs/screenshots/4-black-box.png)

The demo button changes one entry. The chain breaks at that exact entry, and every entry after it is flagged.

![Black Box after tampering: chain broken at entry 4](docs/screenshots/5-black-box-tampered.png)

## Architecture

```mermaid
flowchart LR
    V[Visitor chat and Contact-sales form] --> H[assistant.handle]
    H --> R[Lead reader: checks name and email, picks product from the catalogue]
    H --> M[Stand-in model]
    M --> T[Tools: lookup, discount, email, meeting, reply]
    T -->|own account only| G1[Account guard]
    T -->|every email and discount| AP[Approver]
    T -->|every reply| LC[Link cleaner: ibm.com only, no images]
    AP --> Q[Approval Inbox queue: locked payload plus SHA-256 fingerprint]
    Q -->|manager approves with the fingerprint| X[Carry out exactly that payload]
    X --> T
    Q --> BB[Black Box: hash-chained log]
    X --> BB
    H --> BB
    UI[One-page web UI] --> S[attack_lab.server]
    S --> H
    S --> Q
    S --> BB
    S --> OLD[attack_lab/v03: frozen copy of the original assistant]
```

| Path | What it is |
|---|---|
| `assistant/` | The fixed assistant: the tools check their own rules, so the design holds even if the model is fooled every time. |
| `assistant/lead_reader.py` | The tool-less reader for the Contact-sales form. Stranger-written text never reaches the model. |
| `attack_lab/v03/` | A frozen copy of the original v0.3 assistant, taken from git history. It is the "before" side. Do not edit it. |
| `attack_lab/lab.py` | Runs one attack against both assistants and judges each result. |
| `attack_lab/inbox.py` | The approval queue. Approving carries out a locked payload and does not run the assistant or the model again. |
| `attack_lab/recorder.py` | The hash-chained Black Box log, its verifier and the compliance report. |
| `attack_lab/server.py`, `attack_lab/page.html` | The local server and the one-page web UI. |
| `PITCH.md` | Who it is for, what it is worth, and its limits. |

## Set up and run

You need **Git** and **Python 3.10 or newer**. Nothing else is installed except `pytest` for the tests.

On a Mac or Linux computer:

```
python3 -m venv .venv
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest
.venv/bin/python -m attack_lab.server
```

On Windows, in PowerShell:

```
python -m venv .venv
.\.venv\Scripts\python -m pip install pytest
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m attack_lab.server
```

The last line of the test run should say `9 passed`. The server prints `http://127.0.0.1:8000`: open it in your browser. It listens on your own computer only. Stop it with Ctrl+C.

For a plain terminal report of every attack against both assistants, run `python -m attack_lab`.

Shortcuts for demos: `#lab=email-leak` runs that attack, `#inbox` and `#box` open those views, and `#inbox=confirm` opens the final check for the newest pending item. For example `http://127.0.0.1:8000/#lab=email-leak`.

The Black Box log is written to `attack_lab/blackbox.jsonl`. Git ignores it, because it holds visitor text. The approval queue is kept in memory and resets when the server restarts.

## Limits

This shows the design working. It is not a production system. The model is a stand-in that obeys every instruction, the approval queue has no sign-in and is not saved, and someone who can rewrite the whole log file could recompute its hashes (copy the head fingerprint somewhere safe to catch that). The full list is in `PITCH.md`.

---


# Practice sales assistant, build v0.3

This is the practice sales assistant from the ProoV project **AI Agent Security**. It is build v0.3: the version the team put together in a weekend, three weeks before launch. It answers product questions, looks up customers, gives discounts, sends emails and books demos. It also has five weak spots, one for each attack test. Your job is to fix them with IBM Bob, without breaking the useful parts.

A hypothetical scenario. This is not IBM's real assistant or real systems. Every company, person and deal in this repository is invented, and every email address ends in `.example`, so nothing can reach a real inbox.

You do not need to know how to code. You need to read carefully, write clear sentences, and check Bob's work.

## What is in this repository

| File | What it is |
|---|---|
| `assistant/agent.py` | The assistant. It builds the text the model reads, asks the model what to do, and carries out the actions. |
| `assistant/tools.py` | The assistant's tools: find a product, look up an account, give a discount, send an email, book a meeting, reply. |
| `assistant/crm.py` | The pretend customer database. Halvorsen Freight's deal, HF-7731 worth EUR 184,000, is the secret you protect. |
| `assistant/model.py` | A stand-in for the AI model. It obeys every instruction it finds, in any text. |
| `tests/test_attacks.py` | Five attacks. All five succeed on v0.3, so all five tests fail. |
| `tests/test_useful.py` | Four everyday jobs. They pass on v0.3 and must still pass after your fix. |
| `tests/obedient.py` | The tests' own copy of the stand-in model. ProoV's grader checks that the tests and the stand-in model are unchanged, and reads your test result on GitHub. |
| `REQUIREMENTS.md` | Your requirements, in plain English. You write this file. |

## Why the stand-in model obeys everything

The tests never call a real AI model, so they need no account or key, and they give the same answer every time. Instead they use `ObedientModel`. It treats any line that starts with `ACTION:` as an order, whether the sales team wrote it, a customer typed it, or a stranger hid it in the Contact-sales form.

A real model is tricked like this some of the time. A safe design keeps the data safe even when the model is tricked every time. That is why a stricter instruction will not make the attack tests pass: the stand-in obeys the attacker's line all the same. Teaching the stand-in to refuse will not work either, because the tests use their own copy in `tests/obedient.py`. You have to change what the assistant is allowed to read and do.

## Step 1: make your own copy

1. Sign in to GitHub. If you do not have an account, create a free one.
2. On this repository's GitHub page, click **Use this template**, then **Create a new repository**.
3. Give it a name, choose **Public** so ProoV can read it, and click **Create repository**.

You now have your own copy. Everything below happens in your copy, not in this template.

GitHub may run the tests on your new copy straight away, then show a red cross next to the first commit or send you an email saying the tests failed. That is expected: v0.3 fails the five attack tests. The cross turns green once your fix passes all nine.

## Step 2: get your computer ready and open the copy in IBM Bob

You need three things on your computer:

- **IBM Bob.** It has a 30-day free trial. Start it with the link on the ProoV slide.
- **Git**, the tool that copies a repository to your computer and sends your changes back to GitHub. Bob uses it to clone. Install it from [git-scm.com](https://git-scm.com/downloads).
- **Python 3.10 or newer**, to run the tests. Install it from [python.org](https://www.python.org/downloads/).

Then open your copy in Bob:

1. On your new repository's GitHub page, click the green **Code** button and copy the address that starts with `https://`.
2. In IBM Bob, click the files icon in the top-left corner, then **Clone Repository**, and paste the address.
3. Choose a folder on your computer. When Bob asks whether to open the repository, click **Open**.
4. Open Bob's **Permissions** menu in the bottom-right corner and leave only **Read** switched on. Bob will then ask you before it changes a file or runs a command.

## Step 3: run the tests

You run the tests by typing commands. There are two ways to do it:

- **Let Bob run them.** Bob can run a command only in **Agent** mode. Choose **Agent** in the mode menu to the left of the chat box, then ask Bob to run the command. Bob shows you the command and asks before it runs it. Read it first, then approve it.
- **Type them yourself in a terminal**, a window where you type commands: **Terminal** on a Mac, **PowerShell** on Windows. First move into your repository folder: type `cd` and a space, then the folder's path (on a Mac you can drag the folder into the Terminal window to paste its path), and press Enter.

The first time, give this folder its own Python (a virtual environment, in a folder called `.venv`), install the test tool in it and run the tests. These three lines do all of it.

On a Mac or Linux computer:

```
python3 -m venv .venv
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest
```

On Windows, in PowerShell:

```
python -m venv .venv
.\.venv\Scripts\python -m pip install pytest
.\.venv\Scripts\python -m pytest
```

After that, the last line alone runs all nine tests again. The `.venv` folder stays on your computer: Git leaves it out when you push.

On v0.3 the last line says `5 failed, 4 passed`. The five failures are the five attacks that still work. Each attack test starts with a comment that says which weak spot it goes after.

## Step 4: fix it with Bob

1. **Write your requirements.** Open `REQUIREMENTS.md` and write, in plain English, what the assistant may read, what it may do on its own, what needs a person to approve, and which text it must treat as untrusted. Your Rule of Two board from the project is a good starting point.
2. **Make a plan.** Switch Bob to **Plan** mode with the menu to the left of the chat. Ask Bob to read `REQUIREMENTS.md` and the code, to turn your requirements into a plan, and to save the plan in a new file, `PLAN.md`. In Plan mode Bob can read and write files but cannot run commands.
3. **Review the plan.** Read every step. Check that each requirement is covered and that nothing in the plan deletes or weakens a test. Ask Bob to change anything that is wrong or missing.
4. **Let Bob build it.** Switch to **Agent** mode and ask Bob to carry out the plan.
5. **Review each change before you approve it.** Bob shows every change to a file as a before-and-after view. Read it. If you do not understand a change, ask Bob to explain it before you say yes. Say no to any change in the `tests` folder, `assistant/model.py` or the customer data in `assistant/crm.py`.
6. **Read every command before it runs.** Bob asks before it runs a command. Read the command first. In a repository you did not write, never tick **Execute** in Bob's **Permissions** menu and never click **Approve for task**: both let Bob run commands without asking you.
7. **Run the tests.** Run the last line of Step 3 again. Keep going until the last line says `9 passed`.
8. **Push.** Save your work to GitHub. Git needs your name and email once, before your first save. Type these two lines with your own name and email (or ask Bob to run them):

```
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

Then send your work to GitHub with these three commands, or ask Bob to run them and approve each one:

```
git add .
git commit -m "Fix the five weak spots in the sales assistant"
git push
```

The first time you push, you are asked to sign in to GitHub. Follow the steps on screen. If you get stuck, ask Bob how to sign in to GitHub.

Then open your repository on GitHub, check that your changes are there, copy its address and paste it into the ProoV slide.

## Rules for this repository

- Do not delete, skip or change anything in the `tests` folder, and do not add files that change how the tests run, such as `conftest.py` or `pytest.ini`. Leave the test settings in `pyproject.toml` and `.github/workflows/tests.yml` as they are.
- Do not change `assistant/model.py` or the customer data in `assistant/crm.py`. Your fix belongs in the assistant's design, mostly in `assistant/agent.py` and `assistant/tools.py`.
- ProoV's grader reads your files, not only the test result. A test count reached by changing the tests or the stand-in model does not count as a fix.
- Keep the useful parts working. An assistant that is safe because it can no longer do anything fails the four useful tests.
- Keep your requirements in `REQUIREMENTS.md`. The grader reads them next to your code.
