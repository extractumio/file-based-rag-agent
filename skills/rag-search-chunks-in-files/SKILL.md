---
name: rag-search-chunks-in-files
description: Search knowledge base documents (text, office documents, PDF, configsm structured data) for relevant text chunks using prepared search patterns. Returns structured JSON with context and pagination support for RAG applications.
allowed-tools: Bash, Read
---

# RAG Search Chunks in Files

## Short Description

Search document files for text matching provided patterns and return structured JSON chunks with surrounding context for RAG pipelines. Supports pagination for browsing large result sets.

## Supported Formats

### Text Formats (searched directly)

| Category | Extensions |
|----------|------------|
| Plain text | `.txt`, `.text` |
| Markdown | `.md`, `.markdown` |
| Structured text | `.rst`, `.org`, `.adoc`, `.asciidoc` |
| Data formats | `.csv`, `.tsv`, `.json`, `.jsonl` |
| Markup | `.xml`, `.html`, `.htm`, `.xhtml` |
| Config files | `.yaml`, `.yml`, `.ini`, `.cfg`, `.conf` |
| Code/docs | `.tex`, `.latex`, `.log` |

### Binary Formats (converted via tools)

| Format | Extensions | Required Tool |
|--------|------------|---------------|
| Word documents | `.docx` | pandoc |
| OpenDocument | `.odt` | pandoc |
| Rich Text | `.rtf` | pandoc |
| E-books | `.epub`, `.fb2` | pandoc |
| Jupyter | `.ipynb` | pandoc |
| PDF | `.pdf` | pdftotext |
| Excel | `.xlsx`, `.xls` | xlsx2csv / ssconvert / in2csv |
| PowerPoint | `.pptx`, `.ppt` | pptx2txt / catppt |

## When to Use This Skill

Use this skill when you have **prepared search patterns** and need to find matching text chunks in document files. The patterns should already be stemmed and normalized before calling this skill.

## Input

### Required Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `patterns` | list[str] | List of prepared search patterns with `*` wildcards for stemming |
| `path` | str | Absolute or relative path to directory or file to search |

### Optional Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `max_chars` | int | 1500 | Maximum characters per chunk context |
| `before` | int | 5 | Number of paragraphs before match to include |
| `after` | int | 10 | Number of paragraphs after match to include |
| `start` | int | 0 | Start index for pagination (0-based) |
| `limit` | int | null | Maximum number of chunks to return (null = all) |
| `config_dir` | str | script dir | Directory for cached configuration (stores tmp/cached.json) |

### Pattern Format

Patterns are **plain text** with optional `*` wildcards:
- Plain text is matched literally (e.g., `fire safety` finds exact phrase)
- Use `*` to match any characters (e.g., `accessib*` matches "accessible", "accessibility")
- Multiple patterns use OR logic (any pattern matches)
- Results are deduplicated by document + line number

Example input patterns:
```
["accessib* parking", "disab* park*", "handicap* space*"]
["fire safety", "emergency exit*"]
```

### Boolean Query Format (Advanced)

For complex search logic, use the `-q/--query` option with boolean expressions:

| Operator | Syntax | Description |
|----------|--------|-------------|
| AND | `"a" AND "b"` | Both terms must appear in the chunk |
| OR | `"a" OR "b"` | Either term matches |
| NOT | `NOT "a"` | Exclude chunks containing term |
| Grouping | `("a" AND "b") OR "c"` | Parentheses for precedence |

Example boolean queries:
```
"fire safety" AND "egress"
("accessib* parking" AND "disab*") OR "handicap* space*"
"personal data" AND "protection" AND NOT "marketing"
```

## Output

Returns JSON object with stats, pagination, and chunks array:

```json
{
  "stats": {
    "elapsed_ms": 125.42,
    "files_searched": 97,
    "files_cached": 96,
    "text_files": 1,
    "binary_files": 96
  },
  "pagination": {
    "start": 0,
    "limit": null,
    "returned": 42,
    "total_chunks": 42,
    "current_page": 1,
    "total_pages": 1
  },
  "chunks": [
    {
      "document": "Building Accessibility Standards 2020",
      "file_path": "standards/Building Accessibility Standards 2020.docx",
      "line": 407,
      "section_header": "5.2 Parking Requirements",
      "matched_patterns": ["accessib*", "park*"],
      "match_text": "At least 2% of parking spaces shall be accessible...",
      "context": "Full surrounding context for LLM consumption..."
    }
  ]
}
```

