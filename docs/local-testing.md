# Local Mac Testing Guide

This guide walks you through setting up and testing the blaze-ai-stack on your local Mac (M1/M2/M3/M4).

## Prerequisites

1. **Docker Desktop for Mac** - Make sure it's running
2. **Python 3.11+** - Required for deployment script
3. **An Obsidian vault** (or we'll create a test one)

## Quick Setup

### Step 1: Run Setup Script

```bash
./setup-local.sh
```

This script will:
- Create `.env` from `.env.example`
- Check Docker is running
- Create a test vault if needed
- Verify your setup

### Step 2: Configure Your Vault Path

Edit `.env` and set your Obsidian vault path:

```bash
# For example, if your vault is at:
VAULT_PATH=/Users/yourname/Documents/Obsidian

# Or create a test vault:
VAULT_PATH=/Users/yourname/Documents/test-vault

# Make sure DEPLOY_MODE is set to local:
DEPLOY_MODE=local
```

### Step 3: Activate Virtual Environment

The setup script creates a Python virtual environment. Activate it:

```bash
source venv/bin/activate
# Or use the helper:
source activate.sh
```

You should see `(venv)` in your prompt. Always activate the venv before running Python scripts.

### Step 4: Deploy Services

```bash
# Deploy and build all services
python deploy.py deploy --local --rebuild
```

Or manually:

```bash
# Build embeddings server (first time)
docker compose build embeddings

# Start services
docker compose up -d qdrant embeddings
```

### Step 5: Verify Services

Check that services are running:

```bash
docker compose ps
```

You should see:
- `blaze-qdrant` - running on port 6333
- `blaze-embeddings` - running on port 8081

Test the embeddings service:

```bash
curl http://localhost:8081/health
```

### Step 6: Index Your Vault

```bash
# Using deploy script
python deploy.py index --local

# Or manually
docker compose run --rm indexer full
```

## Testing with a Sample Vault

If you don't have an Obsidian vault yet, the setup script creates a test vault. You can also create one manually:

```bash
mkdir -p ~/Documents/test-vault

# Create a sample note
cat > ~/Documents/test-vault/sample-note.md << 'EOF'
---
title: Sample Note
tags: [test, sample]
date: 2024-01-01
---

This is a sample note for testing the indexer.

It contains some content that will be chunked and embedded into Qdrant.

You can add more notes to test the indexing functionality.
EOF
```

Then set in `.env`:
```bash
VAULT_PATH=/Users/yourname/Documents/test-vault
```

## Troubleshooting

### Services Won't Start

1. **Check Docker is running:**
   ```bash
   docker info
   ```

2. **Check ports are available:**
   ```bash
   lsof -i :6333  # Qdrant
   lsof -i :8081  # Embeddings
   ```

3. **View service logs:**
   ```bash
   docker compose logs qdrant
   docker compose logs embeddings
   ```

### Embeddings Server Issues

The embeddings server may take a few minutes to download the model on first run. Check logs:

```bash
docker compose logs -f embeddings
```

If the model download fails, it will fall back to `all-MiniLM-L6-v2` which is smaller and faster.

### Indexer Fails

1. **Check vault path is correct:**
   ```bash
   # Verify the path exists and is readable
   ls -la $VAULT_PATH
   ```

2. **Check services are running:**
   ```bash
   docker compose ps
   ```

3. **View indexer logs:**
   ```bash
   docker compose run --rm indexer full
   ```

### ARM Architecture Issues

If you see architecture-related errors:

1. **Qdrant** runs via emulation (should work fine)
2. **Embeddings server** should use ARM64 natively
3. **Indexer** builds natively for ARM64

If issues persist, you can force platform in `docker-compose.yml`:
```yaml
platform: linux/arm64
```

## Next Steps

Once everything is working:

1. **Add more notes** to your vault
2. **Re-run the indexer** to see incremental updates
3. **Check Qdrant** to see your indexed vectors:
   ```bash
   curl http://localhost:6333/collections/obsidian-notes
   ```

4. **Query embeddings** directly:
   ```bash
   curl -X POST http://localhost:8081/v1/embeddings \
     -H "Content-Type: application/json" \
     -d '{"input": "test text", "model": "all-MiniLM-L6-v2"}'
   ```

## Performance Notes

- **First run**: Embeddings server downloads the model (~100-400MB depending on model)
- **Indexing**: ~1-2 seconds per note (depends on content length)
- **Qdrant**: Very fast, handles thousands of vectors easily
- **Mac M4**: All services run efficiently on Apple Silicon

## Cleanup

To stop all services:

```bash
docker compose down
```

To remove volumes (clears Qdrant data):

```bash
docker compose down -v
```

