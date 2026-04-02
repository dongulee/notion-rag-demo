"""
voc_generate_pdf.py - Generate a customer-facing VoC guide PDF.

Usage:
    python voc_generate_pdf.py \
        --title "제목" \
        --summary "증상 요약" \
        --steps "Step1|Step2|Step3" \
        [--output-dir output/]
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path


def find_project_root(start: Path) -> Path:
    """Walk up from start until pyproject.toml is found."""
    current = start.resolve()
    while current != current.parent:
        if (current / "pyproject.toml").exists():
            return current
        current = current.parent
    raise FileNotFoundError("pyproject.toml not found — cannot determine project root.")


def load_last_search(saige_dir: Path) -> list[dict]:
    """Load .saige/last_search.json; exits with error JSON if missing."""
    last_search_path = saige_dir / "last_search.json"
    if not last_search_path.exists():
        error = {
            "error": "no_prior_search",
            "message": "/voc-search를 먼저 실행해 주세요.",
        }
        sys.stderr.write(json.dumps(error, ensure_ascii=False) + "\n")
        sys.exit(1)
    with open(last_search_path, encoding="utf-8") as f:
        return json.load(f)


def build_pdf(title: str, summary: str, steps: list[str], references: list[dict],
              font_path: str | None, output_path: str) -> int:
    """Build the PDF and return the page count."""
    from fpdf import FPDF

    class VoCGuidePDF(FPDF):
        _use_nanum: bool = False

        def set_use_nanum(self, value: bool) -> None:
            self._use_nanum = value

        def _font(self, size: int, style: str = "") -> None:
            if self._use_nanum:
                self.set_font("NanumGothic", style=style, size=size)
            else:
                self.set_font("Helvetica", style=style, size=size)

        def header(self) -> None:
            self._font(16, "B")
            self.cell(0, 10, "고객 안내 가이드", align="C", new_x="LMARGIN", new_y="NEXT")
            self._font(10)
            today = datetime.now().strftime("%Y-%m-%d")
            self.cell(0, 8, today, align="C", new_x="LMARGIN", new_y="NEXT")
            self.ln(4)

        def footer(self) -> None:
            self.set_y(-15)
            self._font(9)
            self.cell(0, 10, "문의: support@company.com", align="C")

    pdf = VoCGuidePDF()

    use_nanum = False
    if font_path and os.path.exists(font_path):
        pdf.add_font("NanumGothic", fname=font_path)
        use_nanum = True
    else:
        if font_path:
            sys.stderr.write(
                f"Warning: NanumGothic.ttf not found at {font_path}. "
                "Falling back to Helvetica (Korean will not render correctly).\n"
            )
        else:
            sys.stderr.write(
                "Warning: font_path not provided. "
                "Falling back to Helvetica (Korean will not render correctly).\n"
            )

    pdf.set_use_nanum(use_nanum)
    pdf.add_page()

    def section_title(text: str) -> None:
        if use_nanum:
            pdf.set_font("NanumGothic", style="B", size=13)
        else:
            pdf.set_font("Helvetica", style="B", size=13)
        pdf.set_fill_color(230, 230, 230)
        pdf.cell(0, 9, text, fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    def body_text(text: str, size: int = 11) -> None:
        if use_nanum:
            pdf.set_font("NanumGothic", size=size)
        else:
            pdf.set_font("Helvetica", size=size)
        pdf.multi_cell(0, 7, text)
        pdf.ln(1)

    # Title
    if use_nanum:
        pdf.set_font("NanumGothic", style="B", size=18)
    else:
        pdf.set_font("Helvetica", style="B", size=18)
    pdf.cell(0, 12, title, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # Section 1: 증상 요약
    section_title("1. 증상 요약")
    body_text(summary)
    pdf.ln(4)

    # Section 2: 조치 방법
    section_title("2. 조치 방법")
    for i, step in enumerate(steps, start=1):
        body_text(f"{i}. {step.strip()}")
    pdf.ln(4)

    # Section 3: 참고 이력
    section_title("3. 참고 이력")
    if not references:
        body_text("관련 이력 없음.")
    else:
        for ref in references:
            ref_title = ref.get("title", "(제목 없음)")
            ref_content = ref.get("content", ref.get("summary", ref.get("body", "")))
            # Truncate long content to a brief excerpt
            if ref_content and len(ref_content) > 200:
                ref_content = ref_content[:200].rstrip() + "..."

            if use_nanum:
                pdf.set_font("NanumGothic", style="B", size=11)
            else:
                pdf.set_font("Helvetica", style="B", size=11)
            pdf.multi_cell(0, 7, f"- {ref_title}")

            if ref_content:
                body_text(ref_content, size=10)
            else:
                pdf.ln(2)

    pdf.output(output_path)
    return pdf.page  # type: ignore[return-value]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a customer VoC guide PDF.")
    parser.add_argument("--title", required=True, help="PDF 제목")
    parser.add_argument("--summary", required=True, help="증상 요약 (비기술적 언어)")
    parser.add_argument(
        "--steps",
        required=True,
        help="조치 단계들, | 구분자 (e.g. 'Step1|Step2|Step3')",
    )
    parser.add_argument("--output-dir", default="output/", help="출력 디렉터리")
    args = parser.parse_args()

    steps = [s for s in args.steps.split("|") if s.strip()]

    # Resolve project root from this script's location
    script_path = Path(__file__).resolve()
    project_root = find_project_root(script_path.parent)

    # Load prior search results
    saige_dir = project_root / ".saige"
    references = load_last_search(saige_dir)

    # Font path
    font_path = str(project_root / "assets" / "fonts" / "NanumGothic.ttf")

    # Output directory and file
    output_dir = args.output_dir
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(output_dir, f"guide_{timestamp}.pdf")

    pages = build_pdf(
        title=args.title,
        summary=args.summary,
        steps=steps,
        references=references,
        font_path=font_path,
        output_path=output_path,
    )

    result = {"pdf_path": output_path, "pages": pages}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
