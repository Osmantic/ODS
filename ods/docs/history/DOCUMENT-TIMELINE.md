# Document timeline and path map

[History index](README.md) · [Documentation index](../README.md) · [Complete pre-organization inventory](reviews/2026-12-05-history/DOCUMENT-INVENTORY.md)

Organization snapshot: **2026-12-06**, local `main` at `cc2dd82f73eba9fbf29c0297e2b1f6f6f6280334`.

This map covers 132 central guides, contracts, records and review documents: 85 relocated and 47 retained at stable paths. Component-local READMEs, templates, catalogs and third-party material stay beside their owners; the linked full inventory covers those files.

## How to read the timeline

- **Earliest history** follows tracked renames with `git log --follow` to the oldest reachable file-history commit. Imports can still contain older work; this is not original authorship or release availability. The earlier inventory records first appearance at the pre-organization path instead.
- **Last** is the last committed edit to that path at the source revision above. Existing staged edits and this reorganization are not represented as commits.
- **Previous path** is a lookup key for Git history. The linked document is its current working-tree location. A dash means its path was retained.
- **Uncommitted** documents have no creation commit. Relocating one does not give it a historical commit.

## Placement rules

1. Put cross-component guidance in the topic folder that owns the reader’s task.
2. Keep conventional root entry points and component-local READMEs with their code, artifact or catalog.
3. Keep paths named by code, tests, configuration, import receipts or provenance citations stable. Topic indexes link them without making duplicate copies.
4. Put dated evidence and earlier proposals in history, preserving their results and status. A date alone does not make a live contract obsolete.
5. Link new docs from their topic index. Check relative links and anchors after moves. Do not add another overlapping overview or status diary.

## Creation timeline

Rename-following recovered earlier history for **70 documents** in this map. Dates here are commit dates. They do not replace dates or source identities recorded inside the documents.

| Earliest-history month | Central documents | Most represented areas |
|---|---:|---|
| 2026-02 | 15 | operations, setup |
| 2026-03 | 20 | architecture, setup, history |
| 2026-04 | 5 | operations, development, architecture |
| 2026-05 | 31 | operations, development, releases |
| 2026-06 | 2 | architecture, development |
| 2026-07 | 3 | history, development |
| 2026-08 | 2 | portal |
| 2026-09 | 38 | history, portal, security |
| 2026-10 | 9 | operations, portal, releases |
| 2026-11 | 3 | operations, history, portal |
| Uncommitted | 4 | history |

The June 27 path change (`addb4a18a`) is a repository rename, not the creation of all the older installer and operations guidance. Following renames recovers source history back to February 2026. Later Portal, trust and release records keep their own revisions and limits.

### 2026-02

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-02-17 `f061c21ed` | [setup/HARDWARE-GUIDE.md](../setup/HARDWARE-GUIDE.md) | `ods/docs/HARDWARE-GUIDE.md` | 2026-10-03 `2f1fc64c8` |
| 2026-02-22 `6a5047fd3` | [FAQ.md](../FAQ.md) | — retained | 2026-10-05 `60299fe3b` |
| 2026-02-22 `6a5047fd3` | [INSTALL-TROUBLESHOOTING.md](../INSTALL-TROUBLESHOOTING.md) | — retained | 2026-10-08 `9a4c1be57` |
| 2026-02-22 `6a5047fd3` | [INTEGRATION-GUIDE.md](../INTEGRATION-GUIDE.md) | — retained | 2026-10-23 `230476981` |
| 2026-02-22 `6a5047fd3` | [M1-OFFLINE-MODE.md](../M1-OFFLINE-MODE.md) | — retained | 2026-10-23 `230476981` |
| 2026-02-22 `6a5047fd3` | [MODE-SWITCH.md](../MODE-SWITCH.md) | — retained | 2026-10-04 `d01c7c0b0` |
| 2026-02-22 `6a5047fd3` | [PROFILES.md](../PROFILES.md) | — retained | 2026-10-24 `91204f718` |
| 2026-02-22 `6a5047fd3` | [TROUBLESHOOTING.md](../TROUBLESHOOTING.md) | — retained | 2026-11-17 `e62ceaee3` |
| 2026-02-22 `6a5047fd3` | [WINDOWS-INSTALL-WALKTHROUGH.md](../WINDOWS-INSTALL-WALKTHROUGH.md) | — retained | 2026-10-04 `43c909260` |
| 2026-02-22 `6a5047fd3` | [WINDOWS-QUICKSTART.md](../WINDOWS-QUICKSTART.md) | — retained | 2026-10-23 `d5e1c4487` |
| 2026-02-22 `6a5047fd3` | [WINDOWS-TROUBLESHOOTING-GUIDE.md](../WINDOWS-TROUBLESHOOTING-GUIDE.md) | — retained | 2026-10-23 `230476981` |
| 2026-02-22 `6a5047fd3` | [WSL2-GPU-TROUBLESHOOTING.md](../WSL2-GPU-TROUBLESHOOTING.md) | — retained | 2026-10-23 `230476981` |
| 2026-02-22 `6a5047fd3` | [setup/DOCKER-DESKTOP-OPTIMIZATION.md](../setup/DOCKER-DESKTOP-OPTIMIZATION.md) | `ods/docs/DOCKER-DESKTOP-OPTIMIZATION.md` | 2026-06-27 `addb4a18a` |
| 2026-02-22 `6a5047fd3` | [setup/POST-INSTALL-CHECKLIST.md](../setup/POST-INSTALL-CHECKLIST.md) | `ods/docs/POST-INSTALL-CHECKLIST.md` | 2026-10-04 `4e31064bb` |
| 2026-02-22 `6a5047fd3` | [setup/WINDOWS-WSL2-GPU-GUIDE.md](../setup/WINDOWS-WSL2-GPU-GUIDE.md) | `ods/docs/WINDOWS-WSL2-GPU-GUIDE.md` | 2026-10-05 `5e9b8ebb7` |

