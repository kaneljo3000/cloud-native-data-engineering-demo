# Deploy ClassicApp to Google Cloud Run (us-central1)

Run in Google Cloud Shell (Bash) after cloning the repository ([README.md](../README.md) step 3). Use a dedicated, billing-enabled project that you own. Never use a shared project.

## 1. Configure the project

```bash
gcloud config set project YOUR_PROJECT_ID
PROJECT_ID=$(gcloud config get-value project)
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com compute.googleapis.com iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com
BUILD_SA=$(gcloud builds get-default-service-account --project="$PROJECT_ID")
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$BUILD_SA" --role=roles/run.builder
export DB_HOST=<your database host> DB_USER=<your database user>
```

Allow a few minutes for permissions to propagate.

## 2. Store secrets

```bash
read -r -s -p "Database password: " DB_PASSWORD; echo
printf %s "$DB_PASSWORD" | gcloud secrets create classic-db-password --data-file=-
openssl rand -hex 32 | tr -d '\n' | gcloud secrets create classic-session-secret --data-file=-
RUNTIME_SA="$PROJECT_NUMBER-compute@developer.gserviceaccount.com"
for S in classic-db-password classic-session-secret; do
  gcloud secrets add-iam-policy-binding $S --member="serviceAccount:$RUNTIME_SA" --role=roles/secretmanager.secretAccessor
done
```

`RUNTIME_SA` is the default account Cloud Run services run as. If your project uses a different one, substitute it.

## 3. Deploy manually

```bash
gcloud run deploy classic-app --source . --region us-central1 --port 8000 \
  --allow-unauthenticated --ingress all --max-instances=2 \
  --set-env-vars "DB_HOST=$DB_HOST,DB_USER=$DB_USER,DB_NAME=classicmodels" \
  --set-secrets "DB_PASSWORD=classic-db-password:latest,SESSION_SECRET=classic-session-secret:latest"
```

Confirm repository creation if prompted. Cloud Build builds the image from the `Dockerfile` and stores it in Artifact Registry. `--allow-unauthenticated` gives `allUsers` the Invoker role. The app has its own demo login, but anyone can reach it.

## 4. Verify and redeploy

```bash
URL=$(gcloud run services describe classic-app --region us-central1 --format='value(status.url)')
echo "$URL"
./scripts/test-api.sh "$URL"
gcloud run services get-iam-policy classic-app --region us-central1
```

Open the URL in a private window and log in with `demo` / `classic-demo`. The policy should list `allUsers` with `roles/run.invoker`. If health reports a database error, check `DB_HOST`, the secret, and that your database allows port 3306 from the internet. Read logs with `gcloud run services logs read classic-app --region us-central1`.

Redeploy after a code change (commit, push, then in Cloud Shell). Environment, secrets and public access are kept:

```bash
git pull --ff-only
gcloud run deploy classic-app --source . --region us-central1 --port 8000 --max-instances=2 --quiet
```

## 5. GitHub Actions redeployment (optional)

Complete manual deployment first. Configure keyless authentication, restricted to your repository and `main`:

```bash
REPO=YOUR_USERNAME/classic-app
SA="classic-github@$PROJECT_ID.iam.gserviceaccount.com"
RUN_SA=$(gcloud run services describe classic-app --region us-central1 --format='value(spec.template.spec.serviceAccountName)')
gcloud iam service-accounts create classic-github
for ROLE in roles/run.sourceDeveloper roles/serviceusage.serviceUsageConsumer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$SA" --role="$ROLE"
done
gcloud iam service-accounts add-iam-policy-binding "$RUN_SA" --member="serviceAccount:$SA" --role=roles/iam.serviceAccountUser
gcloud iam workload-identity-pools create classic-github --location=global
gcloud iam workload-identity-pools providers create-oidc github \
  --location=global --workload-identity-pool=classic-github \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping='google.subject=assertion.sub,attribute.repository=assertion.repository' \
  --attribute-condition="assertion.repository=='$REPO' && assertion.ref=='refs/heads/main'"
gcloud iam service-accounts add-iam-policy-binding "$SA" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/classic-github/attribute.repository/$REPO"
echo "GCP_PROJECT_ID=$PROJECT_ID"
echo "GCP_SERVICE_ACCOUNT=$SA"
echo "GCP_WIF_PROVIDER=projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/classic-github/providers/github"
```

Wait five minutes. In GitHub open your **repository**, Settings, Secrets and variables, Actions, **Variables**, and create three variables from the printed values (copy only the part after `=`): `GCP_PROJECT_ID`, `GCP_SERVICE_ACCOUNT`, `GCP_WIF_PROVIDER`. These are variables, not secrets, and no key file is needed. The provider name uses the numeric project number.

```bash
mkdir -p .github/workflows && cp github-actions/deploy-gcp.yml .github/workflows/deploy.yml
git add .github && git commit -m "Automate deployment" && git push origin main
```

Watch the **Actions** tab, then refresh the public URL and check the new revision in Cloud Run. The workflow reuses the environment and secrets already set on the service.

**Troubleshooting:** `unauthorized_client` with `rejected by the attribute condition` means the repository owner/name or branch does not match the provider condition. Check it with `gcloud iam workload-identity-pools providers describe github --workload-identity-pool=classic-github --location=global --format='yaml(attributeCondition,attributeMapping)'`, check the three variables, wait five minutes, and re-run the job. Do not create another service account or remove the repository restriction. Never print tokens.

## 6. Cleanup

```bash
gcloud run services delete classic-app --region us-central1
gcloud artifacts repositories delete cloud-run-source-deploy --location us-central1
gcloud secrets delete classic-db-password
gcloud secrets delete classic-session-secret
```

Delete the `classic-github` pool and service account if you created them. In a dedicated disposable project, deleting the whole project from the console (after checking its ID) is the simplest full cleanup, including build storage and IAM. Never delete a shared project. Close public access to your database. Check billing afterward.

References: [Deploy from source](https://cloud.google.com/run/docs/deploying-source-code), [Workload Identity Federation for pipelines](https://cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
