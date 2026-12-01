# Deploy ClassicApp to AWS (ECS Express Mode, Ohio us-east-2)

Run in AWS CloudShell after cloning the repository ([README.md](../README.md) step 3). Select US East (Ohio). You need a default VPC with public subnets in two Availability Zones and a current AWS CLI v2. Charges apply even when idle (tasks and load balancer).

## 1. Set variables

```bash
export AWS_DEFAULT_REGION=us-east-2
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGISTRY="$ACCOUNT_ID.dkr.ecr.us-east-2.amazonaws.com"
export DB_HOST=<your database host> DB_USER=<your database user>
```

## 2. Store secrets

```bash
read -r -s -p "Database password: " DB_PASSWORD; echo
aws secretsmanager create-secret --name classic-app/db-password --secret-string "$DB_PASSWORD"
aws secretsmanager create-secret --name classic-app/session-secret --secret-string "$(openssl rand -hex 32)"
```

## 3. Build and push the image

```bash
aws ecr create-repository --repository-name classic-app
aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY"
docker build --platform linux/amd64 -t classic-app .
docker tag classic-app "$REGISTRY/classic-app:v1"
docker push "$REGISTRY/classic-app:v1"
```

CloudShell has limited storage. Remove only your own unused images if it fills up.

## 4. Create the roles (once)

```bash
aws iam create-role --role-name classic-task-execution --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
aws iam attach-role-policy --role-name classic-task-execution --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
aws iam put-role-policy --role-name classic-task-execution --policy-name read-secrets --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":\"secretsmanager:GetSecretValue\",\"Resource\":\"arn:aws:secretsmanager:us-east-2:$ACCOUNT_ID:secret:classic-app/*\"}]}"
aws iam create-role --role-name classic-express-infrastructure --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
aws iam attach-role-policy --role-name classic-express-infrastructure --policy-arn arn:aws:iam::aws:policy/AmazonECSInfrastructureRoleforExpressGatewayServices
```

Wait about a minute for IAM propagation.

## 5. Deploy manually

```bash
DB_SECRET_ARN=$(aws secretsmanager describe-secret --secret-id classic-app/db-password --query ARN --output text)
SESSION_SECRET_ARN=$(aws secretsmanager describe-secret --secret-id classic-app/session-secret --query ARN --output text)
cat > service.json <<JSON
{"serviceName": "classic-app",
 "executionRoleArn": "arn:aws:iam::$ACCOUNT_ID:role/classic-task-execution",
 "infrastructureRoleArn": "arn:aws:iam::$ACCOUNT_ID:role/classic-express-infrastructure",
 "healthCheckPath": "/api/health", "cpu": "512", "memory": "1024",
 "scalingTarget": {"minTaskCount": 1, "maxTaskCount": 2},
 "primaryContainer": {"image": "$REGISTRY/classic-app:v1", "containerPort": 8000,
   "environment": [{"name": "DB_HOST", "value": "$DB_HOST"}, {"name": "DB_USER", "value": "$DB_USER"}, {"name": "DB_NAME", "value": "classicmodels"}],
   "secrets": [{"name": "DB_PASSWORD", "valueFrom": "$DB_SECRET_ARN"}, {"name": "SESSION_SECRET", "valueFrom": "$SESSION_SECRET_ARN"}]}}
JSON
aws ecs create-express-gateway-service --cli-input-json file://service.json --monitor-resources
```

ECS provisions Fargate tasks and a public HTTPS endpoint. `service.json` holds only secret ARNs, never values. Do not commit it.

## 6. Verify and redeploy

Open the endpoint from the command output (or the ECS Express Mode service page) in a private window and log in with `demo` / `classic-demo`. Copy the service ARN from ECS:

```bash
SERVICE_ARN='PASTE_ACTUAL_SERVICE_ARN'
./scripts/test-api.sh https://<endpoint>
```

If health reports a database error, check `DB_HOST`, the password secret, and that your database allows port 3306 from the internet. Logs are in CloudWatch.

Redeploy after a code change (commit, push, then `git pull --ff-only` in CloudShell). Re-send the full container block so environment and secrets are kept:

```bash
docker build --platform linux/amd64 -t classic-app .
docker tag classic-app "$REGISTRY/classic-app:v2" && docker push "$REGISTRY/classic-app:v2"
python3 - <<PY
import json
d = json.load(open("service.json"))
d["primaryContainer"]["image"] = "$REGISTRY/classic-app:v2"
json.dump({"serviceArn": "$SERVICE_ARN", "primaryContainer": d["primaryContainer"]}, open("update.json", "w"))
PY
aws ecs update-express-gateway-service --cli-input-json file://update.json --monitor-resources
```