### 2026-03

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-03-03 `48a1d87d3` | [ODS-DOCTOR.md](../ODS-DOCTOR.md) | — retained | 2026-11-14 `78ad64bf0` |
| 2026-03-03 `48a1d87d3` | [PLATFORM-TRUTH-TABLE.md](../PLATFORM-TRUTH-TABLE.md) | — retained | 2026-06-27 `addb4a18a` |
| 2026-03-03 `48a1d87d3` | [PREFLIGHT-ENGINE.md](../PREFLIGHT-ENGINE.md) | — retained | 2026-09-07 `0ae03bac1` |
| 2026-03-03 `48a1d87d3` | [SUPPORT-MATRIX.md](../SUPPORT-MATRIX.md) | — retained | 2026-10-04 `d01c7c0b0` |
| 2026-03-03 `48a1d87d3` | [architecture/BACKEND-CONTRACT.md](../architecture/BACKEND-CONTRACT.md) | `ods/docs/BACKEND-CONTRACT.md` | 2026-10-04 `2f389918b` |
| 2026-03-03 `48a1d87d3` | [architecture/CAPABILITY-PROFILE.md](../architecture/CAPABILITY-PROFILE.md) | `ods/docs/CAPABILITY-PROFILE.md` | 2026-06-27 `addb4a18a` |
| 2026-03-03 `48a1d87d3` | [architecture/HARDWARE-CLASSES.md](../architecture/HARDWARE-CLASSES.md) | `ods/docs/HARDWARE-CLASSES.md` | 2026-06-27 `addb4a18a` |
| 2026-03-03 `48a1d87d3` | [architecture/INSTALLER-ARCHITECTURE.md](../architecture/INSTALLER-ARCHITECTURE.md) | `ods/docs/INSTALLER-ARCHITECTURE.md` | 2026-10-04 `12fb476ff` |
| 2026-03-03 `48a1d87d3` | [development/EXTENSIONS.md](../development/EXTENSIONS.md) | `ods/docs/EXTENSIONS.md` | 2026-10-27 `a59d5364f` |
| 2026-03-03 `48a1d87d3` | [history/plans/OSS-LAUNCH-CHECKLIST.md](plans/OSS-LAUNCH-CHECKLIST.md) | `ods/docs/OSS-LAUNCH-CHECKLIST.md` | 2026-10-03 `d9f1cc3b3` |
| 2026-03-03 `48a1d87d3` | [history/records/KNOWN-GOOD-VERSIONS.md](records/KNOWN-GOOD-VERSIONS.md) | `ods/docs/KNOWN-GOOD-VERSIONS.md` | 2026-10-04 `4e31064bb` |
| 2026-03-04 `6a5c31e7b` | [architecture/HOW-ODS-SERVER-WORKS.md](../architecture/HOW-ODS-SERVER-WORKS.md) | `ods/docs/HOW-ODS-SERVER-WORKS.md` | 2026-10-04 `2f389918b` |
| 2026-03-04 `ffb635c9a` | [history/records/ADR-IMAGE-TAG-PINNING.md](records/ADR-IMAGE-TAG-PINNING.md) | `ods/docs/ADR-IMAGE-TAG-PINNING.md` | 2026-10-04 `2f389918b` |
| 2026-03-05 `a9c920a2f` | [MACOS-QUICKSTART.md](../MACOS-QUICKSTART.md) | — retained | 2026-10-04 `2f389918b` |
| 2026-03-05 `a0ac2a664` | [releases/TESTING.md](../releases/TESTING.md) | `ods/docs/TESTING.md` | 2026-10-04 `12fb476ff` |
| 2026-03-08 `ce863df7a` | [SECURITY_AUDIT.md](../../../SECURITY_AUDIT.md) | — retained | 2026-10-04 `2f389918b` |
| 2026-03-16 `32599d205` | [COMPATIBILITY-MATRIX.md](../COMPATIBILITY-MATRIX.md) | — retained | 2026-10-04 `4e31064bb` |
| 2026-03-17 `f84f1f6b3` | [INTEL-ARC-GUIDE.md](../INTEL-ARC-GUIDE.md) | — retained | 2026-10-04 `4e31064bb` |
| 2026-03-26 `bccad7467` | [setup/LINUX-PORTABILITY.md](../setup/LINUX-PORTABILITY.md) | `ods/docs/LINUX-PORTABILITY.md` | 2026-06-27 `addb4a18a` |
| 2026-03-28 `41e189ee5` | [ARCHITECTURE.md](../../../ARCHITECTURE.md) | — retained | 2026-10-04 `12fb476ff` |

### 2026-04

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-04-03 `e5fe79d19` | [LINUX-TROUBLESHOOTING-GUIDE.md](../LINUX-TROUBLESHOOTING-GUIDE.md) | — retained | 2026-09-28 `caed906d0` |
| 2026-04-03 `69690041e` | [architecture/HOST-AGENT-API.md](../architecture/HOST-AGENT-API.md) | `ods/docs/HOST-AGENT-API.md` | 2026-10-27 `cf8737d22` |
| 2026-04-03 `e5fe79d19` | [operations/FIELD-INSTALL-REPORT-LINUX.md](../operations/FIELD-INSTALL-REPORT-LINUX.md) | `ods/docs/FIELD-INSTALL-REPORT-LINUX.md` | 2026-06-27 `addb4a18a` |
| 2026-04-24 `327c80821` | [operations/SUPPORT-BUNDLE.md](../operations/SUPPORT-BUNDLE.md) | `ods/docs/SUPPORT-BUNDLE.md` | 2026-10-03 `0a63d908d` |
| 2026-04-29 `6955e0701` | [development/DASHBOARD-API-DEVELOPMENT.md](../development/DASHBOARD-API-DEVELOPMENT.md) | `ods/docs/DASHBOARD-API-DEVELOPMENT.md` | 2026-10-21 `e5e098412` |

