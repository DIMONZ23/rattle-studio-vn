# Rattle Studio VN
Local-first verification and test orchestration for multiple frameworks. Vietnamese UI and documentation; original Rattle syntax is retained.

This independent project integrates with upstream Rattle/AnTT (https://github.com/anthropics/rattle). Rattle is a research preview, not security audited. This workspace is only for trusted local code. A test pass is not a formal proof. A partial or unproved run cannot be reported as verified.

## Branch workflow
- Start every feature from the latest `dev`.
- Keep individual feature branches; commit and push only after their checks pass.
- Merge into `dev` after verification.
- January 5, 2027 target: reviewed `main` and release tag; report actual test results and unresolved limitations.

## Development
.NET 8 and Node 22 are the initial local tooling. The Rattle integration requires compatible x86-64 Linux, AVX2, WSL2 or a Linux host, upstream compiler and libraries; a verified bootstrap is not yet available on this machine.
See `docs/ROADMAP.md` and each module's report.

