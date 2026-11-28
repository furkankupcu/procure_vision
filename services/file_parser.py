"""ProcureVision — Dosya Ayrıştırma Servisi

PDF, Excel ve Word dosyalarını okuyarak yapılandırılmış metin çıkarır.
"""

from pathlib import Path

import pdfplumber
import openpyxl
from docx import Document


def parse_file(file_path: str | Path) -> dict:
    """Dosyayı formatına göre ayrıştır ve yapılandırılmış metin döndür."""
    path = Path(file_path)
    ext = path.suffix.lower()

    parsers = {
        ".pdf": _parse_pdf,
        ".xlsx": _parse_excel,
        ".docx": _parse_word,
    }

    parser = parsers.get(ext)
    if not parser:
        if ext in (".xls", ".doc"):
            raise ValueError(
                f"Eski {ext} formatı desteklenmiyor. Lütfen dosyayı "
                f"{'.xlsx' if ext == '.xls' else '.docx'} olarak kaydedip tekrar yükleyin."
            )
        raise ValueError(f"Desteklenmeyen dosya formatı: {ext}")

    content = parser(path)
    return {
        "filename": path.name,
        "format": ext,
        "content": content,
        "char_count": len(content),
    }


def _parse_pdf(path: Path) -> str:
    """PDF dosyasını ayrıştır — metin + tablolar."""
    parts = []

    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            # Sayfa metni
            text = page.extract_text()
            if text:
                parts.append(f"--- Sayfa {i} ---\n{text}")

            # Tablolar
            tables = page.extract_tables()
            for j, table in enumerate(tables, 1):
                if table:
                    table_text = _format_table(table)
                    parts.append(f"[Tablo {j} - Sayfa {i}]\n{table_text}")

    return "\n\n".join(parts) if parts else "[Boş PDF dosyası]"


def _parse_excel(path: Path) -> str:
    """Excel dosyasını ayrıştır — tüm sheet'ler."""
    parts = []

    wb = openpyxl.load_workbook(path, data_only=True)
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []
        for row in ws.iter_rows(values_only=True):
            # None değerleri boş string yap
            cells = [str(cell) if cell is not None else "" for cell in row]
            # Tamamen boş satırları atla
            if any(c.strip() for c in cells):
                rows.append(cells)

        if rows:
            table_text = _format_table(rows)
            parts.append(f"--- Sheet: {sheet_name} ---\n{table_text}")

    wb.close()
    return "\n\n".join(parts) if parts else "[Boş Excel dosyası]"


def _parse_word(path: Path) -> str:
    """Word dosyasını ayrıştır — paragraflar + tablolar."""
    parts = []

    doc = Document(path)

    # Paragraflar
    paragraphs = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            # Başlık stillerini işaretle
            if para.style and para.style.name.startswith("Heading"):
                level = para.style.name.replace("Heading ", "").replace("Heading", "1")
                try:
                    level_num = int(level)
                except ValueError:
                    level_num = 1
                text = f"{'#' * level_num} {text}"
            paragraphs.append(text)

    if paragraphs:
        parts.append("\n".join(paragraphs))

    # Tablolar
    for i, table in enumerate(doc.tables, 1):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(c for c in cells):
                rows.append(cells)
        if rows:
            table_text = _format_table(rows)
            parts.append(f"[Tablo {i}]\n{table_text}")

    return "\n\n".join(parts) if parts else "[Boş Word dosyası]"


def _format_table(rows: list[list]) -> str:
    """Tablo verilerini okunabilir metin formatına dönüştür."""
    if not rows:
        return ""

    lines = []
    for row in rows:
        cells = [str(cell).strip() if cell is not None else "" for cell in row]
        lines.append(" | ".join(cells))

    return "\n".join(lines)


def parse_file_from_bytes(filename: str, content_bytes: bytes) -> dict:
    """Byte verisinden dosya ayrıştır (yüklenen dosyalar için)."""
    ext = Path(filename).suffix.lower()

    # Geçici dosyaya yaz ve ayrıştır
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content_bytes)
        tmp_path = tmp.name

    try:
        result = parse_file(tmp_path)
        result["filename"] = filename
        return result
    finally:
        Path(tmp_path).unlink(missing_ok=True)
