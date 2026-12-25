
from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone

import pymupdf
from sqlalchemy import select

from app import create_app
from extensions import db
from models import RegulatoryDocumentVersion, RegulatoryDocument, RegulatoryIngestionLog


BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "regulatory_documents" / "raw"

EXPECTED_FILES = {
    "d8df8603-2dae-481a-b4c1-3a22aea38928":
        "basel_framework_full.pdf",
    "aef9770a-2248-4946-aab0-f7b6cc0c8f19":
        "basel_framework_full.pdf",
    "c23cd8b8-ac53-4f38-b6ce-c4a5c82f472e":
        "rbi_irac_master_circular_2025_historical.pdf",
    "3274ac2e-702e-48b8-9ffa-da16e7cb2310":
        "rbi_irac_directions_2025.pdf",
}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_pdf(path):
    document = pymupdf.open(path)
    try:
        metadata = document.metadata or {}
        return {
            "pages": len(document),
            "title": metadata.get("title"),
            "author": metadata.get("author"),
            "is_encrypted": document.is_encrypted,
            "has_text_first_page": bool(
                document[0].get_text("text").strip()
            ) if len(document) else False,
        }
    finally:
        document.close()


def main():
    app = create_app()

    with app.app_context():
        report = []
        now = datetime.now(timezone.utc)

        for version_id, filename in EXPECTED_FILES.items():
            version = db.session.get(
                RegulatoryDocumentVersion, version_id
            )

            if version is None:
                report.append({
                    "version_id": version_id,
                    "result": "FAILED",
                    "reason": "Version not found in database",
                })
                continue

            document = db.session.get(
                RegulatoryDocument, version.document_id
            )

            path = RAW_DIR / filename
            checks = {
                "file_exists": path.is_file(),
                "source_url_present": bool(version.source_url),
                "document_metadata_present": document is not None,
            }

            if not path.is_file():
                report.append({
                    "version_id": version_id,
                    "filename": filename,
                    "result": "FAILED",
                    "checks": checks,
                    "reason": "Local PDF file missing",
                })
                continue

            actual_hash = sha256_file(path)
            actual_size = path.stat().st_size
            pdf_info = inspect_pdf(path)

            checks.update({
                "sha256_matches_database": (
                    actual_hash.lower()
                    == (version.file_sha256 or "").lower()
                ),
                "file_size_matches_database": (
                    actual_size == version.file_size_bytes
                ),
                "pdf_is_readable": (
                    pdf_info["pages"] > 0
                    and not pdf_info["is_encrypted"]
                    and pdf_info["has_text_first_page"]
                ),
                "official_domain": (
                    version.source_url.startswith("https://rbi.org.in/")
                    or version.source_url.startswith("https://www.bis.org/")
                ),
            })

            passed = all(checks.values())

            report.append({
                "version_id": version_id,
                "document_title": (
                    document.document_title if document else None
                ),
                "filename": filename,
                "source_url": version.source_url,
                "actual_sha256": actual_hash,
                "actual_size_bytes": actual_size,
                "pdf": pdf_info,
                "checks": checks,
                "result": (
                    "TECHNICAL_CHECKS_PASSED"
                    if passed else "FAILED"
                ),
                "note": (
                    "Technical checks do not independently prove "
                    "official-source authenticity. Confirm the PDF "
                    "was obtained from the registered official source."
                ),
            })

        output_dir = BASE_DIR / "regulatory_documents" / "verification"
        output_dir.mkdir(parents=True, exist_ok=True)

        output_file = output_dir / "document_verification_report.json"
        output_file.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        print("=" * 65)
        print("REGULATORY DOCUMENT VERIFICATION")
        print("=" * 65)

        for item in report:
            print("\nDocument:", item.get("document_title", item["version_id"]))
            print("File:", item.get("filename"))
            print("Result:", item["result"])

            for check, value in item.get("checks", {}).items():
                print(f"  {check}: {value}")

        print("\nReport:", output_file)
        print("\nNo verification statuses were changed.")


if __name__ == "__main__":
    main()
