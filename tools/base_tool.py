from abc import ABC, abstractmethod


class BaseTool(ABC):

    # How long a successful result stays fresh, in seconds. None means the
    # global default. An explicit CACHE_TTL_SECONDS overrides this.
    cache_ttl = None

    @abstractmethod
    def run(self, **kwargs):
        pass

    def cache_params(self, **kwargs):
        """The inputs that actually change this tool's result.

        Override to leave out irrelevant ones: keying a visa lookup on the
        whole request would miss the cache whenever the budget changed.
        """
        return kwargs


def normalize(value):
    """Case/whitespace-insensitive form of a text input, for cache keys."""
    return str(value or "").strip().lower()
