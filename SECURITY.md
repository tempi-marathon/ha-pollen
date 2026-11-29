# Security Policy

## Supported versions

Security fixes are applied to the latest release on `main`. Older tagged releases are not backported unless noted otherwise.

## Reporting a vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Prefer one of these options:

1. **[GitHub private vulnerability reporting](https://github.com/tempi-marathon/ha-pollen/security/advisories/new)** (preferred)
2. Contact the maintainer via GitHub: [@tempi-marathon](https://github.com/tempi-marathon)

Include a short description, steps to reproduce, and the affected version or commit if you can.

I’ll look into reports as soon as I can and follow up when there’s a fix or decision.

## Scope

This is a Home Assistant custom integration distributed via HACS and the Home Assistant Marketplace. Please report security issues in **this** repository’s code. Problems in Home Assistant, HACS, the Marketplace, or Open-Meteo belong upstream unless this integration mishandles their data.

In-scope examples:

- How the config flow and coordinator call the Open-Meteo Air Quality API
- Parsing of untrusted JSON into sensor state and attributes
- Secrets handling (this integration requires no API key today)
- Supply-chain issues in this repo’s GitHub Actions workflows

Out of scope: Home Assistant core, HACS, the Marketplace, and Open-Meteo / CAMS data quality.

## Distribution integrity

HACS and the Marketplace install the integration source from this repository (no separate frontend bundle). Releases are built by the `Release` workflow:

- The release tag is validated against a strict version pattern before it is used anywhere, and untrusted text never reaches a shell.
- `pollen.zip` is built from the tagged commit (the tag must exist before the release is created), is byte-for-byte reproducible, and is published with a SHA-256 checksum and a GitHub build-provenance attestation (`gh attestation verify pollen.zip --repo tempi-marathon/ha-pollen`).
- A published `pollen.zip` is never overwritten.
- Every GitHub Action is pinned to a full commit SHA (kept current by Dependabot), and test/CI Python dependencies are installed from a hash-pinned lock file (`requirements_test.txt`, compiled from `requirements_test.in`).

Tag releases from a clean `main` after CI (hassfest, HACS validate, ruff, mypy, pytest) has passed.
