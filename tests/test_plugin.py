import decimal
import importlib.util
import importlib.machinery
import sys
import types

import pytest
from pathlib import Path

# Unit tests exercise parsing, validation, formatting, and threshold logic and
# do not establish a live Oracle connection. Provide a minimal import stub when
# python-oracledb is unavailable in the build environment.
if "oracledb" not in sys.modules:
    sys.modules["oracledb"] = types.SimpleNamespace(
        Error=Exception,
        ConnectParams=object,
        __version__="test-stub",
        is_thin_mode=lambda: True,
    )

MODULE = Path(__file__).resolve().parents[1] / "bin" / "check_oracle"
spec = importlib.util.spec_from_loader("check_oracle", importlib.machinery.SourceFileLoader("check_oracle", str(MODULE)))
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)

def test_format_result_table():
    table = plugin.format_result_table(["NAME", "VALUE"], [("USERS", 84.1), ("TEMP", None)])
    assert "NAME" in table
    assert "USERS" in table
    assert "NULL" in table

def test_display_value_escapes_multiline():
    assert plugin.display_value("a\nb\tc") == r"a\nb\tc"

def test_range_alerts():
    assert plugin.range_alerts(decimal.Decimal("91"), "90")
    assert not plugin.range_alerts(decimal.Decimal("89"), "90")

def test_normalize_select_with_comment():
    sql = "-- comment\nSELECT 1 FROM dual;"
    assert plugin.normalize_query(sql).endswith("dual")


def parse_args(*items):
    return plugin.build_parser().parse_args(list(items))


def test_password_argument_parses():
    args = parse_args("--mode", "connect", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert args.password == "secret"


def test_listener_rejects_password():
    args = parse_args("--mode", "listener", "--host", "db", "--password", "secret")
    try:
        plugin.validate_args(args)
    except SystemExit as exc:
        assert exc.code == plugin.UNKNOWN
    else:
        raise AssertionError("listener accepted --password")


def test_connect_rejects_multiple_password_sources():
    args = parse_args("--mode", "connect", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--password-file", "/tmp/pass")
    try:
        plugin.validate_args(args)
    except SystemExit as exc:
        assert exc.code == plugin.UNKNOWN
    else:
        raise AssertionError("multiple password sources were accepted")


def test_stdin_conflict_with_query_stdin():
    args = parse_args("--mode", "sql", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password-stdin", "--query", "-")
    try:
        plugin.validate_args(args)
    except SystemExit as exc:
        assert exc.code == plugin.UNKNOWN
    else:
        raise AssertionError("stdin conflict was accepted")


def test_metric_status_low_thresholds():
    assert plugin.metric_status(decimal.Decimal("95"), "90:", "80:") == plugin.OK
    assert plugin.metric_status(decimal.Decimal("85"), "90:", "80:") == plugin.WARNING
    assert plugin.metric_status(decimal.Decimal("75"), "90:", "80:") == plugin.CRITICAL

def test_metric_status_high_thresholds():
    assert plugin.metric_status(decimal.Decimal("70"), "80", "90") == plugin.OK
    assert plugin.metric_status(decimal.Decimal("85"), "80", "90") == plugin.WARNING
    assert plugin.metric_status(decimal.Decimal("95"), "80", "90") == plugin.CRITICAL


def test_tablespace_view_argument_parses():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--tablespace-view", "nagios_tblspc_usage_vw")
    plugin.validate_args(args)
    assert args.tablespace_view == "nagios_tblspc_usage_vw"


def test_tablespace_view_allows_schema_qualified_name():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--tablespace-view", "monitoring.nagios_tblspc_usage_vw")
    plugin.validate_args(args)


def test_tablespace_view_rejects_sql_injection():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--tablespace-view", "nagios_tblspc_usage_vw;drop table x")
    try:
        plugin.validate_args(args)
    except SystemExit as exc:
        assert exc.code == plugin.UNKNOWN
    else:
        raise AssertionError("unsafe tablespace view name was accepted")


def test_tablespace_database_and_server_filters_parse():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--tablespace-view", "nagios_tblspc_usage_vw",
                      "--database", "CANS14", "--server", "caloras01")
    plugin.validate_args(args)
    assert args.database == "CANS14"
    assert args.server == "caloras01"


def test_database_filter_requires_tablespace_view():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--database", "CANS14")
    try:
        plugin.validate_args(args)
    except SystemExit as exc:
        assert exc.code == plugin.UNKNOWN
    else:
        raise AssertionError("--database was accepted without --tablespace-view")


def test_repeatable_exclude_tablespace_parses():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--exclude-tablespace", "TEMP",
                      "--exclude-tablespace", "TEST_TS")
    plugin.validate_args(args)
    assert args.exclude_tablespace == ["TEMP", "TEST_TS"]


def test_tablespace_include_and_exclude_conflict():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--tablespace", "USERS",
                      "--exclude-tablespace", "TEMP")
    try:
        plugin.validate_args(args)
    except SystemExit as exc:
        assert exc.code == plugin.UNKNOWN
    else:
        raise AssertionError("--tablespace and --exclude-tablespace were both accepted")


def test_tablespace_top_defaults_to_five():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert args.top == 5


