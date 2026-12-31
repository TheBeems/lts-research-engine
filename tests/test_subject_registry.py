import unittest
from lts_research.skills.subjects import BASE, NAMES, contract, discover, guide


class Registry(unittest.TestCase):
    def test_discovery_drift_outage(self):
        pages = {BASE + "/": "".join(f'<a class="domain" href="/{k}">' for k in [*NAMES, "future"])}
        for k, label in NAMES.items():
            pages[guide(k)] = "YOUR FOCUS: " + label.upper() + " tools/oma.sh next --problem"
            pages.setdefault(contract(k), "contract")
        first = discover(pages.__getitem__, disabled=["biology"])
        self.assertEqual(first["math"]["status"], "ready")
        self.assertEqual(first["biology"]["status"], "disabled")
        self.assertEqual(first["future"]["status"], "discovered")
        pages[guide("cs")] += " changed"
        second = discover(pages.__getitem__, first)
        self.assertEqual(discover(pages.__getitem__, second)["cs"]["status"], "validating")
        self.assertEqual(second["biology"]["status"], "disabled")
        pages[contract("physics")] += " changed"
        self.assertEqual(discover(pages.__getitem__, second)["physics"]["status"], "validating")
        stale = discover(lambda url: self.fail_read(), second)
        self.assertEqual(stale["cs"]["status"], "blocked")
        self.assertEqual(stale["future"]["lastSeen"], second["future"]["lastSeen"])

    def fail_read(self):
        raise OSError()

    def test_refresh_honors_project_policy(self):
        from unittest.mock import patch
        from lts_research.cli import parser
        from lts_research.skills.subjects import execute
        args = parser().parse_args(["--config-dir", "offline", "subjects", "registry", "--refresh"])
        with patch("lts_research.store.Store") as store, patch("lts_research.skills.subjects.fetch") as fetch:
            store.return_value.__enter__.return_value.bind.return_value = {"permissions": {"network": False}}
            with self.assertRaises(ValueError):
                execute(args)
            fetch.assert_not_called()
