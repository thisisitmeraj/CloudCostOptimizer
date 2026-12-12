# Deployment guide

For local Docker Compose configuration, startup, restart and service addresses, use the [repository README](../README.md). Use [the handoff](../HANDOFF.md) to check build and runtime verification.

## Cloud deployment status

The repository contains Terraform modules for Azure networking, AKS, PostgreSQL and monitoring, Kubernetes manifests, and an Azure DevOps pipeline. These are deployment inputs for M7. Local Compose recovery does not apply them. Live read-only Azure ingestion has its own M3 acceptance criteria in the [roadmap](ROADMAP.md).

The following baseline deployment notes describe future cloud work. Validate the target environment, files and permissions during M7.

## Azure Infrastructure (Terraform)

### 1. Initialize

```bash
cd terraform
terraform init
```

### 2. Plan & Apply

```bash
terraform plan -var="db_admin_password=<strong-password>"
terraform apply -var="db_admin_password=<strong-password>"
```

### 3. Configure kubectl

```bash
az aks get-credentials --resource-group rg-costoptimizer-prod --name aks-costoptimizer
```

## Kubernetes Deployment

### 1. Create namespace and secrets

```bash
kubectl apply -f kubernetes/namespace.yaml
# Edit kubernetes/secrets.yaml with real values, then:
kubectl apply -f kubernetes/secrets.yaml
kubectl apply -f kubernetes/configmap.yaml
kubectl apply -f kubernetes/pvc.yaml
```

### 2. Deploy applications

```bash
export ACR_NAME=acrcostoptimizer
envsubst < kubernetes/backend-deployment.yaml | kubectl apply -f -
envsubst < kubernetes/frontend-deployment.yaml | kubectl apply -f -
kubectl apply -f kubernetes/ingress.yaml
kubectl apply -f kubernetes/hpa.yaml
```

### 3. Verify

```bash
kubectl get pods -n cost-optimizer
kubectl get ingress -n cost-optimizer
```

## Azure DevOps CI/CD

1. Create service connections for ACR and AKS
2. Import `pipelines/azure-pipelines.yml`
3. Configure variable group with secrets
4. Create `production` environment with approval gates

## Azure AD Configuration

1. Register app in Azure AD
2. Add redirect URI: `https://<domain>/api/v1/auth/azure/callback`
3. Grant API permissions: `openid`, `profile`, `email`
4. Set environment variables: `AZURE_AD_TENANT_ID`, `AZURE_AD_CLIENT_ID`, `AZURE_AD_CLIENT_SECRET`

## Azure Cost Ingestion Setup

1. Create service principal with roles:
   - Cost Management Reader
   - Reader
   - Monitoring Reader
2. Connect subscription via API or UI
3. Trigger sync: `POST /api/v1/subscriptions/{id}/sync`

## Production Checklist

- [ ] Change `SECRET_KEY` (use Key Vault)
- [ ] Enable TLS on Ingress
- [ ] Configure SMTP and Teams webhook for alerts
- [ ] Set up database backups
- [ ] Configure HPA and resource limits
- [ ] Enable Azure Monitor alerts
- [ ] Review CORS origins
- [ ] Rotate service principal credentials quarterly
