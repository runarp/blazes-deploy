#!/usr/bin/env python3
"""
Simple OpenAI-compatible embeddings server for local testing.
Uses sentence-transformers for embeddings generation.
"""

import os
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from sentence_transformers import SentenceTransformer
import torch

app = FastAPI(title="Embeddings Server")

# Load model - use a smaller, faster model for local testing
MODEL_NAME = os.getenv("MODEL_NAME", "all-MiniLM-L6-v2")
print(f"Loading model: {MODEL_NAME}")
print("This may take a minute on first run...")

try:
    # Try to use ONNX backend for better ARM64 compatibility
    model = SentenceTransformer(MODEL_NAME, device='cpu')
    # Force ONNX if available
    if hasattr(model, '_modules'):
        for module in model._modules.values():
            if hasattr(module, 'auto_model'):
                # Try to use ONNX
                pass
    print(f"✅ Model loaded successfully")
except Exception as e:
    print(f"⚠️  Failed to load {MODEL_NAME}, falling back to all-MiniLM-L6-v2")
    print(f"   Error: {e}")
    try:
        model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')
        MODEL_NAME = 'all-MiniLM-L6-v2'
        print(f"✅ Fallback model loaded")
    except Exception as e2:
        print(f"❌ Failed to load fallback model: {e2}")
        raise

# Force CPU mode in Docker (MPS doesn't work well in containers)
device = "cpu"
print(f"ℹ️  Using CPU (MPS/CUDA disabled in Docker)")

model = model.to(device)


class EmbeddingRequest(BaseModel):
    input: str | List[str]
    model: Optional[str] = None


class EmbeddingData(BaseModel):
    embedding: List[float]
    index: int
    object: str = "embedding"


class EmbeddingResponse(BaseModel):
    object: str = "list"
    data: List[EmbeddingData]
    model: str
    usage: dict


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/v1/models")
async def list_models():
    return {
        "object": "list",
        "data": [
            {
                "id": MODEL_NAME,
                "object": "model",
                "created": 1677610602,
                "owned_by": "local"
            }
        ]
    }


@app.post("/v1/embeddings", response_model=EmbeddingResponse)
async def create_embeddings(request: EmbeddingRequest):
    try:
        # Handle both string and list inputs
        if isinstance(request.input, str):
            texts = [request.input]
        else:
            texts = request.input
        
        if not texts:
            raise HTTPException(status_code=400, detail="Input cannot be empty")
        
        # Limit batch size to avoid memory issues
        max_batch_size = 32
        if len(texts) > max_batch_size:
            raise HTTPException(
                status_code=400, 
                detail=f"Batch size {len(texts)} exceeds maximum of {max_batch_size}"
            )
        
        # Generate embeddings with memory-efficient settings
        try:
            embeddings = model.encode(
                texts, 
                convert_to_numpy=True, 
                show_progress_bar=False,
                normalize_embeddings=False,
                batch_size=min(16, len(texts))
            )
        except Exception as encode_error:
            print(f"Error encoding: {encode_error}")
            raise HTTPException(status_code=500, detail=f"Encoding failed: {str(encode_error)}")
        
        # Convert to list format
        data = []
        for i, emb in enumerate(embeddings):
            try:
                emb_list = emb.tolist() if hasattr(emb, 'tolist') else list(emb)
                data.append(EmbeddingData(
                    embedding=emb_list,
                    index=i,
                    object="embedding"
                ))
            except Exception as e:
                print(f"Error converting embedding {i}: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to convert embedding: {str(e)}")
        
        return EmbeddingResponse(
            object="list",
            data=data,
            model=MODEL_NAME,
            usage={
                "prompt_tokens": sum(len(t.split()) for t in texts),
                "total_tokens": sum(len(t.split()) for t in texts)
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        error_detail = f"{str(e)}\n{traceback.format_exc()}"
        print(f"Unexpected error: {error_detail}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)

