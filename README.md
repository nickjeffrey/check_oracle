# check_oracle 1.31.0

Modern Oracle Database monitoring plugin for Nagios-compatible monitoring systems, implemented in Python with `python-oracledb` Thin mode.

## Version and mode discovery

Display the installed plugin version without providing database connection arguments:

```bash
/opt/check_oracle/bin/check_oracle --version
/opt/check_oracle/bin/check_oracle -V
```

Output:

```text
check_oracle 1.31.0
```

List all supported monitoring modes without providing connection arguments:

```bash
/opt/check_oracle/bin/check_oracle --list-modes
```

The output groups modes by operational category, making the complete inventory easier to browse than the `--help` usage line.

> **Project history:** `check_oracle` is a modern Python Oracle monitoring plugin for Nagios-compatible systems. It replaces the earlier development name `check_oracle_sql`; the rename occurred before any production users existed, so no compatibility wrapper is included.

Nagios plugin using `python-oracledb` Thin mode.

## Modes

- `--mode listener` or `--mode tnsping`: TCP listener reachability
- `--mode connect`: Oracle login plus `SELECT 1 FROM dual`
- `--mode sessions`: current session utilization and high-water mark
- `--mode instance`: instance and database availability state
- `--mode jobs`: Oracle Scheduler failures and job-state summary
- `--mode backup`: age of the most recent successful RMAN backup
- `--mode invalid_objects`: count invalid database objects
- `--mode dataguard`: database role, standby open mode, and transport/apply lag
- `--mode wait_events`: current user sessions waiting on non-idle events
- `--mode fra_files`: Fast Recovery Area usage by recovery file type
- `--mode patches`: Oracle SQL patch registry and unsuccessful patch actions
- `--mode dictionary_errors`: non-VALID database components in the Oracle registry
- `--mode segment_growth`: largest and total segment growth during the previous 24 hours
- `--mode filesystem`: local filesystem utilization for explicitly supplied paths
- `--mode asm_disk`: individual ASM disk state and header health
- `--mode archive_dest`: detailed status and errors for each enabled archive destination
- `--mode active_sessions`: current active user-session count and longest-running sessions
- `--mode resource_limits`: utilization of remaining numeric Oracle resource limits
- `--mode sql_profiles`: SQL profiles that are disabled or otherwise not enabled
- `--mode services_latency`: current database time per call by Oracle service
- `--mode sql_plan`: disabled or non-reproducible accepted SQL plan baselines
- `--mode cache`: database buffer-cache hit ratio
- `--mode tablespace`: worst tablespace usage, or one selected tablespace
- `--mode sql`: approved `SELECT` or `WITH` query

## Password sources

The `connect`, `sessions`, `cache`, `tablespace`, and `sql` modes require `--username` and exactly one password source:

- `--password PASSWORD`: convenient for testing, but visible in process listings and possibly shell history
- `--password-file FILE`: recommended for Nagios production checks
- `--password-stdin`: reads the first line of standard input

Supplying zero or multiple password sources returns `ORACLE UNKNOWN`. Passwords are never printed in debug output. Debug output identifies only the authentication method.

`--password-stdin` cannot be combined with `--query -` because both would consume standard input.

Examples:

```bash
check_oracle --mode connect --host oracle.example.com --port 1526 \
  --service SERVICE_NAME (formerly referred to as the Oracle SID in legacy single-instance deployments) --username nagios --password 'secret'
```

```bash
printf '%s\n' "$ORACLE_SECRET" | check_oracle --mode connect \
  --host oracle.example.com --port 1526 --service SERVICE_NAME --username nagios \
  --password-stdin
```

```bash
check_oracle --mode sql --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios \
  --password-file /opt/check_oracle/etc/oracle.pass \
  --query 'SELECT 1 FROM dual'
```

The `listener` and `tnsping` modes reject `--username`, `--password`, `--password-file`, and `--password-stdin`.

## Debugging

`--debug`, `--debug-level`, and `--debug-rows` are global options.

- `--debug` is equivalent to `--debug-level 2`
- `--debug-level 0`: normal Nagios output
- `--debug-level 1`: basic connection/query details
- `--debug-level 2`: detailed socket, database-session, or SQL result output
- `--debug-level 3`: driver and timing details
- `--debug-rows N`: caps displayed list/result rows; default 25

