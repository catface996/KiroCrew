"""Fake ``sys.modules`` entries for a block without ever emptying the table.

``mock.patch.dict(sys.modules, ...)`` restores on exit with ``clear()`` followed by
``update(original)``. Between the two calls the table is empty, and a thread that
imports ``kiro_crew.something`` in that gap starts loading a second ``kiro_crew``
package; when it registers the package after the refill, ``sys.modules["kiro_crew"]``
is that new object, which has none of the submodule attributes the already-imported
modules were bound under. Every later ``monkeypatch.setattr("kiro_crew.mod.name", ...)``
on that worker then fails with ``AttributeError``.

:func:`patched_sys_modules` gives a block the same view ``patch.dict`` gives it and
restores key by key: an entry the block added is removed, an entry it changed or
removed is put back, and every other entry stays in the table throughout.

An import ends by binding the module on its parent package, so the exit undoes that
binding with the entry: a module first imported in the block leaves its package too,
and a package whose child the block imported again points back at the child it had.
Otherwise ``from kiro_crew import mod`` and a ``monkeypatch.setattr("kiro_crew.mod.x",
...)`` would reach a module the table does not hold, while ``import kiro_crew.mod``
builds another one.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, MutableMapping
from types import TracebackType
from typing import Any

__all__ = ["patched_sys_modules"]

_ABSENT: Any = object()


class patched_sys_modules:  # noqa: N801 - used as a function, like ``patch.dict``
    """Context manager: ``sys.modules`` with *values* set, restored key by key on exit.

    ``patched_sys_modules({"pip": None})`` makes ``import pip`` fail inside the block;
    ``patched_sys_modules()`` only restores. On exit the table holds exactly what it
    held on entry, as after ``patch.dict``: a module first imported inside the block
    is removed again. One instance may be entered more than once, nested or in turn.
    """

    def __init__(
        self,
        values: Mapping[str, Any] | None = None,
        *,
        _table: MutableMapping[str, Any] | None = None,
    ) -> None:
        self._values = dict(values or {})
        self._table = sys.modules if _table is None else _table
        self._entered: list[dict[str, Any]] = []

    def __enter__(self) -> MutableMapping[str, Any]:
        self._entered.append(dict(self._table))
        self._table.update(self._values)
        return self._table

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        table = self._table
        before = self._entered.pop()
        dropped = {name: table.pop(name, None) for name in list(table) if name not in before}
        displaced: dict[str, Any] = {}
        for name, module in before.items():
            current = table.get(name, _ABSENT)
            if current is not module:
                displaced[name] = current
                table[name] = module
        for name, module in dropped.items():
            _rebind_parent(table, name, module, _ABSENT)
        for name, module in displaced.items():
            _rebind_parent(table, name, module, before[name])


def _rebind_parent(table: MutableMapping[str, Any], name: str, left: Any, original: Any) -> None:
    """Point *name*'s parent package back at *original* where the block bound *left*.

    Only a binding to the very object the block left in the table is touched: a
    package attribute that names anything else (a facade's export shadowing a
    submodule, a stand-in the test set) is not the import's, so it stays.
    """
    parent_name, _, child = name.rpartition(".")
    namespace = getattr(table.get(parent_name), "__dict__", None) if parent_name else None
    if left is None or left is _ABSENT or not isinstance(namespace, dict):
        return
    if namespace.get(child, _ABSENT) is not left:
        return
    if original is _ABSENT or original is None:
        del namespace[child]
    else:
        namespace[child] = original
