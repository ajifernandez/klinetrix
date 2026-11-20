#!/bin/bash
# ============================================================
# Telemed - Update script for Dockge deployment
# ============================================================
# Run this on your TrueNAS server to update telemed from GitHub:
#   cd /mnt/pool/stacks/telemed
#   bash update-dockge.sh
#
# This will:
#   1. Pull latest code from GitHub
#   2. Rebuild backend and frontend containers
#   3. Restart services
# ============================================================

set -e

STACK_DIR="/mnt/pool/stacks/telemed"
REPO_URL="https://<GH_TOKEN>@github.com/ajifernandez/telemed.git"

echo "🔄 Updating Telemed from GitHub..."
echo "   Stack directory: ${STACK_DIR}"

cd "${STACK_DIR}"

# Pull latest changes
echo "📥 Pulling latest code..."
git fetch origin main
git reset --hard origin/main

# Rebuild frontend without cache to avoid stale JS bundles
echo "🔨 Rebuilding frontend (no cache)..."
sudo docker compose build --no-cache frontend

# Rebuild and restart all services
echo "🔨 Rebuilding and restarting all services..."
sudo docker compose up -d --build

echo "✅ Update complete!"
echo "   Check status: sudo docker compose ps"
echo "   View logs:    sudo docker compose logs -f"
echo ""
echo "⚠️  IMPORTANT: Do a hard refresh in your browser (Ctrl+Shift+R or Ctrl+F5)"
echo "   to clear the old frontend cache and load the updated version."
