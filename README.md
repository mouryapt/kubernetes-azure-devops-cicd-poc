# kubernetes-azure-devops-cicd-poc

Proof-of-concept demonstrating production-grade Kubernetes infrastructure with Azure DevOps CI/CD, ArgoCD GitOps automation, Kafka and RabbitMQ on StatefulSets, Azure Key Vault secret injection, and ACR container registry automation.

## Architecture

- **Kubernetes** — multi-namespace cluster with Helm chart deployments and pod disruption budgets
- **Azure DevOps** — three-stage YAML pipeline: Build (Docker + ACR push), Test (pytest), Deploy (Helm upgrade)
- **ArgoCD** — GitOps Application with automated sync, self-heal, and prune from GitLab repository
- **Helm Charts** — parameterised chart with HPA, Key Vault env injection, liveness/readiness probes
- **Kafka** — Strimzi operator deployment with KafkaTopic CRDs (order-events, user-events)
- **RabbitMQ** — StatefulSet with PodDisruptionBudget (minAvailable: 2), credentials from Key Vault
- **Azure Key Vault** — SecretProviderClass via CSI driver, workload identity managed
- **ACR/ECR** — multi-stage Dockerfile with layer caching optimisation

## Structure

```
├── app/                        # Core application and domain models
├── helm/                       # Helm chart (Chart.yaml, values.yaml, templates/)
├── argocd/                     # ArgoCD Application manifest
├── azure-devops/               # azure-pipelines.yml (Build → Test → Deploy)
├── kafka/                      # Strimzi Kafka cluster + KafkaTopic CRDs
├── rabbitmq/                   # RabbitMQ StatefulSet + PodDisruptionBudget
├── keyvault/                   # SecretProviderClass for Azure Key Vault CSI
├── tests/                      # pytest suite (33 tests across all components)
├── Dockerfile                  # Multi-stage optimised build
└── requirements.txt
```

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

Expected: **33 passed**

## Key Patterns Demonstrated

1. Multi-stage Docker builds for minimal image size and ACR layer cache efficiency
2. ArgoCD auto-sync with self-heal for drift correction without manual intervention
3. Azure Key Vault CSI integration — secrets never stored in cluster YAML
4. Kafka StatefulSet with replication factor 3 and PVC-backed persistence
5. RabbitMQ PodDisruptionBudget ensuring minimum 2 replicas during node drain
6. Azure DevOps pipeline with environment approval gates before production deploy
