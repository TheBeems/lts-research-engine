# Temporary assignment pause

Use the original desk client's confirmed refusal and deadline once. If the client
already classified the response, skip the manual check. Never repeat a request
to obtain missing evidence.

For an unclassified direct official `next` HTTP 503, pipe the captured body to
`chat assignment-pause --direct-next --status 503 --content-type TYPE --observed-at UNIX_SECONDS`.
Supply the observed media type and add `--retry-after VALUE` when present.
Redirects, challenges, incomplete evidence and unknown responses require
reconciliation. Preserve the receipt and do not assume the desk refused work.

A confirmed pause affects new assignments only. Keep the returned deadline
or a longer existing hold. Preserve leases, heartbeat, STOP, delivery checks
and incident history. Record no empty result, incident or routing preference.
The pause grants no retry, delivery or named-desk busy exception.
Once the wait expires, resume the ordinary authorized route within budget.
