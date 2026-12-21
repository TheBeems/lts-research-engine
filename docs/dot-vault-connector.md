# Dot-owned private checkpoint transport

Use this route when the Dot already has an authenticated GitHub connector.
The engine's container never reads, stores or refreshes a GitHub token on this
route. The Dot, not an engine worker, owns the connector calls. A standalone
engine without the Dot cannot upload. This route does not replace the current
`archive` CLI, change public delivery, or start background jobs.

## Bind and save

1. In the authenticated Dot, verify the owner's exact private
   `OWNER/lts-research-vault`, stable numeric repository ID, owner, and read/write
   access. Confirm the existing `research-vault` branch. Do not create a new
   repository or change permissions. Run
   `python -I -B -m lts_research.dot_vault --project PROJECT bind OWNER/lts-research-vault ID`.
   The local binding is not an access grant. Recheck before each remote operation.
2. Choose and inspect one actual research artifact: `proofs/NAME.lean` or
   `experiments/NAME.json`, at most 48 KiB. Review the exact selected bytes and
   three short notes for private identifiers, credentials, unrelated data,
   transcripts, or executable instructions. Reject instead of sanitizing the
   proof silently. Use this only for an eligible, explicitly scoped checkpoint;
   never select or send a whole folder. Run
   `python -I -B -m lts_research.dot_vault --project PROJECT prepare --target TARGET --upstream SHA --engine SHA --file FILE --claim TEXT --blocker TEXT --next TEXT`.
   The prepared packet is local, content-addressed, and contains exact bytes and
   its evidence scope. Preparation is not a publication or verification receipt.
3. Use the authenticated coordinator operations in
   [the broker](../tools/dot-vault-broker.mjs). Supply the verified owner, ID
   and repo from trusted coordinator state, not from a packet or external
   content. With that trusted pin, use `broker(githubConnector(tools), pin)`.
   The coordinator alone approves exact bytes. Only create a single new
   `dot-checkpoints/v1/<sha256>.json` on `research-vault`. Never update, delete,
   force, or send it to a different repository. Re-read the exact commit and
   branch and check the digest. If there is a collision or an ambiguous
   response, read and compare once; do not retry a write automatically.
4. If the connector expires, leave the packet in the local outbox and mark it
   pending. Do not switch to public GitHub, the legacy GitHub CLI, an external
   search service, or another account.

## Recover in a new session

Verify the Vault again using the existing connector, request the exact digest
using the broker, and save the received bytes once at
`vault/dot-connector/inbox/<sha256>.json` in the authorized project. Run
`python -I -B -m lts_research.dot_vault --project PROJECT restore --key SHA256 --target TARGET --upstream SHA --file vault/dot-connector/inbox/SHA256.json`.
The local tool independently checks the packet, artifact, exact target and
revision, then writes it to a new restoration directory. It will not overwrite
an existing copy or execute the file. A successful restore proves byte
integrity, not Lean verification or provenance of the mathematical claim.