### 2026-05

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-05-10 `757d791d0` | [DGX-SPARK-GB10-LLAMA-CPP-NOTES.md](../DGX-SPARK-GB10-LLAMA-CPP-NOTES.md) | — retained | 2026-10-17 `0463e6996` |
| 2026-05-10 `eda98f856` | [MULTI-USER-SETUP.md](../MULTI-USER-SETUP.md) | — retained | 2026-11-18 `58b547240` |
| 2026-05-10 `47e4bed65` | [setup/VLLM-SETUP.md](../setup/VLLM-SETUP.md) | `ods/docs/VLLM-SETUP.md` | 2026-06-27 `addb4a18a` |
| 2026-05-12 `4ed133926` | [AP-MODE.md](../AP-MODE.md) | — retained | 2026-09-15 `3b2095353` |
| 2026-05-12 `f33518a86` | [HERMES-SSO.md](../HERMES-SSO.md) | — retained | 2026-10-25 `c0cfc8ea0` |
| 2026-05-12 `305c88c08` | [HERMES.md](../HERMES.md) | — retained | 2026-09-24 `f323412e6` |
| 2026-05-12 `70689b210` | [MDNS.md](../MDNS.md) | — retained | 2026-09-30 `dd30591f1` |
| 2026-05-12 `d6360614e` | [MIGRATION-OPENCLAW-TO-HERMES.md](../MIGRATION-OPENCLAW-TO-HERMES.md) | — retained | 2026-10-04 `0d5b77be4` |
| 2026-05-12 `ccf94f325` | [ODS-PROXY.md](../ODS-PROXY.md) | — retained | 2026-09-24 `0dbdae587` |
| 2026-05-12 `bc95b3451` | [TAILSCALE.md](../TAILSCALE.md) | — retained | 2026-10-24 `df408b9d5` |
| 2026-05-12 `3d527f059` | [operations/NETWORK.md](../operations/NETWORK.md) | `ods/docs/NETWORK.md` | 2026-09-15 `4949d7604` |
| 2026-05-12 `0257cd2a7` | [setup/SETUP-CARD.md](../setup/SETUP-CARD.md) | `ods/docs/SETUP-CARD.md` | 2026-07-15 `7da01ca28` |
| 2026-05-14 `3939486dc` | [setup/HEADLESS-SETUP.md](../setup/HEADLESS-SETUP.md) | `ods/docs/HEADLESS-SETUP.md` | 2026-09-24 `0dbdae587` |
| 2026-05-16 `80be323d8` | [MODEL-MANAGEMENT.md](../MODEL-MANAGEMENT.md) | — retained | 2026-10-31 `06a814f16` |
| 2026-05-20 `c4037049c` | [development/BUILD-ON-ODS-SERVER.md](../development/BUILD-ON-ODS-SERVER.md) | `ods/docs/BUILD-ON-ODS-SERVER.md` | 2026-10-04 `12fb476ff` |
| 2026-05-20 `896591c1c` | [releases/VALIDATION-MATRIX.md](../releases/VALIDATION-MATRIX.md) | `ods/docs/VALIDATION-MATRIX.md` | 2026-10-04 `12fb476ff` |
| 2026-05-25 `25d68c204` | [AI_WORKFLOW_GUARDRAILS.md](../AI_WORKFLOW_GUARDRAILS.md) | — retained | 2026-10-03 `0b3da6ab3` |
| 2026-05-25 `67e40f651` | [INSTALLER_TRUST.md](../INSTALLER_TRUST.md) | — retained | 2026-10-04 `0a714a302` |
| 2026-05-25 `d4ae572d9` | [RELEASE_CHANNELS.md](../RELEASE_CHANNELS.md) | — retained | 2026-11-29 `e0272eb53` |
| 2026-05-25 `00c48ad97` | [architecture/COMPOSE_RESOLVER_CONTRACTS.md](../architecture/COMPOSE_RESOLVER_CONTRACTS.md) | `ods/docs/COMPOSE_RESOLVER_CONTRACTS.md` | 2026-10-04 `12fb476ff` |
| 2026-05-25 `00c48ad97` | [architecture/INSTALLER_PHASE_CONTRACTS.md](../architecture/INSTALLER_PHASE_CONTRACTS.md) | `ods/docs/INSTALLER_PHASE_CONTRACTS.md` | 2026-09-29 `47a4dfc33` |
| 2026-05-25 `25d68c204` | [development/BRANCH_HYGIENE.md](../development/BRANCH_HYGIENE.md) | `ods/docs/BRANCH_HYGIENE.md` | 2026-09-14 `dcda55b73` |
| 2026-05-25 `00c48ad97` | [development/FORKABILITY.md](../development/FORKABILITY.md) | `ods/docs/FORKABILITY.md` | 2026-09-23 `7bf8644ff` |
| 2026-05-25 `00c48ad97` | [development/HIGH_RISK_CHANGE_MAP.md](../development/HIGH_RISK_CHANGE_MAP.md) | `ods/docs/HIGH_RISK_CHANGE_MAP.md` | 2026-06-27 `addb4a18a` |
| 2026-05-25 `bdbdcdb4f` | [history/plans/ODS_CLI_DECOMPOSITION.md](plans/ODS_CLI_DECOMPOSITION.md) | `ods/docs/ODS_CLI_DECOMPOSITION.md` | 2026-06-27 `addb4a18a` |
| 2026-05-25 `1289a9f55` | [history/plans/SERVICE_MANIFEST_V2_PLAN.md](plans/SERVICE_MANIFEST_V2_PLAN.md) | `ods/docs/SERVICE_MANIFEST_V2_PLAN.md` | 2026-10-04 `12fb476ff` |
| 2026-05-25 `00c48ad97` | [operations/OFFLINE_AND_MIRRORING.md](../operations/OFFLINE_AND_MIRRORING.md) | `ods/docs/OFFLINE_AND_MIRRORING.md` | 2026-07-15 `7da01ca28` |
| 2026-05-25 `27f089ba6` | [portal/OAUTH_PROVIDER_SETUP.md](../portal/OAUTH_PROVIDER_SETUP.md) | `ods/docs/OAUTH_PROVIDER_SETUP.md` | 2026-07-20 `a55f2c44f` |
| 2026-05-25 `00c48ad97` | [releases/MAINTAINER_RUNBOOK.md](../releases/MAINTAINER_RUNBOOK.md) | `ods/docs/MAINTAINER_RUNBOOK.md` | 2026-10-04 `12fb476ff` |
| 2026-05-25 `da3aa0f0d` | [releases/RELEASE_VALIDATION.md](../releases/RELEASE_VALIDATION.md) | `ods/docs/RELEASE_VALIDATION.md` | 2026-10-04 `12fb476ff` |
| 2026-05-25 `00c48ad97` | [releases/VALIDATION_REPRODUCIBILITY.md](../releases/VALIDATION_REPRODUCIBILITY.md) | `ods/docs/VALIDATION_REPRODUCIBILITY.md` | 2026-07-20 `4beebcc25` |

