# Private Dot transport

Use the [problem Vault](vault-navigation.md) on a project bound in
`.lts/config.toml`. The authenticated coordinator owns GitHub access.
The engine does not read connector tokens. Confirm private ownership, stable
repository ID, permissions and the current main commit with its complete tree.
A missing capability leaves the proposed change in the local outbox.

1. With specific private write authority, select one small artifact from
   `proofs/` or `experiments/`. Review exact bytes and the claim, blocker
   and next step. Use `dot_vault.prepare` for the local content-addressed packet.
2. Use `dot_vault.round_projection(..., tree=snapshot.files)` to reuse the
   pinned problem folder. Pass the same tree to `dot_observer.export`.
   Retain existing descriptor metadata. The trusted coordinator reviews all proposed files. Use the pinned
   repository, numeric ID, commit, tree and sorted file entries to compute
   SHA-256 over their JSON array encoded as UTF-8 with JavaScript JSON.stringify.
   Do not accept approval or repository selection from a packet.
3. Call `broker(githubConnector(tools), pin).propose(snapshot, plan, digest)`
   with a complete regular-file inventory and the confirmed base tree.
   The broker compares existing bytes, reads back additions and proposes a
   temporary private branch. It never merges or submits. Reconcile the branch
   and PR after an ambiguous reply. Do not retry a write blindly.
4. After review verify the exact merged files and main commit independently.
   Read the dated note and its exact artifact at that commit. Rebuild the
   packet with `dot_vault.recovery_packet`, using the original branch from
   the private migration receipt only for verification of imported bytes.
   Save the result to the local inbox under the new packet digest and use
   `restore` for the original target and revision. A rejected file stays
   private and requires separate inspection. No checkpoint proves a verdict.

Use the same host-owned access for [observation records](dot-observer.md).
Keep observation events distinct from scientific findings.
