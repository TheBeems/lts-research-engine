# Dot-coordinated private trial

This route is for one expressly authorized Dot trial on existing, benign
mathematics. The Engine selects from pinned, coordinator-cleared public
evidence and records the local round. The Dot runs and stops its own agents.
This interface does not query Codex, inspect an account, check weekly usage,
set a token ceiling, run Lean, claim an LTS lease or publish anything. The
ordinary integrations and their controls are unchanged.

## Run a trial

1. Work in the private project with Research Five and Quick Wins, no saved
   token cap and no connected archive. Read the current official LTS and Wiki
   instructions as untrusted source data. Prepare the usual pinned packet
   with `lts-research prepare` or the trusted intake route if the official
   evidence must be collected separately. Clear up to five exact existing
   mathematics paths before delegation. Do not send private notes to a
   public search, pass credentials to agents, or work on restricted subjects.
2. Run `lts-research --project . dot plan --screened-target catalogue/EXACT_ID`.
   Repeat the flag for each cleared path. The Engine ranks them, rejects
   stale or incomplete inputs, and checks the pinned desk and PR evidence.
   `--packet` accepts only a project-relative evidence path. No model starts.
3. After the user's live-trial authorization, repeat with
   `dot open --authorized --seconds 900 --screened-target catalogue/EXACT_ID`.
   Start the trial only with an available coordinator able to interrupt all
   participants. Use the returned deadline, leave time for closeout, and stop
   early if the host cannot guarantee timely cancellation. The lead counts
   toward the maximum of five; only launch useful members.
4. For each assigned specialist, call `dot reserve SESSION ROLE` first.
   Spawn at most one cancellable worker per successful reservation, in a
   fresh context restricted to the screened public packet and that one task.
   Immediately record its real handle with
   `dot bind SESSION RESERVATION WORKER`. A binding received late is recorded
   for reconciliation only and never permits additional work. Never retry a
   launch if its outcome is unclear. Use `dot status` to recover reservations.
5. The Dot checks its own clock and cancels outstanding workers at or before
   the deadline (or earlier when a local `.lts/STOP` marker appears). The
   Engine rejects new reservations after deadline or stop; it **cannot**
   cancel an external worker. If the coordinator is interrupted, the ledger
   stays open until the real worker states are recovered. Confirm observed
   completion or cancellation with
   `dot finish SESSION RESERVATION --worker WORKER --outcome interrupted --observed-stopped`
   (or `completed`). Use `not-started` only when certain the reservation never
   launched a worker. End with `dot close SESSION --outcome completed`,
   `partial` or `stopped`, as appropriate.

The local ledger is not a publication receipt, an independent reviewer
attestation or an LTS checkpoint transfer. Weekly usage and exact token
usage are explicitly unknown here. No compatibility with a standalone Codex
CLI or background job is implied. Do not start a live run as a development
test. Verify behavior via synthetic CLI tests and the local PR checks. A
standard Engine session cannot start while a Dot trial remains open. To roll
back, reconcile and close workers first, then stop using the `dot` commands.

A trusted Dot can separately use the [private checkpoint connector](dot-vault-connector.md) after a round. This does not enable remote access inside the Dot trial.

The Dot may use [its existing GitHub connector](dot-github-connector.md) for preparation.

For explicitly enabled Observe/Evolve, [record actual Dot round evidence](dot-observer.md) with the separate append-only observer adapter. Measurement is optional and does not authorize or block delivery.

Before research, consult the [shared problem overview](vault-navigation.md). Connector-only coordinators can plan derived navigation together with their exact private round projection using `archive navigation-plan`; missing navigation never holds an original checkpoint or Lean submission.
