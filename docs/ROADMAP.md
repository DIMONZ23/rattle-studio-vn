# Roadmap — 05/01/2027
1. Core runner and outcome model: execute actual trusted local commands without shell interpolation; timeout, cancellation, bounded output. Unit and process integration tests.
2. Workspace and adapter registry: explicit trusted project paths, framework-specific test commands with distinct result labels (Node/Vue, .NET, Java/Spring as tooling permits; Rattle separate).
3. Rattle adapter: pin upstream 3237c1496bb7566637d2bacf51c67d8c984d4e56, check prerequisites, real proof pipeline, reject unproved/partial results as verified. Benchmark baseline and incremental verification. Upstream build may require a suitably resourced Linux host.
4. API, job queue, resource limits and cancellation; integration tests. Localhost only, trusted workspaces only.
5. Vue 3 + Vite Studio: editor/workspaces, job status, diagnostics, performance dashboard. UI/E2E checks.
6. Packaging, regression, docs and release audit. Only report proof verification when the real upstream checker establishes the intended scope. No artificial success. 
No existing corporate NAM files, credentials or data are used. Store per-module reports under docs/reports. 