### 2026-06

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-06-13 `aca578222` | [architecture/ENGINE-PROVIDER-MODES.md](../architecture/ENGINE-PROVIDER-MODES.md) | `ods/docs/ENGINE-PROVIDER-MODES.md` | 2026-10-04 `12fb476ff` |
| 2026-06-27 `addb4a18a` | [development/EXTENSION-PR-BRANCHING.md](../development/EXTENSION-PR-BRANCHING.md) | `ods/docs/EXTENSION-PR-BRANCHING.md` | 2026-06-27 `addb4a18a` |

### 2026-07

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-07-13 `6d472c16e` | [development/SWAP-SAFE-EXTENSIONS.md](../development/SWAP-SAFE-EXTENSIONS.md) | `ods/docs/SWAP-SAFE-EXTENSIONS.md` | 2026-10-04 `12fb476ff` |
| 2026-07-19 `4f6bfb75e` | [MODEL-SWITCHBOARD.md](../MODEL-SWITCHBOARD.md) | — retained | 2026-10-25 `4c96f320c` |
| 2026-07-28 `e2a278f1b` | [history/records/RELEASE_NOTES_2.6.0.md](records/RELEASE_NOTES_2.6.0.md) | `ods/docs/RELEASE_NOTES_2.6.0.md` | 2026-10-03 `2f1fc64c8` |

### 2026-08

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-08-27 `6685ccd30` | [PIXEL.md](../PIXEL.md) | — retained | 2026-11-16 `2fda014de` |
| 2026-08-30 `53f7507a6` | [pixel/model-capability-qualification.md](../pixel/model-capability-qualification.md) | — retained | 2026-09-23 `bca0dcf8f` |

