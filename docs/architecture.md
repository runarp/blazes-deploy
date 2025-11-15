# Architecture: blaze-ai-stack

## Overview

blaze-ai-stack is a containerized AI infrastructure stack designed to index and query Obsidian vaults using vector embeddings.

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Host System                           │
│                                                          │
│  ┌──────────────────┐    ┌──────────────────────┐     │
│  │ Obsidian Vault   │    │  Docker Compose      │     │
│  │ /data/obsidian/  │───▶│  Services            │     │
│  │ vault            │    │                      │     │
│  └──────────────────┘    └──────────────────────┘     │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │      Docker Network                   │
        │                                       │
        │  ┌──────────┐  ┌──────────────┐     │
        │  │ Qdrant   │  │ Embeddings   │     │
        │  │ :6333    │  │ :8080        │     │
        │  └──────────┘  └──────────────┘     │
        │       ▲              ▲               │
        │       │              │               │
        │       └──────┬───────┘               │
        │              │                       │
        │       ┌──────▼──────┐                │
        │       │  Indexer    │                │
        │       │  (on-demand)│                │
        │       └─────────────┘                │
        └───────────────────────────────────────┘
```

## Services

### 1. Qdrant

- **Image**: `qdrant/qdrant:v1.7.4`
- **Port**: 6333 (exposed on host)
- **Storage**: Named volume `qdrant_data`
- **Purpose**: Stores vector embeddings and metadata for Obsidian notes

### 2. Embeddings Service

- **Image**: OpenAI-compatible embeddings server
- **Port**: 8081 (host), 8080 (internal)
- **API**: `/v1/embeddings` endpoint
- **Model**: General-purpose text embedding model (e.g., `nomic-embed-text-v1`)

### 3. Indexer

- **Type**: Python service (built from Dockerfile)
- **Execution**: One-shot job via `docker compose run`
- **Inputs**:
  - Obsidian vault (read-only mount at `/vault`)
  - State directory (read-write mount at `/app/state`)
- **Outputs**:
  - Vector embeddings in Qdrant
  - File hash tracking in `state/file_hashes.json`

## Data Flow

### Indexing Process

1. **Discovery**: Recursively find all `*.md` files in vault
2. **Change Detection**: Compare file hashes with previous run
3. **Parsing**: Extract YAML frontmatter and body text
4. **Chunking**: Split body into ~2000 character chunks
5. **Embedding**: Batch requests to embeddings service
6. **Storage**: Upsert vectors + metadata to Qdrant

### Qdrant Schema

**Collection**: `obsidian-notes`

**Point Structure**:
- `id`: Deterministic hash of `path:chunk_index`
- `vector`: Embedding vector (dimension depends on model)
- `payload`:
  - `path`: Relative path in vault
  - `title`: From frontmatter or filename
  - `chunk_index`: Index within file
  - `content`: Chunk text
  - `meta`: Full frontmatter as JSON

## State Management

The indexer maintains state in `state/file_hashes.json`:

```json
{
  "path/to/note.md": "sha256_hash",
  "another/note.md": "sha256_hash"
}
```

This enables incremental indexing: only changed files are re-processed.

## Configuration

All configuration is done via:

1. **Environment variables** (in `.env` or `docker-compose.yml`)
2. **Volume mounts** (vault path, state directory)
3. **Docker Compose** service definitions

No system-level configuration is required.

## Extensibility

The architecture is designed for easy extension:

- **Open WebUI**: Add as new service, query Qdrant for RAG
- **vLLM**: Add LLM inference service, use with embeddings for chat
- **Agent Services**: Add services that query Qdrant and use LLMs

All services communicate via Docker network, making it easy to add new components.

## Security Considerations

- Vault is mounted read-only
- No secrets in code (use environment variables)
- Services isolated in Docker network
- State directory contains only file hashes (no sensitive data)

## Performance

- **Batch Processing**: Embeddings requested in batches (16-32 texts)
- **Incremental Updates**: Only changed files re-indexed
- **Vector Storage**: Qdrant optimized for similarity search
- **Scalability**: Can handle large vaults with thousands of notes