## Installation

Run `install.sh` as root. It creates `/opt/check_oracle/venv`, installs `python-oracledb`, and copies the package files. The production password file should normally be owned by `root:nagios` and mode `0640`.




> **Note:** The plugin uses the `--service` parameter and expects an Oracle
> **service name (SERVICE_NAME)**. Older Oracle documentation may refer to a
> **SID**. In many legacy single-instance databases the SID and service name
> are the same, but in modern Oracle deployments (especially multitenant
> CDB/PDB environments) they are often different. Unless you have a specific
> reason to connect by SID, use the database service name.

## Oracle privileges

Use a dedicated Oracle monitoring account and grant only the privileges required
by the enabled checks. The plugin does not require DBA privileges,
`SELECT ANY DICTIONARY`, or `SELECT_CATALOG_ROLE`.

### Required privileges by mode

| Mode | Oracle access required |
|---|---|
| `listener` | None; performs a TCP connection only |
| `tnsping` | None; currently performs the same TCP reachability check as `listener` |
| `connect` | `CREATE SESSION`; executes `SELECT 1 FROM dual` |
| `sessions` | `CREATE SESSION` and `SELECT` on `SYS.V_$RESOURCE_LIMIT` |
| `cache` | `CREATE SESSION` and `SELECT` on `SYS.V_$SYSSTAT` |
| `tablespace` | `CREATE SESSION` and `SELECT` on `SYS.DBA_TABLESPACE_USAGE_METRICS` |
| `sql` | `CREATE SESSION` plus the object privileges required by the supplied query |

Example least-privilege grants:

```sql
GRANT CREATE SESSION TO nagios;
GRANT SELECT ON SYS.V_$SYSSTAT TO nagios;
GRANT SELECT ON SYS.DBA_TABLESPACE_USAGE_METRICS TO nagios;
```

Grant access to the underlying `SYS.V_$SYSSTAT` object rather than attempting
to grant access to the `V$SYSSTAT` public synonym.

In an Oracle multitenant environment, apply the grants in the same container
reached by the monitored service. Confirm the connection context with:

```sql
SELECT
    SYS_CONTEXT('USERENV', 'DB_NAME')      AS database_name,
    SYS_CONTEXT('USERENV', 'CON_NAME')     AS container_name,
    SYS_CONTEXT('USERENV', 'SERVICE_NAME') AS service_name,
    SYS_CONTEXT('USERENV', 'SESSION_USER') AS session_user
FROM dual;
```

Administrators can verify the object grants with:

```sql
SELECT
    owner,
    table_name,
    privilege
FROM dba_tab_privs
WHERE grantee = 'NAGIOS'
  AND owner = 'SYS'
  AND table_name IN (
      'V_$SYSSTAT',
      'DBA_TABLESPACE_USAGE_METRICS'
  )
ORDER BY owner, table_name;
```

An `ORA-00942: table or view does not exist` error from `cache` or `tablespace`
usually means the monitoring account lacks the required direct object grant, or
the grant was made in a different CDB/PDB container.

See [`docs/oracle-privileges.md`](docs/oracle-privileges.md) for detailed
granting, verification, and troubleshooting guidance.



## Blocking mode

`--mode blocking` counts sessions whose `V$SESSION.BLOCKING_SESSION_STATUS`
is `VALID`. It also reports the number of distinct blocker sessions and the
longest current wait.

Default thresholds are warning above 0 blocked sessions and critical above 5:

```bash
check_oracle --mode blocking \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Use `--warning` and `--critical` to override the defaults.

## Locks mode

`--mode locks` counts outstanding lock requests from `V$LOCK` where
`REQUEST > 0`. It also reports the longest outstanding request time.

Default thresholds are warning above 0 requests and critical above 5:

```bash
check_oracle --mode locks \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## Sessions mode

Sessions mode reads `V$RESOURCE_LIMIT` for the `sessions` resource. It evaluates
the current session count as a percentage of `LIMIT_VALUE` and also reports the
session high-water mark. The check is instance-specific when connected to a RAC
database because it reads `V$RESOURCE_LIMIT`, not `GV$RESOURCE_LIMIT`.

Default thresholds are warning at 80% and critical at 90%:

```bash
check_oracle --mode sessions --host oracle.example.com --port 1526 \
  --service ORCLPDB1 --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Custom thresholds:

```bash
check_oracle --mode sessions --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass \
  --warning 75 --critical 85