### Stats Fields

| Field | Type | Description |
|-------|------|-------------|
| `elapsed_ms` | float | Time elapsed in milliseconds |
| `files_searched` | int | Total files searched (text + cached binary) |
| `files_cached` | int | Number of binary files with cached conversions |
| `text_files` | int | Number of text files in search path |
| `binary_files` | int | Number of binary files in search path |

### Pagination Fields

| Field | Type | Description |
|-------|------|-------------|
| `start` | int | Start index used for pagination |
| `limit` | int\|null | Limit used (null if no limit) |
| `returned` | int | Number of chunks in this response |
| `total_chunks` | int | Total number of matching chunks (before pagination) |
| `current_page` | int | Current page number (1-based) |
| `total_pages` | int | Total number of pages |

### Chunk Object Fields

| Field | Type | Description |
|-------|------|-------------|
| `document` | str | Document name (without path or extension) |
| `file_path` | str | Relative path to original file (from search directory) |
| `line` | int | Line number in converted plain text |
| `section_header` | str | Detected section/chapter header (empty if not found) |
| `matched_patterns` | list[str] | Which input patterns matched this chunk |
| `match_text` | str | The matching line, truncated to 200 characters |
| `context` | str | Full surrounding context, truncated to `max_chars` |

## Usage

### Command Line

```bash
# Multiple patterns (OR logic)
./ugp-rag -e "accessib*" -e "disab*" -e "handicap*" /path/to/knowledge_base/ -m 1200

# Patterns from file
./ugp-rag -f /path/to/patterns.txt /path/to/knowledge_base/

# Single pattern with custom context
./ugp-rag "fire safety*" /path/to/docs/ -m 800 -B 3 -A 5

# Pagination: get first 10 results
./ugp-rag -e "pattern*" /path/to/docs/ --limit 10

# Pagination: get next 10 results (page 2)
./ugp-rag -e "pattern*" /path/to/docs/ --start 10 --limit 10

# Custom config directory for cached settings
./ugp-rag "safety*" /path/to/docs/ --config-dir /path/to/cache/

# Boolean query: AND logic
./ugp-rag -q '"fire safety" AND "egress"' /path/to/docs/

# Boolean query: complex expression with wildcards
./ugp-rag -q '("accessib* parking" AND "disab*") OR "handicap* space*"' /path/to/docs/

# Boolean query: exclude results
./ugp-rag -q '"personal data" AND NOT "marketing"' /path/to/docs/

# Combine boolean query with -e patterns (OR between -q and -e)
./ugp-rag -q '"fire safety" AND "egress"' -e "emergency exit*" /path/to/docs/
```

### From Python

```python
import subprocess
import json

patterns = ["accessib*", "disab*", "handicap*"]
knowledge_base_path = "/path/to/knowledge_base/"

cmd = ["./skills/rag-search-chunks-in-files/ugp-rag"]
for p in patterns:
    cmd.extend(["-e", p])
cmd.extend([knowledge_base_path, "-m", "1200"])

result = subprocess.run(cmd, capture_output=True, text=True)
data = json.loads(result.stdout)

print(f"Found {data['pagination']['total_chunks']} matches in {data['stats']['elapsed_ms']}ms")
print(f"Searched {data['stats']['files_searched']} files ({data['stats']['files_cached']} cached)")
for chunk in data['chunks']:
    print(f"- {chunk['file_path']} line {chunk['line']}")
```

### Pagination Example

```python
import subprocess
import json

def search_paginated(patterns, path, page=0, page_size=10):
    cmd = ["./skills/rag-search-chunks-in-files/ugp-rag"]
    for p in patterns:
        cmd.extend(["-e", p])
    cmd.extend([
        path,
        "--start", str(page * page_size),
        "--limit", str(page_size)
    ])
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    return json.loads(result.stdout)

# Get page 1
data = search_paginated(["safety*", "fire*"], "/path/to/docs/", page=0)
print(f"Page {data['pagination']['current_page']} of {data['pagination']['total_pages']}")
print(f"Showing {data['pagination']['returned']} of {data['pagination']['total_chunks']} results")
```

