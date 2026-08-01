# Changelog

## 1.31.0

- Made `tnsping` an explicit alias for the canonical `listener` mode.
- Retained both mode names in `--help` and `--list-modes` for legacy compatibility.
- Removed the duplicate `tnsping` dispatcher entry and added alias regression tests.

## 1.30.0

- Added `--list-modes`, which lists every supported monitoring mode by category and exits without requiring `--mode` or `--host`.
- Centralized parser mode choices in categorized mode metadata.
- Added regression tests for mode listing and category completeness.

## 1.29.0

- Added `-V` and `--version`.
- Version output no longer requires `--mode` or `--host`.
- Added regression tests for both version options.

## 1.28.0

- Added `goldengate` mode using the Oracle GoldenGate `GG_LAG` heartbeat view.
- Added automatic heartbeat-view discovery, lag and heartbeat-age thresholds, performance data, tests, privileges, and Nagios examples.
- Returns OK with a clear message when GoldenGate heartbeat monitoring is not configured.

## 1.27.0

- Added `services_latency` mode using `V$SERVICEMETRIC` to report current per-service database time per call and call rate.
- Added `sql_plan` mode using `DBA_SQL_PLAN_BASELINES` to detect disabled baselines and accepted plans that cannot be reproduced.
- Added parser validation, dispatch, debug output, performance data, tests, privileges, and Nagios examples.

## 1.26.0

- Added `resource_limits` mode using `V$RESOURCE_LIMIT` for remaining positive numeric limits not covered by the dedicated sessions, processes, and transactions modes.
- Added `sql_profiles` mode using `DBA_SQL_PROFILES` to report profiles that are not enabled.
- Added parser validation, dispatch, debug output, performance data, tests, privileges, and Nagios examples.

## 1.24.0

- Added `cdb` mode using `V$DATABASE`, `V$INSTANCE`, and `V$CONTAINERS` to validate container-database identity and root health.
- Added `scheduler_windows` mode using `DBA_SCHEDULER_WINDOWS` to report enabled, active, and misconfigured windows.
- Added parser validation, dispatch, debug output, performance data, tests, privileges, and Nagios examples.

## 1.23.0

- Added `top_waits` mode using current non-idle waits from `V$SESSION`.
- Added `pdb` mode using `V$PDBS` to detect mounted, closed, or restricted pluggable databases.
- Added parser validation, dispatch, debug output, performance data, tests, privileges, and Nagios examples.

## 1.22.0

- Added `archive_dest` mode with per-destination status and Oracle error details from `V$ARCHIVE_DEST_STATUS`.
- Added `active_sessions` mode using `V$SESSION`, including the five longest-running active user sessions.
- Added parser validation, dispatch, debug output, performance data, tests, privileges, and Nagios examples.


## 1.21.0

- Added `filesystem` mode for explicitly supplied local filesystem paths.
- Added `asm_disk` mode using `V$ASM_DISK_STAT`.
- Added parser validation, dispatch, performance data, tests, privileges, and Nagios examples.
- Clarified that filesystem mode must execute on a host that can see the checked paths.


## 1.20.0

- Added `dictionary_errors` mode using `DBA_REGISTRY`.
- Added `segment_growth` mode using AWR segment statistics for the previous 24 hours.
- Documented the Oracle Diagnostics Pack licensing requirement for segment-growth monitoring.
- Added parser validation, dispatch, debug output, performance data, tests, privileges, and Nagios examples.


## 1.19.0

- Added `datafile_status` mode using `V$DATAFILE` and `V$RECOVER_FILE`.
- Added `stale_statistics` mode using `DBA_TAB_STATISTICS`.
- Added parser validation, dispatch, debug output, performance data, tests, privileges, and Nagios examples.


## 1.15.0

- Added `--mode fra_files` using `V$RECOVERY_AREA_USAGE`.
- Added `--mode patches` using `DBA_REGISTRY_SQLPATCH`.
- Added documentation, privileges, Nagios command definitions, performance data, debug output, and tests.

## 1.13.0

- Added `--mode services` using `V$SERVICES`.
- Added `--mode asm_rebalance` using `V$ASM_OPERATION`.
- Added documentation, privilege grants, Nagios command definitions, performance data, debug output, and tests.

## 1.12.0

- Added `--mode io` using `V$IOSTAT_FILE`.
- Added `--mode rac` using `GV$INSTANCE` and `GV$ACTIVE_SERVICES`.
- Added documentation, privileges, command definitions, perfdata, debug output, and tests.

## 1.11.0

- Added `--mode alerts` using `V$DIAG_ALERT_EXT`.
- Added `--mode redo` using `V$SYSMETRIC`, `V$LOG_HISTORY`, and `V$LOG`.
- Added documentation, privileges, Nagios command definitions, perfdata, debug output, and tests.

## 1.10.0

- Added `--mode instance` using `V$INSTANCE` and `V$DATABASE`.
- Added `--mode jobs` using Oracle Scheduler dictionary views.
- Added parser validation, command definitions, privilege guidance, perfdata, debug output, and tests.

## 1.9.0

- Added `--mode temp` using `V$TEMP_SPACE_HEADER`.
- Added `--mode undo` using `DBA_UNDO_EXTENTS` and `V$UNDOSTAT`.
- Added per-tablespace perfdata, documentation, privileges, command definitions, and tests.

## 1.8.0

