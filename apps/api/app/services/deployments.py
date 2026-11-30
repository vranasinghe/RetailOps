"""Deployment decisions. A failed health check restores the previous champion."""

from __future__ import annotations

from app.services.cache import ChampionCache
from app.services.registry import ActivationError, RegistryGateway


class DeploymentController:
    """Promote or roll back through the registry gateway and the model cache."""

    def __init__(self, registry: RegistryGateway, cache: ChampionCache) -> None:
        self.registry = registry
        self.cache = cache

    def activate(self, model_name: str, version: str, *, force_fail: bool = False) -> str:
        previous = self.registry.champion_version(model_name)
        previous_model = self.cache.model
        try:
            if force_fail:
                raise ActivationError("forced health failure")
            self.registry.verify_health(model_name, version)
            self.registry.promote(model_name, version)
            self.cache.get(version, lambda: self.registry.load_champion(model_name))
        except Exception as exc:
            if previous is not None:
                self.registry.promote(model_name, previous)
            self.cache.restore(previous, previous_model)
            raise ActivationError(str(exc)) from exc
        return previous or ""

    def rollback(self, model_name: str, version: str) -> None:
        self.registry.verify_health(model_name, version)
        self.registry.promote(model_name, version)
        self.cache.get(version, lambda: self.registry.load_champion(model_name))
