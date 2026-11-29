# Pollen Constitution

<!--
Sync Impact Report
Version change: 1.0.0 -> 1.0.1 (PATCH, clarification)
Modified: Principle IV (lint target vs test runtime), Technical Constraints (language/target)
Rationale: the Home Assistant pytest harness requires Python >= 3.14; shipped code and the
ruff target stay Python 3.12-compatible. Templates: no changes needed.
-->

## Core Principles

### I. Provider-Neutral Entity Contract
Every sensor MUST expose the documented attribute contract (`provider`, `species`, `unit`,
`level`, `level_label`, `forecast_hourly`, `forecast_daily`, `attribution`) regardless of data
source. Provider-specific logic MUST stay inside the provider module (currently
`open_meteo.py`); entities, levels and the config flow MUST NOT depend on a particular
provider's payload shape. Changes to attribute names, state values or units are breaking
changes. Rationale: a second (e.g. US) provider and downstream consumers such as the Veðurkort
card must work without per-provider branching.

### II. Honest Data and Attribution
Missing or out-of-coverage data MUST surface as `null`/unavailable, never as zero or a guess.
Setup MUST be refused when the location has no provider coverage. Every sensor MUST carry the
provider attribution string, and README attribution MUST stay accurate (Open-Meteo CC BY 4.0,
Copernicus CAMS, Meteocons). Rationale: users make health decisions from this data.

### III. Home Assistant Conventions (NON-NEGOTIABLE)
The integration MUST follow Home Assistant developer patterns: config flow only (no YAML),
`DataUpdateCoordinator` for polling, `CoordinatorEntity`-based entities with `unique_id`s and
device info, entity IDs derived by Home Assistant (never hardcoded), diagnostic entities
disabled by default, and shared `aiohttp` sessions from Home Assistant. No API key or
credential may be required for v1. The integration MUST pass hassfest and HACS validation.

### IV. Test and Lint Gates
Pure logic (levels, time handling, provider parsing, config flow) MUST have pytest coverage,
and bug fixes MUST include a regression test. `ruff check` and `ruff format --check` MUST pass
on `custom_components` and `tests`, with Python 3.12 as the lint target (shipped code MUST stay
Python 3.12-compatible). Tests run on the Python version required by the pinned Home Assistant
test harness. Tests MUST NOT call live network services.

### V. Simplicity and Minimal Dependencies
Prefer the Home Assistant standard library and bundled dependencies; adding a runtime
dependency requires explicit justification. Do not add abstractions, options or entities
without a concrete user need (YAGNI). Rationale: a small surface keeps the integration
maintainable and reduces breakage across Home Assistant releases.

## Technical Constraints

- Language and target: shipped code and ruff target Python 3.12; tests run on the Python the
  pinned Home Assistant test harness requires. The minimum Home Assistant version is declared in
  `hacs.json` and MUST be raised only deliberately.
- User-facing strings MUST be defined in `strings.json` and `translations/en.json`; other
  translations (currently `cs`) MUST be updated alongside, or flagged as pending.
- Distribution is HACS/zip release (`pollen.zip`); `manifest.json` version MUST match the
  release tag.
- CI workflow actions MUST be pinned (by version or commit SHA) and kept current via
  Dependabot.

## Development Workflow

- Work happens on branches and lands on `main` through pull requests; CI (hassfest, ruff,
  pytest, HACS validation) MUST be green before merge.
- User-visible changes MUST update the README (features, entity table, attribute contract) in
  the same PR.
- Non-trivial features go through the Spec Kit flow (specify → plan → tasks → implement);
  small fixes and dependency bumps may skip it.
- Commits SHOULD be small and focused, with messages describing the why.

## Governance

This constitution supersedes other project practices. Amendments require a pull request that
states the rationale, updates the version below, and refreshes the Sync Impact Report.
Versioning follows semantic versioning: MAJOR for removed or redefined principles, MINOR for
added principles or materially expanded guidance, PATCH for clarifications. Reviewers MUST
check PRs for compliance with these principles, and any deviation MUST be justified in the PR
description. The README and CI workflows are the runtime guidance for day-to-day development.

**Version**: 1.0.1 | **Ratified**: 2026-11-28 | **Last Amended**: 2026-11-29
