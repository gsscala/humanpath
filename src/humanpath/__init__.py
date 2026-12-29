"""Human-like mouse trajectories from real recorded movements."""

from importlib.metadata import PackageNotFoundError, version

from .geometry import Point
from .trajectory import REPORT_RATE, Trajectory, generate

try:
    __version__ = version("humanpath")
except PackageNotFoundError:
    __version__ = "0+unknown"

__all__ = ["REPORT_RATE", "Point", "Trajectory", "__version__", "generate"]
