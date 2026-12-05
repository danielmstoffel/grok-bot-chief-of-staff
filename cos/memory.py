"""Shared memory for several agents, with provenance, compare-and-swap and rollback.

Several agents (here: Grok Bot, Claude Code and Codex) read and write the same
memory files. Two rules keep them from overwriting each other or polluting it:

* Every write carries a provenance tag, so a later reader can tell the owner's
  own words from an agent's inference or another bot's proposal.
* A write states the hash of the file it was based on. If the file changed
  since that read, the write is refused (compare-and-swap). Record the hash
  when you read, not when you write: a base taken at write time would let a
  stale copy overwrite someone else's save with every check green.

Every applied write leaves a receipt that can roll it back.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

PROVENANCE = {"owner-direct", "agent-inferred", "bot-proposal", "checkpoint"}
_ABSENT = "absent"


class Conflict(Exception):
    """The file changed since it was read. Re-read and merge."""


def _hash(data: Optional[bytes]) -> str:
    return _ABSENT if data is None else hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Receipt:
    name: str
    before: Optional[bytes]
    after_hash: str
    provenance: str


class MemoryStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.ledger = self.root / ".ledger.jsonl"

    def _path(self, name: str) -> Path:
        if "/" in name or name.startswith(".") or not name.endswith(".md"):
            raise ValueError(f"bad memory name: {name!r}")
        return self.root / name

    def _bytes(self, name: str) -> Optional[bytes]:
        p = self._path(name)
        return p.read_bytes() if p.exists() else None

    def read(self, name: str) -> tuple[str, str]:
        """Return (text, base_hash). Keep the hash; you need it to write."""
        data = self._bytes(name)
        return ("" if data is None else data.decode("utf-8"), _hash(data))

    def write(self, name: str, text: str, base_hash: str, provenance: str, by: str) -> Receipt:
        if provenance not in PROVENANCE:
            raise ValueError(f"unknown provenance {provenance!r}; one of {sorted(PROVENANCE)}")
        before = self._bytes(name)
        if _hash(before) != base_hash:
            raise Conflict(f"{name} changed since it was read; re-read and merge")
        data = text.encode("utf-8")
        self._atomic_write(self._path(name), data)
        receipt = Receipt(name, before, _hash(data), provenance)
        self._log("write", name, provenance, by)
        return receipt

    def rollback(self, receipt: Receipt, by: str) -> None:
        """Undo one write, but only if nobody has written the file since."""
        if _hash(self._bytes(receipt.name)) != receipt.after_hash:
            raise Conflict(f"{receipt.name} changed after this write; roll back by hand")
        path = self._path(receipt.name)
        if receipt.before is None:
            path.unlink()
        else:
            self._atomic_write(path, receipt.before)
        self._log("rollback", receipt.name, receipt.provenance, by)

    @staticmethod
    def _atomic_write(path: Path, data: bytes) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)

    def _log(self, action: str, name: str, provenance: str, by: str) -> None:
        line = {"ts": time.time(), "action": action, "name": name, "provenance": provenance, "by": by}
        with self.ledger.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
