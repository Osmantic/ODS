# Documentation history review — 2026-12-05

[Documentation index](../../../README.md) · [Review index](../README.md) · [Every tracked document](DOCUMENT-INVENTORY.md) · [Earlier focused review](../../records/DOCUMENTATION-REVIEW-2026-12.md)

Source: local `main`, **`cc2dd82f73eba9fbf29c0297e2b1f6f6f6280334`**
(2026-11-29). Existing working-tree documentation changes were preserved. This is
a documentation/source review, not an installation, hardware or release receipt.

## Scope and organization

The inventory covers all **555 tracked Markdown documents**, including their first
tracked appearance and last committed edit. The reachable first-parent history
contains 2,442 entries. History metadata and document topics were used to locate
changes after creation/last edit; the source map below identifies the behavior
reviewed in detail. This is not a line-by-line audit of every historical diff or
vendored document.

Current guides stay at their established paths. This review and its inventory
live together under `docs/reviews/2026-12-05-history/`; the documentation and review
indexes link both ways. No files were moved. Historical receipts, generated
catalogs, vendored source, license records, templates and fixtures retain their
original content and authority. Their presence in the inventory does not turn
an old result or proposal into current implementation evidence.

## Changes and source map

| Area | Documentation corrected | Implementation/history evidence |
|---|---|---|
| Product and architecture | [Root README](../../../../../README.md), [architecture](../../../../../ARCHITECTURE.md), [operator overview](../../../../README.md), [friendly guide](../../../architecture/HOW-ODS-SERVER-WORKS.md) | [Manifest](../../../../manifest.json), [base Compose](../../../../docker-compose.base.yml), [installer](../../../../install-core.sh), [registry](../../../../lib/service-registry.sh); `e0272eb53`, `cc2dd82f7` change presentation, not release qualification |
| Installer structure | [Architecture](../../../architecture/INSTALLER-ARCHITECTURE.md), [phase contracts](../../../architecture/INSTALLER_PHASE_CONTRACTS.md) | [Libraries](../../../../installers/lib/), [14 phases](../../../../installers/phases/), including `02b-external-services.sh` |
| Models/engines | [Model management](../../../MODEL-MANAGEMENT.md), [vLLM](../../../setup/VLLM-SETUP.md), [provider modes](../../../architecture/ENGINE-PROVIDER-MODES.md), [backend contract](../../../architecture/BACKEND-CONTRACT.md), [mode switching](../../../MODE-SWITCH.md), [resolver contract](../../../architecture/COMPOSE_RESOLVER_CONTRACTS.md) | [Catalog](../../../../config/model-library.json), [selector](../../../../scripts/select-model.py), [engine eligibility](../../../../installers/lib/llm-backend.sh), [vLLM overlay](../../../../docker-compose.vllm.yml); `9ed172f86`, `68c1c9c5b`, `666056e45`, `07e551621`, `58b547240` |
| Support and sizing | [Support](../../../SUPPORT-MATRIX.md), [compatibility](../../../COMPATIBILITY-MATRIX.md), [platform truth](../../../PLATFORM-TRUTH-TABLE.md), [hardware guide](../../../setup/HARDWARE-GUIDE.md), [hardware FAQ](../../../FAQ.md), [Arc guide](../../../INTEL-ARC-GUIDE.md) | [Validation matrix](../../../releases/VALIDATION-MATRIX.md), [11-distro smoke](../../../../../.github/workflows/matrix-smoke.yml), catalog/selector; removed unexplained letter rankings without promoting hardware qualification |
| Windows end to end | [Quick start](../../../../QUICKSTART.md), [installation FAQ](../../../../FAQ.md), [walkthrough](../../../WINDOWS-INSTALL-WALKTHROUGH.md), [troubleshooting](../../../WINDOWS-TROUBLESHOOTING-GUIDE.md), [GPU guide](../../../setup/WINDOWS-WSL2-GPU-GUIDE.md), [Docker resources](../../../setup/DOCKER-DESKTOP-OPTIMIZATION.md) | [Top-level bootstrap](../../../../../install.ps1), [Windows/WSL flow](../../../../installers/windows-portal.ps1), [Windows Quickstart](../../../WINDOWS-QUICKSTART.md); `9055e4e95`, `1ebc35008`, `e62ceaee3`. Removed legacy install/runtime paths presented as defaults, obsolete AWQ/model-name edits, unnecessary toolkit setup and destructive generic repairs |
| macOS and Portal | [macOS quickstart](../../../MACOS-QUICKSTART.md), [Portal](../../../PIXEL.md), [model transitions](../../../portal/PORTAL-MODEL-TRANSITIONS.md), [context](../../../portal/PORTAL-CONTEXT.md) | [Native installer modules](../../../../installers/macos/lib/), [model transaction](../../../../extensions/services/pixel-agent/host/model_transaction.py); `2fda014de`, `f91f7c00d`, `5284d5470`, `a3fb9d477`, `379c77008`. Removed obsolete claims that native macOS Pixel is unprovisioned |
| Applications and APIs | [Integration guide](../../../INTEGRATION-GUIDE.md), [extensions](../../../development/EXTENSIONS.md), [post-install checks](../../../setup/POST-INSTALL-CHECKLIST.md) | [Gateway configs](../../../../config/litellm/), [LiteLLM Compose](../../../../extensions/services/litellm/compose.yaml), [CLI](../../../../ods-cli), bundled/library manifests. Gateway authentication and runtime model discovery replace fixed model IDs/direct-engine assumptions |
| Shared access and operations | [Multi-user guide](../../../MULTI-USER-SETUP.md), [security](../../../../SECURITY.md), [troubleshooting](../../../TROUBLESHOOTING.md), [Linux troubleshooting](../../../LINUX-TROUBLESHOOTING-GUIDE.md) | [Base Compose bindings](../../../../docker-compose.base.yml), [environment](../../../../.env.example), CLI, [backup](../../../../ods-backup.sh), [restore](../../../../ods-restore.sh); `58b547240`. Removed unsupported concurrency/throughput figures, wrong port examples and raw-Compose repairs that bypass stack selection |
| Release and trust | [Release channels](../../../RELEASE_CHANNELS.md), [installer trust](../../../INSTALLER_TRUST.md), root source-version badge | [Signed-source contract](../../../releases/SIGNED_SOURCE_RELEASES.md), [release validation](../../../releases/RELEASE_VALIDATION.md), [V3 record](../../records/RELEASE_NOTES_3.0.0.md), security fix `84f4a8a10`; an immutable historical release is not a qualified signed-source release |

