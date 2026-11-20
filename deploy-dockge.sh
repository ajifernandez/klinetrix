#!/bin/bash
# ============================================================
# Telemed - Deploy to Dockge on TrueNAS (192.168.1.136)
# ============================================================
# Usage: ./deploy-dockge.sh
#
# This script:
# 1. Copies telemed project files to TrueNAS
# 2. Sets up the stack in Dockge
# 3. Starts all services
# ============================================================

set -e

TRUENAS_IP="192.168.1.136"
TRUENAS_USER="truenas_admin"
DEPLOY_DIR="/mnt/pool/stacks/telemed"

echo "=========================================="
echo "  Telemed - Deploy to Dockge"
echo "  Target: ${TRUENAS_IP}"
echo "=========================================="

# Check if we can reach TrueNAS
if ! ping -c 1 -W 3 "${TRUENAS_IP}" > /dev/null 2>&1; then
    echo "❌ Cannot reach TrueNAS at ${TRUENAS_IP}. Is it online?"
    exit 1
fi
echo "✅ TrueNAS is reachable"

# Get current directory (should be telemed/)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "📁 Source directory: ${SCRIPT_DIR}"

# Step 1: Create deployment directory on TrueNAS
echo ""
echo "📦 Step 1: Creating deployment directory on TrueNAS..."
ssh ${TRUENAS_USER}@${TRUENAS_IP} "mkdir -p ${DEPLOY_DIR}"

# Step 2: Copy necessary files
echo ""
echo "📋 Step 2: Copying files to TrueNAS..."
echo "   - backend/ (Dockerfile + app code)"
echo "   - frontend/ (Dockerfile + Next.js app)"
echo "   - infra/nginx/ (Nginx config)"
echo "   - docker-compose.dockge.yml"
echo "   - .env.dockge"

rsync -avz --delete \
    --exclude='.git' \
    --exclude='.venv' \
    --exclude='venv' \
    --exclude='node_modules' \
    --exclude='.next' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.pytest_cache' \
    --exclude='uv.lock' \
    --exclude='test_telemed.db' \
    --exclude='.DS_Store' \
    ${SCRIPT_DIR}/backend/ ${TRUENAS_USER}@${TRUENAS_IP}:${DEPLOY_DIR}/backend/ \
    && echo "   ✅ backend/"

rsync -avz --delete \
    --exclude='node_modules' \
    --exclude='.next' \
    --exclude='.DS_Store' \
    ${SCRIPT_DIR}/frontend/ ${TRUENAS_USER}@${TRUENAS_IP}:${DEPLOY_DIR}/frontend/ \
    && echo "   ✅ frontend/"

rsync -avz ${SCRIPT_DIR}/infra/nginx/ ${TRUENAS_USER}@${TRUENAS_IP}:${DEPLOY_DIR}/infra/nginx/ \
    && echo "   ✅ infra/nginx/"

rsync -avz \
    ${SCRIPT_DIR}/docker-compose.dockge.yml \
    ${TRUENAS_USER}@${TRUENAS_IP}:${DEPLOY_DIR}/compose.yaml \
    && echo "   ✅ compose.yaml"

rsync -avz \
    ${SCRIPT_DIR}/.env.dockge \
    ${TRUENAS_USER}@${TRUENAS_IP}:${DEPLOY_DIR}/.env \
    && echo "   ✅ .env"

# Step 3: Start the stack
echo ""
echo "🚀 Step 3: Starting stack..."
echo "   Open Dockge at http://${TRUENAS_IP}:5001/ and click 'Deploy' on the 'telemed' stack"
echo "   Or run: ssh ${TRUENAS_USER}@${TRUENAS_IP} 'sudo docker compose -f ${DEPLOY_DIR}/compose.yaml up -d'"

echo ""
echo "=========================================="
echo "  ✅ Deployment complete!"
echo "=========================================="
echo ""
echo "  Access URLs:"
echo "    Frontend + API:  http://${TRUENAS_IP}:8080"
echo "    Jitsi Video:     http://${TRUENAS_IP}:8888"
echo "    Dockge UI:       http://${TRUENAS_IP}:5001"
echo ""
echo "  Demo Credentials:"
echo "    IT Admin:  agustinjf87@gmail.com / ChangeMe123!"
echo "    Doctor:    beatrizjc87@gmail.com / ChangeMe123!"
echo "    Med Admin: medical_admin@demo.com / ChangeMe123!"
echo ""
echo "  Useful commands:"
echo "    # Check logs"
echo "    ssh ${TRUENAS_USER}@${TRUENAS_IP} 'cd ${DEPLOY_DIR} && docker compose logs -f'"
echo ""
echo "    # Stop stack"
echo "    ssh ${TRUENAS_USER}@${TRUENAS_IP} 'cd ${DEPLOY_DIR} && docker compose down'"
echo ""
echo "    # Restart stack"
echo "    ssh ${TRUENAS_USER}@${TRUENAS_IP} 'cd ${DEPLOY_DIR} && docker compose up -d'"
echo ""