- Added `--mode processes` using `V$RESOURCE_LIMIT`.
- Added `--mode transactions` using `V$RESOURCE_LIMIT`.
- Refactored the existing sessions logic into a shared resource-limit helper.
- Added command definitions, documentation, privileges, perfdata, and tests.

## 1.7.0

- Added `--mode asm` using `V$ASM_DISKGROUP_STAT`.
- Added capacity thresholds, offline-disk and disk-group-state checks.
- Added per-disk-group perfdata, documentation, privileges, examples, and tests.

## 1.6.0

- Added `--mode dataguard` using `V$DATABASE` and `V$DATAGUARD_STATS`.
- Added `--mode wait_events` using current non-idle waits from `V$SESSION`.
- Added interval parsing, default thresholds, perfdata, privileges, examples, and mocked execution tests.

## 1.5.0

- Added `--mode backup` using `V$RMAN_BACKUP_JOB_DETAILS`.
- Added `--mode invalid_objects` using `DBA_OBJECTS`.
- Added thresholds, perfdata, debug output, privileges, examples, and mocked execution tests.

## 1.4.0

- Added `--mode pga` using `V$PGASTAT`.
- Added `--mode sga` using `V$SGASTAT`.
- Added thresholds, perfdata, debug output, privileges, examples, and mocked execution tests.

## 1.3.0

- Added `--mode archive` using `V$ARCHIVE_DEST_STATUS`.
- Added `--mode flash_recovery` using `V$RECOVERY_FILE_DEST`.
- Added default thresholds, perfdata, debug output, privileges, examples, and mocked execution tests.

## 1.2.0

- Added `--mode blocking` using `V$SESSION`.
- Added `--mode locks` using `V$LOCK`.
- Added default count thresholds, perfdata, debug output, privileges, examples, and execution-level tests.

## 1.1.0

- Added `--mode sessions`.
- Reports current sessions, configured session limit, percentage used, and high-water mark.
- Added default thresholds of 80% warning and 90% critical.
- Added perfdata for current and high-water session counts and percentages.
- Documented the required `SELECT` privilege on `SYS.V_$RESOURCE_LIMIT`.

## 1.0.0

- Renamed the project from `check_oracle_sql` to `check_oracle`.
- Renamed the executable from `check_oracle_sql.py` to `check_oracle`.
- Updated installer paths, command definitions, examples, documentation, and tests.
- Removed the Python file extension from the installed executable because the implementation language is not part of the plugin interface.
- No compatibility wrapper was retained because the plugin had no existing users.

## 0.4.7

- Replaced the implicit SQL-mode fall-through in `main()` with an explicit mode-to-handler dispatch table.
- Added a defensive `RuntimeError` for parser/dispatcher inconsistencies.
- Added regression coverage ensuring every parser mode has a registered handler.

## 0.4.6

- Tablespace status output now shows the five highest-utilization tablespaces by default.
- Added `--top N` to control the number of tablespaces shown in the status summary.
- Added `--top 0` to suppress the summary list while retaining complete perfdata.
- Perfdata continues to include every included tablespace, independent of `--top`.


## 0.4.3

- Replaced generic `SID` placeholders with `SERVICE_NAME`.
- Added documentation explaining the distinction between Oracle service names and legacy SIDs for backward compatibility.


## 0.4.2

- Replaced environment-specific service name examples with generic `SID`.


## 0.4.1

- Replaced environment-specific hostnames in documentation examples with `oracle.example.com`.
- Added a complete Oracle privilege matrix and least-privilege grant guidance.
- Added multitenant CDB/PDB grant instructions and `ORA-00942` troubleshooting.
- Added `docs/oracle-privileges.md` to the build package.


## 0.4.0

- Added built-in `--mode cache` using `V$SYSSTAT`.
- Added built-in `--mode tablespace` using `DBA_TABLESPACE_USAGE_METRICS`.
- Added optional `--tablespace NAME` filtering.
- Added mode-specific default warning and critical thresholds.
- Added debug output and performance data for both modes.


## 0.3.3

- Added `--password` for command-line passwords.
- Added `--password-stdin` for reading a password from standard input.
- Require exactly one password source for `connect` and `sql`.
- Reject all credential options in `listener` and `tnsping`.
- Reject `--password-stdin` together with `--query -`.
- Debug output reports the password source but never the password.

## 0.3.2

- Rejects `--username` and `--password-file` with `--mode listener` and `--mode tnsping`.
- Invalid mode-specific options now return `ORACLE UNKNOWN` before DNS or TCP connection attempts.

## 0.3.0

- Added `--debug` as an alias for `--debug-level 2`.
- Added SQL `--debug-level` values 0 through 3.
- Added `--debug-rows` with a default limit of 25 rows.
- Added formatted column headers and multi-row result output.
- Escapes embedded CR, LF, and tab characters in debug tables.
- Multi-row SQL still returns UNKNOWN after diagnostic output.
- Preserved the existing `--mode` interface.

## 1.17.0

- Added `memory` mode using `V$SGA` and `V$PGASTAT`.
- Added `fra_restore_points` mode using `V$RESTORE_POINT`.
- Added parser, dispatch, performance data, debugging, documentation, privileges, and tests.

## 1.25.0

- Added `audit_growth` mode using `UNIFIED_AUDIT_TRAIL`.
- Added `flashback` mode using `V$DATABASE` and `V$FLASHBACK_DATABASE_LOG`.
- Added tests, privileges, command examples, debug output, and performance data.