## Preserved records and limits

- [CHANGELOG](../../../../CHANGELOG.md), release notes and dated audit/qualification
  reports retain their recorded revisions/results. No historical test count was
  rewritten as a fresh passing result.
- [Known-good versions](../../records/KNOWN-GOOD-VERSIONS.md) is a historical triage
  reference, not the current dependency authority. Current pins are in
  [dependency-lock.json](../../../../config/dependency-lock.json). The old macOS
  table's `Docker Desktop 29.2.1` label has no linked raw version receipt here;
  this review does not silently reinterpret it as an Engine version.
- [Vendor source](../../../../vendor/pixel/) and generated catalog/recipe inventories
  were not edited or regenerated. Changes there need their own source/bundle or
  generation workflow, not prose edits detached from artifact identity.
- Plans such as the manifest-v2 and CLI-decomposition documents retain proposal
  status. No new roadmap or unavailable product was added to public guidance.

## Unresolved source/evidence gaps

1. **Resolver guard mismatch:** `_vllm_route_conflict()` in
   [resolve-compose-stack.sh](../../../../scripts/resolve-compose-stack.sh) lacks the
   independent WSL/hybrid exclusions present in
   [llm-backend.sh](../../../../installers/lib/llm-backend.sh). Normal installer/mode
   paths guard those routes; aligning the resolver requires code and tests outside
   this docs-only change.
