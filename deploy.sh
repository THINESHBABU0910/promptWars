#!/usr/bin/env bash
# Atlas — one-command Cloud Run deployment
#
# Prerequisites:
#   gcloud auth login
#   gcloud auth configure-docker
#   gcloud config set project YOUR_PROJECT_ID
#
# Usage:
#   bash deploy.sh [PROJECT_ID] [REGION]
#
# Defaults to the current gcloud project and asia-south1 (Mumbai).

set -euo pipefail

PROJECT_ID="${1:-$(gcloud config get-value project 2>/dev/null)}"
REGION="${2:-asia-south1}"
SERVICE="atlas"
IMAGE="gcr.io/${PROJECT_ID}/${SERVICE}:latest"

if [[ -z "$PROJECT_ID" ]]; then
  echo "ERROR: No project set. Run: gcloud config set project YOUR_PROJECT_ID"
  exit 1
fi

echo "==> Project : $PROJECT_ID"
echo "==> Region  : $REGION"
echo "==> Image   : $IMAGE"
echo ""

# 1. Build and push the container image.
echo "==> Building image..."
docker build --platform linux/amd64 -t "$IMAGE" .

echo "==> Pushing image..."
docker push "$IMAGE"

# 2. Fill in the project-specific placeholder in cloudrun.yaml.
sed "s|gcr.io/PROJECT_ID/atlas:latest|${IMAGE}|g" cloudrun.yaml > /tmp/atlas-service.yaml

# 3. Deploy via the service YAML (env vars come from --env-vars-file).
echo "==> Deploying to Cloud Run..."
gcloud run services replace /tmp/atlas-service.yaml \
  --region "$REGION" \
  --project "$PROJECT_ID"

# 4. Attach environment variables from .env.yaml.
echo "==> Applying environment variables from .env.yaml..."
gcloud run services update "$SERVICE" \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --env-vars-file .env.yaml

# 5. Make the service publicly accessible.
echo "==> Allowing unauthenticated access..."
gcloud run services add-iam-policy-binding "$SERVICE" \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --member="allUsers" \
  --role="roles/run.invoker"

# 6. Print the live URL.
URL=$(gcloud run services describe "$SERVICE" \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --format="value(status.url)")

echo ""
echo "✓  Atlas is live at: $URL"
echo ""
echo "Tip: Hard-refresh the browser (Ctrl+Shift+R) on first visit to load"
echo "     the new 'atlas-v1' service worker cache."
