import unittest
from lts_research.subjects import BASE, NAMES, discover, guide


class Registry(unittest.TestCase):
    def test_discovery_drift_outage(self):
        pages = {BASE + "/": "".join(f'<a class="domain" href="/{k}">' for k in [*NAMES, "future"])}
        for k, label in NAMES.items():
            pages[guide(k)] = "YOUR FOCUS: " + label.upper() + " tools/oma.sh next --problem"
        first = discover(pages.__getitem__, disabled=["biology"])
        self.assertEqual(first["math"]["status"], "ready")
        self.assertEqual(first["biology"]["status"], "disabled")
        self.assertEqual(first["future"]["status"], "discovered")
        pages[guide("cs")] += " changed"
        second = discover(pages.__getitem__, first)
        self.assertEqual(discover(pages.__getitem__, second)["cs"]["status"], "validating")
        stale = discover(lambda url: self.fail_read(), second)
        self.assertEqual(stale["cs"]["status"], "blocked")
        self.assertEqual(stale["future"]["lastSeen"], second["future"]["lastSeen"])

    def fail_read(self):
        raise OSError()
