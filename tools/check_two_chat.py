"""Repeat software scenarios with new temporary projects. No models or real provider calls."""
from pathlib import Path
import subprocess
import sys
import time

GUIDED = "tests.test_guided.Guided."
CONTROLLER = "tests.test_controller.Controller."
SCENARIOS = [
    GUIDED+"test_new_chat_and_vault_choice",
    CONTROLLER+"test_two_chat_workflow_rehearsal_to_individual_receipt",
    GUIDED+"test_offline_trial_never_runs_the_assignment",
    GUIDED+"test_conversation_confirmation",
    GUIDED+"test_ready_probe_distinguishes_catalogue_and_balance_from_runtime",
    CONTROLLER+"test_incomplete_capture_closes_before_turn",
    GUIDED+"test_assignment_resume_no_duplicate_or_substitution",
    GUIDED+"test_discovery_reject_then_select_measure_close",
    CONTROLLER+"test_missing_counters_stop_and_block_restart",
]


def main():
    for index in range(3):
        start = time.monotonic()
        subprocess.run([sys.executable, "-B", "-m", "unittest", *SCENARIOS],
                       cwd=Path(__file__).resolve().parents[1], check=True)
        print(f"Offline software pass {index+1}, {len(SCENARIOS)} cases, {time.monotonic()-start:.2f} seconds")
    print("Agent decisions, live tokens, official verdicts and research yield remain unmeasured.")


if __name__ == "__main__":
    main()
