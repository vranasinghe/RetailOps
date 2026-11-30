"""In-process champion cache. A failed activation does not drop the previous model."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any


class ChampionCache:
    """Keep one loaded model. Swap only after a successful health check."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.version: str | None = None
        self.model: Any = None
        self.loads: int = 0

    def get(self, version: str, loader: Callable[[], Any]) -> Any:
        with self._lock:
            if self.version == version and self.model is not None:
                return self.model
            loaded = loader()
            self.version = version
            self.model = loaded
            self.loads += 1
            return loaded

    def restore(self, version: str | None, model: Any) -> None:
        with self._lock:
            self.version = version
            self.model = model
