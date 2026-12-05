import unittest

from cos.send_gate import Draft, GateError, SendGate


def draft(body="Hi Anna, Thursday 10:00 works. Best, D."):
    return Draft("email", "me@example.com", "anna@example.com", "Thursday", body)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class SendGateTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.gate = SendGate(ttl_seconds=300, clock=self.clock)

    def test_exact_message_with_explicit_yes_is_sent(self):
        token, transcript = self.gate.read_back(draft())
        self.assertIn("To: anna@example.com", transcript)
        self.assertTrue(self.gate.approve(token, "Yes, send it."))
        self.gate.authorize_send(token, draft())  # no exception

    def test_vague_answers_approve_nothing(self):
        token, _ = self.gate.read_back(draft())
        for answer in ["sounds good", "fine", "ok", "yes", "looks great, thanks", ""]:
            self.assertFalse(self.gate.approve(token, answer), answer)
        with self.assertRaisesRegex(GateError, "no explicit approval"):
            self.gate.authorize_send(token, draft())

    def test_edit_after_read_back_is_refused(self):
        token, _ = self.gate.read_back(draft())
        self.gate.approve(token, "send it")
        with self.assertRaisesRegex(GateError, "changed after read-back"):
            self.gate.authorize_send(token, draft(body="Hi Anna, Friday instead."))

    def test_one_yes_covers_one_message(self):
        token, _ = self.gate.read_back(draft())
        self.gate.approve(token, "yes send it")
        self.gate.authorize_send(token, draft())
        with self.assertRaisesRegex(GateError, "already used"):
            self.gate.authorize_send(token, draft())

    def test_expired_read_back_is_refused(self):
        token, _ = self.gate.read_back(draft())
        self.gate.approve(token, "send it")
        self.clock.t += 301
        with self.assertRaisesRegex(GateError, "expired"):
            self.gate.authorize_send(token, draft())

    def test_unknown_token_is_refused(self):
        with self.assertRaisesRegex(GateError, "unknown token"):
            self.gate.authorize_send("nope", draft())


if __name__ == "__main__":
    unittest.main()
