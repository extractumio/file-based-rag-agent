# Prerequisites

This skill requires the following tools to be installed on the system.

## Required

### 1. ugrep (Required)

Fast grep with archive and filter support.

**macOS (Homebrew):**
```bash
brew install ugrep
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install ugrep
```

**Linux (Fedora/RHEL):**
```bash
sudo dnf install ugrep
```

**Verify installation:**
```bash
ugrep --version
# Should show: ugrep 7.x.x or higher
```

### 2. Python 3.10+ (Required)

The wrapper script is written in Python.

**Verify installation:**
```bash
python3 --version
# Should show: Python 3.10.x or higher
```

## Optional: Boolean Query Support

For complex search queries with AND/OR/NOT operators, install pyparsing:

**All platforms (pip):**
```bash
pip install pyparsing
```

**Verify:**
```bash
python -c "import pyparsing; print(f'pyparsing {pyparsing.__version__}')"
```

This enables queries like:
```bash
./ugp-rag -q '("fire safety" AND "egress") OR "emergency exit*"' /path/to/docs/
```

## Format-Specific Tools

Tools are detected automatically. Install only what you need for your document types.

### pandoc (for Office documents)

Converts DOCX, ODT, RTF, EPUB, FB2, IPYNB to plain text.

**macOS (Homebrew):**
```bash
brew install pandoc
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install pandoc
```

**Verify:**
```bash
pandoc --version
```

### pdftotext (for PDF)

Part of Poppler utilities. Required for PDF searching.

**macOS (Homebrew):**
```bash
brew install poppler
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install poppler-utils
```

**Verify:**
```bash
pdftotext -v
```

### xlsx2csv (for Excel - Recommended)

Python-based Excel converter. Preferred for XLSX/XLS files.

**All platforms (pip):**
```bash
pip install xlsx2csv
```

**Verify:**
```bash
xlsx2csv --help
```

**Alternative: ssconvert (Gnumeric)**
```bash
# macOS
brew install gnumeric

# Linux
sudo apt-get install gnumeric
```

**Alternative: in2csv (csvkit)**
```bash
pip install csvkit
```

### pptx2txt (for PowerPoint)

For searching PPTX/PPT presentations.

**All platforms (pip):**
```bash
pip install pptx2txt
```

**Verify:**
```bash
pptx2txt --help
```

**Alternative: catppt (catdoc package)**
```bash
# Linux
sudo apt-get install catdoc
```

## Quick Install

### macOS (Homebrew)

```bash
# Core requirements
brew install ugrep pandoc poppler

# Optional: Boolean query support
pip install pyparsing

# Optional: Excel support
pip install xlsx2csv

# Optional: PowerPoint support
pip install pptx2txt
```

### Ubuntu/Debian

```bash
# Core requirements
sudo apt-get update
sudo apt-get install -y ugrep pandoc poppler-utils

# Optional: Boolean query support
pip install pyparsing

# Optional: Excel support
pip install xlsx2csv

# Optional: PowerPoint support
pip install pptx2txt
```

### Fedora/RHEL

```bash
# Core requirements
sudo dnf install ugrep pandoc poppler-utils

# Optional: Boolean queries, Excel and PowerPoint
pip install pyparsing xlsx2csv pptx2txt
```

## Verification Script

Run this to verify all prerequisites are installed:

