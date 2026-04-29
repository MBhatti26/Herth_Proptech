#!/bin/bash
# Deploy Herth Compliance Agent to Google Cloud Run
# Run this from the herth-agent directory
#
# Before deploying:
# 1. Set your env vars below or in Google Cloud Console → Secret Manager
# 2. Run: gcloud auth login
# 3. Run: ./deploy.sh

PROJECT_ID="project-tracker-agent-492712"
REGION="us-central1"
SERVICE_NAME="herth-api"

echo "🏗️  Deploying Herth API to Cloud Run..."
echo ""

# Build and deploy
gcloud run deploy $SERVICE_NAME \
  --source . \
  --project $PROJECT_ID \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars="\
GOOGLE_CLOUD_PROJECT=$PROJECT_ID,\
GEMINI_MODEL=gemini-2.5-flash,\
GEMINI_API_KEY=\${GEMINI_API_KEY},\
CHROMA_DIR=/app/chroma_data,\
DATABASE_URL=sqlite:///app/herth.db" \
  --memory=2Gi \
  --timeout=120 \
  --min-instances=0 \
  --max-instances=5 \
  --cpu=1

echo ""
echo "✅ Deployment complete!"
echo ""
echo "Your API will be at: https://$SERVICE_NAME-XXXXXX.$REGION.run.app"
echo ""
echo "Next steps:"
echo "  1. Map api.getherth.co.uk to the Cloud Run URL in Namecheap DNS"
echo "  2. Set up Cloud Scheduler to call /daily-scan every morning"
echo "  3. Configure WhatsApp Business API webhook to point to /webhook/whatsapp"
echo ""
echo "Test endpoints:"
echo "  curl YOUR_URL/health"
echo "  curl YOUR_URL/api/dashboard"
echo "  curl -X POST YOUR_URL/chat -H 'Content-Type: application/json' -d '{\"message\": \"Show me the compliance dashboard\"}'"