### 2026-09

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-09-02 `fa3accec7` | [portal/visual-capability-qualification.md](../portal/visual-capability-qualification.md) | `ods/docs/pixel/visual-capability-qualification.md` | 2026-10-17 `e7ac90786` |
| 2026-09-07 `2a6639eb3` | [history/plans/ENHANCEMENT-PRIORITIES.md](plans/ENHANCEMENT-PRIORITIES.md) | `ods/docs/pixel/ENHANCEMENT-PRIORITIES.md` | 2026-09-23 `f2139ba45` |
| 2026-09-07 `0b21c708a` | [history/records/CONNECTIONS-ROUTING-ACCESS.md](records/CONNECTIONS-ROUTING-ACCESS.md) | `ods/docs/pixel/CONNECTIONS-ROUTING-ACCESS.md` | 2026-09-22 `c2a6193ef` |
| 2026-09-07 `8f870c5f4` | [portal/ODS-RUNTIME-REPAIRS.md](../portal/ODS-RUNTIME-REPAIRS.md) | `ods/docs/pixel/ODS-RUNTIME-REPAIRS.md` | 2026-10-31 `207050fc7` |
| 2026-09-09 `d2542b75a` | [history/records/PUBLIC-BETA-QUALIFICATION.md](records/PUBLIC-BETA-QUALIFICATION.md) | `ods/docs/pixel/PUBLIC-BETA-QUALIFICATION.md` | 2026-11-29 `cc2dd82f7` |
| 2026-09-09 `530f95a83` | [history/records/UI-UX-VALIDATION.md](records/UI-UX-VALIDATION.md) | `ods/docs/pixel/UI-UX-VALIDATION.md` | 2026-09-09 `1be931c03` |
| 2026-09-09 `16cb94b1d` | [operations/WSL-LIFECYCLE.md](../operations/WSL-LIFECYCLE.md) | `ods/docs/WSL-LIFECYCLE.md` | 2026-10-23 `4f76cd34d` |
| 2026-09-09 `0ef46ccd7` | [portal/portal-assistant-identity.md](../portal/portal-assistant-identity.md) | `ods/docs/portal-assistant-identity.md` | 2026-09-09 `0ef46ccd7` |
| 2026-09-10 `d7d76cdc5` | [history/records/COMMUNITY-HANDOFF.md](records/COMMUNITY-HANDOFF.md) | `ods/docs/pixel/COMMUNITY-HANDOFF.md` | 2026-11-29 `cc2dd82f7` |
| 2026-09-10 `45c1f29b2` | [history/records/COMMUNITY-PRS-20260910.md](records/COMMUNITY-PRS-20260910.md) | `ods/docs/pixel/COMMUNITY-PRS-20260910.md` | 2026-11-29 `cc2dd82f7` |
| 2026-09-13 `4da7c2ae7` | [operations/HEALTHCHECK-REDIRECTS.md](../operations/HEALTHCHECK-REDIRECTS.md) | `ods/docs/HEALTHCHECK-REDIRECTS.md` | 2026-09-13 `4da7c2ae7` |
| 2026-09-13 `35294836f` | [operations/INTEGRATION-SNAPSHOTS.md](../operations/INTEGRATION-SNAPSHOTS.md) | `ods/docs/INTEGRATION-SNAPSHOTS.md` | 2026-09-13 `35294836f` |
| 2026-09-16 `b344d73db` | [operations/MODEL-STORES-MTP.md](../operations/MODEL-STORES-MTP.md) | `ods/docs/MODEL-STORES-MTP.md` | 2026-10-04 `95b59501f` |
| 2026-09-16 `38ecf3882` | [portal/PORTAL-CONTEXT.md](../portal/PORTAL-CONTEXT.md) | `ods/docs/PORTAL-CONTEXT.md` | 2026-10-16 `85d111e69` |
| 2026-09-16 `b344d73db` | [portal/PORTAL-MODEL-TRANSITIONS.md](../portal/PORTAL-MODEL-TRANSITIONS.md) | `ods/docs/PORTAL-MODEL-TRANSITIONS.md` | 2026-10-30 `97b765a5f` |
| 2026-09-16 `edb5b9ae6` | [portal/portal-agent-experience.md](../portal/portal-agent-experience.md) | `ods/docs/portal-agent-experience.md` | 2026-09-30 `43e58a6e0` |
| 2026-09-22 `1d6038ef9` | [history/records/PORTAL-HARNESS-MIGRATION.md](records/PORTAL-HARNESS-MIGRATION.md) | `ods/docs/PORTAL-HARNESS-MIGRATION.md` | 2026-09-23 `f2139ba45` |
| 2026-09-22 `1d6038ef9` | [releases/EXTENSION-READINESS.md](../releases/EXTENSION-READINESS.md) | `ods/docs/EXTENSION-READINESS.md` | 2026-09-23 `f2139ba45` |
| 2026-09-23 `7bf8644ff` | [ASSET-PROVENANCE.md](../ASSET-PROVENANCE.md) | — retained | 2026-10-25 `d1b617056` |
| 2026-09-23 `f2139ba45` | [CONTRIBUTOR-LEDGER-2026-09.md](../CONTRIBUTOR-LEDGER-2026-09.md) | — retained | 2026-09-23 `f2139ba45` |
| 2026-09-23 `b96ff9a6a` | [DOCUMENTATION-HYGIENE.md](../DOCUMENTATION-HYGIENE.md) | — retained | 2026-09-23 `b96ff9a6a` |
| 2026-09-23 `7bf8644ff` | [MODEL-TERMS-INVENTORY.md](../MODEL-TERMS-INVENTORY.md) | — retained | 2026-10-27 `68c1c9c5b` |
| 2026-09-23 `bca0dcf8f` | [RECIPE-SOURCE-REGISTER.md](../RECIPE-SOURCE-REGISTER.md) | — retained | 2026-10-04 `8badd91a4` |
| 2026-09-23 `d7f84d3a6` | [SECRET-SCANNING.md](../SECRET-SCANNING.md) | — retained | 2026-09-23 `d7f84d3a6` |
| 2026-09-23 `7bf8644ff` | [THIRD-PARTY-LICENSING.md](../THIRD-PARTY-LICENSING.md) | — retained | 2026-10-04 `8badd91a4` |
| 2026-09-23 `dea4ba7e1` | [history/records/MAINTENANCE-AUDIT-2026-09.md](records/MAINTENANCE-AUDIT-2026-09.md) | `ods/docs/MAINTENANCE-AUDIT-2026-09.md` | 2026-09-23 `77a7651bf` |
| 2026-09-23 `cef18a288` | [history/records/PUBLIC_BETA_PROMOTION_2026-09.md](records/PUBLIC_BETA_PROMOTION_2026-09.md) | `ods/docs/PUBLIC_BETA_PROMOTION_2026-09.md` | 2026-09-24 `6f6cfa817` |
| 2026-09-23 `efda858d9` | [operations/SOURCE-UPDATES.md](../operations/SOURCE-UPDATES.md) | `ods/docs/SOURCE-UPDATES.md` | 2026-09-24 `6f6cfa817` |
| 2026-09-23 `035e1dcb6` | [portal/PORTAL-REGRESSION-ACCEPTANCE.md](../portal/PORTAL-REGRESSION-ACCEPTANCE.md) | `ods/docs/pixel/PORTAL-REGRESSION-ACCEPTANCE.md` | 2026-09-30 `49e698a94` |
| 2026-09-24 `837e9cbf4` | [history/records/RELEASE_NOTES_3.0.0.md](records/RELEASE_NOTES_3.0.0.md) | `ods/docs/RELEASE_NOTES_3.0.0.md` | 2026-11-29 `e0272eb53` |
| 2026-09-29 `7f9d316f0` | [VERIFIED_INSTALL_PREVIEW.md](../VERIFIED_INSTALL_PREVIEW.md) | — retained | 2026-09-29 `7f9d316f0` |
| 2026-09-29 `7f9d316f0` | [history/records/SECURITY_REMEDIATION_2026-09-28.md](records/SECURITY_REMEDIATION_2026-09-28.md) | `ods/docs/SECURITY_REMEDIATION_2026-09-28.md` | 2026-09-29 `7f9d316f0` |
| 2026-09-29 `7f9d316f0` | [releases/RUNTIME_DEPENDENCY_LOCKS.md](../releases/RUNTIME_DEPENDENCY_LOCKS.md) | `ods/docs/RUNTIME_DEPENDENCY_LOCKS.md` | 2026-10-20 `f1b69bc04` |
| 2026-09-29 `7f9d316f0` | [releases/SIGNED_SOURCE_RELEASES.md](../releases/SIGNED_SOURCE_RELEASES.md) | `ods/docs/SIGNED_SOURCE_RELEASES.md` | 2026-09-29 `7f9d316f0` |
| 2026-09-30 `a276e851d` | [portal/APPROVAL-TERMINAL.md](../portal/APPROVAL-TERMINAL.md) | `ods/docs/pixel/APPROVAL-TERMINAL.md` | 2026-09-30 `a276e851d` |
| 2026-09-30 `9ec13d70e` | [portal/portal-project-build.md](../portal/portal-project-build.md) | `ods/docs/portal-project-build.md` | 2026-10-01 `f3a049c83` |
| 2026-09-30 `f976f39e9` | [portal/portal-source-review.md](../portal/portal-source-review.md) | `ods/docs/portal-source-review.md` | 2026-09-30 `f976f39e9` |
| 2026-09-30 `fee0215f0` | [setup/WINDOWS-COMFYUI-STANDALONE.md](../setup/WINDOWS-COMFYUI-STANDALONE.md) | `ods/docs/WINDOWS-COMFYUI-STANDALONE.md` | 2026-09-30 `fee0215f0` |

