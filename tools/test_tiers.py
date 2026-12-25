"""Offline unittest layers. Full release always includes every discovered test."""
import argparse
from collections import Counter
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Classify by purpose, not coverage score or runtime. Unclassified tests are
# operational core. Release runs unfiltered discovery in its original order.
ARCHIVAL_MODULES = {"test_scorecards"}
ARCHIVAL_CASES = {"test_onboarding_evaluation.Evaluation.test_recorded_decisions"}
EXTENDED_MODULES = {
    "test_comparison", "test_cost_study", "test_evaluation",
    "test_field_study", "test_policy_study", "test_learning",
}
# Expensive orchestration variants are release regressions. Keep a short,
# deliberate representative set for daily core work; lower-level tests of
# the same risks (and whole unclassified modules) stay in core.
EXTENDED_CLASSES = {
    "test_automatic.Delivery", "test_statements.StatementDelivery",
    "test_periodic.Periodic", "test_guided.Guided", "test_observer.Integration",
    "test_exploration.Directed", "test_desk_skills.SkillTests",
}
CORE_CASES = {
    # Successful individual official-receipt simulation plus independent
    # review, private-only, STOP, duplicate and uncertain-send boundaries.
    "test_automatic.Delivery.test_auto_through_verified_individual_receipt",
    "test_automatic.Delivery.test_exact_catalogue_fallback_never_claims_or_publishes",
    "test_automatic.Delivery.test_incomplete_review_never_claims",
    "test_automatic.Delivery.test_unsafe_fork_prevents_external_writes",
    "test_automatic.Delivery.test_stop_releases_without_publishing",
    "test_automatic.Delivery.test_lost_receipt_is_not_replayed",
    "test_automatic.Delivery.test_inventory_changed_before_pr",
    # Statement permission is a distinct route, not implied by proof authority.
    "test_statements.StatementDelivery.test_discovery_to_receipt",
    "test_statements.StatementDelivery.test_research_only_exact_target",
    "test_statements.StatementDelivery.test_previous_proof_scope_does_not_expand",
    "test_statements.StatementDelivery.test_wrong_lease_released",
    "test_statements.StatementDelivery.test_stop_releases_before_any_branch",
    "test_statements.StatementDelivery.test_changed_source_before_lease",
    # Shared budget, weekly floor and actual approval/usage gates.
    "test_periodic.Periodic.test_weekly_control_preserves_accounting_and_review",
    "test_periodic.Periodic.test_optional_cap_is_shared_including_cache",
    "test_periodic.Periodic.test_crossing_reserve_closes_after_one_turn",
    "test_periodic.Periodic.test_approval_is_specific_and_not_inferred",
    "test_periodic.Periodic.test_paid_or_unknown_limits_never_start",
    # Local installation, private authority, resumability and source guard.
    "test_guided.Guided.test_offline_trial_never_runs_the_assignment",
    "test_guided.Guided.test_private_merge_is_separate_from_pr_and_research_authority",
    "test_guided.Guided.test_managed_skill_and_native_roster_installation",
    "test_guided.Guided.test_managed_mcp_registration_is_local_reversible_and_guarded",
    "test_guided.Guided.test_side_by_side_and_conflict",
    "test_guided.Guided.test_assignment_resume_no_duplicate_or_substitution",
    "test_guided.Guided.test_refuse_stale_unmetered_unauthorized_and_over_budget",
    # Private exploration remains unverified until exact source and review.
    "test_exploration.Directed.test_draft_kept_when_github_unavailable",
    "test_exploration.Directed.test_verified_route_still_gets_fresh_reviewer",
    "test_exploration.Directed.test_unverified_record_preserves_problem_without_credentials",
    "test_exploration.Directed.test_allow_only_exact_public_question_reads",
    "test_exploration.Directed.test_plan_only_uses_offered_roles_targets_and_skills",
    # Optional learning cannot expand permissions or hide unknown usage.
    "test_learning.Learning.test_known_cost_floor_with_incomplete_counters",
    "test_learning.Learning.test_revocation",
    "test_learning.Learning.test_linked_archive_and_cutoff",
    "test_desk_skills.SkillTests.test_catalogue_is_offline_and_does_not_grant_permissions",
}
EXTENDED_CASES = {
    "test_bench.Reference.test_rebuild_twice_and_detect_corrupt_inputs",
    "test_bench.Reference.test_boundaries",
    "test_onboarding_evaluation.Evaluation.test_failures_are_never_averaged_away",
    "test_review_context.Matched.test_quality_and_cost",
}


def iter_cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from iter_cases(item)
        else:
            yield item


def tier(test_id):
    module = test_id.rsplit(".", 2)[0]
    if module in ARCHIVAL_MODULES or test_id in ARCHIVAL_CASES:
        return "archival"
    if test_id in CORE_CASES:
        return "core"
    if module in EXTENDED_MODULES or test_id.rsplit(".", 1)[0] in EXTENDED_CLASSES or test_id in EXTENDED_CASES:
        return "extended"
    return "core"


def discover():
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT/"tests"))
    tests = list(iter_cases(suite))
    ids = [test.id() for test in tests]
    modules = {test_id.rsplit(".", 2)[0] for test_id in ids}
    classes = {test_id.rsplit(".", 1)[0] for test_id in ids}
    if loader.errors or not ids or len(ids) != len(set(ids)):
        raise RuntimeError("Test discovery incomplete or duplicate IDs: " + str(loader.errors))
    # A moved/deleted classified module or method must be deliberately reviewed.
    if (ARCHIVAL_MODULES & EXTENDED_MODULES or ARCHIVAL_CASES & EXTENDED_CASES
            or (ARCHIVAL_MODULES | EXTENDED_MODULES) - modules
            or EXTENDED_CLASSES - classes
            or any(cls.rsplit(".", 1)[0] in ARCHIVAL_MODULES | EXTENDED_MODULES for cls in EXTENDED_CLASSES)
            or CORE_CASES & (ARCHIVAL_CASES | EXTENDED_CASES)
            or (ARCHIVAL_CASES | EXTENDED_CASES | CORE_CASES) - set(ids)
            or any(case.rsplit(".", 2)[0] in ARCHIVAL_MODULES | EXTENDED_MODULES
                   or case.rsplit(".", 1)[0] in EXTENDED_CLASSES
                   for case in ARCHIVAL_CASES | EXTENDED_CASES)
            or any(case.rsplit(".", 2)[0] not in EXTENDED_MODULES
                   and case.rsplit(".", 1)[0] not in EXTENDED_CLASSES for case in CORE_CASES)):
        raise RuntimeError("Ambiguous or stale test tier classification.")
    return suite, tests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layer", choices=("core", "extended", "archival", "full"))
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    suite, tests = discover()
    counts = Counter(tier(test.id()) for test in tests)
    print("Discovered layers: " + ", ".join(f"{name}={counts[name]}"
                                           for name in ("core", "extended", "archival")),
          flush=True)
    if args.layer != "full":
        suite = unittest.TestSuite(test for test in tests if tier(test.id()) == args.layer)
    if not suite.countTestCases():
        raise RuntimeError("Selected test layer is empty.")
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
