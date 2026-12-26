"""Offline structural checks; API schema validation still needs a cluster or kubeconform."""
from pathlib import Path

import yaml


root = Path(__file__).resolve().parents[1] / "kubernetes"
objects = []
for path in sorted(root.glob("*.yaml")):
    if path.name == "secrets.yaml":  # Local ignored operator data is never validated or emitted.
        continue
    with path.open(encoding="utf-8") as source:
        objects.extend(item for item in yaml.safe_load_all(source) if item)
keys = {(item["kind"], item["metadata"]["name"]) for item in objects}
required = {
    ("Deployment", "cost-optimizer-backend"),
    ("Deployment", "cost-optimizer-frontend"),
    ("Service", "backend"),
    ("Service", "cost-optimizer-backend"),
    ("Service", "cost-optimizer-frontend"),
    ("NetworkPolicy", "backend-ingress"),
    ("NetworkPolicy", "frontend-ingress"),
    ("PersistentVolumeClaim", "reports-pvc"),
    ("Job", "cost-optimizer-migrate-${RELEASE_ID}"),
}
assert required <= keys, required - keys
assert all(item["kind"] != "Secret" for item in objects)
for item in objects:
    if item["kind"] == "Deployment":
        container = item["spec"]["template"]["spec"]["containers"][0]
        assert all(name in container for name in ("startupProbe", "readinessProbe", "livenessProbe", "resources"))
        assert item["spec"]["strategy"]["rollingUpdate"]["maxUnavailable"] == 0
print(f"Validated {len(objects)} YAML documents and deployment invariants (offline structure only)")
