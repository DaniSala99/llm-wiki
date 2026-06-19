#!/usr/bin/env python3
"""
Convert raw source files to full-text markdown for wiki ingestion.

Supports:
  PDF         → pdfplumber (fallback: pymupdf)
  DOCX/DOC    → mammoth (fallback: python-docx)
  TXT/MD      → copied as-is
  Video/Audio → Whisper transcription (mp4, mp3, wav, m4a, webm, mov, avi)

Output: wiki/sources/<slug>.md  (full text, preserved for reference)
Already-converted files are skipped unless --force is passed.
"""

import re
import sys
from pathlib import Path

LOCAL_PROJECT_DIR = Path("/tmp/wiki-project")
RAW_DIR = LOCAL_PROJECT_DIR / "raw"
SOURCES_DIR = LOCAL_PROJECT_DIR / "wiki" / "sources"

AUDIO_VIDEO_EXTS = {".mp4", ".mp3", ".wav", ".m4a", ".webm", ".mov", ".avi", ".ogg", ".flac"}
DOCUMENT_EXTS = {".pdf", ".docx", ".doc", ".txt", ".md", ".rst"}


def slugify(name: str) -> str:
    stem = Path(name).stem
    slug = stem.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")


def convert_pdf(path: Path) -> str:
    try:
        import pdfplumber
        parts = []
        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text and text.strip():
                    parts.append(f"<!-- page {i} -->\n{text.strip()}")
        return "\n\n".join(parts)
    except ImportError:
        pass

    try:
        import fitz  # pymupdf
        doc = fitz.open(path)
        parts = []
        for i, page in enumerate(doc, 1):
            text = page.get_text()
            if text.strip():
                parts.append(f"<!-- page {i} -->\n{text.strip()}")
        return "\n\n".join(parts)
    except ImportError:
        raise RuntimeError("PDF conversion requires pdfplumber or pymupdf.\n  pip install pdfplumber")


def convert_docx(path: Path) -> str:
    try:
        import mammoth
        with open(path, "rb") as f:
            result = mammoth.convert_to_markdown(f)
        return result.value
    except ImportError:
        pass

    try:
        from docx import Document
        doc = Document(path)
        parts = []
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text)
        return "\n\n".join(parts)
    except ImportError:
        raise RuntimeError("DOCX conversion requires mammoth or python-docx.\n  pip install mammoth")


def convert_audio_video(path: Path) -> str:
    try:
        import whisper
    except ImportError:
        raise RuntimeError("Audio/video transcription requires openai-whisper.\n  pip install openai-whisper")

    print(f"    Loading Whisper model (base)...")
    model = whisper.load_model("base")
    print(f"    Transcribing {path.name} — this may take a while...")
    result = model.transcribe(str(path))
    return result["text"]


def convert_file(path: Path) -> str | None:
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return convert_pdf(path)
    elif suffix in (".docx", ".doc"):
        return convert_docx(path)
    elif suffix in (".txt", ".md", ".rst"):
        return path.read_text(encoding="utf-8", errors="replace")
    elif suffix in AUDIO_VIDEO_EXTS:
        return convert_audio_video(path)
    else:
        print(f"  ⚠  Unsupported format: {suffix} — skipping {path.name}")
        return None


def build_source_page(path: Path, text: str) -> str:
    title = path.stem.replace("-", " ").replace("_", " ").title()
    return (
        f"# {title}\n\n"
        f"**Source**: `raw/{path.name}`\n"
        f"**Converted**: auto\n"
        f"**Ingested**: —\n\n"
        f"## Summary\n\n"
        f"_To be filled in by Claude during ingest._\n\n"
        f"## Key claims\n\n"
        f"_To be filled in by Claude during ingest._\n\n"
        f"## Entities mentioned\n\n"
        f"_To be filled in by Claude during ingest._\n\n"
        f"## Concepts mentioned\n\n"
        f"_To be filled in by Claude during ingest._\n\n"
        f"---\n\n"
        f"## Full text\n\n"
        f"{text}\n"
    )


def main():
    force = "--force" in sys.argv

    if not RAW_DIR.exists():
        print("✗ No raw/ directory found in /tmp/wiki-project/")
        sys.exit(1)

    SOURCES_DIR.mkdir(parents=True, exist_ok=True)

    files = sorted(f for f in RAW_DIR.iterdir() if f.is_file())
    if not files:
        print("⚠  No files found in raw/")
        sys.exit(0)

    print(f"Converting {len(files)} file(s) from raw/ to wiki/sources/...\n")

    converted = 0
    skipped = 0
    failed = 0

    for path in files:
        slug = slugify(path.name)
        out_path = SOURCES_DIR / f"{slug}.md"

        if out_path.exists() and not force:
            print(f"  ↷  {path.name} → already converted, skipping")
            skipped += 1
            continue

        ext = path.suffix.lower()
        if ext not in DOCUMENT_EXTS and ext not in AUDIO_VIDEO_EXTS:
            print(f"  ⚠  {path.name} — unsupported format, skipping")
            skipped += 1
            continue

        print(f"  → {path.name}")
        try:
            text = convert_file(path)
            if text is None:
                skipped += 1
                continue

            page = build_source_page(path, text)
            out_path.write_text(page, encoding="utf-8")
            chars = len(text)
            print(f"    ✓ {out_path.name}  ({chars:,} chars)\n")
            converted += 1

        except RuntimeError as e:
            print(f"    ✗ {e}\n")
            failed += 1
        except Exception as e:
            print(f"    ✗ Unexpected error: {e}\n")
            failed += 1

    print(f"Done: {converted} converted, {skipped} skipped, {failed} failed")
    print(f"Output: {SOURCES_DIR}/")

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
