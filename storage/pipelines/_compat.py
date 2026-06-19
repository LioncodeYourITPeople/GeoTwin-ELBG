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
