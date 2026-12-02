# Heretic Archive

Independent historical preservation of the original Heretic repository and its continuation. This is an archival project, not an official upstream or a claim of authorship.

## Provenance

| Source | Upstream | Default branch | Archive entry branch |
| --- | --- | --- | --- |
| Original (archived) | [p-e-w/heretic](https://github.com/p-e-w/heretic) | `master` | `heretic-original` |
| Continuation | [Vinay-Umrethe/heretic](https://github.com/Vinay-Umrethe/heretic) | `master` | `heretic-continuation` |

## Preservation policy

The `main` branch holds archival administration only. The import workflow copies original Git objects without rewriting commits, preserving authorship, history, source files, copyright notices and licenses. Upstream heads are stored under `archive/original/` and `archive/continuation/`; tags under the corresponding `original/` and `continuation/` tag namespaces. Entry branches point at the captured upstream default-branch commits. Existing archive refs are never force-updated.

The import verifies captured reference IDs against destination references and runs Git object integrity checks. An archive is considered populated only after the workflow succeeds and the refs are verified. No upstream code, tests or workflows are executed by the import.

Original licenses apply to the preserved code; consult each captured upstream LICENSE file. This archive does not copy GitHub issues, discussions, pull-request metadata, external dependencies, LFS objects or separately uploaded release assets. Git submodule repositories, if present, remain separate.

In memory of the original author and with respect for the work of all contributors.

## Import status

See [Actions](https://github.com/SaridakisStamatisChristos/HereticArchive/actions) and [branches](https://github.com/SaridakisStamatisChristos/HereticArchive/branches). The archive is not complete until import verification succeeds.
