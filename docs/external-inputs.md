# External inputs

Machine-readable intake: `artifacts/external_inputs_report.json`.

Phase-5 repositories (Hydra, EchoGraph, CacheMind, Aegis-MCP) were searched for
on 2026-10-03: workspace siblings, `/repos`, `C:\repos`, env pointers, compose
mounts, git remotes/submodules. **None found.** There is no git repo here at all.

Consequence: no adapter integration was implemented (spec §0 rule 6 forbids
inventing their APIs). The stable port boundary stands; builtin fallbacks serve
traffic; every adapter reports `degraded: true` with
"Adapter contract prepared; external integration pending repository access."
Contract tests prove the fallback behavior. To integrate later: mount a repo,
read its real interface, implement against it, add integration tests — the
contract already dictates the shape.

k6 is not installed: no k6 evidence exists or is claimed. The Python throughput
test (`tests/load/`) is the bounded-load evidence that does exist.
