# Oracle privileges

`check_oracle` is designed to work with a restricted Oracle monitoring
account. Grant only the privileges required by the modes you use.

## Privilege matrix

| Mode | Required Oracle privileges | Objects queried |
|---|---|---|
| `listener` | None | No Oracle login; TCP socket only |
| `tnsping` | None | No Oracle login; TCP reachability only |
| `connect` | `CREATE SESSION` | `DUAL` |
| `cache` | `CREATE SESSION`; direct `SELECT` on `SYS.V_$SYSSTAT` | `V$SYSSTAT` |
| `tablespace` | `CREATE SESSION`; direct `SELECT` on `SYS.DBA_TABLESPACE_USAGE_METRICS` | `DBA_TABLESPACE_USAGE_METRICS` |
| `sql` | `CREATE SESSION`; privileges required by the supplied query | User-selected objects |

## Least-privilege grants

Run the following as `SYS`, `SYSTEM`, or another account authorized to grant
these privileges:

```sql
GRANT CREATE SESSION TO nagios;

-- Required by --mode sessions
GRANT SELECT ON SYS.V_$RESOURCE_LIMIT TO nagios;
GRANT SELECT ON SYS.V_$SYSSTAT TO nagios;
GRANT SELECT ON SYS.DBA_TABLESPACE_USAGE_METRICS TO nagios;
```

Use `SYS.V_$SYSSTAT` in the `GRANT` statement. `V$SYSSTAT` is normally a public
synonym and is not the underlying object on which the direct grant is made.

The plugin does not require these broad privileges:

```sql
GRANT SELECT ANY DICTIONARY TO nagios;
GRANT SELECT_CATALOG_ROLE TO nagios;
```

Avoid them unless the account has a separate, documented requirement for broad
dictionary access.

## Oracle multitenant databases

For a CDB/PDB environment, grants must exist in the container reached by the
service supplied with `--service`.

Confirm the connection context while logged in as the monitoring user:

```sql
SELECT
    SYS_CONTEXT('USERENV', 'DB_NAME')      AS database_name,
    SYS_CONTEXT('USERENV', 'CON_NAME')     AS container_name,
    SYS_CONTEXT('USERENV', 'SERVICE_NAME (formerly referred to as the Oracle SID in legacy single-instance deployments)') AS service_name,
    SYS_CONTEXT('USERENV', 'SESSION_USER') AS session_user
FROM dual;
```

Connect administratively to that same service or switch to the corresponding
PDB before applying the grants.

Example:

```sql
SHOW CON_NAME;

ALTER SESSION SET CONTAINER = monitored_pdb;

GRANT CREATE SESSION TO nagios;
GRANT SELECT ON SYS.V_$SYSSTAT TO nagios;
GRANT SELECT ON SYS.DBA_TABLESPACE_USAGE_METRICS TO nagios;
```

Do not assume that the service name and PDB name are identical.

## Verify the grants

As an administrator:

```sql
SELECT
    owner,
    table_name,
    privilege,
    grantor
FROM dba_tab_privs
WHERE grantee = 'NAGIOS'
  AND owner = 'SYS'
  AND table_name IN (
      'V_$SYSSTAT',
      'DBA_TABLESPACE_USAGE_METRICS'
  )
ORDER BY table_name;
```

Expected object privileges:

```text
OWNER  TABLE_NAME                       PRIVILEGE
-----  -------------------------------  ---------
SYS    DBA_TABLESPACE_USAGE_METRICS     SELECT
SYS    V_$SYSSTAT                       SELECT
```

## Test as the monitoring user

Cache mode dependency:

```sql
SELECT name, value
FROM v$sysstat
WHERE name IN (
    'physical reads',
    'db block gets',
    'consistent gets'
);
```

Tablespace mode dependency:

```sql
SELECT
    tablespace_name,
    used_percent
FROM dba_tablespace_usage_metrics
ORDER BY used_percent DESC;
```

## Troubleshooting ORA-00942

Oracle may return:

```text
ORA-00942: table or view does not exist
```

when either:

1. the object is not present;
2. the monitoring user lacks the required object privilege; or
3. the privilege was granted in a different multitenant container.

For `--mode cache`, verify:

```sql
GRANT SELECT ON SYS.V_$SYSSTAT TO nagios;
```

For `--mode tablespace`, verify:

```sql
GRANT SELECT ON SYS.DBA_TABLESPACE_USAGE_METRICS TO nagios;
```

Retest the underlying query using the same username, service, host, and port
used by Nagios.

## Restricted DBA-provided tablespace view

Instead of granting access to `SYS.DBA_TABLESPACE_USAGE_METRICS`, a DBA may
create a restricted monitoring view and grant the Nagios account access only to
that view. The view must expose `TABLESPACE_NAME` and `USED_PCT`.