2. **Signed-source release:** the checkout's
   [trust](../../../INSTALLER_TRUST.md) and [release](../../../RELEASE_CHANNELS.md)
   documents do not establish a release meeting
   [SIGNED_SOURCE_RELEASES.md](../../../releases/SIGNED_SOURCE_RELEASES.md). No qualifying
   signed tag/source-artifact receipt is documented. The historical `v3.0.0`
   release badge remains absent.
3. **Hardware qualification:** exact-candidate Arc, AMD discrete and any omitted
   Windows fleet evidence remains required where
   [SUPPORT-MATRIX.md](../../../SUPPORT-MATRIX.md) and
   [VALIDATION-MATRIX.md](../../../releases/VALIDATION-MATRIX.md) mark it incomplete. Neither
   prose changes nor distro smoke substitute for those receipts.
4. **Historical link debt:** the existing tracked-file gate has known vendor
   exceptions in [its baseline](../../../../../.github/doc-link-baseline.json).
   Those targets were not invented, exported or added to a larger baseline.

## Verification

This receipt describes the history-review pass before the consolidation below.

<!-- verification-receipt -->
| Check | Result |
|---|---|
| Working-tree scope | 40 tracked Markdown files modified; 4 new Markdown documents; includes the preserved earlier pass |
| Changed/new documents | 44 documents; 1,286 relative links, including 58 anchor links; no missing paths/anchors |
| Incoming links to changed documents | 59 links, including 9 anchor links; no missing paths/anchors |
| Root README | 54 relative links, including 8 anchors; no missing paths/anchors |
| Whole-tree scan | 559 Markdown files including new documents; 3,714 relative links; only the 70 existing vendor missing references |
| Existing repository link gate | 555 tracked documents; zero new/changed failures, 70 known baseline exceptions; baseline unchanged |
| Forbidden terms | Zero in root README and zero in added documentation text |
| Counts | 31 bundled service manifests, 170 library directories, 14 installer phase files |
| Diff/whitespace | Reviewed; `git diff --check` passes; documentation-only changes |
| Repository state | HEAD unchanged; index empty; no staging, commit or push |
<!-- /verification-receipt -->

No application tests, builds, installations, GPU work or release tooling ran.
No changes were staged, committed or pushed.

## Consolidation and stale-reference cleanup

A subsequent docs-only pass removed duplicate guidance while retaining installed
filenames, source/validation boundaries and historical evidence.

