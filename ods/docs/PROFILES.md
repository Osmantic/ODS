<a id="docker-compose-service-selection"></a>

# Extension operations and Compose selection

[Operations index](operations/README.md) · [Documentation index](README.md)

ODS combines its base stack, platform overlays and selected extension fragments.
Use the ODS lifecycle commands to preserve that selection when starting or
restarting services. A hand-written `docker compose -f ...` command uses only the
files you supply and may omit selected extensions or generated configuration.

## Installing from the Portal conversation

The source tree has 31 bundled service manifests and 170 optional library
entries. Catalog availability also depends on the selected runtime and entry
contract; it does not mean the application has been downloaded, configured or
started. See the [bundled catalog](../extensions/CATALOG.md) and
[library](../extensions/library/README.md).

- `/extensions @name` selects an exact catalog extension. The installer checks
  dependencies and required settings, advances one operation at a time, and
  reports readiness separately from acceptance of an installation request.
- `/extensions https://github.com/owner/repository` asks the model to inspect
  that public repository and propose an ODS recipe at an immutable commit.
  This is research only; accepting a proposal does not start installation.
- `/extensions install https://github.com/owner/repository` authorizes the
  managed installation. The model researches and proposes the recipe, and ODS
  prepares and advances that exact accepted proposal, returning actual receipts.
  Free text after a URL does not grant automatic installation authority: it may
  contain conditions or negations. A later installation needs a new explicit
  install command; a saved research request is never silently promoted.
- Required secrets are entered into the configuration form, outside the
  conversation. Saving the missing values resumes the GitHub request without
  asking the model to create a second recipe.

Recipe authors should use the [GitHub recipe build contract](development/EXTENSIONS.md#github-recipe-build-contract).

Cancelling or switching conversations stops further automatic advancement. An
operation already accepted by the host may still finish. ODS preserves uncertain
operation records instead of repeating a download or start request after a lost
acknowledgement. Viewing saved conversation history does not start installation.

When a successful current request has an identified Playground project, Portal
continues with a real model turn to apply the requested integration to existing
project files. After a reload, a saved pending integration offers **Continue
integration**: it checks current readiness without replaying installation.
The continuation has a stable request ID so duplicate tabs use the retained
chat request boundary. A dispatched continuation is not a claim that project
code integration succeeded; its model result still needs to be assessed.

For use inside a project, the extension inspection tool exposes documentation
and declared connection fields from the installed recipe first. These defaults
do not prove an endpoint is reachable. The model must inspect the actual project
and runtime before changing application code. A saved project association is
not proof that the application has been integrated or tested.

See [dated expansion readiness](releases/EXTENSION-READINESS.md) for implementation and
verification limits.

## Enabling and Disabling Extensions

Use the **Extensions** page to enable or disable an optional extension. An
enabled extension has a `compose.yaml`; disabling it changes that file to
`compose.yaml.disabled`. The resolver omits disabled fragments. Dependencies can
prevent disabling an extension that another selected extension needs.

On systems using the common `ods-cli`, the corresponding commands are:

```bash
ods disable n8n
ods enable n8n
```

On macOS, use the Extensions page for selection. The `ods-macos.sh` command
supports `start`, `stop` and `restart`, but does not implement `enable` or
`disable`. Stopping a service alone does not remove it from the selected stack.

## Service templates

On installations using the common `ods-cli`, service templates select a curated
group of extensions. Inspect the proposed selection before applying it:

```bash
ods template list
ods template preview <template-id>
ods template apply <template-id>
```

Applying a template adds its services without disabling existing selections.
Templates live in [`templates/`](../templates/); they are different from the
[starter files used to author a new service](development/EXTENSIONS.md#extension-directory-structure).

## Portal Updates and Rollback

Extensions installed from the bundled library receive a content receipt. The
Dashboard Extensions page compares that receipt with both the current library
definition and the installed definition:

- `current`: installed files still match the receipt and the library
- `available`: ODS ships a newer library definition
- `modified`: installed definition files changed locally after installation
- `untracked`: legacy install created before content receipts were introduced

An update is staged and security-scanned on the same filesystem before the
installed directory is atomically replaced. Enabled services are reconciled
through the host agent; disabled and one-shot CLI extensions remain disabled.
Existing service configuration is preserved, while new default config files
may be added when they do not already exist. Those newly added defaults are
also preserved if the definition is rolled back.

Local definition changes are never overwritten without an explicit
confirmation. The previous definition is retained as a single rollback backup,
and the portal exposes **Rollback** after a successful update. Update and
rollback replace extension definitions only: service data, Docker volumes,
secrets, and existing configuration remain in place.

## Custom Compose Overrides

An owner can add `docker-compose.override.yml` in the installation directory.
ODS resolves and scans a newly added override before including it in subsequent
start or restart commands, even when the saved `.compose-flags` predates it.

Overrides must pass the resolver's extension-content checks. In particular,
they cannot redeclare protected built-in service names such as `n8n`,
`dashboard-api` or `llama-server`. The former example that put
`profiles: [disabled]` on `n8n` or `perplexica` in this file is rejected by those
checks; use extension selection instead. A rejected override is omitted and the
command prints a warning explaining why.

## Checking What's Running

```bash
ods status
docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"
```

## See Also

- [Extension authoring](development/EXTENSIONS.md) - Manifest, Compose and recipe requirements
- [Windows credential projection](operations/WSL-LIFECYCLE.md#extension-manager-credential-projection) - Manager-owned API-key refresh
- [../QUICKSTART.md](../QUICKSTART.md) - Installation guide
- [../.env.example](../.env.example) - Configuration reference