```bash
#!/bin/bash
echo "Checking prerequisites..."
echo ""

# Required
echo "=== REQUIRED ==="
if command -v ugrep &> /dev/null; then
    echo "✅ ugrep: $(ugrep --version | head -1)"
else
    echo "❌ ugrep: NOT INSTALLED"
fi

if command -v python3 &> /dev/null; then
    echo "✅ python3: $(python3 --version)"
else
    echo "❌ python3: NOT INSTALLED"
fi

echo ""
echo "=== OPTIONAL FEATURES ==="

# pyparsing for boolean queries
if python3 -c "import pyparsing" 2>/dev/null; then
    echo "✅ pyparsing: Boolean query support (AND/OR/NOT)"
else
    echo "⚠️  pyparsing: NOT INSTALLED (no boolean query support)"
fi

echo ""
echo "=== FORMAT SUPPORT ==="

# pandoc
if command -v pandoc &> /dev/null; then
    echo "✅ pandoc: DOCX, ODT, RTF, EPUB, FB2, IPYNB"
else
    echo "⚠️  pandoc: NOT INSTALLED (no Office document support)"
fi

# pdftotext
if command -v pdftotext &> /dev/null; then
    echo "✅ pdftotext: PDF"
else
    echo "⚠️  pdftotext: NOT INSTALLED (no PDF support)"
fi

# Excel
if command -v xlsx2csv &> /dev/null; then
    echo "✅ xlsx2csv: XLSX, XLS"
elif command -v ssconvert &> /dev/null; then
    echo "✅ ssconvert: XLSX, XLS"
elif command -v in2csv &> /dev/null; then
    echo "✅ in2csv: XLSX, XLS"
else
    echo "⚠️  No Excel converter (no XLSX/XLS support)"
fi

# PowerPoint
if command -v pptx2txt &> /dev/null; then
    echo "✅ pptx2txt: PPTX, PPT"
elif command -v catppt &> /dev/null; then
    echo "✅ catppt: PPTX, PPT"
else
    echo "⚠️  No PowerPoint converter (no PPTX/PPT support)"
fi

echo ""
echo "=== TEXT FORMATS (no tools needed) ==="
echo "✅ TXT, MD, RST, CSV, TSV, JSON, XML, HTML, YAML, INI, LOG, TEX, ORG"
```

## Supported File Formats

### Text Formats (no conversion needed)

| Format | Extensions |
|--------|------------|
| Plain text | `.txt`, `.text` |
| Markdown | `.md`, `.markdown` |
| reStructuredText | `.rst` |
| Emacs Org-mode | `.org` |
| AsciiDoc | `.adoc`, `.asciidoc` |
| CSV/TSV | `.csv`, `.tsv` |
| JSON | `.json`, `.jsonl` |
| XML | `.xml`, `.xsl`, `.xslt` |
| HTML | `.html`, `.htm`, `.xhtml` |
| YAML | `.yaml`, `.yml` |
| Config | `.ini`, `.cfg`, `.conf` |
| LaTeX | `.tex`, `.latex` |
| Logs | `.log` |

### Binary Formats (tool required)

| Format | Extensions | Tool | Package |
|--------|------------|------|---------|
| Word | `.docx` | pandoc | pandoc |
| OpenDocument | `.odt` | pandoc | pandoc |
| Rich Text | `.rtf` | pandoc | pandoc |
| EPUB | `.epub` | pandoc | pandoc |
| FictionBook | `.fb2` | pandoc | pandoc |
| Jupyter | `.ipynb` | pandoc | pandoc |
| PDF | `.pdf` | pdftotext | poppler |
| Excel | `.xlsx`, `.xls` | xlsx2csv | pip: xlsx2csv |
| PowerPoint | `.pptx`, `.ppt` | pptx2txt | pip: pptx2txt |

## Troubleshooting

### "ugrep not found"

Ensure ugrep is in your PATH:
```bash
which ugrep
# Should return: /opt/homebrew/bin/ugrep or /usr/bin/ugrep
```

If installed via Homebrew but not found, add to PATH:
```bash
export PATH="/opt/homebrew/bin:$PATH"
```

### Office documents not being searched

Install pandoc to enable DOCX/ODT/RTF/EPUB support:
```bash
brew install pandoc  # or apt-get install pandoc
```

### PDF files not being searched

Install poppler-utils (provides pdftotext):
```bash
brew install poppler  # or apt-get install poppler-utils
```

### Excel files not being searched

Install xlsx2csv:
```bash
pip install xlsx2csv
```

### Slow search on large knowledge bases

Consider using ugrep's indexing feature for faster searches:
```bash
# Create index (run once)
ugrep-indexer --accuracy=4 data/knowledge_base/

# Subsequent searches will be faster
```

## Graceful Degradation

The skill automatically detects available tools and adjusts functionality:

- Without pandoc: Skips DOCX, ODT, RTF, EPUB files
- Without pdftotext: Skips PDF files
- Without xlsx2csv: Skips XLSX, XLS files
- Without pptx2txt: Skips PPTX, PPT files

Text formats (TXT, MD, JSON, etc.) always work with no additional tools.
