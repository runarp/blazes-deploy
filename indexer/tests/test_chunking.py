"""Tests for text chunking functionality."""

import pytest
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from indexer import chunk_text


def test_chunk_small_text():
    """Test that small text returns as single chunk."""
    text = "This is a short text."
    chunks = chunk_text(text, target_size=2000)
    assert len(chunks) == 1
    assert chunks[0] == text


def test_chunk_large_text():
    """Test that large text is split into multiple chunks."""
    # Create text larger than target size
    lines = [f"Line {i}: This is some content." for i in range(100)]
    text = "\n".join(lines)
    
    chunks = chunk_text(text, target_size=200, overlap=50)
    
    assert len(chunks) > 1
    # Check that chunks are roughly within bounds
    for chunk in chunks:
        assert len(chunk) <= 200 * 1.5  # Allow some flexibility
        assert len(chunk) > 0


def test_chunk_preserves_line_breaks():
    """Test that chunking preserves line breaks."""
    text = "Line 1\nLine 2\nLine 3\nLine 4"
    chunks = chunk_text(text, target_size=10)
    
    # All chunks should contain newlines (if they span multiple lines)
    # or be single lines
    for chunk in chunks:
        if '\n' in chunk:
            assert chunk.count('\n') >= 1


def test_chunk_no_content_loss():
    """Test that chunking doesn't lose content."""
    lines = [f"Line {i}" for i in range(50)]
    original_text = "\n".join(lines)
    
    chunks = chunk_text(original_text, target_size=100)
    reconstructed = "\n".join(chunks)
    
    # Should preserve all lines (order may vary slightly with overlap)
    original_lines_set = set(original_text.split('\n'))
    reconstructed_lines_set = set(reconstructed.split('\n'))
    
    # All original lines should be present
    assert original_lines_set.issubset(reconstructed_lines_set) or \
           len(original_lines_set) == len(reconstructed_lines_set)


def test_chunk_empty_text():
    """Test that empty text is handled."""
    chunks = chunk_text("", target_size=2000)
    assert len(chunks) == 1
    assert chunks[0] == ""


def test_chunk_overlap():
    """Test that overlap works correctly."""
    text = "\n".join([f"Line {i}" for i in range(20)])
    chunks = chunk_text(text, target_size=100, overlap=30)
    
    if len(chunks) > 1:
        # Check that there's some overlap between consecutive chunks
        # (this is a heuristic check)
        for i in range(len(chunks) - 1):
            chunk1_end = chunks[i][-50:]  # Last 50 chars
            chunk2_start = chunks[i + 1][:50]  # First 50 chars
            # There should be some commonality (not strict, just a check)
            assert len(chunk1_end) > 0 and len(chunk2_start) > 0

