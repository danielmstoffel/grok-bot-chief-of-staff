import unittest

from cos.router import Handoff, RouteRefused, Router


class RouterTest(unittest.TestCase):
    def setUp(self):
        self.r = Router()
        self.r.add("research", "public")
        self.r.add("coding-agent", "public", "internal")
        self.r.add("company-bot", "public", "internal", "client")

    def test_allowed_class_routes(self):
        self.assertEqual(self.r.route(Handoff("summarise repo", "internal", "coding-agent")).name, "coding-agent")

    def test_class_not_on_lane_is_refused(self):
        with self.assertRaisesRegex(RouteRefused, "does not take client"):
            self.r.route(Handoff("draft proposal", "client", "research"))

    def test_unclassified_is_refused(self):
        for cls in ["", "unknown", "probably-fine"]:
            with self.assertRaisesRegex(RouteRefused, "unclassified"):
                self.r.route(Handoff("x", cls, "company-bot"))

    def test_sensitive_goes_nowhere_unless_declared(self):
        for lane in self.r.lanes:
            with self.assertRaises(RouteRefused):
                self.r.route(Handoff("x", "sensitive", lane))

    def test_unknown_lane_is_refused(self):
        with self.assertRaisesRegex(RouteRefused, "no lane"):
            self.r.route(Handoff("x", "public", "nowhere"))


if __name__ == "__main__":
    unittest.main()
