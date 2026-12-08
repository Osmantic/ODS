# Platform Truth Table

Use this checklist for release claims. [Support Matrix](SUPPORT-MATRIX.md)
owns current platform status; this page defines the evidence a claim needs.

Last reviewed against main: 2026-12-05

For release evidence, pair this claim table with the sanitized
[Validation Matrix](releases/VALIDATION-MATRIX.md).

| Platform path | Evidence required for a release claim |
|---|---|
| Linux NVIDIA | Exact-candidate install, selected engine/model load, real completion, Dashboard/app and lifecycle results on the claimed hardware class |
| Linux AMD unified (Strix Halo) | Exact-candidate install and runtime results for the claimed backend, plus Dashboard/app and lifecycle checks |
| Windows through Ubuntu/WSL2 + Docker Desktop | An enabled Windows candidate target with preflight, install, model-route, Dashboard and UI artifacts; Linux-only evidence does not cover it |
| macOS Apple Silicon | Exact-candidate native inference, service, Dashboard/app and lifecycle evidence for the claimed memory class |
| Linux Intel Arc | A candidate-specific physical Arc install/runtime receipt before a supported claim |
| Linux AMD discrete | Physical target-hardware/model evidence before a supported claim |

[Support Matrix](SUPPORT-MATRIX.md) defines these statuses. The
[release gate](releases/RELEASE_VALIDATION.md) and [Validation Matrix](releases/VALIDATION-MATRIX.md)
define evidence requirements independently of platform support. Record untested
hardware classes and skipped features explicitly; a supported implementation is
not a passing receipt for the current candidate.

## Release language guardrails

Scope a support claim to the implementation and hardware listed in the Support
Matrix. Do not infer full macOS/Linux feature parity, every Apple Silicon
generation, or validated Arc/AMD discrete behavior from a narrower fleet. A
supported implementation is not a passing receipt for the current candidate.
