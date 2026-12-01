# ClassicApp: One Docker App, Two Clouds

One container image (FastAPI + HTML/JS UI, demo login) runs locally, on AWS (ECS Express Mode), and on Google Cloud (Cloud Run). It reads customers from an existing MySQL `classicmodels` database. The database is not part of the container.

```
GitHub ──▶ Cloud Shell ──▶ build image ──▶ ECR ──▶ ECS Express Mode        (docs/aws.md)
                                      └──▶ Artifact Registry ──▶ Cloud Run (docs/gcp.md)
```

**Prerequisites:** personal AWS and/or Google Cloud account with billing and a budget alert (an alert is not a spending cap), GitHub account, Git, Docker Desktop running, and a MySQL database that already holds `classicmodels` and accepts connections from the internet. Use your own account, never a root login or a university project. Charges apply; finish with cleanup.

## 1. Run locally

```bash
export DB_PASSWORD=<your mysql password>        # skip if your MySQL root has no password
docker compose up --build -d                    # http://localhost:8000  (demo / classic-demo)
make test                                       # smoke test
docker compose down
```

The app reaches MySQL on your computer at `host.docker.internal:3306`. Other database: `DB_HOST=... DB_USER=... docker compose up -d app`.

Settings the app reads (the same on every platform):

| Variable | Default | In the cloud |
|----------|---------|--------------|
| `DB_HOST` | `localhost` | plain environment variable |
| `DB_USER` | `root` | plain environment variable |
| `DB_NAME` | `classicmodels` | plain environment variable |
| `DB_PASSWORD` | none | secret manager |
| `SESSION_SECRET` | dev value | secret manager |

Unit tests (SQLite, no database needed):

```bash
pip install -r requirements.txt httpx
PYTHONPATH=src python -m unittest discover -s tests -v
```

## 2. Push the code to GitHub

```bash
git init && git add . && git commit -m "ClassicApp"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/classic-app.git
git push -u origin main
```

Create the repository empty (no README or license). Never commit credentials. Authenticate through Git Credential Manager in your browser if prompted. If the push fails after the commit succeeds, fix authentication and retry only the push.

## 3. Deploy

In the cloud's shell, clone the repository, then follow one guide (or both):

```bash
git clone https://github.com/YOUR_USERNAME/classic-app.git && cd classic-app
```

| Cloud | Guide | Service | Registry |
|-------|-------|---------|----------|
| AWS (us-east-2) | [aws.md](docs/aws.md) | ECS Express Mode | ECR |
| Google Cloud (us-central1) | [gcp.md](docs/gcp.md) | Cloud Run | Artifact Registry |

Add the test workflow first: `mkdir -p .github/workflows && cp github-actions/test.yml .github/workflows/test.yml`. The deploy workflows also run the tests before deploying.

Each guide: deploy manually, verify, redeploy, optionally automate with GitHub Actions (templates in [github-actions/](github-actions/)), clean up.

**Your database must be reachable from the cloud.** Allow inbound 3306 from the internet (lab only: throwaway database, limited user, never real data). Both services use dynamic outbound IPs, so you cannot restrict this to one address without extra networking.

## Files

```
cloud-deployment/
├── src/                 app.py, auth.py, config.py, static/ (HTML/JS/CSS, logo)
├── tests/               unit tests (SQLite, no database needed)
├── scripts/test-api.sh  smoke test against a running app
├── docs/                aws.md, gcp.md deployment guides
├── github-actions/      test.yml, deploy-aws.yml, deploy-gcp.yml templates
└── Dockerfile  docker-compose.yml  Makefile  requirements.txt
```

## Reflection

What changes between local Docker execution, manual cloud deployment, and automated redeployment? Where is the image built and stored on each cloud? Why use short-lived identity federation instead of access keys? What would you change before putting real data behind this app?
