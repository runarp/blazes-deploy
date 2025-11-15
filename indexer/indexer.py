#!/usr/bin/env python3
"""
Obsidian vault indexer for blaze-ai-stack.

This script:
1. Discovers all markdown files in the vault
2. Tracks file hashes for incremental updates
3. Parses YAML frontmatter and chunks content
4. Generates embeddings via the embeddings service
5. Upserts vectors into Qdrant
"""

import os
import sys
import json
import hashlib
import argparse
import time
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
import frontmatter
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import requests


def compute_file_hash(file_path: Path) -> str:
    """Compute SHA-256 hash of file content."""
    with open(file_path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_file_hashes(state_dir: Path) -> Dict[str, str]:
    """Load file hash mapping from state directory."""
    hash_file = state_dir / "file_hashes.json"
    if hash_file.exists():
        with open(hash_file, 'r') as f:
            return json.load(f)
    return {}


def save_file_hashes(state_dir: Path, hashes: Dict[str, str]) -> None:
    """Save file hash mapping to state directory."""
    state_dir.mkdir(parents=True, exist_ok=True)
    hash_file = state_dir / "file_hashes.json"
    with open(hash_file, 'w') as f:
        json.dump(hashes, f, indent=2)


def parse_markdown_file(file_path: Path) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    Parse markdown file with YAML frontmatter.
    Returns (metadata_dict, body_text).
    """
    # frontmatter 3.x uses Frontmatter class - read_file() returns a dict
    fm = frontmatter.Frontmatter()
    result = fm.read_file(str(file_path))
    # result is a dict with 'metadata' and 'content' keys
    metadata = dict(result.get('metadata', {})) if result.get('metadata') else {}
    body = result.get('content', '').strip()
    return metadata, body


def get_title(metadata: Dict[str, Any], file_path: Path) -> str:
    """Extract title from metadata or filename."""
    if 'title' in metadata:
        return str(metadata['title'])
    return file_path.stem


def chunk_text(text: str, target_size: int = 2000, overlap: int = 200) -> List[str]:
    """
    Chunk text into roughly target_size chunks, breaking at line boundaries.
    Uses overlap to avoid cutting mid-sentence.
    """
    if len(text) <= target_size:
        return [text]
    
    chunks = []
    lines = text.split('\n')
    current_chunk = []
    current_size = 0
    
    for line in lines:
        line_size = len(line) + 1  # +1 for newline
        
        if current_size + line_size > target_size and current_chunk:
            # Save current chunk
            chunks.append('\n'.join(current_chunk))
            # Start new chunk with overlap
            if overlap > 0 and current_chunk:
                # Keep last few lines for overlap
                overlap_lines = []
                overlap_size = 0
                for i in range(len(current_chunk) - 1, -1, -1):
                    line_len = len(current_chunk[i]) + 1
                    if overlap_size + line_len <= overlap:
                        overlap_lines.insert(0, current_chunk[i])
                        overlap_size += line_len
                    else:
                        break
                current_chunk = overlap_lines
                current_size = overlap_size
            else:
                current_chunk = []
                current_size = 0
        
        current_chunk.append(line)
        current_size += line_size
    
    # Add remaining chunk
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    return chunks if chunks else [text]


def wait_for_service(url: str, max_retries: int = 30, retry_delay: int = 2) -> None:
    """Wait for a service to become available."""
    for attempt in range(max_retries):
        try:
            response = requests.get(url.replace('/v1/embeddings', '/health'), timeout=5)
            if response.status_code == 200:
                print(f"✅ Service available at {url}")
                return
        except requests.exceptions.RequestException:
            pass
        
        if attempt < max_retries - 1:
            print(f"⏳ Waiting for embeddings service... (attempt {attempt + 1}/{max_retries})")
            time.sleep(retry_delay)
    
    raise ConnectionError(f"Failed to connect to embeddings service at {url} after {max_retries} attempts")


def get_embeddings(texts: List[str], embeddings_url: str, max_retries: int = 3) -> List[List[float]]:
    """
    Get embeddings for a batch of texts from the embeddings service.
    Expects OpenAI-compatible API.
    """
    payload = {
        "input": texts,
        "model": "nomic-embed-text-v1"
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.post(embeddings_url, json=payload, timeout=120)
            response.raise_for_status()
            
            data = response.json()
            if 'data' in data:
                return [item['embedding'] for item in data['data']]
            elif 'embeddings' in data:
                # Some APIs return embeddings directly
                return data['embeddings']
            else:
                raise ValueError(f"Unexpected response format: {data.keys()}")
        except requests.exceptions.ConnectionError as e:
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                print(f"⚠️  Connection error, retrying in {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                raise ConnectionError(f"Failed to connect to embeddings service after {max_retries} attempts: {e}")
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 2
                print(f"⚠️  Request error, retrying in {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                raise


def ensure_collection(client: QdrantClient, collection_name: str, vector_size: int) -> None:
    """Ensure Qdrant collection exists with correct configuration."""
    collections = client.get_collections().collections
    collection_names = [c.name for c in collections]
    
    if collection_name not in collection_names:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=vector_size,
                distance=Distance.COSINE
            )
        )
        print(f"Created collection: {collection_name}")


def generate_point_id(relative_path: str, chunk_index: int) -> str:
    """Generate deterministic point ID from path and chunk index."""
    content = f"{relative_path}:{chunk_index}"
    return hashlib.md5(content.encode()).hexdigest()


def index_vault(
    vault_root: Path,
    state_dir: Path,
    qdrant_url: str,
    qdrant_collection: str,
    embeddings_url: str
) -> None:
    """Main indexing function."""
    print(f"Indexing vault: {vault_root}")
    print(f"State directory: {state_dir}")
    print(f"Qdrant: {qdrant_url}")
    print(f"Collection: {qdrant_collection}")
    print(f"Embeddings: {embeddings_url}")
    print()
    
    # Wait for embeddings service to be ready
    print("🔍 Checking embeddings service availability...")
    wait_for_service(embeddings_url)
    print()
    
    # Load existing hashes
    file_hashes = load_file_hashes(state_dir)
    
    # Discover markdown files
    md_files = list(vault_root.rglob("*.md"))
    print(f"Found {len(md_files)} markdown files")
    
    # Filter changed files
    changed_files = []
    for md_file in md_files:
        relative_path = str(md_file.relative_to(vault_root))
        current_hash = compute_file_hash(md_file)
        
        if relative_path not in file_hashes or file_hashes[relative_path] != current_hash:
            changed_files.append((md_file, relative_path, current_hash))
        else:
            print(f"  Skipping unchanged: {relative_path}")
    
    print(f"Processing {len(changed_files)} changed files")
    print()
    
    if not changed_files:
        print("No files to process. Exiting.")
        return
    
    # Initialize Qdrant client
    qdrant_client = QdrantClient(url=qdrant_url)
    
    # Process files in batches
    batch_size = 16
    total_chunks = 0
    total_points = 0
    
    for file_idx, (md_file, relative_path, file_hash) in enumerate(changed_files, 1):
        print(f"[{file_idx}/{len(changed_files)}] Processing: {relative_path}")
        
        try:
            # Parse file
            metadata, body = parse_markdown_file(md_file)
            title = get_title(metadata, md_file)
            
            # Chunk body
            chunks = chunk_text(body)
            print(f"  Chunked into {len(chunks)} pieces")
            
            if not chunks:
                print(f"  Warning: No content to index for {relative_path}")
                file_hashes[relative_path] = file_hash
                continue
            
            # Get embeddings in batches
            all_embeddings = []
            for i in range(0, len(chunks), batch_size):
                batch_chunks = chunks[i:i + batch_size]
                batch_embeddings = get_embeddings(batch_chunks, embeddings_url)
                all_embeddings.extend(batch_embeddings)
            
            # Determine vector size from first embedding
            if all_embeddings:
                vector_size = len(all_embeddings[0])
                ensure_collection(qdrant_client, qdrant_collection, vector_size)
                
                # Prepare points for upsert
                points = []
                for chunk_idx, (chunk_content, embedding) in enumerate(zip(chunks, all_embeddings)):
                    point_id = generate_point_id(relative_path, chunk_idx)
                    point = PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload={
                            "path": relative_path,
                            "title": title,
                            "chunk_index": chunk_idx,
                            "content": chunk_content,
                            "meta": metadata or {}
                        }
                    )
                    points.append(point)
                
                # Upsert to Qdrant
                qdrant_client.upsert(
                    collection_name=qdrant_collection,
                    points=points
                )
                
                total_chunks += len(chunks)
                total_points += len(points)
                print(f"  Upserted {len(points)} points")
            
            # Update hash
            file_hashes[relative_path] = file_hash
            
        except Exception as e:
            print(f"  ERROR processing {relative_path}: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    # Save updated hashes
    save_file_hashes(state_dir, file_hashes)
    
    print()
    print("=" * 60)
    print(f"Indexing complete!")
    print(f"  Files processed: {len(changed_files)}")
    print(f"  Total chunks: {total_chunks}")
    print(f"  Total points upserted: {total_points}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Index Obsidian vault into Qdrant")
    parser.add_argument(
        "command",
        choices=["full"],
        help="Indexing command (currently only 'full' is supported)"
    )
    args = parser.parse_args()
    
    # Get configuration from environment
    vault_root = Path(os.getenv("VAULT_ROOT", "/vault"))
    state_dir = Path(os.getenv("STATE_DIR", "/app/state"))
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
    qdrant_collection = os.getenv("QDRANT_COLLECTION", "obsidian-notes")
    embeddings_url = os.getenv("EMBEDDINGS_URL", "http://localhost:8080/v1/embeddings")
    
    if not vault_root.exists():
        print(f"ERROR: Vault root does not exist: {vault_root}")
        sys.exit(1)
    
    if args.command == "full":
        index_vault(
            vault_root=vault_root,
            state_dir=state_dir,
            qdrant_url=qdrant_url,
            qdrant_collection=qdrant_collection,
            embeddings_url=embeddings_url
        )
    else:
        print(f"Unknown command: {args.command}")
        sys.exit(1)


if __name__ == "__main__":
    main()