```

Required privilege:

```sql
GRANT SELECT ON SYS.V_$RESOURCE_LIMIT TO nagios;
```

## Cache mode

Cache mode reads `V$SYSSTAT` and calculates the database buffer-cache hit ratio.
The monitoring account needs a direct `SELECT` grant on `SYS.V_$SYSSTAT`.

Defaults:

- warning below 90% (`--warning 90:`)
- critical below 80% (`--critical 80:`)

```bash
check_oracle --mode cache --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios --password-file oracle.pass
```

## Tablespace mode

Tablespace mode evaluates every included tablespace, determines status from the
highest utilization, and emits perfdata for every included tablespace.

Defaults:

- warning above 80% (`--warning 80`)
- critical above 90% (`--critical 90`)
- show the top five tablespaces in the human-readable status (`--top 5`)

### Oracle dictionary view

By default, tablespace mode reads `DBA_TABLESPACE_USAGE_METRICS`. The monitoring
account needs a direct `SELECT` grant on
`SYS.DBA_TABLESPACE_USAGE_METRICS`.

```bash
check_oracle --mode tablespace --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios --password-file oracle.pass
```

Check one tablespace:

```bash
check_oracle --mode tablespace --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios --password-file oracle.pass \
  --tablespace USERS
```

### DBA-approved restricted view

Use `--tablespace-view` when the monitoring account can query a restricted view
instead of `DBA_TABLESPACE_USAGE_METRICS`:

```bash
check_oracle --mode tablespace --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios --password-file oracle.pass \
  --tablespace-view NAGIOS_TBLSPC_USAGE_VW
```

The view must expose these columns:

- `TABLESPACE_NAME`
- `USED_PCT`

Additional columns are permitted. `DATABASE_NAME` and `SERVER_NAME` are required
only when the corresponding filters are used.

Restrict the view to one database and server:

```bash
check_oracle --mode tablespace --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios --password-file oracle.pass \
  --tablespace-view NAGIOS_TBLSPC_USAGE_VW \
  --database DATABASE_NAME \
  --server SERVER_NAME
```

Database and server matching is case-insensitive and uses Oracle bind variables.

### Excluding tablespaces

`--exclude-tablespace` may be repeated and works with either the Oracle
dictionary view or a custom restricted view:

```bash
check_oracle --mode tablespace --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios --password-file oracle.pass \
  --tablespace-view NAGIOS_TBLSPC_USAGE_VW \
  --exclude-tablespace TEMP \
  --exclude-tablespace TEST_TS
```

`--tablespace` cannot be combined with `--exclude-tablespace`.

### Top-N status summary

The human-readable status shows the five highest-utilization tablespaces by
default:

```text
ORACLE WARNING - top 5 of 12 tablespace(s): USERS=85%, SYSTEM=78%, SYSAUX=74%, APP_DATA=69%, TEMP=61% | ...
```

Adjust the number with:

```text
--top N
```

For example, `--top 10` displays the ten highest-utilization tablespaces. Use
`--top 0` to suppress the list and show only the number checked.

The `--top` value affects only the human-readable summary. Every included
tablespace is still evaluated, and perfdata is emitted for every included
tablespace.

Example with filters and a custom top count:

```bash
check_oracle --mode tablespace --host oracle.example.com --port 1526 \
  --service SERVICE_NAME --username nagios --password-file oracle.pass \
  --tablespace-view NAGIOS_TBLSPC_USAGE_VW \
  --database DATABASE_NAME \
  --exclude-tablespace TEMP \
  --top 10 \
  --warning 80 \
  --critical 90
```

With `--debug-level 2`, tablespace mode displays up to `--debug-rows` rows.


## Archive mode

`--mode archive` checks active destinations in `V$ARCHIVE_DEST_STATUS`. It
counts destinations with an Oracle-reported error or `STATUS='ERROR'`, and
reports the valid and active destination totals.

Defaults:

- warning when at least one destination has an error
- critical when more than one destination has an error

```bash
check_oracle --mode archive \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## Flash recovery mode

`--mode flash_recovery` checks fast recovery area utilization using
`V$RECOVERY_FILE_DEST`.

Defaults:

- warning at 80% used
- critical at 90% used

