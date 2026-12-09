# Deployment Guide

## Prerequisites

- Docker & Docker Compose
- Azure subscription with Cost Management Reader permissions
- (Production) Azure CLI, kubectl, Terraform 1.5+

## Local Development

### 1. Start infrastructure

```bash
docker-compose up -d postgres redis
```

### 2. Configure backend

```bash
cd backend
cp .env.example .env
pip install -r requirements.txt
```

### 3. Seed demo data

```bash
python scripts/seed_demo_data.py
```

### 4. Run backend

```bash
uvicorn app.main:app --reload --port 8000
```

### 5. Run frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 — login with `admin@costoptimizer.local` / `Admin123!`

## Docker Compose (Full Stack)

```bash
docker-compose up --build
```

| Service  | URL |
|----------|-----|
| Frontend | http://localhost:3000 |
| API      | http://localhost:8000/api/docs |
| Postgres | localhost:5432 |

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