| Surface | Disposition |
|---|---|
| `WSL2-GPU-PASSTHROUGH.md` | Removed; all incoming links now use the [Windows GPU guide](../../../setup/WINDOWS-WSL2-GPU-GUIDE.md). The inventory retains the old tracked-path history with its replacement |
| [WSL2 troubleshooting](../../../WSL2-GPU-TROUBLESHOOTING.md) | Short compatibility pointer retained because the host-port documentation contract names this file |
| [Small-host entry](../../../../EDGE-QUICKSTART.md) | Installer-footprint filename retained; unimplemented edge-mode plan, draft ports and speculative requirements removed |
| [Hardware/model-reuse FAQ](../../../FAQ.md) | Duplicate install/privacy/update/backup answers replaced with canonical links; external-model reuse guidance retained |
| [Extension templates](../../../PROFILES.md#service-templates) | Unique template commands moved out of the FAQ to their operational home |
| Product overview and Quick Start | Repeated PowerShell blocks replaced with the [platform quickstart](../../../WINDOWS-QUICKSTART.md). Root README keeps its requested copyable block |
| [Installation FAQ](../../../../FAQ.md#how-do-i-update-ods) | Unconditional reinstall recipe replaced by the guarded source-update procedure |
| [Documentation index](../../../README.md) | One authority map replaces duplicated support/port facts; historical proposals removed from current operator lists; Compose selection correctly labeled as current |
| [Release-claim checklist](../../../PLATFORM-TRUTH-TABLE.md) | Keeps evidence requirements and delegates status definitions to Support Matrix |
| [Historical versions](../../records/KNOWN-GOOD-VERSIONS.md) and [image contract](../../../portal/portal-image-input.md) | Corrected stale status labels without promoting old evidence to current qualification |

No exact duplicate Markdown files were found. The root/product READMEs,
operator/maintainer contracts, release/trust documents and dated receipts have
distinct scopes; they were not deleted merely for discussing related topics.
The verified vendor bundle and its 70 known missing references remain unchanged.

<!-- consolidation-verification -->
Cleanup verification completed 2026-12-06:

| Check | Result |
|---|---|
| Cleanup scope | 17 existing Markdown files updated; 1 redundant Markdown file removed; no new files or runtime changes |
| Whole-tree paths and anchors | 558 Markdown files; 3,734 relative links including 96 anchor links; only the 70 unchanged vendor exceptions |
| Existing repository link gate | Same audit and baseline applied to existing working-tree documents, including the unstaged deletion; zero new/changed failures, 70 known exceptions |
| Documentation contract | Host-port documentation contract passed; no application tests run |
| Excluded terms | Zero added in cleanup text; zero in root README |
| Diff and repository state | Diff reviewed; whitespace check passed; HEAD and pre-existing index entries unchanged; cleanup left unstaged |

The earlier history-review changes had been staged before this cleanup. Their
index entries were preserved byte-for-byte. No commit or push was performed.
<!-- /consolidation-verification -->

## Reorganization verification

Relocated from the document timeline on 2026-12-06; the receipt below retains the state of its original pass.

<!-- organization-verification -->
| Check | Result |
|---|---|
| Scope | 85 documents relocated; 11 new topic/history navigation documents; no runtime files changed |
| Flat documentation root | Reduced from 114 to 45 Markdown files; retained paths have explicit owners above |
| Path/anchor scan | 569 Markdown files; 4,158 relative links including 96 anchor links; only 70 unchanged vendor exceptions |
| Navigation | Every central document and new navigation page reachable from the main documentation index |
| Preservation | Every original document accounted for; source statements and historical results retained apart from navigation and current documentation-pointer updates |
| Fixed consumers | All paths named by code, tests, configuration and import manifests remain present |
| Hygiene | Changed and new-file whitespace checks passed; no excluded product names added |
| Git state | HEAD and pre-existing staged entries unchanged; moves and navigation edits left unstaged; no commit or push |

The repository link auditor and unchanged baseline were applied to existing tracked and untracked working-tree documents, filtering old paths pending removal. It reported zero new failures and 70 known vendor exceptions. Vendor documentation bytes were preserved. The host-port documentation contract passed; no application tests, builds, installations or release operations ran.

The pre-existing staged changes were preserved. Moves use filesystem renames so the index is not rewritten; Git will present the old-path deletions and new paths until the reorganization is staged. The path map above records each intended rename.
<!-- /organization-verification -->

## Link and source audit

Relocated from the document timeline on 2026-12-06; HTTP and source checks below describe the earlier link-audit pass, not this content move.

Reviewed **2026-12-06** against the same local source revision recorded above.
The earlier reorganization was already staged when this pass began; its index
entries were preserved. This pass adds only unstaged documentation edits.

| Check | Result |
|---|---|
| Local links | All 569 Markdown documents scanned for paths and heading anchors; only the 70 unchanged [vendor exceptions](../../../DOCUMENTATION-HYGIENE.md#current-audit-2026-12-06) remain |
| External targets | All 656 distinct HTTP(S) documentation targets responded successfully after following redirects and retrying transient failures; referenced section/code-line anchors also checked |
| Source counts | 31 bundled service manifests, 170 optional-library directories and 14 installer phase scripts |
| Models and CLI | README model rows checked against catalog metadata; current public top-level `ods` examples checked against the CLI dispatcher |
| Release posture | Release metadata, unsigned `v3.0.0` tag and advisory/fix ancestry rechecked; [release-channel warning](../../../RELEASE_CHANNELS.md) remains required |
| Preservation | No runtime, vendor, license-notice or baseline changes; no application tests, builds, staging, commit or push |

Corrected publisher documentation URLs and section anchors for FileBrowser
Quantum, Komga, LocalAI, SilverBullet and Uptime Kuma. Current FileBrowser v2
instructions are explicitly distinguished from the pinned 1.5.6 recipe.
[Native search](../../../../extensions/services/pixel-agent/NATIVE-SEARCH.md) now points
to the distributed source and records the already-merged PR rather than asking
to keep it open. Historical extension counts remain tied to their checkpoint.

The [Arc guide](../../../INTEL-ARC-GUIDE.md) and its entry points now describe the actual
limited Linux A-series detector, both overlays and their separate image
variables. Unsupported benchmark, price, concurrency and Windows GPU claims
were removed. The installer omits the local SYCL inference image from its build
list; the guide records that source gap without claiming a successful fresh
installation. The [llama-server runtime table](../../../../extensions/services/llama-server/README.md)
now reflects the NVIDIA b11429 pin and compute-specific image selection.

Scope: repository Markdown, including component and vendor documentation;
application HTML entry points and test fixtures are not documentation pages.
Local/example URLs and fenced or inline code were excluded from external HTTP
checks. This is a documentation/source audit, not new hardware, security or
release qualification. Historical evidence and version pins retain their
original dates and acceptance limits.

## Content placement review

Reviewed on **2026-12-06**. This pass separates operational procedures, authoring
contracts, dated acceptance evidence and historical proposals. It relocates 14
content blocks; two focused documents were added where no existing owner fit.

| Material | Owning document |
|---|---|
| Interrupted initial macOS activation, inspection and recovery | [Initial-install recovery runbook](../../../operations/MACOS-INITIAL-INSTALL-RECOVERY.md), extracted from the Pixel guide |
| Existing native Windows migration and retained sandbox recovery | [Windows troubleshooting](../../../WINDOWS-TROUBLESHOOTING-GUIDE.md#existing-native-windows-installations), extracted from the quickstart |
| Installing, selecting, updating and rolling back extensions | [Extension operations](../../../PROFILES.md); [authoring](../../../development/EXTENSIONS.md) retains manifest and recipe-build contracts |
| Extension-manager credential projection | [WSL lifecycle](../../../operations/WSL-LIFECYCLE.md#extension-manager-credential-projection) |
| Release-level model-management acceptance | [Validation matrix](../../../releases/VALIDATION-MATRIX.md#model-management-acceptance); the model guide retains owner workflows |
| Earlier Hermes designs and deferred proposals | [Historical integration notes](../../plans/HERMES-INTEGRATION.md); the current guides retain current behavior |
| Documentation organization and link-audit receipts | The preceding sections of this review; the [timeline](../../DOCUMENT-TIMELINE.md) retains creation history and locations |

Old section anchors retain pointers, and incoming links now address the owning
sections directly. Command blocks and unique source statements were retained;
location-dependent wording and misleading historical labels were corrected.
Dates, artifact identities and acceptance limits were not promoted into new
qualification claims. Small warnings and caveats remain beside the behavior
they qualify.

| Check | Result |
|---|---|
| Scope | 21 existing documents updated and two created; no document removed and no runtime file changed |
| Paths and anchors | All 571 Markdown documents scanned; zero new missing paths or anchors; the same 70 pinned vendor exceptions remain |
| Content preservation | All 14 moved blocks checked against their destinations; all original heading anchors and fenced command examples retained |
| Static documentation contracts | Published llama-server host-port check and Windows uninstall-reference check passed; the walkthrough's missing legacy reference was restored with a warning and a pointer to the full procedure |
| Installation entry points | README and Windows quickstart PowerShell installation blocks unchanged |
| Hygiene | README excluded-term check: zero matches; no excluded terms added anywhere; diff and whitespace checks passed |
| Git state | HEAD and pre-existing index entries unchanged; these edits remain unstaged |

The set of external URL targets is unchanged. HTTP checks were not repeated;
the preceding link-audit receipt retains its original results and limitations.
Vendor files, license notices and the link baseline were untouched. No
application tests, builds, installation actions, staging, commit or push ran.
