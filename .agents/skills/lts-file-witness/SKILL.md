---
name: lts-file-witness
description: Review a benign CS file answer against the assigned format, independent measurement and current record. Use only for the CS file verifier.
---

# Check a finite file witness

When arithmetic and serialization can disagree, see
[a correct order in the wrong file](references/target-check.md).

Honor the CS scope exclusions, STOP and current official brief. Never execute
a candidate or untrusted checker. This skill grants no action or publication
authority. Compare the current contract with the [reviewed checker](https://github.com/lefttosolve2/open-math-agents/blob/ed1bc026788d114bafaa5f5048c509b5a833ec04/tools/cs_check.py)
and hold on unresolved changes.

1. Pin the exact problem, revision, benchmark cell and direction. Check prior
   answers, including signed-off improvements. A stale initial record can
   overstate progress.
2. Check one new folder `evidence/cs/<id>/<login>-<n>/` with exactly three
   plain files. Read `answer.txt` as data. Check `claim.json` for the same
   problem, value and author (`by`), with optional notes. Require a substantive
   `README.md` of at least 200 characters describing method, tools and sources.
   Check current size and format limits. Refuse duplicate answers.
3. Independently derive the constraints and check indexing, boundaries,
   uniqueness, feasibility and the measured value. Compare the claim to the
   measurement. Compare that measurement strictly against the effective record
   for the same cell. For an upper limit to minimize, 9 improves 10 and 10
   ties. For a size to maximize, 11 improves 10 and 9 fails.
4. Report the exact scope, record source, measurement, comparison, remaining
   gap and independent reviewer. Missing evidence, incomparable cells or a
   held verdict stay unresolved. Separate format, official acceptance, recording
   and credit. A finite answer proves no general optimality claim.

## Identify the package

From the private project, using its installed interpreter, run
`python -I -B -m lts_research --project . subjects file-package workspace/review/evidence/cs/cs-01/Example-1`
with the actual workspace folder. Use forward slashes. Keep every file
unchanged during inspection. The command reads the three files as data
and returns the upstream folder as `path`, each raw file SHA-256 in
`files`, and the whole `artifactSha256`. The latter hashes canonical
UTF-8 JSON (sorted keys, no extra whitespace) containing `format`
(`lts-cs-package-v1`), `path` and `files`.

Use path and artifactSha256 on the assignment. Put files in fileCheck
alongside record, measured and direction. Require the reviewer to derive
the same fields independently from the exact reviewed bytes, measurement
and effective record and include them on the receipt. Recompute after any
edit. The upstream answer-only digest cannot stand in for this local
package digest. Check the underlying official evidence separately.
The identity command cannot establish format compliance or a verdict.
