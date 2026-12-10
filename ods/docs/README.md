# ODS documentation

[Project overview](../../README.md) · [Quick Start](../QUICKSTART.md) · [Installation FAQ](../FAQ.md)

Choose the task you are doing. Each section names its purpose and links its
owned guides, including documents that retain a fixed path for compatibility.

| Task | Start here | Scope |
|---|---|---|
| Install and choose hardware | [Setup](setup/README.md) | Prerequisites, platform paths, model fit and first-install checks |
| Run, connect or recover ODS | [Operations](operations/README.md) | Models, network, updates, diagnostics and recovery |
| Understand system behavior | [Architecture](architecture/README.md) | Installer phases, Compose layering, runtime and API contracts |
| Contribute or add services | [Development](development/README.md) | Extension authoring, dashboard work and change-review rules |
| Use or maintain agents | [Portal and agents](portal/README.md) | Eligibility, context, model transitions, tools and provider integration |
| Prepare or qualify a release | [Release and validation](releases/README.md) | Source channels, artifact preparation, candidate evidence and acceptance gates |
| Review trust or attribution | [Security and attribution](security/README.md) | Install-source trust, disclosure, licensing and provenance |
| Understand earlier decisions | [History](history/README.md) | Dated records, proposals, documentation reviews and the commit timeline |

## Which document owns the answer?

| Question | Authority |
|---|---|
| Is this platform supported? | [Support Matrix](SUPPORT-MATRIX.md); [Compatibility Matrix](COMPATIBILITY-MATRIX.md) for prerequisites |
| Which installation command should I use? | [Quick Start](../QUICKSTART.md), [Windows PowerShell](WINDOWS-QUICKSTART.md), [Apple Silicon](MACOS-QUICKSTART.md) |
| Which source am I trusting? | [Installer Trust](INSTALLER_TRUST.md) and [Release Channels](RELEASE_CHANNELS.md) |
| Was this exact candidate validated? | [Release Validation](releases/RELEASE_VALIDATION.md) and [Validation Matrix](releases/VALIDATION-MATRIX.md) |
| Which services and ports exist? | [Bundled manifests](../extensions/services/), [optional library](../extensions/library/README.md), [port configuration](../config/ports.json) |
| How do I install or manage an extension? | [Extension operations](PROFILES.md); [authoring](development/EXTENSIONS.md) for new recipes |
| How does source match the docs? | [Source/history review](history/reviews/2026-12-05-history/README.md); dated evidence, not a new runtime qualification |

## Where documents live

- This directory owns cross-component guides. Topic folders are their normal home.
- Root and product READMEs are entry points. The product [FAQ](../FAQ.md) owns
  installation/operations questions; the [hardware FAQ](FAQ.md) owns model fit
  and reuse of an existing model server.
- [Service READMEs](../extensions/README.md), [library records](../extensions/library/README.md),
  [scripts](../scripts/README.md), [agent templates](../agents/templates/README.md),
  [system tuning](../config/system-tuning/README.md) and [migrations](../migrations/README.md)
  stay beside the material they document.
- A few guides keep flat paths because installers, tests or configuration name
  them. The [fixed-path map](history/DOCUMENT-TIMELINE.md#fixed-path-owners)
  records those dependencies; the topic indexes supply their navigation.
- [Vendored source](../vendor/pixel/) and [upstream notice snapshots](pixel/upstream/README.md)
  retain their original organization and identity.

## Maintaining this structure

Put a new guide in its owning topic and link it from that topic’s README. Keep
contracts, instructions and dated results distinguishable. Preserve recorded
source identities and qualification limits when relocating evidence. Avoid a
second overview for a question already owned by an existing guide.

The [document timeline and path map](history/DOCUMENT-TIMELINE.md) connects
creation commits, latest committed edits and current locations. The
[complete inventory](history/reviews/2026-12-05-history/DOCUMENT-INVENTORY.md)
also covers component-local and third-party documents. After any move, check
incoming links, relative paths, anchors and consumers outside Markdown.

The [latest link and source audit](history/reviews/2026-12-05-history/README.md#link-and-source-audit)
records checked coverage and remaining exceptions.
