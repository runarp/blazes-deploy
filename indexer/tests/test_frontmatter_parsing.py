"""Tests for YAML frontmatter parsing."""

import pytest
import sys
from pathlib import Path
import tempfile

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from indexer import parse_markdown_file, get_title


def test_parse_file_with_frontmatter():
    """Test parsing a file with YAML frontmatter."""
    content = """---
title: Test Note
tags: [ai, ml]
date: 2024-01-01
---

This is the body content.
It has multiple lines.
"""
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(content)
        temp_path = Path(f.name)
    
    try:
        metadata, body = parse_markdown_file(temp_path)
        
        assert metadata is not None
        assert metadata['title'] == 'Test Note'
        assert 'tags' in metadata
        assert body.strip() == "This is the body content.\nIt has multiple lines."
    finally:
        temp_path.unlink()


def test_parse_file_without_frontmatter():
    """Test parsing a file without frontmatter."""
    content = """This is just plain markdown.
No frontmatter here.
"""
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(content)
        temp_path = Path(f.name)
    
    try:
        metadata, body = parse_markdown_file(temp_path)
        
        assert metadata == {}
        assert body.strip() == content.strip()
    finally:
        temp_path.unlink()


def test_parse_empty_frontmatter():
    """Test parsing a file with empty frontmatter."""
    content = """---
---

Body content here.
"""
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(content)
        temp_path = Path(f.name)
    
    try:
        metadata, body = parse_markdown_file(temp_path)
        
        assert metadata == {}
        assert body.strip() == "Body content here."
    finally:
        temp_path.unlink()


def test_get_title_from_metadata():
    """Test extracting title from frontmatter."""
    metadata = {'title': 'My Custom Title'}
    file_path = Path('test-note.md')
    
    title = get_title(metadata, file_path)
    assert title == 'My Custom Title'


def test_get_title_from_filename():
    """Test extracting title from filename when no frontmatter title."""
    metadata = {}
    file_path = Path('my-awesome-note.md')
    
    title = get_title(metadata, file_path)
    assert title == 'my-awesome-note'


def test_get_title_metadata_overrides_filename():
    """Test that frontmatter title takes precedence over filename."""
    metadata = {'title': 'Frontmatter Title'}
    file_path = Path('filename-title.md')
    
    title = get_title(metadata, file_path)
    assert title == 'Frontmatter Title'
    assert title != file_path.stem


def test_parse_complex_frontmatter():
    """Test parsing complex frontmatter with nested structures."""
    content = """---
title: Complex Note
tags:
  - ai
  - machine-learning
metadata:
  author: John Doe
  created: 2024-01-01
---

Body with **markdown** formatting.
"""
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(content)
        temp_path = Path(f.name)
    
    try:
        metadata, body = parse_markdown_file(temp_path)
        
        assert metadata['title'] == 'Complex Note'
        assert 'tags' in metadata
        assert 'metadata' in metadata
        assert 'author' in metadata['metadata']
        assert 'Body with **markdown** formatting.' in body
    finally:
        temp_path.unlink()