### 2026-10

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-10-01 `f3a049c83` | [portal/MANAGED-DIAGNOSTICS.md](../portal/MANAGED-DIAGNOSTICS.md) | `ods/docs/pixel/MANAGED-DIAGNOSTICS.md` | 2026-10-01 `f3a049c83` |
| 2026-10-01 `dff05249b` | [portal/SOURCE-UPGRADE-RECOVERY.md](../portal/SOURCE-UPGRADE-RECOVERY.md) | `ods/docs/pixel/SOURCE-UPGRADE-RECOVERY.md` | 2026-10-07 `5b714fc56` |
| 2026-10-01 `573ba94f9` | [portal/portal-image-input.md](../portal/portal-image-input.md) | `docs/portal-image-input.md` | 2026-10-01 `573ba94f9` |
| 2026-10-04 `c28b8a9d8` | [operations/MIGRATION-LEMONADE-TO-LLAMACPP.md](../operations/MIGRATION-LEMONADE-TO-LLAMACPP.md) | `ods/docs/MIGRATION-LEMONADE-TO-LLAMACPP.md` | 2026-10-04 `c28b8a9d8` |
| 2026-10-07 `37e393b71` | [MACOS_PIXEL_RETIREMENT_RECOVERY.md](../MACOS_PIXEL_RETIREMENT_RECOVERY.md) | — retained | 2026-10-07 `37e393b71` |
| 2026-10-08 `2623ed329` | [MACOS-MODEL-PROMOTION.md](../MACOS-MODEL-PROMOTION.md) | — retained | 2026-10-18 `43b22e43a` |
| 2026-10-08 `36099f032` | [operations/MACOS_HELD_MODEL_RECOVERY.md](../operations/MACOS_HELD_MODEL_RECOVERY.md) | `ods/docs/MACOS_HELD_MODEL_RECOVERY.md` | 2026-10-08 `36099f032` |
| 2026-10-08 `d48ec9b12` | [releases/llama-runtime-release-policy.md](../releases/llama-runtime-release-policy.md) | `ods/docs/llama-runtime-release-policy.md` | 2026-10-08 `d48ec9b12` |
| 2026-10-15 `994cf6475` | [operations/MACOS-PRIVATE-DASHBOARD-STATE.md](../operations/MACOS-PRIVATE-DASHBOARD-STATE.md) | `ods/docs/MACOS-PRIVATE-DASHBOARD-STATE.md` | 2026-10-15 `994cf6475` |

### 2026-11

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| 2026-11-15 `43082c679` | [history/plans/fleet-performance-study.md](plans/fleet-performance-study.md) | `ods/docs/fleet-performance-study.md` | 2026-11-17 `4062756a3` |
| 2026-11-15 `c68acef15` | [operations/container-performance-tuning.md](../operations/container-performance-tuning.md) | `ods/docs/container-performance-tuning.md` | 2026-11-17 `1ebc35008` |
| 2026-11-15 `c8e44164d` | [portal/pixel-performance-timing.md](../portal/pixel-performance-timing.md) | `ods/docs/pixel-performance-timing.md` | 2026-11-15 `5a2d630fa` |

### Uncommitted

| Earliest history, following renames | Document now | Previous path | Last committed edit |
|---|---|---|---|
| No creation commit | [history/records/DOCUMENTATION-REVIEW-2026-12.md](records/DOCUMENTATION-REVIEW-2026-12.md) | `ods/docs/DOCUMENTATION-REVIEW-2026-12.md` | Uncommitted |
| No creation commit | [history/reviews/2026-12-05-history/DOCUMENT-INVENTORY.md](reviews/2026-12-05-history/DOCUMENT-INVENTORY.md) | `ods/docs/reviews/2026-12-05-history/DOCUMENT-INVENTORY.md` | Uncommitted |
| No creation commit | [history/reviews/2026-12-05-history/README.md](reviews/2026-12-05-history/README.md) | `ods/docs/reviews/2026-12-05-history/README.md` | Uncommitted |
| No creation commit | [history/reviews/README.md](reviews/README.md) | `ods/docs/reviews/README.md` | Uncommitted |

