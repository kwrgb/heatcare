#!/bin/bash
# Puts the HeatCare demo online on Google Cloud Run (sample provider, no AI key).
# Needs gcloud, logged in, with a project that has billing on. Run: ./deploy-cloudrun.command
cd "$(dirname "$0")" || exit 1
gcloud run deploy heatcare \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 1 \
  --memory 1Gi \
  --session-affinity \
  --quiet