The output also includes the configured quota, reclaimable space, file count,
and performance data. If no fast recovery area is configured, the check
returns `UNKNOWN`.

```bash
check_oracle --mode flash_recovery \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```



## PGA mode

`--mode pga` compares `total PGA allocated` from `V$PGASTAT` with the
`aggregate PGA target parameter`. Defaults are warning at 80% and critical at
100%. Output also includes maximum PGA allocation and the cumulative over-allocation count.

```bash
check_oracle --mode pga --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## SGA mode

`--mode sga` calculates aggregate free SGA memory from `V$SGASTAT`. Defaults
are warning below 10% free and critical below 5% free, represented as Nagios
ranges `10:` and `5:`. Because Oracle may deliberately consume memory for
caches, tune these thresholds for the database workload and memory-management configuration.

```bash
check_oracle --mode sga --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## Backup mode

`--mode backup` uses `V$RMAN_BACKUP_JOB_DETAILS` to measure the age, in hours,
of the most recent successful RMAN backup job. It also reports failed or
incomplete jobs started during the previous 24 hours.

Defaults:

- warning when the latest successful backup is older than 24 hours
- critical when it is older than 48 hours

If no successful RMAN job is present in the view, the check returns CRITICAL.

```bash
check_oracle --mode backup \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## Invalid objects mode

`--mode invalid_objects` counts objects in `DBA_OBJECTS` with `STATUS='INVALID'`.
Recycle-bin objects whose names begin with `BIN$` are excluded.

Defaults:

- warning above zero invalid objects
- critical above ten invalid objects

```bash
check_oracle --mode invalid_objects \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## Data Guard mode

`--mode dataguard` reads `V$DATABASE` and `V$DATAGUARD_STATS`. On a physical
standby, status is based on the greater of transport lag and apply lag.
Defaults are warning at 300 seconds and critical at 900 seconds. The check also
returns `CRITICAL` if a standby is neither mounted nor open read-only.

On a primary database, the mode reports database role, open mode, protection
mode, and switchover status without applying standby-lag thresholds.

```bash
check_oracle --mode dataguard \
  --host standby.example.com --service STBY \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## Wait events mode

`--mode wait_events` counts user sessions currently in `WAITING` state on
non-idle wait classes using `V$SESSION`. It reports the distinct event count,
longest current wait, and most common current event.

Defaults are warning above 5 waiting sessions and critical above 20.

```bash
check_oracle --mode wait_events \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## ASM mode

`--mode asm` checks every disk group returned by `V$ASM_DISKGROUP_STAT`.
Capacity status is based on the highest disk-group utilization.

Defaults:

- warning at 80% used
- critical at 90% used
- critical when any ASM disk is offline
- critical when a disk group is not `MOUNTED` or `CONNECTED`

The output includes used percentage, free space, usable file space, redundancy
type, state, offline-disk count, and per-disk-group performance data.

```bash
check_oracle --mode asm \
  --host asm.example.com --service +ASM \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Run this check against an ASM instance rather than a normal database service.


## Processes mode

`--mode processes` checks the Oracle `processes` resource in
`V$RESOURCE_LIMIT`.

Defaults:

- warning at 80%
- critical at 90%

```bash
check_oracle --mode processes \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

The check reports current utilization, configured limit, high-water usage, and
percentage performance data.

## Transactions mode

`--mode transactions` checks the Oracle `transactions` resource in
`V$RESOURCE_LIMIT`.

Defaults:

- warning at 80%
- critical at 90%

```bash
check_oracle --mode transactions \
  --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

\n\n## TEMP mode\n\n`--mode temp` checks each temporary tablespace using `V$TEMP_SPACE_HEADER`.\nIt reports used percentage, used space, and free space. The worst tablespace\ndetermines status. Defaults are warning at 80% and critical at 90%.\n\n```bash\ncheck_oracle --mode temp --host oracle.example.com --service ORCLPDB1 \\\n  --username nagios --password-file /opt/check_oracle/etc/oracle.pass\n```\n\n## UNDO mode\n\n`--mode undo` checks non-reusable UNDO space (`ACTIVE` plus `UNEXPIRED`)\nrelative to total allocated UNDO extents. It also reports active, unexpired,\nexpired space and the recent tuned undo-retention value. Defaults are warning\nat 80% and critical at 90%.\n\n```bash\ncheck_oracle --mode undo --host oracle.example.com --service ORCLPDB1 \\\n  --username nagios --password-file /opt/check_oracle/etc/oracle.pass\n```\n

## Instance mode

`--mode instance` uses `V$INSTANCE` and `V$DATABASE` to verify the instance is
open, the database is active, logins are allowed, and the database is in a
usable open mode. Archive-log and Flashback Database states are reported as
informational context.

```bash
check_oracle --mode instance --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## Jobs mode

