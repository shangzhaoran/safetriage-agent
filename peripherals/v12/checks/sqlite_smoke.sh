#!/usr/bin/env bash
# Linux: the C# code uses system SQLite for this test only. DPAPI requires Windows.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mcs -r:System.Web.Extensions -r:System.Security -define:PORTABLE_TEST \
    -out:"$work/ArchiveTest.exe" desktop/Archive.cs desktop/ArchiveTest.cs
mono "$work/ArchiveTest.exe"
mcs -r:System.Web.Extensions -r:System.Security -define:PORTABLE_TEST \
    -out:"$work/Loop.exe" desktop/Archive.cs checks/SQLiteLoop.cs
python checks/durable_smoke.py --loop "$work/Loop.exe" "$@"
python checks/batch_limits.py --loop "$work/Loop.exe" "$@"
