from lts_research.config import ConfigError, fingerprint
from tests.test_proof_map import MapCase, ROOT
from tests.test_proof_map_ratings import RATING


def fixture():
    candidates, originals = [], {}
    for i in range(14):
        target = f"grid{i}"
        original = dict(source=fingerprint(target), method=RATING["method"], work=RATING["evidence"],
                        nonce=fingerprint([target]))
        originals[target] = original
        candidates.append(dict(question=dict(ROOT, target=target), original=fingerprint(original),
                               actor="alice", source=original["source"], eligible=i != 0, sanitized=True,
                               reason="complete" if i else "missing"))
    return dict(seed="1"*64, candidates=candidates), originals


class Replay(MapCase):
    def test_blind_freeze_and_delayed_comparison(self):
        manifest, originals = fixture()
        self.save("sample", manifest)
        packets = self.get("questions")["packets"]
        self.assertEqual(len(packets), 12)
        first = packets[0]
        original = originals[first["question"]["target"]]
        disclosure = dict(case=first["case"], original=original, assessment=RATING)
        for packet in packets:
            self.assertEqual(set(packet), {"case", "digest", "question"})
            self.assertNotIn("alice", str(packet))
            with self.assertRaises(ConfigError):
                self.save("disclose", disclosure)
            prediction = dict(case=packet["case"], digest=packet["digest"], reviewer="bob",
                              method=RATING["method"], reason="boundary", test="join")
            self.save("predict", prediction)
        with self.assertRaises(ConfigError):
            self.save("predict", prediction)
        with self.assertRaises(ConfigError):
            self.save("disclose", disclosure | dict(original=original | dict(work="0"*64)))
        self.save("disclose", disclosure)
        result = self.get("comparison")
        self.assertEqual((result["agreements"], result["excluded"], result["pending"]), (1, 1, 11))
        self.assertFalse(result["applied"])

    def test_sanitization_and_deterministic_sampling(self):
        from lts_research.evaluation.proof_replay import sample
        manifest, _ = fixture()
        candidates = manifest["candidates"]
        self.assertEqual(sample(manifest)["cases"], sample(manifest | dict(candidates=candidates[::-1]))["cases"])
        alias = candidates[1] | dict(question=dict(ROOT, target="grid2.R1"))
        for bad in (candidates[:12], candidates+[candidates[1]], [alias]+candidates[2:],
                    candidates[:1]+[candidates[1] | dict(sanitized=False)]+candidates[2:]):
            with self.assertRaises(ConfigError):
                sample(manifest | dict(candidates=bad))
