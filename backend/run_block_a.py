from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import re

import pymupdf
from sqlalchemy import text

from app import create_app
from extensions import db


BASE = Path(__file__).resolve().parent
RAW = BASE / "regulatory_documents" / "raw"
OUT = BASE / "regulatory_documents" / "extracted"
OUT.mkdir(parents=True, exist_ok=True)

REPORT = OUT / "block_a_ingestion_report.json"

SOURCES = [
    {
        "name": "LCR",
        "file": "basel_framework_full.pdf",
        "version_id": "d8df8603-2dae-481a-b4c1-3a22aea38928",
        "pages": (816, 906),
        "pattern": re.compile(
            r"^\s*(\d{1,2}\.\d{1,3})\s*(?:[.)])?\s*(.*)$"
        ),
        "prefix": "LCR-",
        "source_url": "https://www.bis.org/committees/bcbs/basel-framework/standard/lcr",
    },
    {
        "name": "NSFR",
        "file": "basel_framework_full.pdf",
        "version_id": "aef9770a-2248-4946-aab0-f7b6cc0c8f19",
        "pages": (907, 935),
        "pattern": re.compile(
            r"^\s*(\d{1,2}\.\d{1,3})\s*(?:[.)])?\s*(.*)$"
        ),
        "prefix": "NSFR-",
        "source_url": "https://www.bis.org/committees/bcbs/basel-framework/standard/nsf",
    },
    {
        "name": "RBI_DIRECTIONS",
        "file": "rbi_irac_directions_2025.pdf",
        "version_id": "3274ac2e-702e-48b8-9ffa-da16e7cb2310",
        "pages": None,
        "pattern": re.compile(
            r"^\s*(\d{1,3})\.\s+([A-Z][^\n]{3,180})$"
        ),
        "prefix": "RBI-DIR-",
        "source_url": "https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13146",
    },
    {
        "name": "RBI_MASTER_CIRCULAR",
        "file": "rbi_irac_master_circular_2025_historical.pdf",
        "version_id": "c23cd8b8-ac53-4f38-b6ce-c4a5c82f472e",
        "pages": None,
        "pattern": re.compile(
            r"^\s*(\d{1,3})\.\s+([A-Z][^\n]{3,180})$"
        ),
        "prefix": "RBI-MC-",
        "source_url": "https://rbi.org.in/scripts/BS_ViewMasCirculardetails.aspx?id=12822",
    },
]


