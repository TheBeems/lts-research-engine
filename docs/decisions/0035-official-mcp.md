# 0035 — One native server per question

Accepted for the Codex workflow. Extends [0031](0031-official-desk.md).
The official server is available separately from the two project registrations.
Both the official and local servers expose lts_status and lts_find_problems with
different inputs. Local Wiki proxies can repeat a direct Wiki request.

Use the [catalogue](../../lts_research/lts/mcp_catalog.py) to identify one server
and one method for each question. Never infer permission from discovery.
Use the official service for platform data. Use the Wiki directly for proof
knowledge. Use the local service for the remaining analysis and coordination.
Local status means index health with live=false. Restrict the local dispatcher
to approved methods. Exclude duplicate search, triage, live refresh, problem
state, science listing, review queues, Wiki proxies, bulk packs and desk actions.
Treat unclassified tools as unavailable pending review.

The native host owns invocation. A global direct server is outside the control
of the engine. A local catalogue cannot enforce the host's permissions.
Keep offline CLI search separate. Do not install another global connection.

A candidate list takes no lease. Preserve automatic official allocation,
exact-file and independent delivery checks. Require separate evidence for
acceptance, merge and credit. Roll back via the previous environment and
project instructions after reconciling active work. Preserve private receipts.

Verify with synthetic host configurations, incomplete replies and interrupted
actions. Do not take a lease or publish as a test.

## Action rollout

Use `tools.studies.mcp_actions.replay(data)` on synthetic JSON only. For example,
`{"target":"demo","events":[{"target":"demo","event":"workspace"},{"target":"demo","event":"claim"},{"target":"demo","event":"timeout"}]}`
must report reconciliation. Replay checks transition order only. It cannot verify a
real approval, signature, heartbeat deadline or remote receipt. The targeted lost
receipt regression covers this named MCP path, outside the existing shell tests.
Select it when the transitions change and retire it when one shared transport test
covers both clients.

The current host has no equivalent automatic allocation or recovery contract
for switching clients. Keep MCP writes disabled until live equivalence has been
separately approved and verified, including the exact candidate, owner and local
signing controls. Keep existing assignment-pause, busy, PR and batch handling.
