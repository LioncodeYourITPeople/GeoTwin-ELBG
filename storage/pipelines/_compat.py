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