def test_tablespace_top_accepts_zero():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret", "--top", "0")
    plugin.validate_args(args)
    assert args.top == 0


def test_tablespace_top_rejects_negative():
    args = parse_args("--mode", "tablespace", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret", "--top", "-1")
    try:
        plugin.validate_args(args)
    except SystemExit as exc:
        assert exc.code == plugin.UNKNOWN
    else:
        raise AssertionError("negative --top was accepted")


def test_tablespace_summary_top_five():
    rows = [(f"TS{i}", decimal.Decimal(str(100 - i))) for i in range(1, 8)]
    summary = plugin.tablespace_summary(rows, 5)
    assert summary == "top 5 of 7 tablespace(s): TS1=99%, TS2=98%, TS3=97%, TS4=96%, TS5=95%"


def test_tablespace_summary_zero_suppresses_list():
    rows = [("USERS", decimal.Decimal("75"))]
    assert plugin.tablespace_summary(rows, 0) == "checked 1 tablespace(s)"


def test_sessions_mode_parses_and_validates():
    args = parse_args("--mode", "sessions", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert args.mode == "sessions"


def test_sessions_accepts_thresholds():
    args = parse_args("--mode", "sessions", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret",
                      "--warning", "75", "--critical", "90")
    plugin.validate_args(args)
    assert args.warning == "75"
    assert args.critical == "90"


def test_sessions_has_explicit_handler():
    assert plugin.MODE_HANDLERS["sessions"] is plugin.sessions_check


def test_sessions_check_reports_warning_and_perfdata(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc, tb):
            return False
        def execute(self, query):
            assert "v$resource_limit" in query.lower()
        def fetchone(self):
            return (85, 92, "100")

    class FakeConnection:
        call_timeout = None
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc, tb):
            return False
        def cursor(self):
            return FakeCursor()

    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())

    args = parse_args("--mode", "sessions", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.sessions_check(args)
    output = capsys.readouterr().out

    assert result == plugin.WARNING
    assert "sessions 85 of 100 used (85%)" in output
    assert "high-water 92 (92%)" in output
    assert "'sessions_used_pct'=85%;80;90;0;100" in output



def test_blocking_mode_parses_and_validates():
    args = parse_args("--mode", "blocking", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert args.mode == "blocking"


def test_locks_mode_parses_and_validates():
    args = parse_args("--mode", "locks", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert args.mode == "locks"


def test_blocking_and_locks_have_explicit_handlers():
    assert plugin.MODE_HANDLERS["blocking"] is plugin.blocking_check
    assert plugin.MODE_HANDLERS["locks"] is plugin.locks_check


def test_blocking_check_reports_warning(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def execute(self, query):
            assert "v$session" in query.lower()
        def fetchone(self):
            return (2, 1, 47)

    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def cursor(self): return FakeCursor()

    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())

    args = parse_args("--mode", "blocking", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.blocking_check(args)
    output = capsys.readouterr().out

    assert result == plugin.WARNING
    assert "2 blocked session(s)" in output
    assert "'blocked_sessions'=2;0;5;0;" in output


def test_locks_check_reports_critical(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def execute(self, query):
            assert "v$lock" in query.lower()
        def fetchone(self):
            return (8, 120)

    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def cursor(self): return FakeCursor()

    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())

    args = parse_args("--mode", "locks", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.locks_check(args)
    output = capsys.readouterr().out

    assert result == plugin.CRITICAL
    assert "8 outstanding lock request(s)" in output
    assert "'waiting_locks'=8;0;5;0;" in output



def test_archive_and_flash_recovery_modes_parse_and_dispatch():
    for mode in ("archive", "flash_recovery"):
        args = parse_args("--mode", mode, "--host", "db", "--service", "svc",
                          "--username", "nagios", "--password", "secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_archive_check_reports_critical(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def execute(self, query): assert "v$archive_dest_status" in query.lower()
        def fetchone(self): return (3, 1, 2)

    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def cursor(self): return FakeCursor()

    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())

    args = parse_args("--mode", "archive", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.archive_check(args)
    output = capsys.readouterr().out

    assert result == plugin.CRITICAL
    assert "2 archive destination error(s)" in output
    assert "'archive_dest_errors'=2;0;1;0;" in output


def test_flash_recovery_check_reports_warning(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def execute(self, query): assert "v$recovery_file_dest" in query.lower()
        def fetchone(self):
            gib = 1024 * 1024 * 1024
            return ("/fra", 100 * gib, 85 * gib, 10 * gib, 42)

    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def cursor(self): return FakeCursor()

    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())

    args = parse_args("--mode", "flash_recovery", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.flash_recovery_check(args)
    output = capsys.readouterr().out

    assert result == plugin.WARNING
    assert "FRA 85% used" in output
    assert "'fra_used_pct'=85%;80;90;0;100" in output



def test_pga_and_sga_modes_parse_and_dispatch():
    for mode in ("pga", "sga"):
        args = parse_args("--mode", mode, "--host", "db", "--service", "svc",
                          "--username", "nagios", "--password", "secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_pga_check_reports_warning(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): assert "v$pgastat" in query.lower()
        def fetchone(self):
            mib = 1024 * 1024
            return (850*mib, 950*mib, 1000*mib, 3)
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "pga", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.pga_check(args)
    output = capsys.readouterr().out
    assert result == plugin.WARNING
    assert "PGA 85% of target" in output
    assert "'pga_used_pct'=85%;80;100;0;" in output


def test_sga_check_reports_critical(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): assert "v$sgastat" in query.lower()
        def fetchone(self):
            mib = 1024 * 1024
            return (1000*mib, 40*mib)
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "sga", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.sga_check(args)
    output = capsys.readouterr().out
    assert result == plugin.CRITICAL
    assert "SGA free 4%" in output
    assert "'sga_free_pct'=4%;10:;5:;0;100" in output



def test_backup_and_invalid_objects_modes_parse_and_dispatch():
    for mode in ("backup", "invalid_objects"):
        args = parse_args("--mode", mode, "--host", "db", "--service", "svc",
                          "--username", "nagios", "--password", "secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_backup_check_reports_warning(monkeypatch, capsys):
    import datetime
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): assert "v$rman_backup_job_details" in query.lower()
        def fetchone(self): return (30, 1, datetime.datetime(2026, 7, 27, 12, 0, 0))
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "backup", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.backup_check(args)
    output = capsys.readouterr().out
    assert result == plugin.WARNING
    assert "30h ago" in output
    assert "'backup_age'=30h;24;48;0;" in output


def test_invalid_objects_check_reports_critical(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): assert "dba_objects" in query.lower()
        def fetchone(self): return (12, 3)
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "invalid_objects", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.invalid_objects_check(args)
    output = capsys.readouterr().out
    assert result == plugin.CRITICAL
    assert "12 invalid object(s)" in output
    assert "'invalid_objects'=12;0;10;0;" in output



def test_dataguard_and_wait_events_modes_parse_and_dispatch():
    for mode in ("dataguard", "wait_events"):
        args = parse_args("--mode", mode, "--host", "db", "--service", "svc",
                          "--username", "nagios", "--password", "secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_interval_seconds_handles_oracle_interval_text():
    assert plugin.interval_seconds("+00 00:05:30") == plugin.decimal.Decimal(330)


def test_dataguard_check_reports_warning(monkeypatch, capsys):
    class FakeCursor:
        def __init__(self): self.query = ""
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): self.query = query.lower()
        def fetchone(self):
            assert "v$database" in self.query
            return ("PHYSICAL STANDBY", "READ ONLY WITH APPLY", "NOT ALLOWED", "MAXIMUM PERFORMANCE")
        def fetchall(self):
            assert "v$dataguard_stats" in self.query
            return [("transport lag", "+00 00:02:00"), ("apply lag", "+00 00:10:00")]
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "dataguard", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.dataguard_check(args)
    output = capsys.readouterr().out
    assert result == plugin.WARNING
    assert "apply lag 600s" in output
    assert "'dataguard_lag'=600s;300;900;0;" in output


def test_wait_events_check_reports_critical(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): assert "v$session" in query.lower()
        def fetchone(self): return (25, 180, 4, "db file sequential read")
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "wait_events", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.wait_events_check(args)
    output = capsys.readouterr().out
    assert result == plugin.CRITICAL
    assert "25 user session(s) waiting" in output
    assert "top event db file sequential read" in output



def test_asm_mode_parses_and_dispatches():
    args = parse_args("--mode", "asm", "--host", "db", "--service", "+ASM",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert plugin.MODE_HANDLERS["asm"] is plugin.asm_check


def test_asm_check_reports_warning(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): assert "v$asm_diskgroup_stat" in query.lower()
        def fetchall(self):
            return [
                ("DATA", 1000, 150, 100, 0, "MOUNTED", "NORMAL"),
                ("FRA", 500, 250, 220, 0, "MOUNTED", "EXTERN"),
            ]
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "asm", "--host", "db", "--service", "+ASM",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.asm_check(args)
    output = capsys.readouterr().out
    assert result == plugin.WARNING
    assert "DATA 85%" in output
    assert "'data_used_pct'=85%;80;90;0;100" in output


def test_asm_check_reports_critical_for_offline_disk(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): pass
        def fetchall(self): return [("DATA", 1000, 400, 300, 1, "MOUNTED", "NORMAL")]
    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return FakeCursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())
    args = parse_args("--mode", "asm", "--host", "db", "--service", "+ASM",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert plugin.asm_check(args) == plugin.CRITICAL
    assert "1 offline disk(s)" in capsys.readouterr().out



def test_processes_and_transactions_parse_and_dispatch():
    for mode in ("processes", "transactions"):
        args = parse_args("--mode", mode, "--host", "db", "--service", "svc",
                          "--username", "nagios", "--password", "secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_processes_check_reports_warning(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def execute(self, query):
            assert "v$resource_limit" in query.lower()
            assert "'processes'" in query.lower()
        def fetchone(self): return (850, 920, "1000")

    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def cursor(self): return FakeCursor()

    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())

    args = parse_args("--mode", "processes", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.processes_check(args)
    output = capsys.readouterr().out

    assert result == plugin.WARNING
    assert "processes 850 of 1000 used (85%)" in output
    assert "'processes_used_pct'=85%;80;90;0;100" in output


def test_transactions_check_reports_critical(monkeypatch, capsys):
    class FakeCursor:
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def execute(self, query):
            assert "'transactions'" in query.lower()
        def fetchone(self): return (950, 975, "1000")

    class FakeConnection:
        call_timeout = None
        def __enter__(self): return self
        def __exit__(self, exc_type, exc, tb): return False
        def cursor(self): return FakeCursor()

    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: FakeConnection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda args: object())

    args = parse_args("--mode", "transactions", "--host", "db", "--service", "svc",
                      "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    result = plugin.transactions_check(args)
    output = capsys.readouterr().out

    assert result == plugin.CRITICAL
    assert "transactions 950 of 1000 used (95%)" in output
    assert "'transactions_used_pct'=95%;80;90;0;100" in output



def test_temp_mode_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$temp_space_header" in q.lower()
        def fetchall(self): return [("TEMP", 850, 150)]
    class D:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **k:D(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda a:object())
    args=parse_args("--mode","temp","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(args)
    assert plugin.temp_check(args)==plugin.WARNING
    out=capsys.readouterr().out
    assert "TEMP 85%" in out
    assert "temp_used_pct'=85%;80;90" in out


def test_undo_mode_critical(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            assert "dba_undo_extents" in q.lower()
            assert "v$undostat" in q.lower()
        def fetchall(self): return [("UNDOTBS1", 300, 650, 50, 900)]
    class D:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **k:D(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda a:object())
    args=parse_args("--mode","undo","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(args)
    assert plugin.undo_check(args)==plugin.CRITICAL
    out=capsys.readouterr().out
    assert "UNDOTBS1 95%" in out
    assert "undo_retention'=900s" in out


def test_temp_and_undo_dispatch():
    for mode in ("temp","undo"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS



def test_instance_mode_ok(monkeypatch, capsys):
    import datetime
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            assert "v$instance" in q.lower()
            assert "v$database" in q.lower()
        def fetchone(self):
            return ("ORCL", "OPEN", "ACTIVE", "ALLOWED", datetime.datetime(2026,7,29,1,2,3),
                    "ORCL", "PRIMARY", "READ WRITE", "ARCHIVELOG", "YES")
    class D:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:D(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    args=parse_args("--mode","instance","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(args)
    assert plugin.instance_check(args)==plugin.OK
    out=capsys.readouterr().out
    assert "instance ORCL OPEN" in out
    assert "PRIMARY, READ WRITE" in out


def test_instance_mode_critical_when_logins_restricted(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): pass
        def fetchone(self): return ("ORCL","OPEN","ACTIVE","RESTRICTED","now","ORCL","PRIMARY","READ WRITE","ARCHIVELOG","NO")
    class D:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:D(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    args=parse_args("--mode","instance","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(args)
    assert plugin.instance_check(args)==plugin.CRITICAL
    assert "logins RESTRICTED" in capsys.readouterr().out


def test_jobs_mode_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            assert "dba_scheduler_jobs" in q.lower()
            assert "dba_scheduler_job_run_details" in q.lower()
        def fetchone(self): return (2,1,3,2,"2026-07-29 03:00:00")
    class D:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:D(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    args=parse_args("--mode","jobs","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(args)
    assert plugin.jobs_check(args)==plugin.WARNING
    out=capsys.readouterr().out
    assert "2 failed Scheduler run(s)" in out
    assert "'scheduler_failed_24h'=2;0;5;0;" in out


def test_instance_and_jobs_dispatch():
    for mode in ("instance","jobs"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS



def test_alerts_mode_warning(monkeypatch, capsys):
    import datetime
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$diag_alert_ext" in q.lower()
        def fetchone(self): return (2, datetime.datetime(2026,7,29,4,0,0), "ORA-00600 internal error")
    class D:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:D(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    args=parse_args("--mode","alerts","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(args)
    assert plugin.alerts_check(args)==plugin.WARNING
    out=capsys.readouterr().out
    assert "2 ORA/TNS alert message(s)" in out
    assert "'oracle_alerts_1h'=2;0;5;0;" in out


def test_redo_mode_critical(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            assert "v$sysmetric" in q.lower()
            assert "v$log_history" in q.lower()
        def fetchone(self): return (10485760, 15, 1, 3221225472)
    class D:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:D(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    args=parse_args("--mode","redo","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(args)
    assert plugin.redo_check(args)==plugin.CRITICAL
    out=capsys.readouterr().out
    assert "15 redo log switch(es)" in out
    assert "redo 10 MiB/s" in out


def test_alerts_and_redo_dispatch():
    for mode in ("alerts","redo"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS



def test_io_and_rac_parse_and_dispatch():
    for mode in ("io", "rac"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args); assert mode in plugin.MODE_HANDLERS


def test_io_check_warning(monkeypatch,capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$iostat_file" in q.lower()
        def fetchone(self): return (100,100,500,250,2500,1000)
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False); monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","io","--host","db","--service","svc","--username","nagios","--password","secret"); plugin.validate_args(a)
    assert plugin.io_check(a)==plugin.WARNING; out=capsys.readouterr().out; assert "read latency 25 ms" in out


def test_rac_check_warning(monkeypatch,capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "gv$instance" in q.lower()
        def fetchone(self): return (2,1,2,3,"ORCL1:OPEN, ORCL2:MOUNTED")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False); monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","rac","--host","db","--service","svc","--username","nagios","--password","secret"); plugin.validate_args(a)
    assert plugin.rac_check(a)==plugin.WARNING; assert "1/2 instance(s) healthy" in capsys.readouterr().out



def test_services_and_asm_rebalance_parse_and_dispatch():
    for mode in ("services", "asm_rebalance"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_services_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            assert "v$services" in q.lower()
        def fetchone(self): return (3,1,"APP:OK, REPORTING:BLOCKED, PDB1:OK")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","services","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.services_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "3 configured service(s); 1 blocked" in out
    assert "'blocked_services'=1;0;1;0;3" in out


def test_asm_rebalance_check_ok(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            assert "v$asm_operation" in q.lower()
        def fetchone(self): return (1,0,45,8,"REBAL:RUN")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","asm_rebalance","--host","asm","--service","+ASM","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.asm_rebalance_check(a)==plugin.OK
    out=capsys.readouterr().out
    assert "1 active operation(s): REBAL:RUN" in out
    assert "'asm_rebalance_eta'=45min" in out


def test_datapump_and_longops_parse_and_dispatch():
    for mode in ("datapump", "longops"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_datapump_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "dba_datapump_jobs" in q.lower()
        def fetchone(self): return (3,1,1,"SYSTEM.EXP1:EXECUTING, SYSTEM.OLD_EXP:NOT RUNNING")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","datapump","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.datapump_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "3 Data Pump job(s); 1 active, 1 not running" in out
    assert "'datapump_not_running'=1;0;1;0;3" in out


def test_longops_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$session_longops" in q.lower()
        def fetchone(self): return (2,90,30,"RMAN:75%, Table Scan:50%")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","longops","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.longops_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "2 unfinished operation(s)" in out
    assert "maximum elapsed 90 min" in out


def test_fra_files_and_patches_parse_and_dispatch():
    for mode in ("fra_files", "patches"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_fra_files_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$recovery_area_usage" in q.lower()
        def fetchone(self): return (85, 15, 12, "ARCHIVED LOG:60%/8, BACKUP PIECE:25%/4")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","fra_files","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.fra_files_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "FRA files use 85%" in out
    assert "'fra_files_used_pct'=85%;80;90;0;100" in out


def test_patches_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "dba_registry_sqlpatch" in q.lower()
        def fetchone(self): return (4, 1, "2026-07-20 02:15:00", "Database Release Update", "WITH ERRORS")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","patches","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.patches_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 unsuccessful action(s)" in out
    assert "latest 2026-07-20 02:15:00 WITH ERRORS" in out
    assert "'sql_patch_unsuccessful'=1;0;1;0;" in out


def test_resource_manager_and_standby_apply_parse_and_dispatch():
    for mode in ("resource_manager", "standby_apply"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_resource_manager_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$rsrc_consumer_group" in q.lower()
        def fetchone(self): return (12, 2, 1, "APP_GROUP:2 waiting/8 active, OTHER_GROUPS:0 waiting/4 active")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","resource_manager","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.resource_manager_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "2 execution waiter(s)" in out
    assert "'resource_manager_waiters'=2;0;5;0;" in out


def test_standby_apply_check_warning(monkeypatch, capsys):
    class C:
        calls=0
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            self.q=q.lower(); self.calls += 1
        def fetchone(self):
            if "v$database" in self.q: return ("PHYSICAL STANDBY", "READ ONLY WITH APPLY")
            if "v$dataguard_process" in self.q: return (1, 1, "MRP0:APPLYING_LOG")
            raise AssertionError(self.q)
        def fetchall(self):
            assert "v$dataguard_stats" in self.q
            return [("transport lag", "+00 00:01:00"), ("apply lag", "+00 00:10:00")]
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","standby_apply","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.standby_apply_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1/1 apply process(es) healthy" in out
    assert "apply lag 600s" in out
    assert "'standby_apply_lag'=600s;300;900;0;" in out


def test_memory_and_fra_restore_points_parse_and_dispatch():
    for mode in ("memory", "fra_restore_points"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_memory_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): self.q=q.lower()
        def fetchone(self):
            if "v$sga" in self.q: return (8 * 1024 * 1024 * 1024,)
            if "v$pgastat" in self.q: return (9 * 1024 * 1024 * 1024, 10 * 1024 * 1024 * 1024, 11 * 1024 * 1024 * 1024)
            raise AssertionError(self.q)
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","memory","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.memory_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "PGA 9216/10240 MiB (90% of target)" in out
    assert "'pga_target_used_pct'=90%;80;90;0;100" in out


def test_fra_restore_points_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$restore_point" in q.lower()
        def fetchone(self): return (2, 1, 5 * 1024 * 1024 * 1024, "BEFORE_PATCH:YES, DAILY:NO")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","fra_restore_points","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.fra_restore_points_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 guaranteed" in out
    assert "retaining 5120 MiB" in out
    assert "'guaranteed_restore_points'=1;0;1;0;" in out


def test_password_expiry_and_unusable_indexes_parse_and_dispatch():
    for mode in ("password_expiry", "unusable_indexes"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_password_expiry_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "dba_users" in q.lower()
        def fetchone(self): return (12, 0, 2, 7, "APPUSER:7d, REPORT:20d")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","password_expiry","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.password_expiry_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "0 expired account(s), 2 expiring within 30d" in out
    assert "earliest expiry 7d" in out
    assert "'password_expiring_30d'=2;0;5;0;" in out


def test_password_expiry_check_expired_is_critical(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): pass
        def fetchone(self): return (4, 1, 0, None, "APPUSER:EXPIRED")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","password_expiry","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.password_expiry_check(a)==plugin.CRITICAL
    assert "1 expired account(s)" in capsys.readouterr().out


def test_unusable_indexes_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower()
            assert "dba_indexes" in q
            assert "dba_ind_partitions" in q
            assert "dba_ind_subpartitions" in q
        def fetchone(self): return (2, 1, "APP.IX_ORDERS, APP.IX_SALES:P2026")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","unusable_indexes","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.unusable_indexes_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "2 unusable index item(s)" in out
    assert "APP.IX_SALES:P2026" in out
    assert "'unusable_indexes'=2;0;10;0;" in out


def test_datafile_status_and_stale_statistics_parse_and_dispatch():
    for mode in ("datafile_status", "stale_statistics"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_datafile_status_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$datafile" in q and "v$recover_file" in q
        def fetchone(self): return (12, 1, 1, "/u02/oradata/users01.dbf:OFFLINE:RECOVERY")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","datafile_status","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.datafile_status_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 affected datafile(s)" in out
    assert "OFFLINE:RECOVERY" in out
    assert "'datafiles_affected'=1;0;1;0;12" in out


def test_stale_statistics_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "dba_tab_statistics" in q.lower()
        def fetchone(self): return (250, 4, 2, "APP.ORDERS:STALE, APP.NEW_TABLE:MISSING")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","stale_statistics","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.stale_statistics_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "6 table(s) with stale or missing statistics" in out
    assert "4 stale, 2 missing" in out
    assert "'statistics_affected'=6;0;100;0;250" in out


def test_dictionary_errors_and_segment_growth_parse_and_dispatch():
    for mode in ("dictionary_errors", "segment_growth"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_dictionary_errors_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "dba_registry" in q.lower()
        def fetchone(self): return (18, 1, "JAVAVM:INVALID")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","dictionary_errors","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.dictionary_errors_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 non-VALID database component(s)" in out
    assert "JAVAVM:INVALID" in out
    assert "'dictionary_components_invalid'=1;0;1;0;18" in out


def test_segment_growth_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower()
            assert "dba_hist_seg_stat" in q
            assert "dba_hist_snapshot" in q
            assert "dba_objects" in q
        def fetchone(self): return (4, 2200, 1500, "APP.ORDERS:1500MiB, APP.AUDIT:500MiB")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","segment_growth","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.segment_growth_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "4 segment(s) grew 2200 MiB in 24h" in out
    assert "largest growth 1500 MiB" in out
    assert "'segment_growth_max'=1500MiB;1024;10240;0;" in out


def test_filesystem_and_asm_disk_parse_and_dispatch(tmp_path):
    a=parse_args("--mode","filesystem","--host","localhost","--path",str(tmp_path))
    plugin.validate_args(a)
    assert "filesystem" in plugin.MODE_HANDLERS
    b=parse_args("--mode","asm_disk","--host","db","--service","+ASM","--username","nagios","--password","secret")
    plugin.validate_args(b)
    assert "asm_disk" in plugin.MODE_HANDLERS


def test_filesystem_check_ok(tmp_path, capsys):
    a=parse_args("--mode","filesystem","--host","localhost","--path",str(tmp_path),"--warning","100","--critical","100")
    plugin.validate_args(a)
    assert plugin.filesystem_check(a)==plugin.OK
    out=capsys.readouterr().out
    assert "1 filesystem path(s)" in out
    assert "_used_pct'" in out


def test_asm_disk_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q): assert "v$asm_disk_stat" in q.lower()
        def fetchone(self): return (8, 1, "DATA_0007:CLOSED/MEMBER/OFFLINE/UNKNOWN")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","asm_disk","--host","db","--service","+ASM","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.asm_disk_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 unhealthy ASM disk(s) across 8 disk(s)" in out
    assert "DATA_0007" in out


def test_archive_dest_and_active_sessions_parse_and_dispatch():
    for mode in ("archive_dest", "active_sessions"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_archive_dest_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$archive_dest_status" in q and "listagg" in q
        def fetchone(self): return (3, 1, "DEST1:VALID, DEST2:ERROR:ORA-16014, DEST3:VALID")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","archive_dest","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.archive_dest_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 unhealthy archive destination(s) across 3 enabled destination(s)" in out
    assert "ORA-16014" in out
    assert "'archive_dest_unhealthy'=1;0;1;0;3" in out


def test_active_sessions_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$session" in q and "last_call_et" in q
        def fetchone(self): return (75, 900, "APP:101:900s, REPORT:202:300s")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","active_sessions","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.active_sessions_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "75 active user session(s)" in out
    assert "longest active 900s" in out
    assert "'active_sessions'=75;50;100;0;" in out


def test_top_waits_and_pdb_parse_and_dispatch():
    for mode in ("top_waits", "pdb"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_top_waits_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$session" in q and "wait_class" in q
        def fetchone(self): return (15, 120, "User I/O:10/120s, Concurrency:5/30s")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","top_waits","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.top_waits_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "15 non-idle waiting user session(s)" in out
    assert "User I/O:10/120s" in out
    assert "'waiting_sessions'=15;10;25;0;" in out


def test_pdb_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$pdbs" in q and "restricted" in q
        def fetchone(self): return (3, 1, "APP:READ WRITE, REPORT:MOUNTED, DEV:READ ONLY")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","pdb","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.pdb_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 unhealthy PDB(s) across 3 PDB(s)" in out
    assert "REPORT:MOUNTED" in out
    assert "'pdb_unhealthy'=1;0;1;0;3" in out



def test_cdb_and_scheduler_windows_parse_and_dispatch():
    for mode in ("cdb", "scheduler_windows"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_cdb_check_ok(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$database" in q and "v$instance" in q and "v$containers" in q
        def fetchone(self): return ("YES", "READ WRITE", "PRIMARY", "ARCHIVELOG", "YES", "OPEN", "ACTIVE", "ALLOWED", 4)
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","cdb","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.cdb_check(a)==plugin.OK
    out=capsys.readouterr().out
    assert "CDB YES, READ WRITE, role PRIMARY" in out
    assert "4 container(s), 0 issue(s)" in out
    assert "'cdb_issues'=0;0;1;0;" in out


def test_scheduler_windows_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "dba_scheduler_windows" in q and "next_start_date" in q
        def fetchone(self): return (3, 2, 1, 1, "WEEKEND_WINDOW:ACTIVE, NIGHT_WINDOW:ENABLED, BROKEN_WINDOW:ENABLED")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","scheduler_windows","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.scheduler_windows_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 unhealthy Scheduler window(s) across 3 window(s)" in out
    assert "1 active" in out
    assert "'scheduler_windows_unhealthy'=1;0;1;0;3" in out


def test_audit_growth_and_flashback_parse_and_dispatch():
    for mode in ("audit_growth", "flashback"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_audit_growth_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "unified_audit_trail" in q and "48" in q
        def fetchone(self): return (15000, 9000, "2026-07-29 01:00:00")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","audit_growth","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.audit_growth_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "15000 unified audit record(s) in 24h" in out
    assert "previous 24h 9000, change 6000" in out
    assert "'audit_records_24h'=15000;10000;50000;0;" in out


def test_flashback_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$database" in q and "v$flashback_database_log" in q
        def fetchone(self): return ("YES", 45, 2048, "2026-07-29 00:15:00")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","flashback","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.flashback_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "Flashback Database YES; retained window 45 min" in out
    assert "'flashback_retained_minutes'=45min;60:;30:;0;" in out


def test_resource_limits_and_sql_profiles_parse_and_dispatch():
    for mode in ("resource_limits", "sql_profiles"):
        args=parse_args("--mode",mode,"--host","db","--service","svc","--username","nagios","--password","secret")
        plugin.validate_args(args)
        assert mode in plugin.MODE_HANDLERS


def test_resource_limits_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "v$resource_limit" in q and "regexp_like" in q
        def fetchone(self): return (7, 85, "enqueue_locks:85%, parallel_max_servers:40%")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","resource_limits","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.resource_limits_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "7 additional resource limit(s)" in out
    assert "maximum utilization 85%" in out
    assert "'resource_limits_max_pct'=85%;80;90;0;100" in out


def test_sql_profiles_check_warning(monkeypatch, capsys):
    class C:
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def execute(self,q):
            q=q.lower(); assert "dba_sql_profiles" in q and "status" in q
        def fetchone(self): return (4, 1, "PROFILE_BAD:DISABLED, PROFILE_GOOD:ENABLED")
    class X:
        call_timeout=None
        def __enter__(self): return self
        def __exit__(self,*a): return False
        def cursor(self): return C()
    monkeypatch.setattr(plugin.oracledb,"connect",lambda **k:X(),raising=False)
    monkeypatch.setattr(plugin,"connection_params",lambda a:object())
    a=parse_args("--mode","sql_profiles","--host","db","--service","svc","--username","nagios","--password","secret")
    plugin.validate_args(a)
    assert plugin.sql_profiles_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 SQL profile(s) not enabled across 4 profile(s)" in out
    assert "PROFILE_BAD:DISABLED" in out
    assert "'sql_profiles_unhealthy'=1;0;1;0;4" in out


def test_services_latency_and_sql_plan_parse_and_dispatch():
    for mode in ("services_latency", "sql_plan"):
        args = parse_args("--mode", mode, "--host", "db", "--service", "svc", "--username", "nagios", "--password", "secret")
        assert args.mode == mode
        assert mode in plugin.MODE_HANDLERS


def test_services_latency_check_warning(monkeypatch, capsys):
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, q):
            q=q.lower(); assert "v$servicemetric" in q and "dbtimepercall" in q
        def fetchone(self): return (3, 150, 42.5, "APP:150ms, REPORT:40ms")
    class Connection:
        call_timeout = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: Connection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda a: object())
    a=parse_args("--mode","services_latency","--host","db","--service","svc","--username","nagios","--password","secret")
    assert plugin.services_latency_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "maximum database time per call 150 ms" in out
    assert "'service_latency_max'=150ms;100;500;0;" in out


def test_sql_plan_check_warning(monkeypatch, capsys):
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, q):
            q=q.lower(); assert "dba_sql_plan_baselines" in q and "reproduced" in q
        def fetchone(self): return (4, 1, "SQL_PLAN_BAD:YES/YES/NO, SQL_PLAN_GOOD:YES/YES/YES")
    class Connection:
        call_timeout = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: Connection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda a: object())
    a=parse_args("--mode","sql_plan","--host","db","--service","svc","--username","nagios","--password","secret")
    assert plugin.sql_plan_check(a)==plugin.WARNING
    out=capsys.readouterr().out
    assert "1 unhealthy SQL plan baseline(s)" in out
    assert "'sql_plan_unhealthy'=1;0;1;0;4" in out


def test_goldengate_parse_and_dispatch():
    args = parse_args("--mode", "goldengate", "--host", "db", "--service", "svc", "--username", "nagios", "--password", "secret")
    plugin.validate_args(args)
    assert args.mode == "goldengate"
    assert "goldengate" in plugin.MODE_HANDLERS


def test_goldengate_check_warning(monkeypatch, capsys):
    class Cursor:
        calls = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query):
            self.calls += 1
            q = query.lower()
            if self.calls == 1:
                assert "all_views" in q and "gg_lag" in q
            else:
                assert "oggadmin.gg_lag" in q and "incoming_lag" in q
        def fetchall(self): return [("OGGADMIN",)]
        def fetchone(self): return (2, 120, 75, "SOURCE1:120s, SOURCE2:20s")
    class Connection:
        call_timeout = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: Connection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda a: object())
    args = parse_args("--mode", "goldengate", "--host", "db", "--service", "svc", "--username", "nagios", "--password", "secret")
    assert plugin.goldengate_check(args) == plugin.WARNING
    out = capsys.readouterr().out
    assert "GoldenGate 2 replication path(s); maximum lag 120s" in out
    assert "'goldengate_lag_max'=120s;60;300;0;" in out


def test_goldengate_not_configured_is_ok(monkeypatch, capsys):
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query): assert "all_views" in query.lower()
        def fetchall(self): return []
    class Connection:
        call_timeout = 0
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()
    monkeypatch.setattr(plugin.oracledb, "connect", lambda **kwargs: Connection(), raising=False)
    monkeypatch.setattr(plugin, "connection_params", lambda a: object())
    args = parse_args("--mode", "goldengate", "--host", "db", "--service", "svc", "--username", "nagios", "--password", "secret")
    assert plugin.goldengate_check(args) == plugin.OK
    assert "heartbeat monitoring is not configured" in capsys.readouterr().out


def test_version_long_option(capsys):
    with pytest.raises(SystemExit) as excinfo:
        plugin.build_parser().parse_args(["--version"])
    assert excinfo.value.code == 0
    assert capsys.readouterr().out.strip() == "check_oracle 1.31.0"


def test_version_short_option(capsys):
    with pytest.raises(SystemExit) as excinfo:
        plugin.build_parser().parse_args(["-V"])
    assert excinfo.value.code == 0
    assert capsys.readouterr().out.strip() == "check_oracle 1.31.0"


def test_list_modes_without_required_arguments(capsys):
    with pytest.raises(SystemExit) as excinfo:
        plugin.build_parser().parse_args(["--list-modes"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "check_oracle 1.31.0" in out
    assert "Available modes:" in out
    assert "Connectivity" in out
    assert "  listener" in out
    assert "  goldengate" in out
    assert "  sql" in out


def test_mode_categories_cover_each_mode_once():
    categorized = [mode for modes in plugin.MODE_CATEGORIES.values() for mode in modes]
    assert len(categorized) == len(set(categorized))
    canonical_modes = {plugin.normalize_mode(mode) for mode in categorized}
    assert canonical_modes == set(plugin.MODE_HANDLERS)


def test_tnsping_is_listener_alias():
    assert plugin.normalize_mode("tnsping") == "listener"
    assert plugin.normalize_mode("listener") == "listener"
    assert "tnsping" not in plugin.MODE_HANDLERS
    assert "listener" in plugin.MODE_HANDLERS


def test_tnsping_and_listener_accept_same_arguments():
    listener = parse_args("--mode", "listener", "--host", "db")
    tnsping = parse_args("--mode", "tnsping", "--host", "db")
    listener.mode = plugin.normalize_mode(listener.mode)
    tnsping.mode = plugin.normalize_mode(tnsping.mode)
    plugin.validate_args(listener)
    plugin.validate_args(tnsping)
    assert listener.mode == tnsping.mode == "listener"
