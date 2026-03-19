"""
pytest test suite for kubernetes-azure-devops-cicd-poc
Covers: KeyVault, ContainerRegistry, HelmRelease, ArgoCD,
        KafkaTopic, RabbitMQ, AzureDevOpsPipeline, HealthCheck
Minimum 15 tests required.
"""

import pytest
import sys
import os

# Allow importing from app package regardless of working directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.main import (
    KeyVaultClient,
    ContainerRegistryConfig,
    HelmRelease,
    ArgoCDApplication,
    KafkaTopic,
    RabbitMQQueue,
    AzureDevOpsPipeline,
    HealthCheck,
)


# ── KeyVault Tests ────────────────────────────────────────────────────────────

class TestKeyVaultClient:
    def setup_method(self):
        self.kv = KeyVaultClient("https://my-vault.vault.azure.net/")

    def test_set_and_get_secret(self):
        self.kv.set_secret("db-password", "s3cr3t!")
        assert self.kv.get_secret("db-password") == "s3cr3t!"

    def test_get_missing_secret_returns_none(self):
        assert self.kv.get_secret("nonexistent") is None

    def test_list_secrets_returns_names(self):
        self.kv.set_secret("key-a", "val-a")
        self.kv.set_secret("key-b", "val-b")
        names = self.kv.list_secrets()
        assert "key-a" in names
        assert "key-b" in names

    def test_delete_secret_removes_it(self):
        self.kv.set_secret("temp-key", "temp-val")
        result = self.kv.delete_secret("temp-key")
        assert result is True
        assert self.kv.get_secret("temp-key") is None

    def test_delete_nonexistent_secret_returns_false(self):
        assert self.kv.delete_secret("ghost-key") is False

    def test_vault_url_stored(self):
        assert "vault.azure.net" in self.kv.vault_url


# ── Container Registry Tests ──────────────────────────────────────────────────

class TestContainerRegistryConfig:
    def test_acr_image_ref_format(self):
        cfg = ContainerRegistryConfig("myregistry.azurecr.io", "myapp", "v1.2.3")
        assert cfg.full_image_ref == "myregistry.azurecr.io/myapp:v1.2.3"

    def test_is_acr_returns_true_for_azure(self):
        cfg = ContainerRegistryConfig("myregistry.azurecr.io", "myapp", "latest")
        assert cfg.is_acr() is True

    def test_is_ecr_returns_true_for_aws(self):
        cfg = ContainerRegistryConfig("123456789.dkr.ecr.eu-west-1.amazonaws.com", "myapp", "latest")
        assert cfg.is_ecr() is True

    def test_validate_returns_true_for_complete_config(self):
        cfg = ContainerRegistryConfig("myregistry.azurecr.io", "backend", "sha256-abc")
        assert cfg.validate() is True

    def test_validate_returns_false_for_empty_repo(self):
        cfg = ContainerRegistryConfig("myregistry.azurecr.io", "", "latest")
        assert cfg.validate() is False


# ── Helm Release Tests ────────────────────────────────────────────────────────

class TestHelmRelease:
    def test_upgrade_command_contains_release_name(self):
        hr = HelmRelease("myapp", "./helm/myapp", "production")
        cmd = hr.to_upgrade_command()
        assert "myapp" in cmd
        assert "--install" in cmd

    def test_set_and_get_value(self):
        hr = HelmRelease("backend", "./helm/backend", "staging")
        hr.set_value("replicaCount", 3)
        assert hr.get_value("replicaCount") == 3

    def test_get_missing_value_returns_default(self):
        hr = HelmRelease("frontend", "./helm/frontend", "dev")
        assert hr.get_value("nonexistent", "fallback") == "fallback"


# ── ArgoCD Application Tests ──────────────────────────────────────────────────

