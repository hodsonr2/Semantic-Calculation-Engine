"""Executable, auditable semantic operations. No external dependencies."""
__version__ = "0.1.2"
from .engine import Program, State, evaluate, intervene, compare, alternatives, digest
from .zeros import search_zeros
from .zeros_factorized import search_factorized_zeros
