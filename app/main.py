"""
kubernetes-azure-devops-cicd-poc — Application Core
Simulates a cloud-native microservice with Azure Key Vault integration,
container registry helpers, and health endpoint logic.
"""

import os
from typing import Optional


# ---------------------------------------------------------------------------
# Key Vault Secret Resolver
# ---------------------------------------------------------------------------

class KeyVaultClient:
    """Simulates Azure Key Vault secret retrieval (no live calls in tests)."""

    def __init__(self, vault_url: str, credential=None):
        self.vault_url = vault_url
        self._secrets: dict = {}

    def set_secret(self, name: str, value: str) -> None:
        """Seed a secret (used in tests / local mock)."""
        self._secrets[name] = value

    def get_secret(self, name: str) -> Optional[str]:
        """Return secret value or None if missing."""
        return self._secrets.get(name)

    def list_secrets(self) -> list:
        return list(self._secrets.keys())

    def delete_secret(self, name: str) -> bool:
        if name in self._secrets:
            del self._secrets[name]
            return True
        return False


# ---------------------------------------------------------------------------
# Container Registry (ACR/ECR) Helpers
# ---------------------------------------------------------------------------

class ContainerRegistryConfig:
    """Configuration model for container registry integration."""

    def __init__(self, registry_url: str, repository: str, tag: str = "latest"):
        self.registry_url = registry_url
        self.repository = repository
        self.tag = tag

    @property
    def full_image_ref(self) -> str:
        return f"{self.registry_url}/{self.repository}:{self.tag}"

    def is_acr(self) -> bool:
        return "azurecr.io" in self.registry_url

    def is_ecr(self) -> bool:
        return "amazonaws.com" in self.registry_url

    def validate(self) -> bool:
        return bool(self.registry_url and self.repository and self.tag)


# ---------------------------------------------------------------------------
# Helm Release Config
# ---------------------------------------------------------------------------

class HelmRelease:
    """Represents a Helm chart release configuration."""

    def __init__(self, release_name: str, chart: str, namespace: str, values: dict = None):
        self.release_name = release_name
        self.chart = chart
        self.namespace = namespace
        self.values = values or {}

    def get_value(self, key: str, default=None):
        return self.values.get(key, default)

    def set_value(self, key: str, value) -> None:
        self.values[key] = value

    def to_upgrade_command(self) -> str:
        values_str = " ".join(
            f"--set {k}={v}" for k, v in self.values.items()
        )
        return (
            f"helm upgrade --install {self.release_name} {self.chart} "
            f"--namespace {self.namespace} {values_str}"
        ).strip()


# ---------------------------------------------------------------------------
# ArgoCD Application
# ---------------------------------------------------------------------------

class ArgoCDApplication:
    """Models an ArgoCD Application manifest."""

    def __init__(self, name: str, repo_url: str, path: str,
                 target_namespace: str, server: str = "https://kubernetes.default.svc"):
        self.name = name
        self.repo_url = repo_url
        self.path = path
        self.target_namespace = target_namespace
        self.server = server
        self.sync_policy: dict = {}

    def enable_auto_sync(self, self_heal: bool = True, prune: bool = True) -> None:
        self.sync_policy = {
            "automated": {"selfHeal": self_heal, "prune": prune}
        }

    def is_auto_sync_enabled(self) -> bool:
        return "automated" in self.sync_policy

    def to_manifest(self) -> dict:
        manifest = {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "Application",
            "metadata": {"name": self.name, "namespace": "argocd"},
            "spec": {
                "source": {
                    "repoURL": self.repo_url,
                    "path": self.path,
                    "targetRevision": "HEAD",
                },
                "destination": {
                    "server": self.server,
                    "namespace": self.target_namespace,
                },
                "project": "default",
            },
        }
        if self.sync_policy:
            manifest["spec"]["syncPolicy"] = self.sync_policy
        return manifest


# ---------------------------------------------------------------------------
# Kafka Topic Config
# ---------------------------------------------------------------------------

class KafkaTopic:
    """Models a Kafka topic configuration for Kubernetes deployment."""

    def __init__(self, name: str, partitions: int = 3, replication_factor: int = 1):
        self.name = name
        self.partitions = partitions
        self.replication_factor = replication_factor

    def validate(self) -> bool:
        return (
            bool(self.name)
            and self.partitions >= 1
            and self.replication_factor >= 1
        )

    def to_k8s_resource(self) -> dict:
        return {
            "apiVersion": "kafka.strimzi.io/v1beta2",
            "kind": "KafkaTopic",
            "metadata": {"name": self.name, "labels": {"strimzi.io/cluster": "kafka-cluster"}},
            "spec": {
                "partitions": self.partitions,
                "replicas": self.replication_factor,
            },
        }


# ---------------------------------------------------------------------------
# RabbitMQ Queue Config
# ---------------------------------------------------------------------------

class RabbitMQQueue:
    """Models a RabbitMQ queue configuration."""

    def __init__(self, name: str, durable: bool = True, max_length: Optional[int] = None):
        self.name = name
        self.durable = durable
        self.max_length = max_length
        self.bindings: list = []

    def bind_exchange(self, exchange: str, routing_key: str) -> None:
        self.bindings.append({"exchange": exchange, "routing_key": routing_key})

    def to_config(self) -> dict:
        config: dict = {"name": self.name, "durable": self.durable}
        if self.max_length is not None:
            config["x-max-length"] = self.max_length
        config["bindings"] = self.bindings
        return config


# ---------------------------------------------------------------------------
# Azure DevOps Pipeline Builder
# ---------------------------------------------------------------------------

class AzureDevOpsPipeline:
    """Builds Azure DevOps YAML pipeline definitions programmatically."""

    def __init__(self, name: str, trigger_branches: list = None):
        self.name = name
        self.trigger_branches = trigger_branches or ["main"]
        self.stages: list = []

    def add_stage(self, stage_id: str, display_name: str, jobs: list) -> None:
        self.stages.append({
            "stage": stage_id,
            "displayName": display_name,
            "jobs": jobs,
        })

    def get_stage(self, stage_id: str) -> Optional[dict]:
        for stage in self.stages:
            if stage["stage"] == stage_id:
                return stage
        return None

    def stage_count(self) -> int:
        return len(self.stages)

    def has_trigger(self, branch: str) -> bool:
        return branch in self.trigger_branches


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------

class HealthCheck:
    """Kubernetes liveness/readiness probe simulator."""

    def __init__(self, service_name: str):
        self.service_name = service_name
        self._dependencies: dict = {}

    def register_dependency(self, name: str, healthy: bool) -> None:
        self._dependencies[name] = healthy

    def is_ready(self) -> bool:
        return all(self._dependencies.values())

    def is_live(self) -> bool:
        return True  # process is running

    def status(self) -> dict:
        return {
            "service": self.service_name,
            "live": self.is_live(),
            "ready": self.is_ready(),
            "dependencies": self._dependencies,
        }