## 7. GitHub Actions redeployment (optional)

Complete manual deployment first. Create an OpenID Connect provider (IAM, Identity providers, URL `https://token.actions.githubusercontent.com`, audience `sts.amazonaws.com`) or reuse it. The trust policy restricts the role to your repository and `main`:

```bash
REPO=YOUR_USERNAME/classic-app
cat > /tmp/trust.json <<EOF
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Federated":"arn:aws:iam::$ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"},"Action":"sts:AssumeRoleWithWebIdentity","Condition":{"StringEquals":{"token.actions.githubusercontent.com:aud":"sts.amazonaws.com","token.actions.githubusercontent.com:sub":"repo:$REPO:ref:refs/heads/main"}}}]}
EOF
aws iam create-role --role-name classic-github --assume-role-policy-document file:///tmp/trust.json
cat > /tmp/policy.json <<EOF
{"Version":"2012-10-17","Statement":[
{"Effect":"Allow","Action":"ecr:GetAuthorizationToken","Resource":"*"},
{"Effect":"Allow","Action":["ecr:BatchCheckLayerAvailability","ecr:InitiateLayerUpload","ecr:UploadLayerPart","ecr:CompleteLayerUpload","ecr:PutImage","ecr:BatchGetImage","ecr:GetDownloadUrlForLayer"],"Resource":"arn:aws:ecr:us-east-2:$ACCOUNT_ID:repository/classic-app"},
{"Effect":"Allow","Action":["ecs:UpdateExpressGatewayService","ecs:DescribeServices","ecs:DescribeExpressGatewayService"],"Resource":"$SERVICE_ARN"},
{"Effect":"Allow","Action":"secretsmanager:DescribeSecret","Resource":"arn:aws:secretsmanager:us-east-2:$ACCOUNT_ID:secret:classic-app/*"},
{"Effect":"Allow","Action":"iam:PassRole","Resource":["arn:aws:iam::$ACCOUNT_ID:role/classic-task-execution","arn:aws:iam::$ACCOUNT_ID:role/classic-express-infrastructure"]}
]}
EOF
aws iam put-role-policy --role-name classic-github --policy-name classic-deploy --policy-document file:///tmp/policy.json
```

Wait five minutes. In GitHub open your **repository**, Settings, Secrets and variables, Actions, **Variables**, and create:

| Name | Value |
|------|-------|
| `AWS_ROLE_ARN` | `arn:aws:iam::<account>:role/classic-github` |
| `ECS_SERVICE_ARN` | the actual service ARN |
| `AWS_ACCOUNT_ID` | your 12-digit account number |
| `DB_HOST` | your database host |
| `DB_USER` | your database user |

These are variables, not secrets. The password stays in Secrets Manager. Install the workflow and push:

```bash
mkdir -p .github/workflows && cp github-actions/deploy-aws.yml .github/workflows/deploy.yml
git add .github && git commit -m "Automate deployment" && git push origin main
```

Watch the **Actions** tab, then watch ECS until the new tasks are healthy. A green run does not guarantee healthy tasks.

**Troubleshooting:** if the credentials step cannot assume the role, check the repository owner/name and branch against the trust policy, the variables, and `id-token: write`. Wait five minutes and re-run the job. Never remove the repository or branch restriction to bypass an error, and never grant the workflow administrator access. For AccessDenied from ECR or ECS, compare the denied action and resource with the policy above.

## 8. Cleanup

```bash
aws ecs delete-express-gateway-service --service-arn "$SERVICE_ARN" --monitor-resources
aws ecr delete-repository --repository-name classic-app --force
aws secretsmanager delete-secret --secret-id classic-app/db-password --force-delete-without-recovery
aws secretsmanager delete-secret --secret-id classic-app/session-secret --force-delete-without-recovery
```

Check the Ohio ECS, EC2 Load Balancers/Target Groups and CloudWatch Logs consoles for leftovers. Keep the infrastructure role until ECS cleanup finishes, then delete only roles you created (`classic-task-execution`, `classic-express-infrastructure`, `classic-github`; detach managed policies and delete inline policies first). Keep a shared OIDC provider or VPC. Close public access to your database. Check billing afterward.

References: [ECS Express Mode](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-getting-started.html), [GitHub OIDC on AWS](https://docs.github.com/en/actions/security-for-github-actions/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services)