def sha256_file(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def sha256_text(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def extract_source(source):
    path = RAW / source["file"]

    if not path.exists():
        raise FileNotFoundError(path)

    pdf_hash = sha256_file(path)
    pdf = pymupdf.open(path)

    start, end = source["pages"] or (1, len(pdf))

    if end > len(pdf):
        raise ValueError(
            f"{source['name']}: requested page exceeds PDF length"
        )

    clauses = {}
    current = None
    page_count = 0
    empty_pages = []

    def save_current():
        nonlocal current

        if current is None:
            return

        body = "\n".join(current["lines"]).strip()

        if body:
            current["clause_text"] = body
            clauses[current["clause_reference"]] = current

        current = None

    try:
        for page_number in range(start, end + 1):
            page = pdf.load_page(page_number - 1)
            page_text = page.get_text("text").strip()
            page_count += 1

            if not page_text:
                empty_pages.append(page_number)
                continue

            for line in page_text.splitlines():
                clean = line.strip()
                match = source["pattern"].match(clean)

                if match:
                    reference_number = match.group(1)
                    remainder = match.group(2).strip()

                    # Avoid treating the same clause marker as a new
                    # clause when the reference is repeated.
                    reference = (
                        source["prefix"] + reference_number
                    )

                    if current and current["clause_reference"] == reference:
                        if remainder:
                            current["lines"].append(remainder)
                        current["page_end"] = page_number
                        continue

                    save_current()

                    current = {
                        "clause_reference": reference,
                        "section_title": None,
                        "page_start": page_number,
                        "page_end": page_number,
                        "lines": [remainder] if remainder else [],
                    }

                elif current:
                    current["lines"].append(clean)
                    current["page_end"] = page_number

        save_current()

    finally:
        pdf.close()

    # Filter out references with no substantive text.
    valid_clauses = []

    for clause in clauses.values():
        body = clause["clause_text"].strip()

        if len(body) < 30:
            continue

        valid_clauses.append({
            "clause_reference": clause["clause_reference"],
            "section_title": clause["section_title"],
            "page_start": clause["page_start"],
            "page_end": clause["page_end"],
            "clause_text": body,
            "text_sha256": sha256_text(body),
        })

    return {
        "source": source,
        "path": path,
        "sha256": pdf_hash,
        "page_count": page_count,
        "empty_pages": empty_pages,
        "clauses": valid_clauses,
    }


def insert_source(result):
    source = result["source"]
    version_id = source["version_id"]
    path = result["path"]

    inserted = 0
    unchanged = 0
    conflicts = 0

    # The earlier NSFR ingestion incorrectly included unrelated chapters
    # through page 1333. Rebuild this version from the verified NSF range.
    if source["name"] == "NSFR":
        db.session.execute(
            text("""
                DELETE FROM regulatory_clauses
                WHERE version_id = CAST(:version_id AS UUID)
            """),
            {"version_id": version_id},
        )

    for clause in result["clauses"]:
        existing = db.session.execute(
            text("""
                SELECT text_sha256
                FROM regulatory_clauses
                WHERE version_id = CAST(:version_id AS UUID)
                  AND clause_reference = :reference
            """),
            {
                "version_id": version_id,
                "reference": clause["clause_reference"],
            },
        ).scalar_one_or_none()

        if existing:
            if existing == clause["text_sha256"]:
                unchanged += 1
            else:
                conflicts += 1
            continue

        db.session.execute(
            text("""
                INSERT INTO regulatory_clauses (
                    version_id,
                    clause_reference,
                    section_title,
                    page_start,
                    page_end,
                    clause_text,
                    text_sha256
                )
                VALUES (
                    CAST(:version_id AS UUID),
                    :reference,
                    :section_title,
                    :page_start,
                    :page_end,
                    :clause_text,
                    :sha256
                )
                ON CONFLICT (version_id, clause_reference)
                DO NOTHING
            """),
            {
                "version_id": version_id,
                "reference": clause["clause_reference"],
                "section_title": clause["section_title"],
                "page_start": clause["page_start"],
                "page_end": clause["page_end"],
                "clause_text": clause["clause_text"],
                "sha256": clause["text_sha256"],
            },
        )

        inserted += 1

    storage_uri = str(
        path.relative_to(BASE)
    ).replace("\\", "/")

    db.session.execute(
        text("""
            UPDATE regulatory_document_versions
            SET file_sha256 = :sha256,
                file_size_bytes = :size,
                content_type = 'application/pdf',
                storage_uri = :storage_uri,
                extraction_status = 'COMPLETED',
                updated_at = NOW()
            WHERE version_id = CAST(:version_id AS UUID)
        """),
        {
            "sha256": result["sha256"],
            "size": path.stat().st_size,
            "storage_uri": storage_uri,
            "version_id": version_id,
        },
    )

    details = {
        "source_name": source["name"],
        "source_file": path.name,
        "source_sha256": result["sha256"],
        "pages_processed": result["page_count"],
        "empty_pages": result["empty_pages"],
        "clauses_detected": len(result["clauses"]),
        "inserted": inserted,
        "unchanged": unchanged,
        "hash_conflicts": conflicts,
    }

    # These logs validate the already-present local artifact. They do not
    # assert that a network download occurred during this execution.
    for stage, stage_details in (
        ("DOWNLOAD", {
            "local_file_present": path.is_file(),
            "network_download_performed": False,
            "source_url": source.get("source_url"),
        }),
        ("HASH_VALIDATION", {
            "sha256": result["sha256"],
            "file_size_bytes": path.stat().st_size,
            "sha256_computed_from_local_file": True,
        }),
    ):
        db.session.execute(
            text("""
                INSERT INTO regulatory_ingestion_logs (
                    version_id, ingestion_stage, ingestion_status,
                    source_url, details, completed_at
                ) VALUES (
                    CAST(:version_id AS UUID), :stage, 'SUCCESS',
                    :source_url, CAST(:details AS JSONB), NOW()
                )
            """),
            {
                "version_id": version_id,
                "stage": stage,
                "source_url": source.get("source_url"),
                "details": json.dumps(stage_details),
            },
        )

    db.session.execute(
        text("""
            INSERT INTO regulatory_ingestion_logs (
                version_id,
                ingestion_stage,
                ingestion_status,
                details,
                completed_at
            )
            VALUES (
                CAST(:version_id AS UUID),
                'EXTRACTION',
                'SUCCESS',
                CAST(:details AS JSONB),
                NOW()
            )
        """),
        {
            "version_id": version_id,
            "details": json.dumps(details),
        },
    )

    db.session.execute(
        text("""
            INSERT INTO regulatory_ingestion_logs (
                version_id,
                ingestion_stage,
                ingestion_status,
                details,
                completed_at
            )
            VALUES (
                CAST(:version_id AS UUID),
                'CLAUSE_VALIDATION',
                :status,
                CAST(:details AS JSONB),
                NOW()
            )
        """),
        {
            "version_id": version_id,
            "status": "FAILED" if conflicts else "SUCCESS",
            "details": json.dumps(details),
        },
    )

    return details


def main():
    results = []

    print("BLOCK A: Extracting all regulatory documents", flush=True)

    for source in SOURCES:
        print(
            f"\nProcessing {source['name']}...",
            flush=True
        )

        result = extract_source(source)

        print(
            "Pages:", result["page_count"],
            "| Candidate clauses:", len(result["clauses"]),
            "| Empty pages:", len(result["empty_pages"]),
            flush=True,
        )

        results.append(result)

    report_sources = []

    try:
        for result in results:
            details = insert_source(result)
            report_sources.append(details)

        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    report = {
        "block": "A",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_results": report_sources,
        "total_pages": sum(
            item["pages_processed"] for item in report_sources
        ),
        "total_detected": sum(
            item["clauses_detected"] for item in report_sources
        ),
        "total_inserted": sum(
            item["inserted"] for item in report_sources
        ),
        "total_unchanged": sum(
            item["unchanged"] for item in report_sources
        ),
        "total_hash_conflicts": sum(
            item["hash_conflicts"] for item in report_sources
        ),
        "verification_status_note": (
            "Official source verification remains PENDING. "
            "Extraction completion does not establish legal validity."
        ),
    }

    REPORT.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n" + "=" * 65)
    print("BLOCK A INGESTION SUMMARY")
    print("=" * 65)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("\nReport:", REPORT)
    print("Database transaction: COMMITTED")


if __name__ == "__main__":
    app = create_app()

    with app.app_context():
        main()
