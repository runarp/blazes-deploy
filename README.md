# blaze-ai-stack

A reproducible, docker-compose-based AI infrastructure stack for indexing and querying Obsidian vaults.

## Overview

This repository provides a complete local AI stack that:

- Indexes your Obsidian vault into a vector database (Qdrant)
- Provides embeddings via an OpenAI-compatible API
- Tracks file changes for incremental updates
- Runs entirely in Docker containers

## Quick Start

### Local Mac Testing (Recommended for Development)

1. **Run the setup script:**

```bash
./setup-local.sh
```

This will:
- Create `.env` from `.env.example`
- Set up local paths
- Create a test vault if needed
- Create a Python virtual environment
- Install Python dependencies
- Verify Docker is running

2. **Activate the virtual environment:**

```bash
source venv/bin/activate
# Or use the helper script:
source activate.sh
```

3. **Edit `.env` and set your vault path:**

```bash
# For Mac, use a path like:
VAULT_PATH=/Users/yourname/Documents/Obsidian
DEPLOY_MODE=local
```

4. **Deploy and build services:**

```bash
python deploy.py deploy --local --rebuild
```

5. **Index your vault:**

```bash
python deploy.py index --local
```

**Note:** Always activate the virtual environment before running Python scripts. The setup script installs dependencies into `venv/`.

### Manual Setup

1. **Clone and configure:**

```bash
git clone <repo-url>
cd blaze-ai-stack
cp .env.example .env
# Edit .env to set VAULT_PATH to your Obsidian vault location
```

2. **Start core services:**

```bash
docker compose up -d qdrant embeddings
```

3. **Index your vault:**

```bash
docker compose run --rm indexer full
```

## Architecture

The stack consists of three main services:

- **Qdrant**: Vector database for storing embeddings (port 6333)
- **Embeddings**: OpenAI-compatible embeddings service (port 8081)
- **Indexer**: Python service that processes Obsidian vaults (runs on-demand)

See [docs/architecture.md](docs/architecture.md) for detailed architecture documentation.

## Project Structure

```
blaze-ai-stack/
├── docker-compose.yml      # Service definitions
├── .env.example            # Environment variable template
├── setup-local.sh          # Local Mac setup script
├── activate.sh             # Quick venv activation helper
├── deploy.py               # Deployment script
├── requirements.txt        # Python dependencies (for deploy script)
├── venv/                   # Python virtual environment (created by setup)
├── indexer/                # Indexer service
│   ├── Dockerfile
│   ├── requirements.txt    # Indexer Python dependencies
│   ├── indexer.py          # Main indexing logic
│   └── tests/              # Test suite
├── embeddings-server/      # Local embeddings server
│   ├── Dockerfile
│   └── server.py           # OpenAI-compatible API
├── state/                  # Runtime state (file hashes)
└── docs/                   # Documentation
```

## Configuration

### Environment Variables

- `VAULT_PATH`: Path to your Obsidian vault on the host (default: `/data/obsidian/vault`)
- `QDRANT_URL`: Qdrant service URL (default: `http://qdrant:6333`)
- `QDRANT_COLLECTION`: Collection name in Qdrant (default: `obsidian-notes`)
- `EMBEDDINGS_URL`: Embeddings service URL (default: `http://embeddings:8080/v1/embeddings`)

### Volume Mounts

- Obsidian vault: Mounted read-only at `/vault` in the indexer container
  - For Mac local testing: Set `VAULT_PATH` in `.env` to your local vault (e.g., `/Users/yourname/Documents/Obsidian`)
- State directory: `./state` is mounted at `/app/state` for tracking file hashes

### Mac M4/ARM Architecture Support

The stack is configured to work on Mac M1/M2/M3/M4 (ARM64):
- Qdrant runs via emulation (works well)
- Embeddings server uses native ARM64 Python images
- Indexer builds natively for ARM64

All services are tested on Apple Silicon.

📖 **See [docs/local-testing.md](docs/local-testing.md) for detailed local testing instructions.**

## Deployment

The project includes a deployment script that supports both local and remote (SSH) deployment with real-time feedback.

### Setup

1. **Create and activate virtual environment (if not done already):**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Or run the setup script which does this automatically:
```bash
./setup-local.sh
```

2. **Configure deployment settings in `.env`:**

```bash
# For remote deployment
DEPLOY_MODE=remote
DEPLOY_HOST=blaze.local
DEPLOY_PORT=22
DEPLOY_USER=ubuntu
DEPLOY_SSH_KEY=~/.ssh/id_rsa
DEPLOY_REMOTE_PATH=/opt/blaze-ai-stack
```

### Usage

**Deploy services locally:**
```bash
source venv/bin/activate  # Activate venv first
python deploy.py deploy --local
```

**Deploy services remotely:**
```bash
source venv/bin/activate  # Activate venv first
python deploy.py deploy --remote
```

**Deploy specific services:**
```bash
python deploy.py deploy --remote --services qdrant embeddings
```

**Deploy with rebuild:**
```bash
python deploy.py deploy --remote --rebuild
```

**Run indexer locally:**
```bash
python deploy.py index --local
```

**Run indexer remotely:**
```bash
python deploy.py index --remote
```

The deployment script:
- Pulls latest changes from git (if remote)
- Builds images if needed
- Starts services with real-time output
- Shows service status after deployment

## Development

### Running Tests

```bash
cd indexer
pytest
```

### Rebuilding Services

```bash
docker compose build indexer
```

## Future Extensions

This stack is designed to be extended with:

- Open WebUI for chat interface
- vLLM for local LLM inference
- Agent/tool servers that query Qdrant

## License

[Add your license here]

