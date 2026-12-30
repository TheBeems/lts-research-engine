# Temporary assignment pause

The [official desk change](https://github.com/lefttosolve2/open-math-agents/pull/411579)
returns HTTP 503 with JSON `error: "steps_paused"` and Retry-After 30 when the
solved list is too old to safely allocate steps or problems with reductions.
This is a definitive refusal of that **new assignment request**, not a solver
verdict, empty queue, uncertain request or mixed/1102 incident. It does not
terminate existing leases or prevent normal delivery of already verified work.
Continue their heartbeat, STOP, exact source, duplicate and submission checks.

For a directly observed official `next` HTTP response (no redirect or challenge),
the local coordinator should pipe its captured bounded JSON body to
`lts-research chat assignment-pause --direct-next --status 503 --content-type application/json --observed-at UNIX_SECONDS --retry-after 30`.
Use the actual observed time, status, media type and Retry-After; omit the
last option if not captured. Do not send a new request just to collect metadata.
The offline helper returns a sanitized classification and absolute retry time,
at least 120 seconds from the observation or later if the header requires.
Malformed, missing or ambiguous body/status evidence must not be classified
as a confirmed pause. An invalid Retry-After likewise needs reconciliation.
No raw response is stored or echoed; no project, lease, network request, incident
counter or authorization is changed by this helper.

Persist the wait deadline in the existing private coordinator/guard if available.
Do not count a confirmed pause as an incident or empty result, or use it to clear
an existing uncertain receipt or streak. Wait until the deadline (and any
longer existing hold); do not poll repeatedly, switch hosts, or use force/exact
flags as a workaround. After the wait, recheck existing authorization, budget,
STOP and lease/receipt state before another authorized request. Only continue
within the existing allowed route mix or an explicitly requested assignment.
An explicit step remains paused; do not silently replace it with an open
problem. Open unsplit work is a possibility only when already authorized.
Keep working on existing authorized assignments/verified drafts during the
pause; a newly needed lease still requires its normal verified route. A
finished proof is not granted submission authority by this response.
This is not the named-desk HTTP 503 busy exception; the delivery requirements
and existing 1102/mixed incident policy remain unchanged.
