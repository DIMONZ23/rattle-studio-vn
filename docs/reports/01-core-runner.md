# Module 01 — Core Process Runner
Date: 2026-12-30 (ICT)
Branch: feature/01-core-runner (from dev)
## Changes
- Core command runner launches actual processes without shell interpolation, captures stdout/stderr with size limits, and distinguishes completion, timeout, cancellation and startup failure.
- Added an isolated console test entry point and PowerShell/Bash test scripts. No external package restore is needed beyond the .NET 8 SDK.
## Actual test result
Command: dotnet run --project tests/RattleStudio.Core.Tests/RattleStudio.Core.Tests.csproj -c Release
Environment: Windows, .NET SDK 8.0.200.
| Test | Result |
|---|---|
| Real process exit and exact arguments | PASS |
| Nonzero exit is not success | PASS |
| Bounded stdout and stderr | PASS |
| Timeout stops long command | PASS |
| Cancelled command | PASS |
| Already cancelled does not launch | PASS |
| Missing executable fails honestly | PASS |
| Invalid working directory rejected | PASS |
TOTAL 8 PASS 8 FAIL 0.
## Limitations
This is process execution infrastructure, not the Rattle compiler or a security sandbox. No formal proof was performed. Rattle upstream build is still pending: Windows machine has 20 logical CPUs, 31.82 GiB RAM, WSL not installed; upstream requires compatible x86-64 Linux and approximately 32 GiB RAM for bootstrap. No NAM data was accessed or copied.