The topic indexes, history indexes and this timeline created during the organization pass are also uncommitted. They are navigation, not new runtime or qualification evidence.

## Fixed-path owners

These files are organized through the topic indexes while their physical paths remain compatible with their consumers. The listed consumer is an example, not an exhaustive dependency list.

| Document | Why its location remains fixed |
|---|---|
| [ARCHITECTURE.md](../../../ARCHITECTURE.md) | [`ods/scripts/check-version-consistency.py`](../../scripts/check-version-consistency.py) names this path |
| [SECURITY_AUDIT.md](../../../SECURITY_AUDIT.md) | [`.github/workflows/test-linux.yml`](../../../.github/workflows/test-linux.yml) names this path |
| [ods/docs/AI_WORKFLOW_GUARDRAILS.md](../AI_WORKFLOW_GUARDRAILS.md) | [`.github/scripts/test_security_workflows.py`](../../../.github/scripts/test_security_workflows.py) names this path |
| [ods/docs/AP-MODE.md](../AP-MODE.md) | [`ods/scripts/ap-mode.conf.example`](../../scripts/ap-mode.conf.example) names this path |
| [ods/docs/ASSET-PROVENANCE.md](../ASSET-PROVENANCE.md) | Stable policy, provenance or platform entry point |
| [ods/docs/COMPATIBILITY-MATRIX.md](../COMPATIBILITY-MATRIX.md) | [`ods/scripts/preflight-engine.sh`](../../scripts/preflight-engine.sh) names this path |
| [ods/docs/CONTRIBUTOR-LEDGER-2026-09.md](../CONTRIBUTOR-LEDGER-2026-09.md) | Stable policy, provenance or platform entry point |
| [ods/docs/DGX-SPARK-GB10-LLAMA-CPP-NOTES.md](../DGX-SPARK-GB10-LLAMA-CPP-NOTES.md) | [`ods/installers/windows/lib/native-llama-runtime.ps1`](../../installers/windows/lib/native-llama-runtime.ps1) names this path |
| [ods/docs/DOCUMENTATION-HYGIENE.md](../DOCUMENTATION-HYGIENE.md) | [`.github/scripts/check-doc-links.py`](../../../.github/scripts/check-doc-links.py) names this path |
| [ods/docs/FAQ.md](../FAQ.md) | [`ods/installers/lib/extension-env-carry.sh`](../../installers/lib/extension-env-carry.sh) names this path |
| [ods/docs/HERMES-SSO.md](../HERMES-SSO.md) | [`ods/extensions/services/hermes/manifest.yaml`](../../extensions/services/hermes/manifest.yaml) names this path |
| [ods/docs/HERMES.md](../HERMES.md) | [`ods/extensions/services/hermes/compose.yaml`](../../extensions/services/hermes/compose.yaml) names this path |
| [ods/docs/INSTALL-TROUBLESHOOTING.md](../INSTALL-TROUBLESHOOTING.md) | [`ods/installers/lib/pixel-preview-inspection.py`](../../installers/lib/pixel-preview-inspection.py) names this path |
| [ods/docs/INSTALLER_TRUST.md](../INSTALLER_TRUST.md) | [`ods/tests/test-install-docs.sh`](../../tests/test-install-docs.sh) names this path |
| [ods/docs/INTEGRATION-GUIDE.md](../INTEGRATION-GUIDE.md) | [`ods/tests/contracts/test-docs-llama-host-port.sh`](../../tests/contracts/test-docs-llama-host-port.sh) names this path |
| [ods/docs/INTEL-ARC-GUIDE.md](../INTEL-ARC-GUIDE.md) | [`ods/.env.schema.json`](../../.env.schema.json) names this path |
| [ods/docs/LINUX-TROUBLESHOOTING-GUIDE.md](../LINUX-TROUBLESHOOTING-GUIDE.md) | [`ods/scripts/linux-install-preflight.sh`](../../scripts/linux-install-preflight.sh) names this path |
| [ods/docs/M1-OFFLINE-MODE.md](../M1-OFFLINE-MODE.md) | [`ods/installers/phases/09-offline.sh`](../../installers/phases/09-offline.sh) names this path |
| [ods/docs/MACOS-MODEL-PROMOTION.md](../MACOS-MODEL-PROMOTION.md) | [`ods/scripts/macos-bootstrap-promote.py`](../../scripts/macos-bootstrap-promote.py) names this path |
| [ods/docs/MACOS-QUICKSTART.md](../MACOS-QUICKSTART.md) | Stable policy, provenance or platform entry point |
| [ods/docs/MACOS_PIXEL_RETIREMENT_RECOVERY.md](../MACOS_PIXEL_RETIREMENT_RECOVERY.md) | [`ods/installers/macos/lib/pixel-native-uninstall.py`](../../installers/macos/lib/pixel-native-uninstall.py) names this path |
| [ods/docs/MDNS.md](../MDNS.md) | [`ods/bin/ods-mdns.py`](../../bin/ods-mdns.py) names this path |
| [ods/docs/MIGRATION-OPENCLAW-TO-HERMES.md](../MIGRATION-OPENCLAW-TO-HERMES.md) | [`ods/installers/macos/install-macos.sh`](../../installers/macos/install-macos.sh) names this path |
| [ods/docs/MODE-SWITCH.md](../MODE-SWITCH.md) | [`ods/tests/test-mode-switch-status.sh`](../../tests/test-mode-switch-status.sh) names this path |
| [ods/docs/MODEL-MANAGEMENT.md](../MODEL-MANAGEMENT.md) | [`ods/installers/lib/extension-env-carry.sh`](../../installers/lib/extension-env-carry.sh) names this path |
| [ods/docs/MODEL-SWITCHBOARD.md](../MODEL-SWITCHBOARD.md) | [`ods/bin/model_switchboard/state.py`](../../bin/model_switchboard/state.py) names this path |
| [ods/docs/MODEL-TERMS-INVENTORY.md](../MODEL-TERMS-INVENTORY.md) | Stable policy, provenance or platform entry point |
| [ods/docs/MULTI-USER-SETUP.md](../MULTI-USER-SETUP.md) | [`ods/.env.example`](../../.env.example) names this path |
| [ods/docs/ODS-DOCTOR.md](../ODS-DOCTOR.md) | [`ods/scripts/ods-doctor.sh`](../../scripts/ods-doctor.sh) names this path |
| [ods/docs/ODS-PROXY.md](../ODS-PROXY.md) | [`ods/.env.example`](../../.env.example) names this path |
| [ods/docs/PIXEL.md](../PIXEL.md) | [`ods/extensions/services/pixel-agent/tests/prompt_contract.test.mjs`](../../extensions/services/pixel-agent/tests/prompt_contract.test.mjs) names this path |
| [ods/docs/PLATFORM-TRUTH-TABLE.md](../PLATFORM-TRUTH-TABLE.md) | [`ods/scripts/check-release-claims.sh`](../../scripts/check-release-claims.sh) names this path |
| [ods/docs/PREFLIGHT-ENGINE.md](../PREFLIGHT-ENGINE.md) | [`ods/installers/macos.sh`](../../installers/macos.sh) names this path |
| [ods/docs/PROFILES.md](../PROFILES.md) | [`ods/installers/macos/ods-macos.sh`](../../installers/macos/ods-macos.sh) names this path |
| [ods/docs/RECIPE-SOURCE-REGISTER.md](../RECIPE-SOURCE-REGISTER.md) | Stable policy, provenance or platform entry point |
| [ods/docs/RELEASE_CHANNELS.md](../RELEASE_CHANNELS.md) | [`ods/tests/test-install-docs.sh`](../../tests/test-install-docs.sh) names this path |
| [ods/docs/SECRET-SCANNING.md](../SECRET-SCANNING.md) | [`.gitleaksignore`](../../../.gitleaksignore) names this path |
| [ods/docs/SUPPORT-MATRIX.md](../SUPPORT-MATRIX.md) | [`ods/install.sh`](../../install.sh) names this path |
| [ods/docs/TAILSCALE.md](../TAILSCALE.md) | [`ods/.env.example`](../../.env.example) names this path |
| [ods/docs/THIRD-PARTY-LICENSING.md](../THIRD-PARTY-LICENSING.md) | Stable policy, provenance or platform entry point |
| [ods/docs/TROUBLESHOOTING.md](../TROUBLESHOOTING.md) | [`ods/installers/lib/pixel-host-install.sh`](../../installers/lib/pixel-host-install.sh) names this path |
| [ods/docs/VERIFIED_INSTALL_PREVIEW.md](../VERIFIED_INSTALL_PREVIEW.md) | [`ods/tests/test-verified-release-bootstrap.py`](../../tests/test-verified-release-bootstrap.py) names this path |
| [ods/docs/WINDOWS-INSTALL-WALKTHROUGH.md](../WINDOWS-INSTALL-WALKTHROUGH.md) | [`ods/tests/test-install-docs.sh`](../../tests/test-install-docs.sh) names this path |
| [ods/docs/WINDOWS-QUICKSTART.md](../WINDOWS-QUICKSTART.md) | [`ods/installers/windows/lib/wsl-portal-setup.ps1`](../../installers/windows/lib/wsl-portal-setup.ps1) names this path |
| [ods/docs/WINDOWS-TROUBLESHOOTING-GUIDE.md](../WINDOWS-TROUBLESHOOTING-GUIDE.md) | [`ods/installers/windows/lib/compose-diagnostics.ps1`](../../installers/windows/lib/compose-diagnostics.ps1) names this path |
| [ods/docs/WSL2-GPU-TROUBLESHOOTING.md](../WSL2-GPU-TROUBLESHOOTING.md) | [`ods/tests/contracts/test-docs-llama-host-port.sh`](../../tests/contracts/test-docs-llama-host-port.sh) names this path |
| [ods/docs/pixel/model-capability-qualification.md](../pixel/model-capability-qualification.md) | [`ods/config/model-library.json`](../../config/model-library.json) names this path |

