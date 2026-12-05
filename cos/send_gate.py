"""Read-back send gate.

A message may go out only when all of this holds:

1. The agent read the exact message back to the owner (recipient, channel,
   account, subject, full body) and got a token for that read-back.
2. The owner then said plainly that it should be sent ("yes, send it").
   "Sounds good", "fine" or "ok" approve nothing.
3. The message about to be sent is byte for byte the one that was read back.
4. The token is fresh and has not been used. One yes covers one message.

Any edit after the read-back changes the fingerprint, so the agent has to
read the new version back and ask again.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import time
from dataclasses import asdict, dataclass
from typing import Callable, Dict

# Explicit send phrases only. Anything else is not an approval.
_APPROVAL = re.compile(
    r"^\s*(yes[,.!]?\s*)*(please\s+)?send\s+(it|this|that)(\s+now)?\s*[.!]?\s*$",
    re.IGNORECASE,
)


class GateError(Exception):
    """Raised when a send is not authorised. The reason is in the message."""


@dataclass(frozen=True)
class Draft:
    channel: str  # e.g. "email", "chat"
    account: str  # the account the message is sent from
    recipient: str
    subject: str
    body: str

    def fingerprint(self) -> str:
        canonical = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def transcript(self) -> str:
        """The text the agent reads aloud, in full. Nothing is summarised."""
        return (
            f"Channel: {self.channel}\n"
            f"From: {self.account}\n"
            f"To: {self.recipient}\n"
            f"Subject: {self.subject}\n"
            f"---\n{self.body}"
        )


@dataclass
class _Pending:
    fingerprint: str
    expires_at: float
    approved: bool = False
    used: bool = False


class SendGate:
    def __init__(self, ttl_seconds: float = 300, clock: Callable[[], float] = time.time):
        self._ttl = ttl_seconds
        self._clock = clock
        self._pending: Dict[str, _Pending] = {}

    def read_back(self, draft: Draft) -> tuple[str, str]:
        """Register a read-back. Returns (token, transcript to read aloud)."""
        token = secrets.token_hex(8)
        self._pending[token] = _Pending(draft.fingerprint(), self._clock() + self._ttl)
        return token, draft.transcript()

    def approve(self, token: str, utterance: str) -> bool:
        """Record the owner's answer. Returns True only for an explicit send phrase."""
        pending = self._get(token)
        if not _APPROVAL.match(utterance or ""):
            return False
        pending.approved = True
        return True

    def authorize_send(self, token: str, draft: Draft) -> None:
        """Call immediately before sending. Raises GateError unless the send is allowed.

        Consumes the token on success, so a retry or a second message needs a new
        read-back and a new yes.
        """
        pending = self._get(token)
        if pending.used:
            raise GateError("token already used: one yes covers one message")
        if not pending.approved:
            raise GateError("no explicit approval for this read-back")
        if draft.fingerprint() != pending.fingerprint:
            raise GateError("message changed after read-back: read it back again")
        pending.used = True

    def _get(self, token: str) -> _Pending:
        pending = self._pending.get(token)
        if pending is None:
            raise GateError("unknown token: nothing was read back")
        if self._clock() > pending.expires_at:
            raise GateError("read-back expired: read it back again")
        return pending