class TestArgoCDApplication:
    def setup_method(self):
        self.app = ArgoCDApplication(
            name="myapp",
            repo_url="https://github.com/mouryapt/kubernetes-azure-devops-cicd-poc",
            path="helm",
            target_namespace="production",
        )

    def test_auto_sync_disabled_by_default(self):
        assert self.app.is_auto_sync_enabled() is False

    def test_enable_auto_sync_sets_policy(self):
        self.app.enable_auto_sync()
        assert self.app.is_auto_sync_enabled() is True

    def test_manifest_contains_app_name(self):
        manifest = self.app.to_manifest()
        assert manifest["metadata"]["name"] == "myapp"

    def test_manifest_kind_is_application(self):
        manifest = self.app.to_manifest()
        assert manifest["kind"] == "Application"

    def test_manifest_includes_sync_policy_when_enabled(self):
        self.app.enable_auto_sync(self_heal=True, prune=True)
        manifest = self.app.to_manifest()
        assert "syncPolicy" in manifest["spec"]
        assert manifest["spec"]["syncPolicy"]["automated"]["selfHeal"] is True


# ── Kafka Topic Tests ─────────────────────────────────────────────────────────

class TestKafkaTopic:
    def test_valid_topic_passes_validation(self):
        topic = KafkaTopic("order-events", partitions=6, replication_factor=3)
        assert topic.validate() is True

    def test_topic_k8s_resource_has_correct_kind(self):
        topic = KafkaTopic("user-events", partitions=3, replication_factor=1)
        resource = topic.to_k8s_resource()
        assert resource["kind"] == "KafkaTopic"
        assert resource["spec"]["partitions"] == 3

    def test_zero_partitions_fails_validation(self):
        topic = KafkaTopic("bad-topic", partitions=0, replication_factor=1)
        assert topic.validate() is False


# ── RabbitMQ Queue Tests ──────────────────────────────────────────────────────

class TestRabbitMQQueue:
    def test_queue_config_includes_name_and_durability(self):
        q = RabbitMQQueue("task-queue", durable=True)
        cfg = q.to_config()
        assert cfg["name"] == "task-queue"
        assert cfg["durable"] is True

    def test_bind_exchange_adds_binding(self):
        q = RabbitMQQueue("notifications")
        q.bind_exchange("events-exchange", "notification.created")
        cfg = q.to_config()
        assert len(cfg["bindings"]) == 1
        assert cfg["bindings"][0]["exchange"] == "events-exchange"

    def test_max_length_included_when_set(self):
        q = RabbitMQQueue("bounded-queue", max_length=1000)
        cfg = q.to_config()
        assert cfg["x-max-length"] == 1000


# ── Azure DevOps Pipeline Tests ───────────────────────────────────────────────

class TestAzureDevOpsPipeline:
    def test_pipeline_has_trigger_for_main(self):
        pipeline = AzureDevOpsPipeline("ci-pipeline", trigger_branches=["main", "develop"])
        assert pipeline.has_trigger("main") is True

    def test_add_stage_increments_count(self):
        pipeline = AzureDevOpsPipeline("build-deploy")
        pipeline.add_stage("Build", "Build Stage", jobs=[{"job": "BuildApp"}])
        pipeline.add_stage("Deploy", "Deploy Stage", jobs=[{"job": "DeployToK8s"}])
        assert pipeline.stage_count() == 2

    def test_get_stage_returns_correct_stage(self):
        pipeline = AzureDevOpsPipeline("full-pipeline")
        pipeline.add_stage("Test", "Run Tests", jobs=[])
        stage = pipeline.get_stage("Test")
        assert stage is not None
        assert stage["displayName"] == "Run Tests"

    def test_get_nonexistent_stage_returns_none(self):
        pipeline = AzureDevOpsPipeline("minimal-pipeline")
        assert pipeline.get_stage("Nonexistent") is None


# ── Health Check Tests ────────────────────────────────────────────────────────

class TestHealthCheck:
    def test_service_is_live(self):
        hc = HealthCheck("api-service")
        assert hc.is_live() is True

    def test_ready_when_all_deps_healthy(self):
        hc = HealthCheck("api-service")
        hc.register_dependency("kafka", True)
        hc.register_dependency("mongodb", True)
        assert hc.is_ready() is True

    def test_not_ready_when_dep_unhealthy(self):
        hc = HealthCheck("api-service")
        hc.register_dependency("kafka", True)
        hc.register_dependency("rabbitmq", False)
        assert hc.is_ready() is False

    def test_status_includes_service_name(self):
        hc = HealthCheck("worker-service")
        hc.register_dependency("keyvault", True)
        status = hc.status()
        assert status["service"] == "worker-service"
        assert "dependencies" in status