Example grant:

```sql
GRANT SELECT ON monitoring.nagios_tblspc_usage_vw TO nagios;
```

Use it with:

```text
--mode tablespace --tablespace-view monitoring.nagios_tblspc_usage_vw
```

This mode still emits performance data for every tablespace returned by the
view.


## Blocking and locks modes

```sql
GRANT SELECT ON SYS.V_$SESSION TO nagios;
GRANT SELECT ON SYS.V_$LOCK TO nagios;
```

`blocking` reads `V$SESSION`. `locks` reads `V$LOCK`.


## Archive and fast recovery area modes

```sql
GRANT SELECT ON SYS.V_$ARCHIVE_DEST_STATUS TO nagios;
GRANT SELECT ON SYS.V_$RECOVERY_FILE_DEST TO nagios;
```

`archive` reads `V$ARCHIVE_DEST_STATUS`. `flash_recovery` reads
`V$RECOVERY_FILE_DEST`.


## PGA and SGA modes

```sql
GRANT SELECT ON SYS.V_$PGASTAT TO nagios;
GRANT SELECT ON SYS.V_$SGASTAT TO nagios;
```


## Backup and invalid-object modes

```sql
GRANT SELECT ON SYS.V_$RMAN_BACKUP_JOB_DETAILS TO nagios;
GRANT SELECT ON SYS.DBA_OBJECTS TO nagios;
```

`backup` reads `V$RMAN_BACKUP_JOB_DETAILS`. `invalid_objects` reads
`DBA_OBJECTS` and excludes recycle-bin names beginning with `BIN$`.


## Data Guard and wait-events modes

```sql
GRANT SELECT ON SYS.V_$DATABASE TO nagios;
GRANT SELECT ON SYS.V_$DATAGUARD_STATS TO nagios;
GRANT SELECT ON SYS.V_$SESSION TO nagios;
```

`dataguard` reads `V$DATABASE` and `V$DATAGUARD_STATS`. `wait_events` reads
`V$SESSION`; the latter grant may already exist for `blocking` mode.


## ASM mode

```sql
GRANT SELECT ON SYS.V_$ASM_DISKGROUP_STAT TO nagios;
```

The monitoring account must connect to the ASM instance. Depending on the
Oracle deployment and authentication model, an ASM-specific account or a
locally authenticated account may be required.


## Processes and transactions modes

Both modes use the same privilege as `sessions`:

```sql
GRANT SELECT ON SYS.V_$RESOURCE_LIMIT TO nagios;
```
\n\n## TEMP mode\n\n```sql\nGRANT SELECT ON SYS.V_$TEMP_SPACE_HEADER TO nagios;\n```\n\n## UNDO mode\n\n```sql\nGRANT SELECT ON SYS.DBA_UNDO_EXTENTS TO nagios;\nGRANT SELECT ON SYS.V_$UNDOSTAT TO nagios;\n```\n

## Instance mode

```sql
GRANT SELECT ON SYS.V_$INSTANCE TO nagios;
GRANT SELECT ON SYS.V_$DATABASE TO nagios;
```

## Jobs mode

```sql
GRANT SELECT ON SYS.DBA_SCHEDULER_JOBS TO nagios;
GRANT SELECT ON SYS.DBA_SCHEDULER_JOB_RUN_DETAILS TO nagios;
```


## Alerts mode

```sql
GRANT SELECT ON SYS.V_$DIAG_ALERT_EXT TO nagios;
```

## Redo mode

```sql
GRANT SELECT ON SYS.V_$SYSMETRIC TO nagios;
GRANT SELECT ON SYS.V_$LOG_HISTORY TO nagios;
GRANT SELECT ON SYS.V_$LOG TO nagios;
```


## I/O mode
```sql
GRANT SELECT ON SYS.V_$IOSTAT_FILE TO nagios;
```

## RAC mode
```sql
GRANT SELECT ON SYS.GV_$INSTANCE TO nagios;
GRANT SELECT ON SYS.GV_$ACTIVE_SERVICES TO nagios;
```


## Services mode

```sql
GRANT SELECT ON SYS.V_$SERVICES TO nagios;
```

## ASM rebalance mode

```sql
GRANT SELECT ON SYS.V_$ASM_OPERATION TO nagios;
```

The monitoring account must connect to the ASM instance.

### Data Pump jobs

```sql
GRANT SELECT ON SYS.DBA_DATAPUMP_JOBS TO nagios;
```

### Long operations

```sql
GRANT SELECT ON SYS.V_$SESSION_LONGOPS TO nagios;
```


