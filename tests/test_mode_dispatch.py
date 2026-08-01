import importlib.util
import importlib.machinery
from pathlib import Path


PLUGIN_PATH = Path(__file__).resolve().parents[1] / "bin" / "check_oracle"


def load_plugin():
    spec = importlib.util.spec_from_loader("check_oracle_dispatch_test", importlib.machinery.SourceFileLoader("check_oracle_dispatch_test", str(PLUGIN_PATH)))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_all_parser_modes_have_handlers():
    plugin = load_plugin()
    parser = plugin.build_parser()

    mode_action = next(
        action for action in parser._actions
        if action.dest == "mode"
    )

    canonical_choices = {plugin.normalize_mode(mode) for mode in mode_action.choices}
    assert canonical_choices == set(plugin.MODE_HANDLERS)


def test_sql_mode_has_explicit_handler():
    plugin = load_plugin()
    assert plugin.MODE_HANDLERS["sql"] is plugin.sql_check
