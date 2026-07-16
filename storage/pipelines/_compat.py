"""Compatibility shims for Bonobo on Python 3.10+."""

import collections
import collections.abc
import warnings

# Bonobo's fs dependency imports pkg_resources; setuptools 81+ warns on each import.
warnings.filterwarnings(
    "ignore",
    message=r"pkg_resources is deprecated as an API\..*",
    category=UserWarning,
)

_LEGACY_ALIASES = (
    "Iterable",
    "Mapping",
    "MutableMapping",
    "Callable",
    "Sequence",
)

for _name in _LEGACY_ALIASES:
    if not hasattr(collections, _name):
        setattr(collections, _name, getattr(collections.abc, _name))


def _patch_mondrian_logging_style() -> None:
    """Mondrian's PercentStyle subclass omits _defaults (required since Python 3.10)."""
    try:
        from mondrian import formatters as mondrian_formatters
    except ImportError:
        return

    _orig_init = mondrian_formatters._Style.__init__

    def _init_with_defaults(self, *args: object, **kwargs: object) -> None:
        _orig_init(self, *args, **kwargs)
        if not hasattr(self, "_defaults"):
            self._defaults = None

    mondrian_formatters._Style.__init__ = _init_with_defaults  # type: ignore[method-assign]


_patch_mondrian_logging_style()


def _patch_bonobo_lifecycle_stop() -> None:
    """Make node stop() idempotent when threadpool nodes never entered their loop.

    Bonobo's default threadpool strategy can call ``stop()`` on downstream nodes
    (via graph shutdown or input finalization) before their worker thread has
    called ``start()``. Upstream extract/transform nodes on fast dry-run graphs
    can finish while the load node is still queued on the executor.
    """
    try:
        from bonobo.execution.contexts.base import Lifecycle
    except ImportError:
        return

    _orig_stop = Lifecycle.stop

    def stop(self) -> None:
        if not self.started:
            return
        _orig_stop(self)

    Lifecycle.stop = stop  # type: ignore[method-assign]


_patch_bonobo_lifecycle_stop()