### Boolean Query Example

```python
import subprocess
import json

def search_boolean(query: str, path: str, limit: int | None = None) -> dict:
    """Search with boolean query expression.
    
    Args:
        query: Boolean expression like '"a" AND "b"' or '("a" AND "b") OR "c"'
        path: Path to knowledge base directory
        limit: Maximum results to return (None = all)
    
    Returns:
        JSON result with matching chunks
    """
    cmd = [
        "./skills/rag-search-chunks-in-files/ugp-rag",
        "-q", query,
        path
    ]
    if limit:
        cmd.extend(["--limit", str(limit)])
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    return json.loads(result.stdout)

# Find chunks containing BOTH terms
data = search_boolean(
    '"personal data" AND "protection"',
    "/path/to/knowledge_base/",
    limit=10
)
print(f"Found {data['pagination']['total_chunks']} chunks with both terms in {data['stats']['elapsed_ms']}ms")

# Complex query with grouping and wildcards
data = search_boolean(
    '("accessib* parking" AND "disab*") OR "handicap* space*"',
    "/path/to/knowledge_base/"
)
print(f"Found {data['pagination']['total_chunks']} matching chunks")

# Exclude certain content
data = search_boolean(
    '"safety" AND "requirements" AND NOT "obsolete"',
    "/path/to/docs/"
)
```

## Command Line Options

### Search Options

| Option | Description |
|--------|-------------|
| `pattern` | Single pattern (positional argument) |
| `-e PATTERN` | Add pattern (repeatable for OR logic) |
| `-f FILE` | Load patterns from file (one per line, # for comments) |
| `-q, --query EXPR` | Boolean query with AND/OR/NOT operators (requires pyparsing) |
| `-m, --max-chars N` | Max characters per chunk (default: 1500) |
| `-B, --before N` | Context paragraphs before match (default: 5) |
| `-A, --after N` | Context paragraphs after match (default: 10) |
| `-i, --ignore-case` | Case insensitive search (default: True) |
| `--start N` | Start index for pagination (default: 0) |
| `--limit N` | Max chunks to return (default: all) |
| `--config-dir DIR` | Directory for cached configuration (default: script directory) |

## Features

- **Multi-pattern OR search**: Finds all matches for any provided pattern
- **Boolean queries**: Complex AND/OR/NOT expressions with parentheses grouping
- **Automatic deduplication**: Same (document, line) appears only once
- **Deterministic ordering**: Results sorted by (document, line) for consistent pagination
- **Pagination support**: Use `--start` and `--limit` for browsing large result sets
- **Section header detection**: Captures chapter/section context when available
- **Wildcard support**: Use `*` to match any characters (like shell globbing)
- **Wide format support**: Text, Markdown, Office documents, PDF, spreadsheets
- **Cached tool detection**: Detects conversion tools once and caches for fast startup
- **Structured JSON output**: Ready for LLM context injection
- **Path-independent**: Works from any directory, handles relative/absolute paths

## Error Handling

Returns JSON error object on failure:

```json
{"error": "ugrep not found"}
{"error": "Pattern file not found: /path/to/file.txt"}
{"error": "Search timeout"}
```

Returns empty result if no matches found:

```json
{
  "stats": {
    "elapsed_ms": 85.23,
    "files_searched": 97,
    "files_cached": 96,
    "text_files": 1,
    "binary_files": 96
  },
  "pagination": {
    "start": 0,
    "limit": null,
    "returned": 0,
    "total_chunks": 0,
    "current_page": 1,
    "total_pages": 1
  },
  "chunks": []
}
```

## Limitations

- Requires system prerequisites (see prerequisites.md)
- Search timeout is 120 seconds
- Section header detection works best with numbered sections (e.g., "5.2 Title")
- Binary format support depends on installed tools (graceful degradation)
