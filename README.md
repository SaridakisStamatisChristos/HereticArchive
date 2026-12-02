# Heretic Archive

Independent historical preservation of the original Heretic repository and its continuation. This is an archival project, not an official upstream or a claim of authorship.

## Provenance

| Source | Upstream | Default branch | Archive entry branch |
| --- | --- | --- | --- |
| Original (archived) | [p-e-w/heretic](https://github.com/p-e-w/heretic) | `master` | `heretic-original` |
| Continuation | [Vinay-Umrethe/heretic](https://github.com/Vinay-Umrethe/heretic) | `master` | `heretic-continuation` |

## Preservation policy

The `main` branch holds archival administration only. The preservation workflow copies original Git objects without rewriting commits, preserving authorship, history, source files, copyright notices and licenses. When native branch import is authorized, upstream heads are stored under `archive/original/` and `archive/continuation/`; tags under the corresponding `original/` and `continuation/` tag namespaces. Entry branches point at the captured upstream default-branch commits. Existing archive refs are never force-updated.

The preservation workflow first creates complete Git bundles of both upstreams and publishes them as permanent [release assets](https://github.com/SaridakisStamatisChristos/HereticArchive/releases), with SHA-256 checksums and ref manifests. It downloads the published files, restores each into a clean mirror, runs Git object integrity checks, and compares every captured branch and tag ID. No upstream code, tests or workflows are executed.

Native branch import is a separate optional operation: GitHub's built-in Actions token cannot introduce upstream workflow files. To enable exact native branch and tag import, configure a repository secret named `ARCHIVE_PUSH_TOKEN` (or `HERETICARCHIVE`) with a repository-scoped GitHub token authorized for Contents and Workflows write access, then manually run the preservation workflow. Never paste the token into chat or source code. If the secret is absent, a green run certifies release-bundle preservation only, not native branch import.

## Restore offline

Download the two `.bundle` files, the `.refs` manifests and `SHA256SUMS` from a verified release. Use `git clone --mirror original.bundle original.git` and `git clone --mirror continuation.bundle continuation.git` to restore the complete Git histories. Run `git -C original.git fsck --full` and the corresponding command for the continuation. Compare refs with the provided manifests.

Original licenses apply to the preserved code; consult each captured upstream LICENSE file. This archive does not copy GitHub issues, discussions, pull-request metadata, external dependencies, LFS objects or separately uploaded release assets. Git submodule repositories, if present, remain separate.

In memory of the original author and with respect for the work of all contributors.

## Import status

See [Actions](https://github.com/SaridakisStamatisChristos/HereticArchive/actions) and [branches](https://github.com/SaridakisStamatisChristos/HereticArchive/branches). Bundle preservation and native branch import are separately reported in the workflow summary.

## Grimoire metadata archive

The separate [Grimoire preservation workflow](https://github.com/SaridakisStamatisChristos/HereticArchive/actions/workflows/grimoire.yml) discovers publicly accessible model repositories using the original collector's `heretic` and `reproducible` tags. It archives the unchanged `reproduce/reproduce.json` files at pinned source revisions, preserving attribution and reported licenses in an index. The workflow never loads models or executes upstream code. Gated models and GGUF repositories are excluded, missing files and failures are recorded, and no model weights are downloaded. Each snapshot is retained in a separate release with SHA-256 checksums and an independent restore test. A partial snapshot is explicitly reported if unresolved collection errors remain. Older snapshots are not overwritten. No personal access token or Hugging Face login is required. The published index is the authoritative record of coverage; the archive cannot recover previously deleted or inaccessible manifests.

### Expanded catalogue

The [expanded collection workflow](https://github.com/SaridakisStamatisChristos/HereticArchive/actions/workflows/grimoire-expanded.yml) takes the verified first snapshot as its baseline and unions its 723 model IDs with current discovery results. It inspects all categories, captures publicly accessible model cards, manifests and small configuration files at pinned revisions, records file inventories and source-reported base-model relationships, and deduplicates captured bytes by SHA-256. It searches up to 20 recent historical revisions for missing manifests (3 for GGUF derivatives), plus up to 10 manifest-related commits, stopping when a recoverable manifest is found. Gated files are not accessed with credentials. Historical recovery is bounded, not exhaustive; restricted, missing, oversized or failed files are recorded explicitly. Separate releases contain the original baseline index, expanded catalogue, content-addressed blobs and checksums, verified by an independent restore. No weights are downloaded and the original archive branches remain untouched.
