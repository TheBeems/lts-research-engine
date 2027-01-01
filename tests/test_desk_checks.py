"""Offline checks against synthetic desk history and GitHub-shaped objects."""
from collections import Counter
import re
from unittest import TestCase
from unittest.mock import Mock, patch

from lts_research.research import chat
from lts_research.lts import desk, overlap
from lts_research.evaluation import desk_observer as observer
from lts_research.cli import parser
from lts_research.config import ConfigError
from lts_research.ledger import canonical, digest
from tests.test_chat import ACCESS, SKIP, TRY


class DeskChecks(TestCase):
    def test_adaptive_requires_exact_evidence_and_recovers(self):
        routes = tuple(desk.DEFAULT_WEIGHTS)
        skip = dict(SKIP, route="formalize", observation=dict(cause="duplicate", overlap=dict(kind="exact")))
        legacy = dict(skip, observation=dict(cause="duplicate"))
        def advice(rows):
            return desk.recommend(dict(items=rows), routes, adaptive=True)
        for n, expected in ((4, 40), (5, 20), (8, 20), (9, 10)):
            self.assertEqual(advice([skip]*n+[legacy]*(10-n))["weights"]["formalize"], expected)
        self.assertEqual(advice([skip]*4)["weights"]["formalize"], 40)
        self.assertEqual(desk.recommend(dict(items=[skip]), routes, adaptive=True, steps_paused=True)["route"], "open")
        early, _ = desk.adaptive_goals([skip]*5, [dict(route="open", afterItems=0)])
        late, _ = desk.adaptive_goals([skip]*5, [dict(route="open", afterItems=5)])
        self.assertEqual(early["formalize"] - late["formalize"], 30)
        self.assertEqual(advice([skip]*10+[legacy]*10)["weights"]["formalize"], 40)
        with self.assertRaises(ConfigError):
            desk.recommend({}, ["open"], adaptive=True)
        rows = []
        for _ in range(120):
            route = advice(rows)["route"]
            rows.append(skip if route == "formalize" else dict(TRY, route=route))
        self.assertEqual(Counter(r["route"] for r in rows[-100:]), dict(step=45, open=45, formalize=10))

    def test_metrics_exclude_unknown_cost_and_duplicate_acceptance(self):
        """LTS risk: counting a merge or partial team costs inflates acceptance rates."""
        item = dict(TRY, stage="submitted", receipt="same", tokens=100,
                    observation=dict(firstTestSeconds=3, roles=dict(lead=dict(tokens=100, netTokens=80)),
                                     reuse=dict(source="a"*40, effect="changed-test")))
        pairs = [(item, dict(verdict="accepted"))]*2
        result = observer.research_metrics(pairs)
        self.assertEqual((result["acceptedReceipts"], result["acceptedPerMillion"]), (1, 6250))
        self.assertEqual(result["changedByVault"], 1)
        from lts_research.lts.mcp_outcomes import manual
        url = "https://github.com/Example/team/pull/14 "
        first = dict(item, receipt=url+"b"*40)
        accepted = manual(first, {}, "accepted", "b"*40)
        merged = manual(first, accepted, "merged", "PR merged")
        corrected = dict(item, receipt=url+"c"*40)
        replay = dict(first, receipt="Status "+first["receipt"],
                      observation=dict(first["observation"], reviewedSha256="f"*64))
        report = observer.research_metrics([(first, merged), (replay, accepted), (corrected, {"merge":"merged"})])
        self.assertEqual(report["acceptedReceipts"], 1)
        self.assertEqual(len(observer.submissions([(first, merged), (corrected, {})])), 2)
        self.assertEqual(merged["verdict"], "accepted")
        self.assertEqual(merged["merge"], "merged")
        result = observer.research_metrics(pairs+[(dict(item, receipt="other", observation={}), dict(verdict="merged"))])
        self.assertIsNone(result["acceptedPerMillion"])
        self.assertEqual((result["acceptedReceipts"], result["missingTeamUsage"], result["unknownReuse"]), (1, 1, 1))

    def test_intake_seconds_are_parts_of_elapsed_time(self):
        obs = dict(roles={}, screenSeconds=3, incidentSeconds=7, cause="duplicate",
                   overlap=dict(kind="exact", path="proofs/"+SKIP["target"]+".lean", pr=2, head="a"*40))
        item = dict(SKIP, seconds=10, observation=obs)
        chat.validate(item)
        stats = observer.stats([(item, {})])
        self.assertEqual((stats["seconds"], stats["meanScreenSeconds"], stats["incidentSeconds"]), (10,3,7))
        self.assertEqual((stats["exactSkipElapsedSeconds"], stats["exactSkipScreenSeconds"]), (10, 3))
        self.assertIsNone(observer.stats([(SKIP, {})])["exactSkipScreenSeconds"])
        self.assertIsNone(observer.stats([(SKIP, {})])["incidentSeconds"])
        for value in (True, -1, 8):
            with self.assertRaises(ConfigError):
                chat.validate(dict(item, observation=dict(obs, incidentSeconds=value)))

    def test_live_refresh_rechecks_only_returned_target_and_ancestors(self):
        target = "Example.R2.H1"
        client = Mock()
        def answer(rev, head, present=False):
            query = overlap.screen({}, "step", target, rev)["query"]
            keys = re.findall(r"(p[0-9a-f]+):object", query)
            repo = dict.fromkeys(keys)
            repo.update(nameWithOwner=overlap.UPSTREAM, ref=dict(target=dict(oid=head)))
            if present:
                repo[keys[-1]] = dict(__typename="Blob", oid="e"*40)
            return dict(data=dict(repository=repo))
        a, b, c, d = (x*40 for x in "abcd")
        for hit in (False, True):
            client.metadata.side_effect = [answer(a, b), answer(b, b, hit)]
            result = overlap.live_screen({}, "step", target, a, client)
            self.assertEqual(result["status"], "duplicate" if hit else "clear")
            self.assertEqual((result["reads"], result["revision"]), (2, b))
            self.assertIn(b+":proofs/Example.lean", client.metadata.call_args.args[-1])
        client.metadata.side_effect = [answer(a, b), answer(b, c), answer(c, d)]
        pending = overlap.live_screen({}, "step", target, a, client)
        self.assertEqual((pending["status"], pending["refresh"]["revision"]), ("unknown", d))
        client.metadata.side_effect = [dict(answer(a, b), errors=[{}])]
        self.assertEqual(overlap.live_screen({}, "step", target, a, client)["status"], "unknown")

    def test_new_work_fields_still_reject_sensitive_content(self):
        for label in ("RSA ", ""):
            work = dict(strategist="-----BEGIN " + label + "PRIVATE KEY-----")
            with self.assertRaises(ConfigError):
                chat.validate(dict(TRY, report=dict(TRY["report"], work=work)))

    def test_proof_focus_only_for_clear_open_root(self):
        rev = "a"*40
        for route, target in (("open", "T"), ("step", "T"), ("formalize", "T"), ("open", "T.R1.H2")):
            def read(raw=None):
                return overlap.screen({}, route, target, rev, raw)
            self.assertNotIn("proofFocus", read())
            self.assertNotIn("proofFocus", read(b"{}"))
            keys = re.findall(r"(p[0-9a-f]+):object", read()["query"])
            repo = dict.fromkeys(keys)
            repo.update(nameWithOwner=overlap.UPSTREAM, ref=dict(target=dict(oid=rev)))
            reply = dict(data=dict(repository=repo))
            result = read(canonical(reply))
            self.assertEqual(result["status"], "clear")
            self.assertEqual("proofFocus" in result, route == "open" and target == "T")
            repo[keys[0]] = dict(__typename="Blob", oid="c"*40)
            self.assertNotIn("proofFocus", read(canonical(reply)))

    def test_deep_ancestor_null_and_partial_results(self):
        target = "Example" + ".R12.H3"*17
        rev = "a"*40

        def screen(reply=None, node=target):
            return overlap.screen({}, "step", node, rev, reply)

        plan = screen()
        keys = re.findall(r"(p[0-9a-f]+):object", plan["query"])
        self.assertEqual(len(set(keys)), 18)
        self.assertEqual(plan["paths"][-1], "proofs/Example.lean")
        repo = dict.fromkeys(keys)
        repo.update(nameWithOwner=overlap.UPSTREAM, ref=dict(target=dict(oid=rev)))
        response = dict(data=dict(repository=repo))
        self.assertEqual(screen(canonical(response))["status"], "clear")
        repo[keys[2]] = dict(__typename="Blob", oid="c"*40)
        result = screen(canonical(response))
        self.assertEqual(result["status"], "duplicate")
        self.assertEqual(result["hits"], [plan["paths"][2]])
        self.assertEqual(screen(canonical(response), "Other")["status"], "unknown")
        self.assertEqual(screen(canonical(dict(response, errors=[{}])))["status"], "unknown")
        repo["ref"]["target"]["oid"] = "b"*40
        self.assertEqual(screen(canonical(response))["status"], "unknown")
        repo["ref"]["target"]["oid"] = rev
        del repo[keys[-1]]
        self.assertEqual(screen(canonical(response))["status"], "unknown")
        self.assertEqual(screen(b"{")["status"], "unknown")
        with self.assertRaises(ConfigError):
            screen(node="../wrong")

    def test_prior_hints_do_not_clear_another_route(self):
        data = dict(items=[TRY, dict(SKIP, target="b", observation=dict(cause="duplicate"))])
        self.assertEqual(overlap.screen(data, "step", "b", "d"*40)["prior"], [1, 2])
        statement = overlap.screen(data, "formalize", "b", "d"*40)
        self.assertEqual(statement["paths"], ["statements/b.lean"])
        self.assertFalse(statement["prior"])

    def test_mix_counts_empties_and_never_expands_permission(self):
        cli = parser()

        def mix(turns, *options):
            allowed = cli.parse_args(["chat", "route", "20000101-test", *options]).allow
            data = dict(empty=[])
            for n in range(turns):
                suggestion = desk.recommend(data, allowed)
                self.assertEqual(suggestion["requests"], n)
                data["empty"].append(dict(route=suggestion["route"]))
            return Counter(i["route"] for i in data["empty"])

        self.assertEqual(mix(10), {"step": 3, "open": 3, "formalize": 4})
        self.assertEqual(mix(7, "--allow", "step", "formalize"), {"step": 3, "formalize": 4})
        self.assertEqual(mix(33, "--allow", *chat.DESK),
                         {"open": 9, "step": 9, "formalize": 12, "next": 1, "warmup": 1, "level-warmup": 1})
        data = dict(items=[dict(SKIP, route="open", observation=dict(cause="duplicate"))]*2)
        self.assertTrue(desk.recommend(data, ["open", "step"])["diverted"])
        self.assertEqual(desk.recommend(data, ["open"])["route"], "open")

    def test_fresh_approval_and_extra_roles(self):
        work = dict(review="Fresh approval", candidate="example\n", search_engineer="bounded",
                    strategist="alternative", ci_reader="diagnostics")
        roles = dict(lead=dict(effect="stop"), proof_reviewer=dict(effect="caught"),
                     search_engineer=dict(effect="witness"), strategist=dict(effect="pivot"),
                     ci_reader=dict(effect="diagnostics"))
        obs = dict(roles=roles)
        item = dict(TRY, report=dict(TRY["report"], work=work), observation=obs)
        chat.validate(item)
        self.assertEqual(len(observer.breakdown([(item, {})], [])["roles"]), 5)
        for turn in roles.values():
            turn["runtime"] = dict(status="matched")
        with patch.object(observer, "context"), patch.object(observer.observer_store, "record", return_value=None):
            self.assertFalse(observer.record(None, ACCESS, "key", 1, item)["usable"])
            obs["reviewedSha256"] = digest(work["candidate"].encode())
            self.assertTrue(observer.record(None, ACCESS, "key", 1, item)["usable"])
            roles["ci_reader"]["runtime"]["status"] = "unverified"
            self.assertFalse(observer.record(None, ACCESS, "key", 1, item)["usable"])
        for turn in roles.values():
            del turn["runtime"]
        chat.validate(item)
        self.assertEqual(observer.stats([(item, {})])["correctedReviews"], 1)
        work["candidate"] = "example"
        with self.assertRaises(ConfigError):
            chat.validate(item)
