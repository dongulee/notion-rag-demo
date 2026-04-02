"""
parse_notion_md.py - Parse crawled Notion markdown files into raw JSON for chunk_documents.py.

Reads *.md files from notion_content/, converts markdown structure to block JSON,
and writes one JSON file per page into data/raw/.

Usage:
    python parse_notion_md.py [--input-dir data/notion_content/] [--output-dir data/raw/]
"""

import argparse
import json
import os
import re
import sys


# ── Helpers ─────────────────────────────────────────────────────────────────────

def strip_html(text: str) -> str:
    """Remove HTML tags and decode basic entities."""
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return text.strip()


def parse_table(lines: list[str]) -> str:
    """Convert markdown table lines to 'key: value' text, skipping separator rows."""
    rows = []
    for line in lines:
        if re.match(r"^\s*\|[\s\-|:]+\|\s*$", line):
            continue
        cells = [strip_html(c.strip()) for c in line.strip().strip("|").split("|")]
        cells = [c for c in cells if c]
        if len(cells) == 2:
            rows.append(f"{cells[0]}: {cells[1]}")
        elif len(cells) > 2:
            rows.append(" | ".join(cells))
    return "\n".join(rows)


def md_to_blocks(md_text: str) -> tuple[str, list[dict]]:
    """
    Parse markdown text into (title, blocks).
    title = text of the first heading found.
    blocks follow the schema chunk_documents.py expects:
      {"type": "heading_1"|"heading_2"|"heading_3"|"paragraph", "text": str, "children": []}
    """
    lines = md_text.splitlines()
    blocks: list[dict] = []
    title = ""

    table_buffer: list[str] = []

    def flush_table():
        if not table_buffer:
            return
        text = parse_table(table_buffer)
        table_buffer.clear()
        if text.strip():
            blocks.append({"type": "paragraph", "text": text, "children": []})

    for line in lines:
        stripped = line.strip()

        # Skip blank lines, horizontal rules, <br/> tags
        if not stripped or stripped in ("---", "<br/>", "<br />"):
            flush_table()
            continue

        # Skip comment lines
        if stripped.startswith("[//]:"):
            continue

        # Skip image references
        if re.match(r"^!\[.*?\]\(.*?\)$", stripped):
            continue

        # Headings
        m = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if m:
            flush_table()
            level = len(m.group(1))
            text = strip_html(m.group(2)).strip()
            # Remove bold markers
            text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
            htype = f"heading_{level}"
            blocks.append({"type": htype, "text": text, "children": []})
            if not title and level == 1:
                title = text
            continue

        # Table rows
        if stripped.startswith("|"):
            table_buffer.append(stripped)
            continue
        else:
            flush_table()

        # Blockquote → paragraph
        if stripped.startswith(">"):
            text = strip_html(stripped.lstrip("> ")).strip()
            if text:
                blocks.append({"type": "paragraph", "text": text, "children": []})
            continue

        # Regular text / bullet
        text = strip_html(stripped)
        text = re.sub(r"^\s*[-*]\s+", "", text)          # strip bullet marker
        text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)     # unbold
        text = re.sub(r"\*(.+?)\*", r"\1", text)          # unitalic
        text = text.strip()
        if text:
            blocks.append({"type": "paragraph", "text": text, "children": []})

    flush_table()
    return title, blocks


# ── File helpers ────────────────────────────────────────────────────────────────

def is_page_md(filename: str) -> bool:
    """True for Notion page MD files (32-char hex filename)."""
    name = os.path.splitext(filename)[0]
    return bool(re.match(r"^[0-9a-f]{32}$", name))


# ── Main ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Parse Notion markdown files to raw JSON.")
    parser.add_argument("--input-dir", default="data/notion_content/",
                        help="Directory with crawled .md files (default: data/notion_content/)")
    parser.add_argument("--output-dir", default="data/raw/",
                        help="Output directory for JSON files (default: data/raw/)")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    md_files = [f for f in os.listdir(args.input_dir) if f.endswith(".md") and is_page_md(f)]
    if not md_files:
        print(f"ERROR: No Notion page .md files found in {args.input_dir}", file=sys.stderr)
        sys.exit(1)

    success, skipped = 0, 0
    for filename in sorted(md_files):
        page_id = os.path.splitext(filename)[0]
        in_path = os.path.join(args.input_dir, filename)

        try:
            with open(in_path, "r", encoding="utf-8") as f:
                md_text = f.read()
        except OSError as e:
            print(f"  ERROR reading {in_path}: {e}", file=sys.stderr)
            skipped += 1
            continue

        title, blocks = md_to_blocks(md_text)

        if not blocks:
            print(f"  SKIP {filename} (no content)", file=sys.stderr)
            skipped += 1
            continue

        doc = {
            "page_id": page_id,
            "title": title or page_id,
            "url": "",
            "last_edited": "",
            "blocks": blocks,
        }

        out_path = os.path.join(args.output_dir, f"{page_id}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)

        print(f"  {filename} → {len(blocks)} blocks  [{title[:50]}]", file=sys.stderr)
        success += 1

    print(json.dumps({"parsed": success, "skipped": skipped, "output_dir": args.output_dir}))


if __name__ == "__main__":
    main()
