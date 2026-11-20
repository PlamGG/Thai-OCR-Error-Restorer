"""
Universal OCR Compatibility Layer & Document Adapter:
Enables drop-in integration with OCR engines:
- Plain Text OCR: Tesseract, EasyOCR
- Structured Document / Markdown OCR: AksonOCR-Lite, PaddleOCR
"""

import re
from typing import Callable, List, Optional

from stage1_normalizer import Stage1Normalizer
from stage1_5_confusion_normalizer import Stage1_5ConfusionNormalizer
from semantic_guard import SemanticGuard


class OCRDocumentAdapter:
    """
    Adapter providing seamless post-processing for both unstructured OCR text
    and structured Markdown / Document outputs (preserving tables, headers, and bullet points).
    """

    def __init__(
        self,
        restorer_fn: Optional[Callable[[str], str]] = None,
        stage1_normalizer: Optional[Stage1Normalizer] = None,
        stage1_5_normalizer: Optional[Stage1_5ConfusionNormalizer] = None,
        semantic_guard: Optional[SemanticGuard] = None,
    ):
        """
        :param restorer_fn: Callable taking a single text line and returning restored text.
                            If None, defaults to Stage1 + Stage 1.5 + Semantic Guard.
        """
        self.stage1 = stage1_normalizer or Stage1Normalizer()
        self.stage1_5 = stage1_5_normalizer or Stage1_5ConfusionNormalizer()
        self.guard = semantic_guard or SemanticGuard()
        self.restorer_fn = restorer_fn or self._default_restore

    def _default_restore(self, text: str) -> str:
        """Fallback fast restoration using Stage 1, Stage 1.5, and Semantic Guard."""
        norm = self.stage1.normalize_unicode(text)
        conf_res = self.stage1_5.normalize(norm)
        guard_res = self.guard.validate(text, conf_res.normalized_text)
        return guard_res.final_text

    def restore_line(self, line: str) -> str:
        """
        Restore a single line of OCR output while strictly preserving leading/trailing whitespace.
        """
        if not line or not line.strip():
            return line

        leading_space = line[: len(line) - len(line.lstrip())]
        trailing_space = line[len(line.rstrip()) :]
        core_text = line.strip()

        restored_core = self.restorer_fn(core_text)
        # Final pass through semantic guard to ensure zero corruption
        guard_res = self.guard.validate(core_text, restored_core)
        return f"{leading_space}{guard_res.final_text}{trailing_space}"

    def restore_markdown_table(self, table_md: str) -> str:
        """
        Restore cell contents within a Markdown table while preserving table pipes ('|'),
        alignment dashes (e.g. '| :--- | :---: |'), and column counts.
        """
        lines = table_md.strip().split("\n")
        restored_lines = []

        for line in lines:
            stripped = line.strip()
            # If not a table row or is a separator row (e.g. |---|---| or |:---:|)
            if not stripped.startswith("|") or re.match(r"^\|(?:\s*:?-+:?\s*\|)+$", stripped):
                restored_lines.append(line)
                continue

            # Split cells by pipe
            cells = stripped.split("|")
            # First and last are typically empty due to leading/trailing '|'
            restored_cells = []
            for idx, cell in enumerate(cells):
                if idx == 0 and cell == "":
                    restored_cells.append("")
                elif idx == len(cells) - 1 and cell == "":
                    restored_cells.append("")
                else:
                    cell_lead = cell[: len(cell) - len(cell.lstrip())]
                    cell_trail = cell[len(cell.rstrip()) :]
                    cell_text = cell.strip()
                    if cell_text:
                        restored_val = self.restore_line(cell_text)
                    else:
                        restored_val = cell_text
                    restored_cells.append(f"{cell_lead}{restored_val}{cell_trail}")

            restored_line = "|".join(restored_cells)
            restored_lines.append(restored_line)

        return "\n".join(restored_lines)

    def restore_markdown_document(self, doc_md: str) -> str:
        """
        Restore an entire Markdown document (from AksonOCR-Lite or PaddleOCR):
        - Preserves Markdown headers ('#', '##')
        - Preserves bullet points and blockquotes
        - Preserves code blocks (``` ... ```)
        - Preserves table structures
        """
        lines = doc_md.split("\n")
        output_lines: List[str] = []
        in_code_block = False
        table_buffer: List[str] = []

        def flush_table():
            nonlocal table_buffer
            if table_buffer:
                restored_tbl = self.restore_markdown_table("\n".join(table_buffer))
                output_lines.extend(restored_tbl.split("\n"))
                table_buffer = []

        for line in lines:
            stripped = line.strip()

            # Handle code blocks
            if stripped.startswith("```"):
                flush_table()
                in_code_block = not in_code_block
                output_lines.append(line)
                continue

            if in_code_block:
                output_lines.append(line)
                continue

            # Handle Markdown table lines
            if stripped.startswith("|") and stripped.endswith("|"):
                table_buffer.append(line)
                continue
            else:
                flush_table()

            # Handle Markdown headers
            header_match = re.match(r"^(#{1,6}\s+)(.*)$", line)
            if header_match:
                prefix, content = header_match.groups()
                output_lines.append(f"{prefix}{self.restore_line(content)}")
                continue

            # Handle bullet points (e.g. '* ', '- ', '1. ')
            list_match = re.match(r"^(\s*(?:[-*+]|\d+\.)\s+)(.*)$", line)
            if list_match:
                prefix, content = list_match.groups()
                output_lines.append(f"{prefix}{self.restore_line(content)}")
                continue

            # Standard paragraph line
            output_lines.append(self.restore_line(line))

        flush_table()
        return "\n".join(output_lines)
