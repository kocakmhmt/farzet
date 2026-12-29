"""farzet: write down what your code assumes, and find out when it is wrong."""

from ._core import AssumptionBroken, assume, configure, farzet, flush, watch

__version__ = "0.3.0"
__all__ = ["AssumptionBroken", "assume", "configure", "farzet", "flush", "watch"]
