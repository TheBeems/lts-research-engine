# Credits and source notices

Thank you to the authors and maintainers whose work made this engine possible.
The engine's original contributions use the [MIT license](LICENSE). Third-party
materials retain their own terms. References do not imply endorsement.

## Research methods and adapted guidance

- **[kimihiro64/math-research-template](https://github.com/kimihiro64/math-research-template/tree/ebf75751f9dc3562083b158df4a71a843e814144)**.
  We adapted the methodology into shorter checks for coverage, obstructions,
  falsification, tensor design and static Lean review. We changed the workflow
  to respect the engine's separate permissions and verification rules.
  [Apache 2.0](licenses/Apache-2.0.txt).
- **[Hugh Armstrong – ThEbLoBiNc, Witness State Theory](https://github.com/theblobinc/Witness-State-Theory/tree/13a091b69ba54aaa2946d7d44f739b412a96578d)**.
  Copyright © 2026 Hugh Armstrong - ThEbLoBiNc. We condensed and reorganized
  general witness principles into review prompts and original exercises,
  with page references to revision 57. We also adapted selected Collatz
  research into a searchable index, method prompts and
  examples, adding status labels and checks. The index records source paths
  and symbols. Inclusion does not certify a claim. The [upstream notice](https://github.com/theblobinc/Witness-State-Theory/blob/13a091b69ba54aaa2946d7d44f739b412a96578d/COPYRIGHT.md)
  distinguishes [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
  research, text and media from MIT software.
- **[Cameron Freer, Lean 4 Skills](https://github.com/cameronfreer/lean4-skills/tree/3f913c66251b8712bb58e6ce83a453fa96e3f94f)**.
  Selected drafting and review guidance informed our static checklists.
  The full plugin is not required. [MIT notice](licenses/lean4-skills-MIT.txt).
- **[OpenAI, Arithmetic tensor geometry](https://github.com/openai/math/tree/d8a83e95f2784780115951f4e26343f0de305676/preprints/Arithmetic-tensor-geometry-December-11-2026)**.
  Our tensor skill turns selected arguments into design questions and
  feasibility checks and cites individual source passages. See the
  [repository license](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/LICENSE).

- **[AxiomMath, CFSG](https://github.com/AxiomMath/CFSG/tree/a41915e0ff87cecea74bdae2913db9b498a39c90) and [CFSG-applications](https://github.com/AxiomMath/CFSG-applications/tree/15cab20add0a9f7ebe69fa8907e8b8f20267049f)**.
  The selective offline catalogue contains independently written theorem
  summaries, explicit applicability limits and pinned declaration pointers.
  The expanded view includes declaration headers and one class field from
  those revisions, with separate section context and commentary.
  It does not bundle or require the proof corpus. The source repositories
  use [Apache 2.0](licenses/Apache-2.0.txt).

## Services and software used separately

- **[Left to Solve](https://lefttosolve.com/)**, the [Wiki](https://wiki.lefttosolve.com/agents.txt)
  and [open-math-agents contributors](https://github.com/lefttosolve2/open-math-agents)
  provide problem statements, the official desk, contribution rules and verification.
- **[hawktalktech/lts-mcp](https://github.com/hawktalktech/lts-mcp/tree/v0.3.0)**
  provides local catalogue search and the MCP tool pack. It is installed
  separately for connected use under its [own license](https://github.com/hawktalktech/lts-mcp/blob/v0.3.0/LICENSE).
- **[Lean](https://github.com/leanprover/lean4)**, **[Mathlib](https://github.com/leanprover-community/mathlib4)**
  and **[Google DeepMind formal-conjectures](https://github.com/google-deepmind/formal-conjectures)**
  support the optional isolated verification environment.

## Other tools evaluated

The design also considered [lean-lsp-mcp](https://github.com/oOo0oOo/lean-lsp-mcp),
[lean-tools-mcp](https://github.com/optsuite/lean-tools-mcp) and
[lefttosolve-cli](https://github.com/aiandcivilization/lefttosolve-cli).
These comparisons do not make the tools required dependencies.
