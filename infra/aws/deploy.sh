#!/usr/bin/env bash
# Deploys the CBA demo (independent academic project) to YOUR AWS account. Nothing here has been run by the
# project authors on AWS; follow docs/09-aws-deployment.md and keep the evidence you collect yourself.
#
#   export AWS_REGION=ap-south-1 ALLOWED_CIDR=$(curl -s https://checkip.amazonaws.com)/32 BUDGET_EMAIL=you@example.com
#   export VPC_ID=vpc-xxxx SUBNET_ID=subnet-xxxx        # a public subnet (default VPC is fine)
#   ./infra/aws/deploy.sh                                 # optional: ENABLE_OLLAMA=true INSTANCE_TYPE=t3.large
#
# Steps: (1) create the JWT secret in SSM as a SecureString if missing, (2) deploy the CloudFormation stack,
# (3) build and push the backend/frontend images to ECR, (4) upload the deploy bundle to S3; the instance
# waits for the bundle, pulls the images and starts the stack. The app is reachable from ALLOWED_CIDR only.
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${AWS_REGION:?set AWS_REGION}" "${ALLOWED_CIDR:?set ALLOWED_CIDR to your IP/32}" "${BUDGET_EMAIL:?set BUDGET_EMAIL}"
: "${VPC_ID:?set VPC_ID}" "${SUBNET_ID:?set SUBNET_ID}"
PROJECT=${PROJECT:-cba-demo}
STACK=${STACK:-$PROJECT}
TAG=${IMAGE_TAG:-$(date +%Y%m%d%H%M%S)}
ENABLE_OLLAMA=${ENABLE_OLLAMA:-false}
INSTANCE_TYPE=${INSTANCE_TYPE:-$([ "$ENABLE_OLLAMA" = true ] && echo t3.large || echo t3.medium)}

case "$ALLOWED_CIDR" in 0.0.0.0/*) echo "Refusing: the demo must not be public. Use your own IP/32." >&2; exit 1;; esac

ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY=$ACCOUNT.dkr.ecr.$AWS_REGION.amazonaws.com
echo "Account $ACCOUNT, region $AWS_REGION, stack $STACK, image tag $TAG"

# 1) JWT secret (SecureString; never in the template, the repo or the instance user data)
if ! aws ssm get-parameter --region "$AWS_REGION" --name "/$PROJECT/JWT_SECRET" >/dev/null 2>&1; then
  aws ssm put-parameter --region "$AWS_REGION" --name "/$PROJECT/JWT_SECRET" --type SecureString \
    --value "$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" >/dev/null
  echo "Created /$PROJECT/JWT_SECRET (SecureString)"
fi

# 2) infrastructure
aws cloudformation deploy --region "$AWS_REGION" --stack-name "$STACK" \
  --template-file infra/aws/cloudformation/cba-demo.yaml --capabilities CAPABILITY_IAM \
  --parameter-overrides ProjectName="$PROJECT" AllowedCidr="$ALLOWED_CIDR" VpcId="$VPC_ID" SubnetId="$SUBNET_ID" \
    InstanceType="$INSTANCE_TYPE" EnableOllama="$ENABLE_OLLAMA" ImageTag="$TAG" BudgetEmail="$BUDGET_EMAIL" \
    AlarmEmail="${ALARM_EMAIL:-}" \
  --tags Project="$PROJECT"
out() { aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$STACK" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
BUCKET=$(out BucketName)

# 3) images (linux/amd64 to match the t3 instance, also when building on an Apple-silicon Mac)
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$REGISTRY"
docker buildx build --platform linux/amd64 -t "$REGISTRY/$PROJECT/backend:$TAG" --push backend
docker buildx build --platform linux/amd64 -t "$REGISTRY/$PROJECT/frontend:$TAG" --push frontend

# 4) bundle: compose files, instance script, CloudWatch config, env template and the ETL datasets
tmp=$(mktemp -d)
tar czf "$tmp/bundle.tar.gz" docker-compose.yml docker-compose.aws.yml backend/.env.example infra/aws/ec2 infra/aws/cloudwatch data
aws s3 cp "$tmp/bundle.tar.gz" "s3://$BUCKET/deploy/bundle.tar.gz" --sse AES256
rm -rf "$tmp"

cat <<MSG

Deployed stack $STACK. The instance installs Docker and starts the app within about 5-10 minutes.
  App (allowlisted network only): $(out AppUrl)
  Shell without SSH:               $(out ConnectWithoutSsh)
  Logs:                            CloudWatch Logs group $(out LogGroup)
Seed the synthetic demo data once (inside an SSM session):
  cd /opt/cba && sudo docker compose -f docker-compose.yml -f docker-compose.aws.yml exec backend \\
    sh -c 'SEED_DEMO_PASSWORD=<choose one> python -m scripts.seed_demo'
Tear down when finished:  aws cloudformation delete-stack --region $AWS_REGION --stack-name $STACK
  (the S3 bucket is retained; empty and delete it yourself, and delete the ECR images / SSM parameter)
MSG