`--mode jobs` checks Oracle Scheduler activity during the previous 24 hours.
It reports failed runs, running jobs, disabled jobs, jobs with a nonzero failure
count, and the most recent successful run. Disabled jobs are informational
because they may be intentionally disabled.

Defaults:

- warning above 0 failed runs
- critical above 5 failed runs

```bash
check_oracle --mode jobs --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## Alerts mode

`--mode alerts` counts Oracle `ORA-` and `TNS-` messages recorded in
`V$DIAG_ALERT_EXT` during the previous hour. Defaults are warning above zero
and critical above five messages.

```bash
check_oracle --mode alerts --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

The latest matching timestamp and message are included in the plugin output.

## Redo mode

`--mode redo` checks redo-log switches during the previous hour and reports the
current redo generation rate from `V$SYSMETRIC`. Defaults are warning above six
switches per hour and critical above twelve. Frequent switches can indicate
undersized redo logs, although workload-specific tuning is recommended.

```bash
check_oracle --mode redo --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## I/O mode

`--mode io` uses `V$IOSTAT_FILE` to report aggregate read/write latency, request counts, and cumulative MiB transferred. Defaults are 20 ms warning and 50 ms critical, based on the worse of read and write latency.

## RAC mode

`--mode rac` uses `GV$INSTANCE` and `GV$ACTIVE_SERVICES` to report instance health, host count, and active service placement. Defaults produce WARNING for one unhealthy instance and CRITICAL for more than one.


## Services mode

`--mode services` reads `V$SERVICES`, excludes Oracle internal services, and
reports the number of configured and blocked services. Status is based on the
blocked-service count.

Defaults:

- warning: 0
- critical: 1

With Nagios range semantics, one blocked service is WARNING and more than one
is CRITICAL.

```bash
check_oracle --mode services --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## ASM rebalance mode

`--mode asm_rebalance` reads `V$ASM_OPERATION` and reports active ASM
operations, operation errors, maximum estimated completion time, and maximum
rebalance power. Connect this mode to the ASM instance.

Defaults apply to operation errors:

- warning: 0
- critical: 1

```bash
check_oracle --mode asm_rebalance --host asm.example.com --service +ASM \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## FRA file-usage mode

`--mode fra_files` queries `V$RECOVERY_AREA_USAGE` and reports aggregate FRA
space usage, reclaimable space, file count, and a per-file-type summary. The
default warning and critical thresholds are 80% and 90% used.

```bash
check_oracle --mode fra_files --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Example output:

```text
ORACLE WARNING - FRA files use 85%; 15% reclaimable across 12 file(s); ARCHIVED LOG:60%/8, BACKUP PIECE:25%/4 | 'fra_files_used_pct'=85%;80;90;0;100 ...
```

This complements `flash_recovery`: `flash_recovery` checks overall FRA capacity
from `V$RECOVERY_FILE_DEST`, while `fra_files` shows which recovery file types
consume the space.

## SQL patch-registry mode

`--mode patches` queries `DBA_REGISTRY_SQLPATCH` and reports distinct SQL patch
IDs, unsuccessful patch actions, and the latest recorded patch action. Default
thresholds are warning 0 and critical 1, so one unsuccessful action is warning
and more than one is critical under Nagios range semantics.

