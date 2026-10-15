"""HypoDoc command line package."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("hypodoc")
except PackageNotFoundError:
    __version__ = "0+uninstalled"
