"""``patched_sys_modules`` fakes module-table entries and never empties the table.

The table is ``sys.modules``. Emptying it, even for an instant, lets a thread that
imports in that instant register a second copy of a package; these tests pin that the
restore touches only the entries the block changed.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from unittest.mock import patch

import pytest

import kiro_crew
from kiro_crew.testing.module_table import patched_sys_modules


class _Recording(dict):
    """A table that records every write, removal and ``clear``."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.written: list[str] = []
        self.removed: list[str] = []
        self.cleared = 0

    def __setitem__(self, key, value) -> None:
        self.written.append(key)
        super().__setitem__(key, value)

    def update(self, other=(), **kwargs) -> None:
        self.written.extend(dict(other, **kwargs))
        super().update(other, **kwargs)

    def __delitem__(self, key) -> None:
        self.removed.append(key)
        super().__delitem__(key)

    def pop(self, key, *default):
        if key in self:
            self.removed.append(key)
        return super().pop(key, *default)

    def clear(self) -> None:
        self.cleared += 1
        super().clear()


def _table() -> tuple[_Recording, dict]:
    kept, faked = types.ModuleType("kept"), types.ModuleType("faked")
    start = {"kept": kept, "faked": faked, "blocked": None}
    return _Recording(start), start


def test_the_block_sees_the_values_and_the_exit_puts_every_entry_back() -> None:
    table, start = _table()
    stand_in = types.ModuleType("stand_in")
    with patched_sys_modules({"faked": stand_in, "absent": None}, _table=table) as seen:
        assert seen is table
        assert table["faked"] is stand_in
        assert table["absent"] is None
        assert table["kept"] is start["kept"]
    assert dict(table) == start
    assert all(table[name] is module for name, module in start.items())


def test_what_the_block_added_removed_or_replaced_is_undone() -> None:
    table, start = _table()
    with patched_sys_modules(_table=table):
        table["first_import"] = types.ModuleType("first_import")
        del table["faked"]
        table["blocked"] = types.ModuleType("blocked")
    assert dict(table) == start
    assert table["faked"] is start["faked"]


def test_an_entry_the_block_left_alone_is_never_removed_or_rewritten() -> None:
    table, _ = _table()
    with patched_sys_modules({"faked": None, "absent": None}, _table=table):
        table["first_import"] = types.ModuleType("first_import")
    assert table.cleared == 0
    assert "kept" not in table.removed
    assert "kept" not in table.written
    assert sorted(table.removed) == ["absent", "first_import"]


def test_the_end_state_is_the_one_patch_dict_leaves() -> None:
    ours, start = _table()
    theirs = dict(start)
    values = {"faked": None, "absent": types.ModuleType("absent")}
    with patched_sys_modules(values, _table=ours), patch.dict(theirs, values):
        for table in (ours, theirs):
            table["first_import"] = None
            del table["kept"]
    assert dict(ours) == theirs == start


def test_one_instance_is_entered_in_turn_and_nested() -> None:
    table, start = _table()
    faking = patched_sys_modules({"faked": None}, _table=table)
    for _ in range(2):
        with faking:
            assert table["faked"] is None
            with faking:
                table["inner"] = None
            assert "inner" not in table
            assert table["faked"] is None
        assert dict(table) == start


def test_the_exit_restores_when_the_block_raises() -> None:
    table, start = _table()
    with pytest.raises(RuntimeError):
        with patched_sys_modules({"faked": None}, _table=table):
            raise RuntimeError("boom")
    assert dict(table) == start


def test_the_default_table_is_sys_modules_and_the_package_stays_bound() -> None:
    name = "module_table_probe_that_is_not_installed"
    with patched_sys_modules({name: None}):
        assert sys.modules[name] is None
        with pytest.raises(ImportError):
            __import__(name)
        assert sys.modules["kiro_crew"] is kiro_crew
    assert name not in sys.modules
    assert sys.modules["kiro_crew"] is kiro_crew


def _package_table() -> tuple[dict, types.ModuleType, types.ModuleType]:
    package, child = types.ModuleType("pkg"), types.ModuleType("pkg.child")
    package.child = child
    return {"pkg": package, "pkg.child": child}, package, child


def test_a_module_first_imported_in_the_block_leaves_its_package_too() -> None:
    """An import binds the module on its parent; the exit takes both away.

    A binding left behind would hand ``from pkg import fresh`` a module the table
    does not hold, while ``import pkg.fresh`` builds a second one.
    """
    table, package, _ = _package_table()
    with patched_sys_modules(_table=table):
        fresh = types.ModuleType("pkg.fresh")
        table["pkg.fresh"] = fresh
        package.fresh = fresh
    assert "pkg.fresh" not in table
    assert not hasattr(package, "fresh")


def test_a_child_imported_again_in_the_block_is_bound_back_on_its_package() -> None:
    table, package, child = _package_table()
    with patched_sys_modules(_table=table):
        again = types.ModuleType("pkg.child")
        table["pkg.child"] = again
        package.child = again
    assert table["pkg.child"] is child
    assert package.child is child


def test_a_package_attribute_the_import_did_not_bind_is_left_alone() -> None:
    """A facade name that shadows its submodule on purpose is not the import's."""
    table, package, _ = _package_table()
    export = object()
    package.child = export
    with patched_sys_modules({"pkg.blocked": None}, _table=table):
        table["pkg.child"] = types.ModuleType("pkg.child")
        table["pkg.other"] = types.ModuleType("pkg.other")
        package.blocked = "set by the test"
    assert package.child is export
    assert package.blocked == "set by the test"


def test_a_real_import_in_the_block_leaves_no_binding_on_its_package(tmp_path, monkeypatch) -> None:
    root = "module_table_binding_probe"
    (tmp_path / root).mkdir()
    (tmp_path / root / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / root / "child.py").write_text("VALUE = 1\n", encoding="utf-8")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec = importlib.util.spec_from_file_location(
        root, tmp_path / root / "__init__.py", submodule_search_locations=[str(tmp_path / root)]
    )
    assert spec is not None and spec.loader is not None
    package = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, root, package)
    spec.loader.exec_module(package)

    with patched_sys_modules():
        child = importlib.import_module(f"{root}.child")
        assert package.child is child
    assert f"{root}.child" not in sys.modules
    assert not hasattr(package, "child")