```bash
check_oracle --mode patches --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Example output:

```text
ORACLE WARNING - 4 SQL patch ID(s); 1 unsuccessful action(s); latest 2026-07-20 02:15:00 WITH ERRORS: Database Release Update | 'sql_patch_ids'=4;;;0; 'sql_patch_unsuccessful'=1;0;1;0;
```

This mode verifies the database SQL patch registry. It does not compare the
Oracle home against current Oracle Critical Patch Updates or determine whether
a newer Release Update is available.

## Memory mode

`--mode memory` uses `V$SGA` and `V$PGASTAT` to report SGA allocation, current and maximum PGA allocation, and PGA use as a percentage of the aggregate PGA target. Defaults are warning 80% and critical 90%.

## FRA restore-points mode

`--mode fra_restore_points` uses `V$RESTORE_POINT` to report restore-point count, guaranteed restore points, and storage retained by guaranteed restore points. Defaults are warning 0 and critical 1 guaranteed restore points. Guaranteed restore points are not inherently erroneous, but forgotten restore points can prevent FRA space reclamation.


## Datafile status mode

Checks `V$DATAFILE` and `V$RECOVER_FILE` for datafiles that are not `ONLINE`/`SYSTEM` or require media recovery. Default thresholds are warning `0` and critical `1`.

```bash
check_oracle --mode datafile_status --host oracle.example.com --service ORCLPDB1 --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## Stale statistics mode

Checks application-table optimizer statistics in `DBA_TAB_STATISTICS`. It counts stale and missing statistics for nonpartition table-level rows, excluding common Oracle-maintained schemas. Default thresholds are warning `0` and critical `100`.

```bash
check_oracle --mode stale_statistics --host oracle.example.com --service ORCLPDB1 --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## Dictionary component mode

Uses `DBA_REGISTRY` to identify installed Oracle database components whose status is not `VALID`. Default thresholds are warning `0` and critical `1`.

```bash
check_oracle --mode dictionary_errors --host oracle.example.com --service ORCLPDB1 --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Example output:

```text
ORACLE WARNING - 1 non-VALID database component(s) across 18 registered component(s); JAVAVM:INVALID | 'dictionary_components_invalid'=1;0;1;0;18 ...
```

## Segment growth mode

Uses `DBA_HIST_SEG_STAT`, `DBA_HIST_SNAPSHOT`, and `DBA_OBJECTS` to calculate positive net segment growth during the previous 24 hours. The largest-growing individual segment determines the state. Default thresholds are 1024 MiB warning and 10240 MiB critical.

```bash
check_oracle --mode segment_growth --host oracle.example.com --service ORCLPDB1 --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Example output:

```text
ORACLE WARNING - 4 segment(s) grew 2200 MiB in 24h; largest growth 1500 MiB; APP.ORDERS:1500MiB, APP.AUDIT:500MiB | 'segment_growth_max'=1500MiB;1024;10240;0; ...
```

> **Oracle licensing:** `segment_growth` reads AWR history views. Use this mode only where the Oracle Diagnostics Pack is licensed and AWR access is permitted. The mode reports net growth recorded in available snapshots; snapshot gaps or retention settings can reduce coverage.

## Filesystem mode

Checks one or more local filesystem paths with `os.statvfs()`. This mode does not connect to Oracle and is intended for deployments where the plugin executes on the database host. Specify `--path` more than once to check multiple mount points. Defaults are warning 80% and critical 90%.

```bash
check_oracle --mode filesystem --host localhost --path /u01 --path /u02 --warning 80 --critical 90
```

## ASM disk mode

Checks individual disks from `V$ASM_DISK_STAT`. A disk is unhealthy when it is not cached, online, and normal, or when its header is neither `MEMBER` nor `FORMER`. Defaults are warning 0 and critical 1 unhealthy disks.

```bash
check_oracle --mode asm_disk --host asm.example.com --service +ASM --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```


## Archive destination detail mode

`--mode archive_dest` queries `V$ARCHIVE_DEST_STATUS` and reports every enabled archive destination, including its status and current Oracle error text. It complements the existing `archive` mode by adding a concise per-destination summary. Inactive and deferred destinations are excluded.

Default thresholds apply to the number of unhealthy enabled destinations:

```text
warning: 0
critical: 1
```

```bash
check_oracle --mode archive_dest --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.V_$ARCHIVE_DEST_STATUS TO nagios;
```

## Active sessions mode

`--mode active_sessions` queries `V$SESSION` for active user sessions, excluding the monitoring connection itself. It reports the current active-session count, the longest active duration, and up to five longest-running sessions.

Default thresholds apply to the number of active user sessions:

```text
warning: 50
critical: 100
```

```bash
check_oracle --mode active_sessions --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.V_$SESSION TO nagios;
```


## Top waits mode

`--mode top_waits` counts user sessions currently waiting on non-idle wait classes and reports the five most significant wait classes. The default warning and critical thresholds are 10 and 25 waiting sessions.

```bash
check_oracle --mode top_waits --host oracle.example.com --service ORCLPDB1 --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.V_$SESSION TO nagios;
```

## PDB mode

`--mode pdb` checks all pluggable databases visible from the connected container. A PDB is unhealthy when its open mode is neither `READ WRITE` nor `READ ONLY`, or when it is open in restricted mode. The default warning and critical thresholds are 0 and 1 unhealthy PDBs.

```bash
check_oracle --mode pdb --host oracle.example.com --service CDBROOT --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.V_$PDBS TO nagios;
```


## Container database health

`--mode cdb` verifies that the connected database is a container database and checks the root instance state, database open mode, login availability, database role, and visible container count.

Default thresholds apply to the number of detected CDB health issues:

```text
warning:  0
critical: 1
```

Example:

```bash
check_oracle --mode cdb --host oracle.example.com --service CDBROOT --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privileges:

