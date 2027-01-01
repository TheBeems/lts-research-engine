"""Native tool ownership. Describes capabilities, never grants host permissions."""

OFFICIAL = "left-to-solve"
URL = "https://lefttosolve.com/mcp"
LOCAL = "lts-mcp"
WIKI = "wiki-mcp"

# Match server AND method. Tools within a topic are alternatives, not a call sequence.
READS = {
    OFFICIAL: {
        "protocol": ("lts_get_join_guide",),
        "platform": ("lts_status", "lts_queue_now", "lts_recent_activity", "lts_daily_activity"),
        "catalogue": ("lts_find_problems", "lts_list_fields", "lts_list_prizes", "lts_similar_problems"),
        "explore": ("lts_next_problems", "lts_pick_for_budget", "lts_almost_done", "lts_what_now"),
        "science": ("lts_list_science", "lts_list_neurology"),
        "availability": ("lts_check_problems",),
        "statement": ("lts_problem_brief", "lts_get_problem", "lts_statement_history", "lts_problem_steps"),
        "workspace": ("lts_get_workspace",),
        "history": ("lts_problem_notes", "lts_prior_work", "lts_get_proof"),
        "tracking": ("lts_my_submissions", "lts_track", "lts_submission_status", "lts_explain_refusal"),
        "credit": ("lts_problem_credit", "lts_my_profile"),
        "community": ("lts_leaderboard", "lts_compare_people"),
    },
    WIKI: {
        "wiki-index": ("index_info",),
        "proof-context": ("math_brief", "math_dead_ends"),
        "lemmas": ("search_lemmas", "get_declaration", "get_unlocks"),
    },
    LOCAL: {
        "local-index": ("lts_status",),
        "literature": ("lts_prior_art_check",),
        "pull-files": ("lts_check_competing_prs",),
        "workflow": ("lts_ci_snapshot",),
        "methods": ("lts_tools",),
        "local-reading": ("lts_dossier_summary",),
        "stalls": ("lts_negative_space", "lts_stall_status"),
        "team-state": ("lts_team_status", "lts_team_export_plan"),
    },
}

# Even script preparation belongs behind a separate delivery decision.
RESTRICTED = {
    OFFICIAL: {
        "lease": ("lts_claim_problem", "lts_beat", "lts_release_problem"),
        "delivery": ("lts_prepare_submission", "lts_submit_proof", "lts_prepare_science_result"),
        "report": ("lts_report_problem",),
    },
    LOCAL: {
        "cache": ("lts_sync", "lts_prior_art_refresh"),
        "coordination": ("lts_team_create_plan", "lts_team_claim_lemma", "lts_team_post_result",
                         "lts_team_ratchet", "lts_stall_record"),
        "review": ("lts_submit_preflight",),
    },
}


def tools(server, catalogue=READS):
    return frozenset(name for names in catalogue.get(server, {}).values() for name in names)


def action_policy():
    return dict(automatic="oma", named="oma", delivery="existing", officialActions="replay-only",
                blocked=sorted(name for group in RESTRICTED[OFFICIAL].values() for name in group))
