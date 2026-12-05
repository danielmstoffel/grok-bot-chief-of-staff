# grok-bot-chief-of-staff

Patterns, prompts and small tested guard rails for running **Grok Bot** as a multi-agent chief of staff, with Claude Code and Codex as coding workers.

I'm an anaesthesiologist and run a small company. A Lead bot handles my admin day: it routes work to six specialist bots (company, work admin, private life, AI tooling watch, infrastructure upkeep and web pages), runs routines across Gmail, Calendar, Drive, X and GitHub, and hands longer jobs to Claude Code or Codex on an always-on Mac mini. This repo holds the parts of that setup that are worth reusing. It contains no personal data.

## Why guard rails need to be code

Grok Bot has no hooks. A rule like "draft, never send" lives only in the prompt, and a capable model fails believably, not loudly: it sends a well-written message you never approved. So the risky steps get a small deterministic checker the agent has to call, and the prompt tells it to call it.

## The patterns

| Pattern                                                | What it stops                                                                                                                                                                                                                                | Code                                   |
| ------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| **Read-back send gate**                                | Sending something the owner never heard in full. The agent reads the exact message back, the owner says "yes, send it", and only that byte-identical message goes out, once. "Sounds good" approves nothing. Any edit means a new read-back. | [`cos/send_gate.py`](cos/send_gate.py) |
| **Shared memory with provenance and compare-and-swap** | Two agents overwriting each other's saves, and an agent's guess passing as the owner's words. Every write names its source and the hash it was based on; a stale base is refused; every write can be rolled back.                            | [`cos/memory.py`](cos/memory.py)       |
| **Data-class routing**                                 | Sensitive work drifting to a lane that should never see it. Each lane lists the classes it accepts; unclassified means refused.                                                                                                              | [`cos/router.py`](cos/router.py)       |
| **Lead + specialists**                                 | One bot doing everything with every permission. The Lead routes and talks to the owner; specialists hold narrow scopes.                                                                                                                      | [`prompts/`](prompts/)                 |

## Lessons from running it

- **Rehearse a workflow with the real agent, then once in the real setting.** A voice-walk workflow passed 64 tests and still failed on the first real walk: the Mac showed an "allow" prompt with nobody there to click it.
- **Check what the host sees, not what the bot reports.** In a meeting test the bot said a rename had worked, then joined under the old name.
- **A yes in conversation is not a send approval.** Agreeing with a draft and approving a send are different acts; the gate makes the agent ask for the second one.
- **Record the base hash when you read.** Taking it at write time lets a stale copy overwrite a newer save while every check passes. The memory tests cover exactly that case.

## Run the tests

```bash
python3 -m unittest discover -s tests -t . -v
```

Python 3.10+, standard library only.

## Use it with Grok Bot

Copy a prompt from [`prompts/`](prompts/) into an agent, adjust the lanes, and give the bot's machine a copy of `cos/` so it can call the gate before any send:

```python
from cos.send_gate import Draft, SendGate

gate = SendGate()
draft = Draft("email", "me@example.com", "anna@example.com", "Thursday", "Hi Anna, ...")
token, transcript = gate.read_back(draft)   # read `transcript` aloud, in full
gate.approve(token, owner_reply)            # True only for "yes, send it" and close variants
gate.authorize_send(token, draft)           # raises GateError unless allowed; then send
```

## License

MIT
