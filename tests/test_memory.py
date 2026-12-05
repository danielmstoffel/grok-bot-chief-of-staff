import json
import tempfile
import unittest
from pathlib import Path

from cos.memory import Conflict, MemoryStore


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.dir.name))

    def tearDown(self):
        self.dir.cleanup()

    def test_write_then_read(self):
        _, base = self.store.read("projects.md")
        self.store.write("projects.md", "Client A: proposal sent\n", base, "owner-direct", by="grok-lead")
        text, _ = self.store.read("projects.md")
        self.assertEqual(text, "Client A: proposal sent\n")

    def test_stale_copy_cannot_overwrite_a_newer_save(self):
        # Two agents read the same version.
        _, base_grok = self.store.read("projects.md")
        _, base_codex = self.store.read("projects.md")
        self.store.write("projects.md", "from codex\n", base_codex, "agent-inferred", by="codex")
        # Grok's base is now stale: refused, not silently overwritten.
        with self.assertRaises(Conflict):
            self.store.write("projects.md", "from grok\n", base_grok, "bot-proposal", by="grok-lead")
        self.assertEqual(self.store.read("projects.md")[0], "from codex\n")

    def test_provenance_is_required(self):
        _, base = self.store.read("projects.md")
        with self.assertRaises(ValueError):
            self.store.write("projects.md", "x", base, "trust-me", by="grok-lead")

    def test_rollback_restores_previous_version(self):
        _, base = self.store.read("projects.md")
        self.store.write("projects.md", "v1\n", base, "owner-direct", by="claude")
        _, base = self.store.read("projects.md")
        receipt = self.store.write("projects.md", "v2\n", base, "agent-inferred", by="claude")
        self.store.rollback(receipt, by="claude")
        self.assertEqual(self.store.read("projects.md")[0], "v1\n")

    def test_rollback_refuses_after_someone_else_wrote(self):
        _, base = self.store.read("projects.md")
        receipt = self.store.write("projects.md", "v1\n", base, "owner-direct", by="claude")
        _, base = self.store.read("projects.md")
        self.store.write("projects.md", "v2\n", base, "bot-proposal", by="grok-lead")
        with self.assertRaises(Conflict):
            self.store.rollback(receipt, by="claude")

    def test_ledger_records_who_and_why(self):
        _, base = self.store.read("projects.md")
        self.store.write("projects.md", "v1\n", base, "owner-direct", by="grok-lead")
        line = json.loads(self.store.ledger.read_text().splitlines()[0])
        self.assertEqual((line["by"], line["provenance"]), ("grok-lead", "owner-direct"))

    def test_path_escape_is_refused(self):
        for bad in ["../x.md", ".ledger.jsonl", "notes.txt"]:
            with self.assertRaises(ValueError):
                self.store.read(bad)


if __name__ == "__main__":
    unittest.main()