```sql
GRANT SELECT ON SYS.V_$DATABASE TO nagios;
GRANT SELECT ON SYS.V_$INSTANCE TO nagios;
GRANT SELECT ON SYS.V_$CONTAINERS TO nagios;
```

## Scheduler windows

`--mode scheduler_windows` reports configured Oracle Scheduler windows, including how many are enabled, active, or unhealthy. An enabled, inactive window with no `NEXT_START_DATE` is considered unhealthy because it cannot run again without administrative correction.

Default thresholds:

```text
warning:  0 unhealthy windows
critical: 1 unhealthy window
```

Example:

```bash
check_oracle --mode scheduler_windows --host oracle.example.com --service ORCLPDB1 --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.DBA_SCHEDULER_WINDOWS TO nagios;
```

## Audit growth mode

`--mode audit_growth` counts unified-audit records generated during the previous 24 hours and compares that value with the preceding 24-hour period. Defaults are warning at 10,000 records and critical at 50,000 records. This measures event volume, not the physical size of the audit trail.

```bash
check_oracle --mode audit_growth --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.UNIFIED_AUDIT_TRAIL TO nagios;
```

## Flashback mode

`--mode flashback` verifies that Flashback Database is enabled and checks the currently retained flashback window. Defaults warn below 60 minutes and become critical below 30 minutes.

```bash
check_oracle --mode flashback --host oracle.example.com --service ORCL \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privileges:

```sql
GRANT SELECT ON SYS.V_$DATABASE TO nagios;
GRANT SELECT ON SYS.V_$FLASHBACK_DATABASE_LOG TO nagios;
```


## Resource limits

`--mode resource_limits` uses `V$RESOURCE_LIMIT` to evaluate all positive numeric limits except `sessions`, `processes`, and `transactions`, which have dedicated modes. The maximum current utilization percentage determines status. Defaults are warning 80% and critical 90%.

```bash
check_oracle --mode resource_limits --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.V_$RESOURCE_LIMIT TO nagios;
```

## SQL profiles

`--mode sql_profiles` uses `DBA_SQL_PROFILES` and reports profiles whose status is not `ENABLED`. Defaults are warning 0 and critical 1 using Nagios range semantics. A disabled profile may be intentional, so thresholds should reflect local change-management practices.

```bash
check_oracle --mode sql_profiles --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

Required privilege:

```sql
GRANT SELECT ON SYS.DBA_SQL_PROFILES TO nagios;
```


## Service latency mode

`services_latency` reads the most recent service metrics from `V$SERVICEMETRIC`. It reports the maximum database time per call in milliseconds, aggregate calls per second, and a per-service summary. Oracle internal services beginning with `SYS$` are excluded.

Default thresholds are 100 ms warning and 500 ms critical.

```bash
check_oracle --mode services_latency --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```

## SQL plan mode

`sql_plan` reads `DBA_SQL_PLAN_BASELINES`. It treats a baseline as unhealthy when it is disabled, or when an accepted baseline is not reproducible. Unaccepted plans are evolution candidates and are not considered failures solely because `ACCEPTED` is `NO`.

Default thresholds are 0 warning and 1 critical using Nagios range semantics.

```bash
check_oracle --mode sql_plan --host oracle.example.com --service ORCLPDB1 \
  --username nagios --password-file /opt/check_oracle/etc/oracle.pass
```
