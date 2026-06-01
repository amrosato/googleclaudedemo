#!/bin/bash
set -e

# Load .env if present
[ -f .env ] && export $(grep -v '^#' .env | xargs)

: "${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT in .env}"
: "${GOOGLE_CLOUD_LOCATION:=us-central1}"

echo "Deploying weather_agent to Cloud Run..."
echo "  Project : $GOOGLE_CLOUD_PROJECT"
echo "  Region  : $GOOGLE_CLOUD_LOCATION"

adk deploy cloud_run \
  --project="$GOOGLE_CLOUD_PROJECT" \
  --region="$GOOGLE_CLOUD_LOCATION" \
  --service-name="weather-agent" \
  weather_agent

echo "Done. Your agent is live on Cloud Run."
