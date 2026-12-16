# Changelog

Significant changes are grouped by release following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Performance includes measured token costs. Releases will use [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- Established the project and its local-first research goals. [Initial overview](https://github.com/TheBeems/lts-research-engine/commit/28feecd5eb761b2e2806410ec4aae09d6558d121)
- Added the architecture and an advisory comparison of research methods with 20 synthetic checks. [Prototype](https://github.com/TheBeems/lts-research-engine/commit/53ef54f7ae598540b1c391c3cb4471b914024d28)
- Documented optional integrations, Wiki access, Lean alternatives and a comparison of CLI preview costs. [Integration study](https://github.com/TheBeems/lts-research-engine/commit/7e5f2ceb55d56dc162e9124244e9ece02d7d4901)
- Defined ten implementation sprints with functional, performance and token-efficiency criteria. [Initial roadmap](https://github.com/TheBeems/lts-research-engine/commit/f1cb103192776416c917833357882fdebff90565)
- Added [Sprint 00](docs/sprints.md#s00) with engineering guidance, contribution and decision templates, release notes, automated checks and a local guard against direct pushes to `main`. [PR #1](https://github.com/TheBeems/lts-research-engine/pull/1)

### Changed

- Replaced four technical presets with Quick research, Deep research and Formalization examples. The design separates personal profiles, research mode and search strategy, and defaults local Lean execution to off. [Profile contract](https://github.com/TheBeems/lts-research-engine/commit/ae90685cfd68b85c0ef3f80e91b8c2284e50cbfe)
- Adopted a [PR-only workflow](docs/decisions/0001-delivery.md) with squash merges and automatic deletion of merged branches. Server-side protection remains dependent on GitHub plan support.
