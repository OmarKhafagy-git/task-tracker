# Task Tracker: GitOps Kubernetes Platform

[![CI](https://github.com/OmarKhafagy-git/task-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/OmarKhafagy-git/task-tracker/actions/workflows/ci.yml)

A small 3-tier web app (Flask API + PostgreSQL + nginx frontend), used as the base for a production-style platform:
it is **tested and security-scanned in CI**, **deployed to Kubernetes by Argo CD from Git**, and runs with
**encrypted secrets, HTTPS and full observability** (metrics, alerts, dashboards, logs).

> **Two repos (GitOps pattern)**
> - **This repo:** application code + CI pipeline
> - **[task-tracker-gitops](https://github.com/OmarKhafagy-git/task-tracker-gitops):** Helm chart, environments, and Argo CD apps. This is what the cluster runs.

## How a change reaches the cluster

```mermaid
flowchart LR
    dev["Developer"] -->|git push| app["App repo<br/>(this repo)"]
    app --> ci["GitHub Actions<br/>test → build → Trivy scan"]
    ci -->|push images| ghcr["GHCR<br/>container registry"]
    ci -->|commit new image tag| gitops["GitOps repo"]
    argo["Argo CD<br/>(inside the cluster)"] -->|watches & pulls| gitops
    argo -->|syncs| k8s["Kubernetes"]
    k8s -->|pulls images| ghcr
```

1. Push to `main` → CI runs the tests against a real PostgreSQL.
2. Two images (`api`, `frontend`) are built, scanned by **Trivy** (the build fails on CRITICAL CVEs), and pushed to GHCR tagged with the commit SHA.
3. A bot commit updates the image tag in the gitops repo.
4. **Argo CD** sees the change and deploys it. Nobody runs `kubectl apply` by hand.
5. **Rollback** = `git revert` the bot commit in the gitops repo.

## Highlights

| Area | What I built |
|---|---|
| **GitOps** | Two-repo pull model with Argo CD (automated sync, self-heal, prune) |
| **CI/CD** | GitHub Actions: pytest with a Postgres service container, matrix builds, Trivy gate, GHCR, automatic image-tag update |
| **Kubernetes** | Helm chart: Deployments, PostgreSQL StatefulSet + PVC, readiness/liveness probes, resource limits, dev/prod values |
| **Security** | Non-root containers, least-privilege workflow permissions, pinned action versions, Sealed Secrets, TLS via cert-manager |
| **Networking** | Gateway API (HTTPS termination, path routing `/api` → API, `/` → frontend) |
| **Observability** | Prometheus metrics + alert rules, Grafana dashboard as code, logs with Loki + Alloy |

## Tech stack

Python (Flask, gunicorn) · PostgreSQL · nginx · Docker · Kubernetes (kind) · Helm · Argo CD · GitHub Actions · GHCR · Trivy ·
Sealed Secrets · cert-manager · Gateway API · Prometheus · Grafana · Alertmanager · Loki · Grafana Alloy

## The application

| Endpoint | What it does |
|---|---|
| `GET /api/tasks` | List tasks |
| `POST /api/tasks` | Create a task (`{"title": "..."}`); empty title → `400` |
| `PATCH /api/tasks/<id>` | Toggle done / not done; unknown id → `404` |
| `GET /health` | Liveness: the process is alive |
| `GET /ready` | Readiness: the database is reachable (`503` if not) |
| `GET /metrics` | Prometheus metrics (requests, status codes, latency per route) |

The API reads its database settings from environment variables (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`).
The frontend is a static page served by nginx, which forwards `/api/` to the API.

## Run it locally

```bash
docker compose up --build
# open http://localhost:8080
```

## Run the tests

```bash
docker compose up -d db
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v
```

## CI pipeline (`.github/workflows/ci.yml`)

```mermaid
flowchart LR
    test["test<br/>pytest + Postgres"] --> build["build (matrix)<br/>api · frontend<br/>Trivy scan → push"]
    build --> update["update-gitops<br/>commit new tag"]
```

- **test:** runs on every push and pull request, against a PostgreSQL service container.
- **build:** only on push to `main`. `fail-fast: false`, so one image failing doesn't cancel the other.
- **update-gitops:** uses a fine-grained token (`GITOPS_TOKEN`) limited to the gitops repo.
- Workflow permissions are read-only by default; only the build job may write packages.

## Problems I hit (and fixed)

- **Trivy blocked the frontend image.** It found 5 CRITICAL CVEs in the base image (brotli, nginx). I fixed them with `apk upgrade` and the nginx mainline image, then started scanning locally before pushing.
- **The first GHCR push was denied** after a cancelled run had half-created the package. A re-run fixed it, and I added `fail-fast: false`.
- **Supply-chain risk.** After the March 2026 compromise of `trivy-action` tags, I pinned both the action and the Trivy binary to versions confirmed safe.

## More screenshots

![CI pipeline](docs/images/ci-pipeline.png)

Argo CD, Grafana and log screenshots are in the [gitops repo](https://github.com/OmarKhafagy-git/task-tracker-gitops).
