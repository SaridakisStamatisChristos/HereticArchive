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
