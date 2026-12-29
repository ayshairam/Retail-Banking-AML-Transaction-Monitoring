# 9. AWS Deployment Documentation

> **Status: NOT DEPLOYED.** The build environment has no AWS account or credentials, so nothing below has been run on AWS and there are no instance IDs, URLs, screenshots or bills to show. The CloudFormation template passes `cfn-lint` with no errors, the shell scripts pass `bash -n`, and the AWS compose override renders with `docker compose config`; that is the extent of the verification. After you deploy, replace this notice with your own evidence (stack outputs, CloudWatch and Budgets screenshots). Do not submit invented evidence.

> **Access rule.** The app is reachable only from one allowlisted network (`AllowedCidr`, normally your own IP `/32`). The template refuses `0.0.0.0/0`, there is no SSH port (use SSM Session Manager), and MongoDB and Ollama are never exposed. Do not put the login page on a public URL.

## 9.1 Selected services
| Service | Use |
|---|---|
| **CloudFormation** | One stack (`infra/aws/cloudformation/cba-demo.yaml`) creates everything below, and `delete-stack` removes it |
| **EC2** (t3.medium; t3.large+ with Ollama) | Runs the Docker Compose stack: nginx + React, FastAPI (with Java + PySpark), MongoDB replica set, optional Ollama. IMDSv2 only, encrypted gp3 30 GB root volume, auto-recover alarm |
| **ECR** | `cba-demo/backend` and `cba-demo/frontend` image repositories (scan on push, keep last 5). Images are built on your machine by `deploy.sh`, not on the instance |
| **S3** | Private, encrypted, versioned bucket, TLS-only policy. App files under `sentinelbank/` (ETL raw/processed/rejected, evidence uploads, archived approved reports); the deploy bundle under `deploy/` |
| **IAM** | Instance role with least privilege: the bucket prefixes above, pull from the two ECR repos, write to its own log group, read `/cba-demo/*` parameters, plus Session Manager. **No access keys anywhere** |
| **SSM Parameter Store** | `/cba-demo/JWT_SECRET` (SecureString, created by `deploy.sh`, never in the template or repo) and `/cba-demo/S3_BUCKET` |
| **CloudWatch** | Containers log to `/cba-demo/containers` with the `awslogs` driver (one stream per service, 14-day retention). Metric filters for API 5xx, failed sign-ins and ACCESS_DENIED; alarms for 5xx, failed sign-ins, CPU and system status |
| **SNS** | Alarm topic (optional e-mail subscription) |
| **AWS Budgets** | Monthly cost budget (default $15) with e-mail at 50% actual and 100% forecast |
| **Lambda** (optional, manual) | `etl_validator` checks CSVs dropped in `sentinelbank/landing/`; see 9.4 |

## 9.2 Files
```
infra/aws/cloudformation/cba-demo.yaml   the stack (parameters: AllowedCidr, VpcId, SubnetId, InstanceType, EnableOllama, BudgetEmail, ...)
infra/aws/deploy.sh                      secret -> stack -> images to ECR -> bundle to S3
infra/aws/ec2/user-data.sh               runs on the instance: reads SSM, writes .env, ECR login, compose up
docker-compose.aws.yml                   override: ECR images, CloudWatch logging, origin/CORS, Ollama profile
infra/aws/lambda/etl_validator/          optional Lambda (+ test_handler.py)
infra/aws/iam/, infra/aws/cloudwatch/, infra/aws/budget/   the same policies/alarms/budget as JSON for manual CLI use
```

## 9.3 Deploy (AWS CLI v2 and Docker with buildx on your machine)
Sign in with your own credentials (`aws configure sso` or `aws configure`); never commit keys.
```bash
export AWS_REGION=ap-south-1
export ALLOWED_CIDR=$(curl -s https://checkip.amazonaws.com)/32     # only this IP can open the app
export BUDGET_EMAIL=<your e-mail>
export VPC_ID=$(aws ec2 describe-vpcs --region $AWS_REGION --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)
export SUBNET_ID=$(aws ec2 describe-subnets --region $AWS_REGION --filters Name=vpc-id,Values=$VPC_ID Name=map-public-ip-on-launch,Values=true --query 'Subnets[0].SubnetId' --output text)
./infra/aws/deploy.sh                       # add ENABLE_OLLAMA=true for in-instance AI (uses t3.large)
```
The script prints the app URL, the Session Manager command and the teardown command. The instance waits for the bundle, installs Docker, pulls the images and starts the stack (about 5 to 10 minutes). Then seed the synthetic data once from a Session Manager shell:
```bash
cd /opt/cba && sudo docker compose -f docker-compose.yml -f docker-compose.aws.yml exec backend \
  sh -c 'SEED_DEMO_PASSWORD=<choose one> python -m scripts.seed_demo'
```
(`--reset` is refused because the instance runs with `ENVIRONMENT=production`.) If your IP changes, update the stack with the new `ALLOWED_CIDR` by running `deploy.sh` again.

