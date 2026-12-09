"""Private mutation guard for assistant-owned conversation/action records."""

from contextlib import contextmanager
from contextvars import ContextVar


_MUTATION_DEPTH = ContextVar("ai_sales_agent_internal_mutation_depth", default=0)


@contextmanager
def internal_mutation():
    """Allow Python service/controller mutations, never a caller-supplied context flag."""
    token = _MUTATION_DEPTH.set(_MUTATION_DEPTH.get() + 1)
    try:
        yield
    finally:
        _MUTATION_DEPTH.reset(token)


def mutation_is_internal() -> bool:
    return _MUTATION_DEPTH.get() > 0
