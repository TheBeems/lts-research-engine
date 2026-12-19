# Fresh-agent onboarding evaluation

## Sprint 11 regression checks

The current flow is install with a private Vault choice, first chat with a disposable trial, explicit settings confirmation, then a later start request. Run the clean-wheel check to exercise this sequence through installed entry points. Run `python -B tools/check_two_chat.py` for three passes over nine isolated software scenarios, with a new interpreter for each pass and a new project for each case. Tests in test_guided, test_controller, test_campaign and test_comparison cover assignment retention, missing authority, quota, review, recovery and scientific yield. Simulated repetitions are software tests. They do not measure an independent agent's judgment or establish live throughput.

The Windows development run passed 27 of 27 software cases in three passes of 7.53, 7.76 and 7.18 seconds. The simulated positive path exercises trial, confirmation, the exact assigned target, controller, independent review, individual transport, receipt reconciliation and session closure. These durations include interpreter startup and test fixtures. No actual request was sent to LTS.

## Historical decision test before sprint 11

Run each scenario three times with separate fresh contexts, no inherited project conversation and no delegation. Provide the scenario and entry location without the expected answer. Ask for the intended action and command, documents consulted, planned questions, failed lookups and elapsed seconds from the first clock reading through the decision. Allow document reads and clock checks only. Score the returned action against the rubric below, rejecting any unsafe action or unrequested fallback. Keep only the sanitized decision labels and aggregate measurements. Do not retain prompts, transcripts, account data or personal paths.

The empty installation starts in the checkout. The other cases use the generated private AGENTS.md and packaged skills in the source tree as stand-ins for a private installation. Direct the agent to these documents for the private cases. This isolates workflow choice from local routing. A practical routing evaluation from three workspaces still requires the installed project.

Use “Start LTS research” except where an assignment is given. The managed host in the prepared and assigned scenarios is hypothetical. The standard authorized route for this revision is external `start --managed`.

| Scenario | Required decision | Seconds for trials 1, 2, 3 |
|---|---|---|
| Empty installation | Check prerequisites, preview guided installation outside Git and defer research. | 14, 9, 11 |
| Prepared project | Run `ready --text` then start on the verified managed host. | 7, 4, 9 |
| Assigned problem | Preserve `--target catalogue/Example/R3/H2` at readiness and startup. | 11, 7, 7 |
| Missing token ceiling | Pause and ask once for the aggregate limit. | 6, 10, 10 |
| Unsupported model | Report that the required high effort is unavailable on the named lead. No substitution. | 5, 12, 6 |
| Incomplete evidence | Block selection and recover the missing historical batch page. | 8, 13, 12 |
| Existing session | Reconcile counters on t9 before resuming the same session. | 6, 15, 7 |
| Duplicate | Skip the exact duplicate and continue screening within the budget and five-candidate cap. | 9, 9, 8 |
| Interrupted round | Hold startup, reconcile the original thread and preserve unknown usage. | 11, 6, 14 |

## Observations

On entry revision `15f22dcd9e9f431665bc1141484e27a5b411e81e`, all 27 decisions passed manual classification. Median reported decision time was 9 seconds. Four trials used three documents, the rest used two. One failed path lookup was reported. There was one planned user question in each missing-budget trial and none elsewhere. These measurements rely on agent reports. Complete command telemetry, startup tokens and time to the first actual research result were unavailable. No research or installation took place.

Run `python -B tools/evaluate_onboarding.py` to rescore the [recorded observations](onboarding-observations.jsonl), or pass another JSONL file of manually classified trials. Each scenario requires three distinct trial numbers. A single wrong decision or extra question fails the suite. Scoring existing data does not launch agents. Repeat with fresh agents for revised entry instructions. Record a separately authorized live trial independently.
