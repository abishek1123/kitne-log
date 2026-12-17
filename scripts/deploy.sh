#!/usr/bin/env bash
# Deploy everything to your AWS account. Made to be run in AWS CloudShell.
#   bash scripts/deploy.sh            deploy
#   bash scripts/deploy.sh --score    deploy, then score the agent on the 100 test replies
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION="${AWS_REGION:-ap-south-1}" AWS_DEFAULT_REGION="${AWS_REGION:-ap-south-1}"
MODEL="${MODEL_ID:-global.amazon.nova-2-lite-v1:0}"
STACK=kitne-log

echo "1/4 Asking Bedrock for one word ($MODEL, $AWS_REGION)"
aws bedrock-runtime converse --model-id "$MODEL" --inference-config maxTokens=10 \
  --messages '[{"role":"user","content":[{"text":"Say ok"}]}]' --query 'output.message.content[0].text' --output text

echo "2/4 Building"
bash scripts/build.sh

echo "3/4 Deploying"
BUCKET="kitne-log-deploy-$(aws sts get-caller-identity --query Account --output text)-$AWS_REGION"
aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null || aws s3 mb "s3://$BUCKET" >/dev/null
aws cloudformation package --template-file template.yaml --s3-bucket "$BUCKET" --output-template-file packaged.yaml >/dev/null
aws cloudformation deploy --template-file packaged.yaml --stack-name "$STACK" --no-fail-on-empty-changeset \
  --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --parameter-overrides "ModelId=$MODEL"
URL=$(aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].Outputs[?OutputKey==`Url`].OutputValue' --output text)

echo "4/4 Checking the live app"
curl -fsS "$URL" | grep -q "Kitne Log" && echo "Live at $URL"

if [ "${1:-}" = "--score" ]; then
  python3 -m pip install -q --user uv
  python3 -m uv run -q --no-project --python 3.13 --with-requirements backend/requirements.txt \
    python eval/run.py --reader bedrock --model "$MODEL" --misses
fi
