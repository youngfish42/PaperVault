# PaperVault production

GitHub Actions publishes the public multi-architecture image. A cluster CronJob
checks the GHCR `main` digest every five minutes and patches only the PaperVault
Deployment when it changes. Version tags do not deploy. Check rollout status
separately from the build. SSH and cluster credentials are unnecessary in Actions.

## Bootstrap

Use the production Kubernetes context and an existing `papervault` namespace.
Provision the `papervault-runtime` Secret through the operator's secret store.
Set a random persistent PAPERVAULT_SECRET_KEY, the application's GitHub and
Zhihu OAuth variables, and the analytics variables from .env.example. The
dataset is public. Do not copy a dataset writer token to the web server.

Run from the repository root. The application manifest pins the bootstrap
image. Reapplying it later resets the image, so preserve the live digest when
changing the Pod template. The application Service must exist before Caddy
starts so Kubernetes provides PAPERVAULT_SERVICE_HOST.

```sh
kubectl apply -f deploy/kubernetes.yaml
kubectl -n papervault rollout status deployment/papervault --timeout=40m
kubectl apply -f deploy/edge.yaml
bash deploy/route.sh
kubectl -n papervault create configmap papervault-release \
  --from-file=deploy/reconcile.py --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deploy/reconcile.yaml
```

Caddy handles ACME and stores its certificates on the local PVC. Traefik
passes these two SNI names through and forwards HTTP challenges. Re-run the
route script after replacing the shared routing ConfigMap or recreating the
edge Service. Restart Caddy after changing its ConfigMap. Both PVCs are local
to turn-kor1. Back up users.sqlite3 before moving nodes. The paper index is
derived from the public Hugging Face dataset. The startup probe allows 35
minutes for the first build. Readiness also requires a nonempty corpus.

## Verification and rollback

```sh
kubectl -n papervault get cronjob,jobs,pods -o wide
kubectl -n papervault rollout status deployment/papervault --timeout=40m
curl -fsS https://papervault.top/api/v1/healthz
curl -fsS 'https://papervault.top/api/v1/papers?q=transformer&page_size=1'
```

To roll back, suspend reconciliation first. Check rollout history, select a
known good revision, and resume reconciliation only after repairing the main
image. Preserve the PVCs. To detach the hostnames after moving DNS elsewhere,
run `bash deploy/route.sh remove`.

```sh
kubectl -n papervault patch cronjob papervault-release --type=merge -p '{"spec":{"suspend":true}}'
kubectl -n papervault rollout history deployment/papervault
kubectl -n papervault rollout undo deployment/papervault --to-revision="$REVISION"
kubectl -n papervault patch cronjob papervault-release --type=merge -p '{"spec":{"suspend":false}}'
```

## Optional haru runner

Only enable PAPERVAULT_HARU_RUNNER=true after a repository administrator has
registered a dedicated isolated Linux x64 runner with label papervault-haru
and verified Docker Buildx, Python 3.10 and Node 20 support. Use an isolated
ephemeral environment without access to the host Docker socket, other runners
or production credentials. Public pull requests, tags and manual runs stay on
GitHub-hosted machines. Unset the variable to restore hosted main builds.
The legacy deploy.sh is retained for the old Docker host only.
