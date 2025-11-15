#!/bin/bash
# Quick activation script for the virtual environment

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found. Run ./setup-local.sh first."
    exit 1
fi

source venv/bin/activate
echo "✅ Virtual environment activated"
echo "   Python: $(which python)"
echo "   Run 'deactivate' to exit"
echo ""

