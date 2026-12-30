from tests.test_proof_map import MapCase, ROOT, NODE


class Dependencies(MapCase):
    def test_accepted_bridge_still_explains_open_leaves_without_reviewer_identity(self):
        self.save("create", ROOT)
        self.save("node", NODE)
        self.save("node", NODE | dict(id="inner", claim="interior"))
        scope = self.get("graph")["bindings"]
        for op in ("AND", "OR"):
            self.save("route", dict(id="join", op=op, inputs={k: scope[k] for k in ("edge", "inner")},
                                    parent="root", output=scope["root"], author="alice", bridge="combine"))
            self.save("review", dict(graph=self.get("graph")["graph"], kind="route", id="join",
                                     evidence="a"*64, reviewer="eve", decision="accept", rationale="valid"))
            packet = self.get("brief")["packet"]
            route = packet["routes"]["join"]
            self.assertEqual(set(packet["gaps"]), {"edge", "inner"})
            self.assertEqual((route["operation"], route["review"], route["parent"]), (op, "accept", "root"))
            self.assertEqual(set(route["inputs"]), {"edge", "inner"})
            self.assertEqual(route["bridge"], "combine")
            self.assertNotIn("alice", str(packet))
            self.assertNotIn("eve", str(packet))
