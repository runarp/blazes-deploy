# Project Brief: blaze-ai-stack

## High-level Context

This project provides a small, reproducible AI infrastructure stack that runs on a **Ubuntu Server VM** on a Proxmox host "Blaze":

- **Blaze hardware:**
  - AMD Ryzen Threadripper PRO 9965
  - 128 GB ECC DDR5
  - RTX 4080 SUPER passed through to the VM
- **The VM runs:**
  - Ubuntu Server LTS
  - Docker + Docker Compose
- **Host path with Obsidian vault** mounted into the VM:
  - `/data/obsidian/vault` (canonical vault root on the host)

The goal is to provide **all infrastructure and app code** as a **single Git repo** so that on any machine:

```bash
git clone <repo>
cd blaze-ai-stack
docker compose up -d <services>
docker compose run --rm indexer full
```

...and have a working local knowledge stack built over Obsidian notes.

## Overall Goals

1. **Reproducible, docker-compose-based stack** for:
   - Vector database: **Qdrant**
   - Embeddings service (OpenAI-compatible `/v1/embeddings`)
   - **Obsidian indexer** that walks vault, chunks markdown, extracts YAML frontmatter, and sends embeddings to Qdrant

2. **Infrastructure as code**: No "magic" commands; everything in `docker-compose.yml` or clearly defined scripts.

3. **Extendable foundation**: Easy to plug in Open WebUI, vLLM, agent/tool servers later.

4. **Readable, maintainable code**: Clear, well-structured Python with tests.

## Initial Architecture (v0)

### Services

1. **qdrant**: Vector database (port 6333, named volume)
2. **embeddings**: OpenAI-compatible embeddings API (port 8081)
3. **indexer**: Python service that processes Obsidian vaults (runs on-demand)

### Indexer Behavior

- Discovers all `*.md` files recursively
- Tracks file hashes for incremental updates
- Parses YAML frontmatter
- Chunks content (~1500-2500 characters)
- Gets embeddings via embeddings service
- Upserts to Qdrant with metadata

## Non-goals (for now)

- Open WebUI or vLLM integration
- Cloud-hosted models
- System-level configuration changes

