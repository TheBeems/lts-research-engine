from hashlib import sha256
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from lts_research.skills import lean_patterns
from lts_research.cli import parser


class LeanPatterns(TestCase):
    def test_read_only_examples(self):
        args = parser().parse_args(["lean-patterns", "WitnessPreservation"])
        self.assertEqual(args.name, "WitnessPreservation")
        with patch("subprocess.Popen", side_effect=AssertionError):
            for name in lean_patterns.read()["patterns"]:
                result = lean_patterns.read(name)
                path = Path(__file__).resolve().parents[1] / "docs/certificates" / (name + ".lean")
                self.assertEqual(result["sha256"], sha256(path.read_bytes()).hexdigest())
                self.assertFalse(result["verified"] or result["executed"] or result["importApproved"])
                for symbol in result["symbols"].split(", "):
                    self.assertIn("theorem " + symbol, result["source"])
                self.assertNotRegex(result["source"], r"\b(?:sorry|admit|axiom|unsafe)\b")
            with self.assertRaises(KeyError):
                lean_patterns.read("../outside")
