
from pathlib import Path
import hashlib
import json
import re
from datetime import datetime, timezone

import pymupdf


BASE_DIR = Path(__file__).resolve().parent
PDF_PATH = BASE_DIR / "regulatory_documents" / "raw" / "basel_framework_full.pdf"

OUTPUT_DIR = BASE_DIR / "regulatory_documents" / "extracted"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "basel_lcr_nsfr_pages.jsonl"
MANIFEST_FILE = OUTPUT_DIR / "basel_extraction_manifest.json"

# Verified PDF page ranges. Both ranges are inclusive.
SECTIONS = {
    "LCR": (816, 906),
    "NSFR": (907, 935),
}

# Basel clause references. Keep the original reference in each record.
CLAUSE_PATTERN = re.compile(
    r"\b(?:LCR|NSF)\d{2}(?:\.\d{1,2})?(?:\(\d+\))?\b",
    re.IGNORECASE,
)


def sha256_file(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def extract_sections():
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"PDF not found: {PDF_PATH}")

    print("PDF:", PDF_PATH.name, flush=True)
    print("Opening PDF...", flush=True)

    pdf_hash = sha256_file(PDF_PATH)
    document = pymupdf.open(PDF_PATH)

    records = []
    empty_pages = []
    errors = []

    try:
        total_expected = sum(
            end - start + 1
            for start, end in SECTIONS.values()
        )

        processed = 0

        for standard, (start_page, end_page) in SECTIONS.items():
            print(
                f"\nExtracting {standard}: pages "
                f"{start_page}-{end_page}",
                flush=True,
            )

            for page_number in range(start_page, end_page + 1):
                try:
                    page = document.load_page(page_number - 1)
                    page_text = page.get_text("text")

                    normalized_text = page_text.strip()

                    if not normalized_text:
                        empty_pages.append(page_number)
                        continue

                    clause_ids = sorted(
                        {
                            match.upper()
                            for match in CLAUSE_PATTERN.findall(
                                normalized_text
                            )
                        }
                    )

                    records.append({
                        "standard": standard,
                        "pdf_page_number": page_number,
                        "source_file": PDF_PATH.name,
                        "source_sha256": pdf_hash,
                        "extraction_method": "pymupdf",
                        "extracted_at": datetime.now(
                            timezone.utc
                        ).isoformat(),
                        "clause_references": clause_ids,
                        "text": normalized_text,
                    })

                except Exception as error:
                    errors.append({
                        "standard": standard,
                        "pdf_page_number": page_number,
                        "error": type(error).__name__,
                        "message": str(error),
                    })

                processed += 1

                if processed % 25 == 0:
                    print(
                        f"Progress: {processed}/{total_expected}",
                        flush=True,
                    )

    finally:
        document.close()

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )

    manifest = {
        "source_file": PDF_PATH.name,
        "source_sha256": pdf_hash,
        "total_pdf_pages": 1430,
        "sections": {
            name: {
                "start_pdf_page": bounds[0],
                "end_pdf_page": bounds[1],
                "expected_pages": bounds[1] - bounds[0] + 1,
            }
            for name, bounds in SECTIONS.items()
        },
        "expected_total_pages": total_expected,
        "extracted_records": len(records),
        "empty_pages": empty_pages,
        "extraction_errors": errors,
        "output_file": str(OUTPUT_FILE.relative_to(BASE_DIR)),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    MANIFEST_FILE.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n" + "=" * 65)
    print("BASEL EXTRACTION SUMMARY")
    print("=" * 65)
    print("Expected pages:", total_expected)
    print("Extracted pages:", len(records))
    print("Empty pages:", len(empty_pages))
    print("Errors:", len(errors))
    print("LCR records:", sum(r["standard"] == "LCR" for r in records))
    print("NSFR records:", sum(r["standard"] == "NSFR" for r in records))
    print("Output:", OUTPUT_FILE)
    print("Manifest:", MANIFEST_FILE)
    print("PDF SHA256:", pdf_hash)

    if errors:
        print("\nExtraction errors:")
        for item in errors:
            print(item)

    print("\nExtraction finished.", flush=True)


if __name__ == "__main__":
    extract_sections()
