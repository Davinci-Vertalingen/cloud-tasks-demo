#!/usr/bin/env bash
set -euo pipefail

PROJECT="davincivertalingen-96854"
REGION="europe-west1"
SERVICE_NAME="cloud-tasks-demo"
QUEUE_NAME="demo-queue"

echo "=== 1. Create Cloud Tasks queue (if not exists) ==="
gcloud tasks queues create "$QUEUE_NAME" \
    --location="$REGION" \
    --max-concurrent-dispatches=1 \
    --max-dispatches-per-second=1 \
    --project="$PROJECT" 2>/dev/null || \
gcloud tasks queues update "$QUEUE_NAME" \
    --location="$REGION" \
    --max-concurrent-dispatches=1 \
    --max-dispatches-per-second=1 \
    --project="$PROJECT"

echo "=== 2. Deploy to Cloud Run ==="
gcloud run deploy "$SERVICE_NAME" \
    --source=. \
    --region="$REGION" \
    --project="$PROJECT" \
    --allow-unauthenticated \
    --set-env-vars="LOCAL_MODE=false"

echo "=== 3. Get service URL ==="
SERVICE_URL=$(gcloud run services describe "$SERVICE_NAME" \
    --region="$REGION" \
    --project="$PROJECT" \
    --format="value(status.url)")
echo "Service URL: $SERVICE_URL"

echo "=== 4. Update SERVICE_URL env var ==="
SERVICE_ACCOUNT="$(gcloud iam service-accounts list \
    --project="$PROJECT" \
    --filter="displayName:Default compute service account" \
    --format="value(email)" | head -1)"

# Fallback to numeric project service account
if [ -z "$SERVICE_ACCOUNT" ]; then
    PROJECT_NUMBER=$(gcloud projects describe "$PROJECT" --format="value(projectNumber)")
    SERVICE_ACCOUNT="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
fi

gcloud run services update "$SERVICE_NAME" \
    --region="$REGION" \
    --project="$PROJECT" \
    --set-env-vars="LOCAL_MODE=false,SERVICE_URL=$SERVICE_URL,SERVICE_ACCOUNT_EMAIL=$SERVICE_ACCOUNT"

echo "=== 5. Grant Cloud Run invoker to service account ==="
gcloud run services add-iam-policy-binding "$SERVICE_NAME" \
    --region="$REGION" \
    --project="$PROJECT" \
    --member="serviceAccount:$SERVICE_ACCOUNT" \
    --role="roles/run.invoker"

echo ""
echo "=== Done! ==="
echo "Swagger UI: $SERVICE_URL/docs"
echo "Service account: $SERVICE_ACCOUNT"