## FRA file-usage mode

```sql
GRANT SELECT ON SYS.V_$RECOVERY_AREA_USAGE TO nagios;
```

## SQL patch-registry mode

```sql
GRANT SELECT ON SYS.DBA_REGISTRY_SQLPATCH TO nagios;
```


## Resource Manager mode

```sql
GRANT SELECT ON SYS.V_$RSRC_CONSUMER_GROUP TO nagios;
```

## Standby apply mode

```sql
GRANT SELECT ON SYS.V_$DATABASE TO nagios;
GRANT SELECT ON SYS.V_$DATAGUARD_STATS TO nagios;
GRANT SELECT ON SYS.V_$DATAGUARD_PROCESS TO nagios;
```

### Memory
```sql
GRANT SELECT ON SYS.V_$SGA TO nagios;
GRANT SELECT ON SYS.V_$PGASTAT TO nagios;
```

### FRA restore points
```sql
GRANT SELECT ON SYS.V_$RESTORE_POINT TO nagios;
```


### Password expiry
```sql
GRANT SELECT ON SYS.DBA_USERS TO nagios;
```

### Unusable indexes
```sql
GRANT SELECT ON SYS.DBA_INDEXES TO nagios;
GRANT SELECT ON SYS.DBA_IND_PARTITIONS TO nagios;
GRANT SELECT ON SYS.DBA_IND_SUBPARTITIONS TO nagios;
```


## Datafile status

```sql
GRANT SELECT ON SYS.V_$DATAFILE TO nagios;
GRANT SELECT ON SYS.V_$RECOVER_FILE TO nagios;
```

## Stale statistics

```sql
GRANT SELECT ON SYS.DBA_TAB_STATISTICS TO nagios;
```


## Dictionary components

```sql
GRANT SELECT ON SYS.DBA_REGISTRY TO nagios;
```

## Segment growth

```sql
GRANT SELECT ON SYS.DBA_HIST_SEG_STAT TO nagios;
GRANT SELECT ON SYS.DBA_HIST_SNAPSHOT TO nagios;
GRANT SELECT ON SYS.DBA_OBJECTS TO nagios;
```

`DBA_HIST_SEG_STAT` and `DBA_HIST_SNAPSHOT` are AWR views. Use this check only when Oracle Diagnostics Pack licensing permits it.


## ASM disk mode

```sql
GRANT SELECT ON SYS.V_$ASM_DISK_STAT TO nagios;
```

The `filesystem` mode is local and requires no Oracle privilege. The Nagios user must have execute/search permission on each supplied path.


## Version 1.22.0 modes

```sql
GRANT SELECT ON SYS.V_$ARCHIVE_DEST_STATUS TO nagios; -- archive_dest
GRANT SELECT ON SYS.V_$SESSION TO nagios;             -- active_sessions
```


## Version 1.23.0 modes

```sql
GRANT SELECT ON SYS.V_$SESSION TO nagios; -- top_waits
GRANT SELECT ON SYS.V_$PDBS TO nagios;    -- pdb
```


## Version 1.24.0 modes

```sql
GRANT SELECT ON SYS.V_$DATABASE TO nagios;          -- cdb
GRANT SELECT ON SYS.V_$INSTANCE TO nagios;          -- cdb
GRANT SELECT ON SYS.V_$CONTAINERS TO nagios;        -- cdb
GRANT SELECT ON SYS.DBA_SCHEDULER_WINDOWS TO nagios; -- scheduler_windows
```

### audit_growth

```sql
GRANT SELECT ON SYS.UNIFIED_AUDIT_TRAIL TO nagios;
```

### flashback

```sql
GRANT SELECT ON SYS.V_$DATABASE TO nagios;
GRANT SELECT ON SYS.V_$FLASHBACK_DATABASE_LOG TO nagios;
```


## Version 1.26.0 modes

```sql
GRANT SELECT ON SYS.V_$RESOURCE_LIMIT TO nagios; -- resource_limits
GRANT SELECT ON SYS.DBA_SQL_PROFILES TO nagios;  -- sql_profiles
```


## Version 1.27.0 modes

```sql
GRANT SELECT ON SYS.V_$SERVICEMETRIC TO nagios;       -- services_latency
GRANT SELECT ON SYS.DBA_SQL_PLAN_BASELINES TO nagios; -- sql_plan
```


## Version 1.28.0 mode

The `GG_LAG` view is created in the GoldenGate heartbeat schema. Replace `OGGADMIN` with the actual owner:

```sql
GRANT SELECT ON OGGADMIN.GG_LAG TO nagios; -- goldengate
```

No grant on `ALL_VIEWS` is required; it lists views already accessible to the monitoring account.
