"""
chunk_documents.py - Chunk crawled Notion documents for RAG ingestion.

Usage:
    python chunk_documents.py [--input-dir data/raw/] [--output-dir data/chunks/]
                              [--max-tokens 1000] [--min-tokens 50]
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

HEADING_TYPES = {"heading_1", "heading_2", "heading_3"}
HEADING_LEVEL = {"heading_1": 1, "heading_2": 2, "heading_3": 3}


def estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token."""
    return max(1, len(text) // 4)


def extract_sections(blocks: list, parent_headings: list = None) -> list:
    """
    Walk blocks and group them into sections by heading boundaries.
    Returns list of dicts: {heading, level, section_path, paragraphs}
    """
    if parent_headings is None:
        parent_headings = []

    sections = []
    current_heading = None
    current_level = 0
    current_path = list(parent_headings)
    current_paragraphs = []

    def flush_section():
        if current_paragraphs or current_heading:
            sections.append({
                "heading": current_heading or "",
                "level": current_level,
                "section_path": list(current_path),
                "paragraphs": list(current_paragraphs),
            })

    for block in blocks:
        btype = block.get("type", "")
        text = block.get("text", "").strip()

        if btype in HEADING_TYPES:
            flush_section()
            current_heading = text
            current_level = HEADING_LEVEL[btype]
            # Build section path: replace headings of same/lower level
            new_path = []
            for h in current_path:
                if h["level"] < current_level:
                    new_path.append(h)
            new_path.append({"level": current_level, "text": text})
            current_path = new_path
            current_paragraphs = []
        else:
            if text:
                current_paragraphs.append(text)
            # Recurse into children
            children = block.get("children", [])
            if children:
                child_sections = extract_sections(children, current_path)
                if child_sections:
                    flush_section()
                    sections.extend(child_sections)
                    current_heading = None
                    current_level = 0
                    current_paragraphs = []
                    continue

    flush_section()
    return sections


def split_paragraphs_into_chunks(
    paragraphs: list,
    max_tokens: int,
    min_tokens: int,
    heading_prefix: str,
) -> list:
    """
    Split a list of paragraphs into token-bounded chunks.
    Prepends heading_prefix as context to each chunk.
    """
    chunks = []
    current_parts = []
    current_tokens = estimate_tokens(heading_prefix) if heading_prefix else 0

    def flush_chunk():
        text = "\n\n".join(current_parts).strip()
        if heading_prefix:
            full_text = f"{heading_prefix}\n\n{text}" if text else heading_prefix
        else:
            full_text = text
        if estimate_tokens(full_text) >= min_tokens:
            chunks.append(full_text)
        elif chunks:
            # Merge undersized trailing chunk into previous
            chunks[-1] = chunks[-1] + "\n\n" + full_text
        else:
            # Keep even if undersized (only chunk in section)
            if full_text.strip():
                chunks.append(full_text)

    for para in paragraphs:
        para_tokens = estimate_tokens(para)
        if current_tokens + para_tokens > max_tokens and current_parts:
            flush_chunk()
            current_parts = [para]
            current_tokens = estimate_tokens(heading_prefix) + para_tokens
        else:
            current_parts.append(para)
            current_tokens += para_tokens

    if current_parts:
        flush_chunk()

    return chunks


def build_section_path_str(section_path: list) -> str:
    return " > ".join(h["text"] for h in section_path if h.get("text"))


def chunk_document(doc: dict, max_tokens: int, min_tokens: int) -> list:
    """
    Chunk a single document into RAG-ready chunk records.
    """
    page_id = doc.get("page_id", "unknown")
    title = doc.get("title", "Untitled")
    source_url = doc.get("url", "")
    last_edited = doc.get("last_edited", "")
    blocks = doc.get("blocks", [])

    # Parse date from last_edited ISO string
    try:
        date_str = last_edited[:10] if last_edited else datetime.utcnow().strftime("%Y-%m-%d")
    except Exception:
        date_str = datetime.utcnow().strftime("%Y-%m-%d")

    sections = extract_sections(blocks)

    # If no blocks/sections but there's plain content, treat as single section
    if not sections and doc.get("content"):
        sections = [{
            "heading": title,
            "level": 0,
            "section_path": [],
            "paragraphs": [p for p in doc["content"].split("\n\n") if p.strip()],
        }]

    chunks = []
    chunk_index = 0

    for section in sections:
        section_path_str = build_section_path_str(section["section_path"])
        heading = section.get("heading", "")
        heading_prefix = heading if heading else (title if not section_path_str else "")

        paragraphs = section.get("paragraphs", [])
        if not paragraphs and not heading:
            continue

        # If no paragraphs, emit a heading-only chunk
        if not paragraphs:
            full_text = heading_prefix
            if estimate_tokens(full_text) >= min_tokens:
                chunks.append({
                    "chunk_id": str(uuid.uuid4()),
                    "source_page_id": page_id,
                    "title": title,
                    "section_path": section_path_str,
                    "content": full_text,
                    "chunk_index": chunk_index,
                    "date": date_str,
                    "source_url": source_url,
                })
                chunk_index += 1
            continue

        # Split paragraphs respecting max_tokens
        text_chunks = split_paragraphs_into_chunks(
            paragraphs, max_tokens, min_tokens, heading_prefix
        )

        for text in text_chunks:
            chunks.append({
                "chunk_id": str(uuid.uuid4()),
                "source_page_id": page_id,
                "title": title,
                "section_path": section_path_str,
                "content": text,
                "chunk_index": chunk_index,
                "date": date_str,
                "source_url": source_url,
            })
            chunk_index += 1

    return chunks


def main():
    parser = argparse.ArgumentParser(description="Chunk crawled Notion documents for RAG.")
    parser.add_argument("--input-dir", default="data/raw/", help="Input directory with JSON files (default: data/raw/)")
    parser.add_argument("--output-dir", default="data/chunks/", help="Output directory (default: data/chunks/)")
    parser.add_argument("--max-tokens", type=int, default=1000, help="Max tokens per chunk (default: 1000)")
    parser.add_argument("--min-tokens", type=int, default=50, help="Min tokens per chunk (default: 50)")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    json_files = [f for f in os.listdir(args.input_dir) if f.endswith(".json")]
    if not json_files:
        print(f"ERROR: No JSON files found in {args.input_dir}", file=sys.stderr)
        sys.exit(1)

    all_chunks = []

    for filename in json_files:
        path = os.path.join(args.input_dir, filename)
        print(f"Processing: {path}", file=sys.stderr)
        try:
            with open(path, "r", encoding="utf-8") as f:
                doc = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            print(f"  ERROR reading {path}: {e}", file=sys.stderr)
            continue

        doc_chunks = chunk_document(doc, args.max_tokens, args.min_tokens)
        print(f"  -> {len(doc_chunks)} chunks", file=sys.stderr)
        all_chunks.extend(doc_chunks)

    out_path = os.path.join(args.output_dir, "chunks.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)

    total = len(all_chunks)
    if total > 0:
        avg_tokens = sum(estimate_tokens(c["content"]) for c in all_chunks) // total
    else:
        avg_tokens = 0

    print(f"Saved {total} chunks -> {out_path}", file=sys.stderr)
    print(json.dumps({"total_chunks": total, "avg_tokens": avg_tokens}))


if __name__ == "__main__":
    main()
