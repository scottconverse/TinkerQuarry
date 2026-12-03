# Preservation inventory

The candidate's product code and original commits are already retained by
[PR #39](https://github.com/scottconverse/TinkerQuarry/pull/39).
The earlier change sets are on `main` through
[#37](https://github.com/scottconverse/TinkerQuarry/pull/37) and
[#38](https://github.com/scottconverse/TinkerQuarry/pull/38).
Older bore and adapter checkouts showed no worktree changes; the candidate
showed a `Cargo.toml` status flag but no content diff. The handoff doesn't
modify any existing product file.

| Included | Purpose |
| --- | --- |
| [Start here](README.md), [release observations](RELEASE-BLOCKER.md), [reproduce](REPRODUCE.md) | Candidate and publication status, hold instructions, event timeline, diagnosis, prerequisites, and restart order. |
| [`reports/`](reports/) | Standalone historical reports covering the bore fix, independent geometry, broad benchmark, adapter prototype and real checks, GUI edit, 0.53 compatibility, policy, and parked scope. Later decisions and release corrections supersede older claims. |
| [`results/`](results/) | Filtered phase-1, breadth, benchmark and metrology manifests/results, desktop verdict, and the tighter-chord thread sample. Numeric results and applicable provenance retained; volatile streams and operator identifiers omitted. |
| [`harness/`](harness/) | Reviewed plain-text source and inputs from the plate, resolver, breadth, benchmark, v3 metrology and compatibility packages; adapter real-engine source and local-only metrology configs/helpers and bore diagnostics. Host defaults are replaced by explicit scratch and input locations. |

Excluded: raw private transcripts and operator data, local credentials or
settings, screenshots/profiles, raw command logs and API captures, archives
and opaque CAD/mesh exports, installers, native tools, build caches and
virtual environments, and unrelated tooling work. Reports and curated
results preserve technical findings from these materials. Harnesses regenerate
test geometry; use upstream provenance to obtain external tools.
Older metrology archive revisions are superseded by v3. Bore and licence
patches are historical duplicates of landed changes; use the GitHub commits
and their review history. No raw patch needs to be applied to this checkout.

## Archival push scope

Use only `handoff/v1.5.2-replacement`, not a PR branch. At preparation time
CI's `push` filter was `main`; the release-gate push filter was `v*` tags.
Other repository workflows were scheduled or manually dispatched, and
Pages published from `main:/docs`. No workflow or branch rule was changed;
no skip marker, new PR, tag, dispatch, or main push is needed.
