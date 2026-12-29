#!/bin/bash
# Runs on the EC2 instance (Amazon Linux 2023) from /opt/cba after the deploy bundle is unpacked.
# Called by the CloudFormation user data (infra/aws/cloudformation/cba-demo.yaml); can also be run by hand
# via SSM Session Manager:  sudo PROJECT=cba-demo REGION=ap-south-1 REGISTRY=<acct>.dkr.ecr.<region>.amazonaws.com \
#                             IMAGE_TAG=latest ENABLE_OLLAMA=false LOG_GROUP=/cba-demo/containers bash infra/aws/ec2/user-data.sh
# The instance role supplies credentials; there are no access keys on the box.
set -euxo pipefail
: "${PROJECT:?}" "${REGION:?}" "${REGISTRY:?}" "${IMAGE_TAG:=latest}" "${ENABLE_OLLAMA:=false}" "${LOG_GROUP:=/$PROJECT/containers}"
cd /opt/cba

ssm() { aws ssm get-parameter --region "$REGION" --name "/$PROJECT/$1" ${2:-} --query Parameter.Value --output text; }
JWT=$(ssm JWT_SECRET --with-decryption)
BUCKET=$(ssm S3_BUCKET)
TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
PUBLIC_IP=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4 || echo localhost)

cp backend/.env.example backend/.env
sed -i "s|^JWT_SECRET=.*|JWT_SECRET=$JWT|; s|^S3_BUCKET=.*|S3_BUCKET=$BUCKET|; s|^ENVIRONMENT=.*|ENVIRONMENT=production|; s|^LOG_JSON=.*|LOG_JSON=true|; s|^AWS_REGION=.*|AWS_REGION=$REGION|" backend/.env
chmod 600 backend/.env
unset JWT

cat > .env <<ENV
REGISTRY=$REGISTRY
PROJECT=$PROJECT
IMAGE_TAG=$IMAGE_TAG
AWS_REGION=$REGION
LOG_GROUP=$LOG_GROUP
APP_ORIGIN=http://$PUBLIC_IP:8080
ENV
if [ "$ENABLE_OLLAMA" = "true" ]; then
  echo "OLLAMA_BASE_URL=http://ollama:11434" >> .env
  echo "COMPOSE_PROFILES=ollama" >> .env
fi

aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY"
docker compose -f docker-compose.yml -f docker-compose.aws.yml pull --ignore-buildable || true
docker compose -f docker-compose.yml -f docker-compose.aws.yml up -d --no-build
if [ "$ENABLE_OLLAMA" = "true" ]; then
  docker compose -f docker-compose.yml -f docker-compose.aws.yml exec -T ollama ollama pull llama3.2:3b \
    || echo "Ollama model pull failed; AI features will report unavailable until it succeeds."
fi
echo "CBA demo started. Open http://$PUBLIC_IP:8080 from the allowlisted network only."
