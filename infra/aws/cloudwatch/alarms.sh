#!/usr/bin/env bash
# Creates the CloudWatch metric filters and alarms used by SentinelBank AI.
# Usage: REGION=ap-south-1 INSTANCE_ID=i-xxxx SNS_TOPIC_ARN=arn:aws:sns:... ./alarms.sh
set -euo pipefail
: "${REGION:?}" "${INSTANCE_ID:?}" "${SNS_TOPIC_ARN:?}"
LG=/sentinelbank/containers

# API 5xx responses (the API logs "-> 5xx" for every request it fails)
aws logs put-metric-filter --region "$REGION" --log-group-name "$LG" --filter-name api-5xx \
  --filter-pattern '"-> 5"' --metric-transformations metricName=Api5xx,metricNamespace=SentinelBank/App,metricValue=1,defaultValue=0
aws cloudwatch put-metric-alarm --region "$REGION" --alarm-name sentinelbank-api-5xx --namespace SentinelBank/App --metric-name Api5xx \
  --statistic Sum --period 300 --evaluation-periods 1 --threshold 5 --comparison-operator GreaterThanOrEqualToThreshold \
  --treat-missing-data notBreaching --alarm-actions "$SNS_TOPIC_ARN"

# Failed sign-ins (brute force indicator)
aws logs put-metric-filter --region "$REGION" --log-group-name "$LG" --filter-name failed-logins \
  --filter-pattern '"LOGIN_FAILED"' --metric-transformations metricName=FailedLogins,metricNamespace=SentinelBank/App,metricValue=1,defaultValue=0
aws cloudwatch put-metric-alarm --region "$REGION" --alarm-name sentinelbank-failed-logins --namespace SentinelBank/App --metric-name FailedLogins \
  --statistic Sum --period 300 --evaluation-periods 1 --threshold 20 --comparison-operator GreaterThanOrEqualToThreshold \
  --treat-missing-data notBreaching --alarm-actions "$SNS_TOPIC_ARN"

# EC2 CPU
aws cloudwatch put-metric-alarm --region "$REGION" --alarm-name sentinelbank-ec2-cpu --namespace AWS/EC2 --metric-name CPUUtilization \
  --dimensions Name=InstanceId,Value="$INSTANCE_ID" --statistic Average --period 300 --evaluation-periods 2 --threshold 85 \
  --comparison-operator GreaterThanThreshold --alarm-actions "$SNS_TOPIC_ARN"
echo "Alarms created."
