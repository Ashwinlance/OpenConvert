# Changelog

All notable changes are recorded in this file. The format follows Keep a Changelog.

## [Unreleased]

### Added (M1, core foundation, 2026-11-25)
- `openconvert-core` package: format detection, option validation, policy, sandbox, Python worker, registry, runner and the `openconvert` CLI.
- Engine adapters: Pillow, FFmpeg (requires 6.0 or newer), pypdf and the stdlib archive modules. Every output is independently verified before delivery.
- Test suite: 161 tests (unit, engine, security, in-process, CLI) with 92% coverage.
- CI workflow for Ubuntu, Windows and macOS (not yet run).
- `LICENSE`: AGPL-3.0-or-later, approved by the founder.

### Changed
- ADR-001, 002, 003 and 006 accepted. ADR-007 is enforced in code.
- The spike now resolves FFmpeg 7.1, and the matrix passes 39/39. KI-001 is resolved.

### Phase 1 (2026-11-24)
- Phase 1 research: FreeConvert public feature inventory, workflow and network analysis, frontend observations, category analysis, open-source engine research, licensing matrix and competitive gap analysis.
- Architecture proposal: system and deployment architecture, conversion engine design, tool registry, data storage, security and privacy model, ADRs 001–010.
- Planning: product requirements, roadmap (M1–M6), testing strategy, risks and limitations.
- `spikes/engine_verification.py`: a real-engine verification spike (38 of 39 checks pass; one known FFmpeg 4.2.2 issue).
- Root files: README, CONTRIBUTING, SECURITY, LICENSE-RECOMMENDATION, PROJECT_STATUS, ROADMAP.
