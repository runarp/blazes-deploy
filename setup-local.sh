#!/bin/bash
# Setup script for local Mac testing environment

set -e

echo "🚀 Setting up blaze-ai-stack for local Mac testing"
echo ""

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check if .env exists, if not create from .env.example
if [ ! -f .env ]; then
    echo "📝 Creating .env from .env.example..."
    cp .env.example .env
    echo "✅ Created .env file"
    echo ""
    echo "⚠️  Please edit .env and set:"
    echo "   - VAULT_PATH to your local Obsidian vault path"
    echo "   - DEPLOY_MODE=local (for local-only testing)"
    echo ""
    read -p "Press Enter to continue after editing .env (or Ctrl+C to exit)..."
fi

# Load .env file
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Set default vault path if not set
if [ -z "$VAULT_PATH" ]; then
    DEFAULT_VAULT="$HOME/Documents/Obsidian"
    echo "⚠️  VAULT_PATH not set in .env"
    echo "   Using default: $DEFAULT_VAULT"
    echo "   You can set VAULT_PATH in .env to point to your vault"
    VAULT_PATH="$DEFAULT_VAULT"
fi

# Check if vault path exists
if [ ! -d "$VAULT_PATH" ]; then
    echo "⚠️  Vault path does not exist: $VAULT_PATH"
    echo "   Creating test vault structure..."
    mkdir -p "$VAULT_PATH"
    # Create a sample note for testing
    cat > "$VAULT_PATH/test-note.md" << 'EOF'
---
title: Test Note
tags: [test, sample]
date: 2024-01-01
---

This is a test note for the blaze-ai-stack.

It contains some sample content that will be indexed and embedded.

You can add more markdown files to this directory to test the indexing functionality.
EOF
    echo "✅ Created test vault at: $VAULT_PATH"
    echo "   Added sample note: test-note.md"
fi

# Create state directory if it doesn't exist
mkdir -p state
echo "✅ State directory ready"

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker Desktop for Mac."
    exit 1
fi

if ! docker info &> /dev/null; then
    echo "❌ Docker is not running. Please start Docker Desktop."
    exit 1
fi

echo "✅ Docker is running"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose is not available."
    exit 1
fi

echo "✅ Docker Compose is available"

# Check architecture
ARCH=$(uname -m)
echo "📱 Detected architecture: $ARCH"

if [ "$ARCH" = "arm64" ]; then
    echo "✅ Running on Apple Silicon (M1/M2/M3/M4)"
    echo "   Docker images will use ARM64 architecture"
fi

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.11+."
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✅ Python $PYTHON_VERSION found"

# Setup virtual environment
if [ ! -d "venv" ]; then
    echo ""
    echo "🐍 Creating Python virtual environment..."
    python3 -m venv venv
    echo "✅ Virtual environment created"
else
    echo "✅ Virtual environment already exists"
fi

# Activate venv and install requirements
echo ""
echo "📦 Installing Python dependencies..."
source venv/bin/activate
pip install --upgrade pip > /dev/null 2>&1
pip install -q -r requirements.txt
echo "✅ Python dependencies installed"

# Deactivate venv (user will activate it themselves)
deactivate

echo ""
echo "🎯 Setup complete!"
echo ""
echo "Next steps:"
echo "1. Activate the virtual environment:"
echo "   source venv/bin/activate"
echo ""
echo "2. Ensure VAULT_PATH in .env points to your Obsidian vault"
echo ""
echo "3. Build and start services:"
echo "   python deploy.py deploy --local --rebuild"
echo ""
echo "4. Run the indexer:"
echo "   python deploy.py index --local"
echo ""
echo "💡 Tip: Always activate the venv before running Python scripts:"
echo "   source venv/bin/activate"
echo ""

