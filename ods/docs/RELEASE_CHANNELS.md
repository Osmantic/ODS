# Release Channels

ODS moves quickly because installer, hardware, model, and service
ecosystems move quickly. Treat each ref intentionally.

## ODS V3

ODS V3 is no longer designated a pre-release.
The historical source release documented here is `v3.0.0`,
originally published on GitHub as **ODS V3 Pre-Release**.
It pins commit `bec0c42e7c9885a5aecd419a166a6a81e0d37236` on September 24, 2026.
`v3.0.0` is a lightweight, unsigned Git tag. Since October 3, 2026 a repository
ruleset blocks moving or deleting `v*` tags. As of December 6, 2026, GitHub
reports this release as immutable, but it has no signed-source assets and
remains ineligible for the verified installer preview.

**Security:** `v3.0.0` is affected by
[GHSA-vqpg-pvjj-4cmq](https://github.com/Osmantic/ODS/security/advisories/GHSA-vqpg-pvjj-4cmq)
(critical). Its fix (`84f4a8a10` on `main`) is not in the tag, so use `v3.0.0`
to reproduce the historical snapshot, not to deploy.

Source publication and the GitHub Latest label do not certify user journeys
or operational recovery. The designation change adds no fleet qualification
evidence. See [V3 release notes](history/records/RELEASE_NOTES_3.0.0.md)
for the acceptance boundaries.

This presentation change preserves the existing tag, numeric product versions,
and GitHub release classification used by update discovery.

`main` also identifies as `3.0.0` and continues receiving qualification fixes.
The manifest's `release.stable_version` records the published non-prerelease
version used by documentation checks; it does not select a maintenance branch
or prove fleet acceptance. `release.channel` remains `development` to describe
the moving `main` install source.

## README version and install-source labels

The README shows the source version from [manifest.json](../manifest.json) and
its development install source. The version identifies the code; it does not
advertise a qualified stable release. The historical `release-v3.0.0` badge is
omitted because that tag remains affected by the advisory above.

| Signal | Documented state | Interpretation |
|---|---|---|
| Manifest version | `3.0.0`, channel `development` | Current source version; `stable_version` is update/discovery metadata |
| Default install source | Moving, unsigned `main` | Includes subsequent fixes; pin an audited commit for reproducibility |
| Historical tag | `v3.0.0`, lightweight and unsigned | Reproduce historical source only; do not deploy |
| GitHub release immutability | Rechecked as enabled on 2026-12-06 | Protects the published artifact set; does not repair its source or supply missing signatures |
| Verified installer eligibility | No qualified release documented in this checkout | Required signed tag, attested source assets and candidate validation are absent as a qualified set |

A qualified release badge requires the exact signed release and its evidence
under [Signed Source Releases](releases/SIGNED_SOURCE_RELEASES.md) and
[Release Validation](releases/RELEASE_VALIDATION.md). Editing a badge or relabeling the
historical tag cannot satisfy those requirements.

## Channels

| Channel | Use it for | Expectation |
|---|---|---|
| `v3.0.0` | Reproducing the historical v3.0.0 source snapshot | Not for deployment: affected by GHSA-vqpg-pvjj-4cmq. Later `main` fixes, including that one, are not included. |
| `main` | Active development, V3 fixes and validation candidates | Can change many times per day. Bind tests to the exact commit. |
| `release/2.6.x` | Patch-only maintenance for the older 2.6 line | Narrow operator-continuity fixes. No 2.x release contains the fixes for GHSA-v3hj-52g2-2hmc or GHSA-vqpg-pvjj-4cmq; move 2.x deployments to `main`. |
| `release/2.5.x` | Older 2.5 maintenance baseline | As for 2.6.x: not patched for the advisories above. |
| Tagged releases | Reproducible source snapshots | Publication alone does not establish an acceptance result; inspect each release's receipt. |
| Pinned commits | Security reviews, internal mirrors, candidates and hotfix baselines | Record the commit with its validation receipt. |
| Downstream forks | Custom hardware images, labs, private extensions and offline mirrors | Record upstream ref, downstream changes and local validation results. |

## Default Guidance

- New users can follow the README quickstart, which tracks `main` and is not
  signed. A signed-source path is staged in
  [Verified Install Preview](VERIFIED_INSTALL_PREVIEW.md); it becomes the
  default only after the first eligible immutable release is published and
  validated. The historical `v3.0.0` release does not meet that contract.
- Pin `v3.0.0` only to reproduce the historical source. For a pinned deployment,
  use an audited `main` commit at or after `84f4a8a10` and check the
  [security advisories](https://github.com/Osmantic/ODS/security/advisories)
  first. Do not relabel earlier tests as a later-head pass.
- V3 fixes target `main`. No `release/3.x` branch is implied by the new tag.
- Only fixes specifically needed on the older 2.6 line should target
  `release/2.6.x`; merge applicable fixes forward into `main`.
- Hardware builders and downstream operators must add their own validation
  receipts for local changes. Do not treat moving `main` as a frozen API.

## Older-Line Patch Policy

Use an older maintenance lane for narrow installer, lifecycle, security,
model-routing or data-safety fixes affecting that line. New capabilities,
changed defaults, broad refactors and speculative changes belong on `main`.
Choose the lane based on the affected installed version, and preserve the
upstream/downstream evidence for every backport.

## Fork-And-Pin

Use this when you want a stable local edition and do not need frequent upstream
updates.

1. Choose a tagged release or audited commit.
2. Record it in `DOWNSTREAM.md`.
3. Apply your local extensions, model catalog changes, branding, or docs.
4. Run the validation subset from [HIGH_RISK_CHANGE_MAP.md](development/HIGH_RISK_CHANGE_MAP.md).
5. Update only on an explicit cadence you control.

## Fork-And-Mirror

Use this when you want to stay closer to upstream while still owning the
operational substrate.

1. Mirror the upstream repository.
2. Mirror allowed Docker images, model artifacts, and checksums.
3. Track upstream tags or selected commits, not every push to `main`.
4. Re-run downstream validation after each upstream merge.
5. Keep release receipts with both upstream and downstream refs.

See [OFFLINE_AND_MIRRORING.md](operations/OFFLINE_AND_MIRRORING.md) for artifact details.

## Validation Receipts

A ref is most useful when paired with a receipt:

```text
Upstream ref:
Downstream ref:
Install command:
Hardware / OS:
Services enabled:
Model selected:
Validation run:
Skipped or deferred surfaces:
Known local patches:
```

Use [RELEASE_VALIDATION.md](releases/RELEASE_VALIDATION.md) to understand upstream User
Green gates and [VALIDATION_REPRODUCIBILITY.md](releases/VALIDATION_REPRODUCIBILITY.md)
to reproduce the relevant layers in your own environment.