## Reproduce a document history

Before committing this reorganization, use the **Previous path** above (or the retained path):

```bash
git log --follow --format="%h %cs %s" -- path/to/document.md
git log --diff-filter=A --format="%h %cs %s" -- path/to/document.md
```

After moves are committed, `git log --follow -- path/to/document.md` can follow rename history. These commands inspect history; they do not prove runtime behavior.

## Reorganization verification

See [Reorganization verification](reviews/2026-12-05-history/README.md#reorganization-verification).

## Link and source audit

See [Link and source audit](reviews/2026-12-05-history/README.md#link-and-source-audit).

## Added content owners

Added during the 2026-12-06 content-placement review; these files have no creation
commit yet. Their material came from existing documents, not new runtime work.

| Document | Material relocated from | Purpose |
|---|---|---|
| [Initial macOS install recovery](../operations/MACOS-INITIAL-INSTALL-RECOVERY.md) | `ods/docs/PIXEL.md`, retained initial-install section | Maintainer recovery procedure |
| [Historical Hermes integration notes](plans/HERMES-INTEGRATION.md) | `ods/docs/HERMES.md` and `ods/docs/HERMES-SSO.md` | Earlier designs and deferred proposals |

The [content-placement receipt](reviews/2026-12-05-history/README.md#content-placement-review)
records the moves and their verification.