Update after code changes: run `deploy.sh` again. It pushes new image tags, and the stack update changes the user data. To apply it without replacing the instance, open a Session Manager shell and rerun `infra/aws/ec2/user-data.sh` with the new `IMAGE_TAG`.

## 9.4 Optional: S3-triggered ETL validator (Lambda)
Not in the stack, to keep it small. Replace `REPLACE_BUCKET`/`REPLACE_REGION`/`REPLACE_ACCOUNT_ID` in `infra/aws/iam/lambda-*.json` with your stack's bucket, then:
```bash
export REGION=$AWS_REGION ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export BUCKET=$(aws cloudformation describe-stacks --stack-name cba-demo --query "Stacks[0].Outputs[?OutputKey=='BucketName'].OutputValue" --output text)
# 6. Lambda validator
aws iam create-role --role-name SentinelBankEtlValidator --assume-role-policy-document file://infra/aws/iam/lambda-trust-policy.json
aws iam put-role-policy --role-name SentinelBankEtlValidator --policy-name validator --policy-document file://infra/aws/iam/lambda-etl-validator-policy.json
(cd infra/aws/lambda/etl_validator && zip -q ../etl_validator.zip handler.py)
aws lambda create-function --function-name sentinelbank-etl-validator --runtime python3.12 --handler handler.lambda_handler \
  --role arn:aws:iam::$ACCOUNT_ID:role/SentinelBankEtlValidator --zip-file fileb://infra/aws/lambda/etl_validator.zip --timeout 60 --memory-size 512
aws lambda add-permission --function-name sentinelbank-etl-validator --statement-id s3 --action lambda:InvokeFunction \
  --principal s3.amazonaws.com --source-arn arn:aws:s3:::$BUCKET --source-account $ACCOUNT_ID
aws s3api put-bucket-notification-configuration --bucket $BUCKET --notification-configuration '{"LambdaFunctionConfigurations":[{"LambdaFunctionArn":"arn:aws:lambda:'$REGION':'$ACCOUNT_ID':function:sentinelbank-etl-validator","Events":["s3:ObjectCreated:*"],"Filter":{"Key":{"FilterRules":[{"Name":"prefix","Value":"sentinelbank/landing/"},{"Name":"suffix","Value":".csv"}]}}}]}'
```

## 9.5 Verify (collect this as your evidence)
1. From the allowlisted network, the `AppUrl` output loads the sign-in page and `<AppUrl>/api/health` returns healthy JSON. From any other network the page does not load (expected).
2. Sign in, open Data & ETL and upload a CSV: the run shows storage backend **s3** and objects appear under `s3://<bucket>/sentinelbank/etl/`.
3. Data & ETL shows the Spark job as ready; run it and see the daily summary.
4. CloudWatch Logs `/cba-demo/containers` has `backend`, `frontend` and `mongo` streams with JSON API logs; the alarms are visible.
5. Admin overview: "Verify audit chain" reports valid.
6. Budgets shows `cba-demo-monthly`. ECR shows both repositories with scan results.

## 9.6 Cost estimate (ap-south-1, on-demand, approximate; check the AWS Pricing Calculator)
| Item | Basis | about USD/month |
|---|---|---|
| EC2 t3.medium | 8 h/day x 22 days (stop when idle) | ~8 |
| EC2 t3.large (with Ollama) | 8 h/day x 22 days | ~15 |
| EC2 t3.large | 24x7 | ~65 |
| EBS gp3 30 GB | always | ~3 |
| ECR, S3, CloudWatch, SNS, Lambda | demo volumes | ~1 |
Stop the instance when not presenting, and `delete-stack` after the project. The budget alarm is the safety net, not a limit.

## 9.7 Not done (recommended for anything beyond a demo)
HTTPS (ALB + ACM, still restricted to an allowlist or behind SSO); MongoDB Atlas or a managed replica set with backups; Secrets Manager rotation; WAF rate limiting; image builds in CI; EBS snapshots via Data Lifecycle Manager; private subnet + NAT or VPC endpoints.

## 9.8 Docker notes
- The backend image is multi-stage: the Java 21 runtime is copied from `eclipse-temurin:21-jre` and PySpark is installed from `requirements-spark.txt` (`INSTALL_SPARK=false` builds a smaller image without the Spark job).
- It runs as a non-root user with a single uvicorn worker, because the live transaction stream and the Spark job lock live in the API process.
- In the build sandbox the backend image was built and the Spark job ran inside it (110,609 raw rows, 108,661 valid, 224 flagged, about 71 s).
