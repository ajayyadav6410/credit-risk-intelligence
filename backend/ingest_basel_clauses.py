from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import re

from sqlalchemy import text

from app import create_app
from extensions import db


BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = (
    BASE_DIR
    / "regulatory_documents"
    / "extracted"
    / "basel_lcr_nsfr_pages.jsonl"
)

REPORT_FILE = (
    BASE_DIR
    / "regulatory_documents"
    / "extracted"
    / "basel_clause_ingestion_report.json"
)

VERSIONS = {
    "LCR": "d8df8603-2dae-481a-b4c1-3a22aea38928",
    "NSFR": "aef9770a-2248-4946-aab0-f7b6cc0c8f19",
}

# Recognize explicit Basel clause references at the beginning of a line.
# Examples: LCR10.1, NSF10.2, LCR30, NSF20.3
MARKER = re.compile(
    r"^\s*((?:LCR|NSF)\d{2}(?:\.\d{1,2})?(?:\(\d+\))?)\s*(.*)$",
    re.IGNORECASE,
)

def sha256_text(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def load_pages():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    pages = []

    with INPUT_FILE.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            record = json.loads(line)

            standard = record.get("standard")
            page_number = record.get("pdf_page_number")
            page_text = record.get("text", "")

            if standard not in VERSIONS:
                raise ValueError(
                    f"Unexpected standard at JSONL line {line_number}"
                )

            if not isinstance(page_number, int) or page_number <= 0:
                raise ValueError(
                    f"Invalid PDF page number at line {line_number}"
                )

            if not isinstance(page_text, str) or not page_text.strip():
                raise ValueError(
                    f"Empty page text at line {line_number}"
                )

            pages.append(record)

    return sorted(
        pages,
        key=lambda item: item["pdf_page_number"]
    )


def build_clauses(pages):
    clauses = {}
    current_key = None
    current_lines = []
    current_start_page = None
    current_end_page = None
    skipped_pages = []

    def save_current():
        nonlocal current_key, current_lines
        nonlocal current_start_page, current_end_page

        if current_key and current_lines:
            clause_text = "\n".join(current_lines).strip()

            if clause_text:
                standard, reference = current_key

                if current_key not in clauses:
                    clauses[current_key] = {
                        "standard": standard,
                        "clause_reference": reference,
                        "section_title": None,
                        "page_start": current_start_page,
                        "page_end": current_end_page,
                        "clause_text": clause_text,
                    }
                else:
                    existing = clauses[current_key]
                    existing["clause_text"] += "\n" + clause_text
                    existing["page_end"] = max(
                        existing["page_end"],
                        current_end_page
                    )

        current_key = None
        current_lines = []
        current_start_page = None
        current_end_page = None

    for page in pages:
        standard = page["standard"]
        page_number = page["pdf_page_number"]
        lines = page["text"].splitlines()
        found_marker = False

        for line in lines:
            match = MARKER.match(line)

            if match:
                found_marker = True
                save_current()

                reference = match.group(1).upper()
                remainder = match.group(2).strip()

                current_key = (standard, reference)
                current_lines = [remainder] if remainder else []
                current_start_page = page_number
                current_end_page = page_number

            elif current_key:
                current_lines.append(line)
                current_end_page = page_number

        if not found_marker and current_key:
            # Continuation page: attach only when a clause is already open.
            current_lines.extend(lines)
            current_end_page = page_number

        elif not found_marker and not current_key:
            skipped_pages.append({
                "standard": standard,
                "pdf_page_number": page_number,
                "reason": "No identifiable clause boundary",
            })

    save_current()

    return list(clauses.values()), skipped_pages


def insert_clauses(clauses):
    inserted = 0
    existing = 0

    insert_sql = text("""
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
            :clause_reference,
            :section_title,
            :page_start,
            :page_end,
            :clause_text,
            :text_sha256
        )
        ON CONFLICT (version_id, clause_reference)
        DO NOTHING
        RETURNING clause_id
    """)

    for clause in clauses:
        version_id = VERSIONS[clause["standard"]]
        clause_text = clause["clause_text"].strip()

        if not clause_text:
            continue

        result = db.session.execute(
            insert_sql,
            {
                "version_id": version_id,
                "clause_reference": clause["clause_reference"],
                "section_title": clause["section_title"],
                "page_start": clause["page_start"],
                "page_end": clause["page_end"],
                "clause_text": clause_text,
                "text_sha256": sha256_text(clause_text),
            }
        )

        if result.scalar_one_or_none():
            inserted += 1
        else:
            existing += 1

    return inserted, existing


def write_ingestion_log(version_id, status, details, error=None):
    db.session.execute(
        text("""
            INSERT INTO regulatory_ingestion_logs (
                version_id,
                ingestion_stage,
                ingestion_status,
                details,
                error_message,
                completed_at
            )
            VALUES (
                CAST(:version_id AS UUID),
                'CLAUSE_VALIDATION',
                :status,
                CAST(:details AS JSONB),
                :error,
                NOW()
            )
        """),
        {
            "version_id": version_id,
            "status": status,
            "details": json.dumps(details),
            "error": error,
        }
    )


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    print("Loading extracted Basel pages...", flush=True)
    pages = load_pages()

    if len(pages) != 518:
        raise ValueError(
            f"Expected 518 extracted pages; found {len(pages)}"
        )

    print("Building clause records...", flush=True)
    clauses, skipped_pages = build_clauses(pages)

    counts = {
        "LCR": sum(c["standard"] == "LCR" for c in clauses),
        "NSFR": sum(c["standard"] == "NSFR" for c in clauses),
    }

    if not clauses:
        raise RuntimeError(
            "No reliable clause boundaries found. Nothing was inserted."
        )

    print("Identified clauses:", len(clauses))
    print("LCR:", counts["LCR"])
    print("NSFR:", counts["NSFR"])
    print("Pages without identifiable boundaries:", len(skipped_pages))

    inserted = 0
    existing = 0
    log_details = {}

    try:
        inserted, existing = insert_clauses(clauses)

        for standard, version_id in VERSIONS.items():
            standard_clauses = [
                clause for clause in clauses
                if clause["standard"] == standard
            ]

            log_details[standard] = {
                "identified_clauses": len(standard_clauses),
                "inserted_in_this_run": sum(
                    1 for clause in standard_clauses
                    if clause["standard"] == standard
                ),
            }

            write_ingestion_log(
                version_id,
                "SUCCESS",
                {
                    "standard": standard,
                    "identified_clauses": len(standard_clauses),
                    "total_inserted_in_transaction": inserted,
                    "existing_or_duplicate": existing,
                    "input_pages": 91 if standard == "LCR" else 427,
                }
            )

        # Mark extraction completed only after successful database writes.
        db.session.execute(
            text("""
                UPDATE regulatory_document_versions
                SET extraction_status = 'COMPLETED',
                    updated_at = NOW()
                WHERE version_id = CAST(:version_id AS UUID)
            """),
            {"version_id": VERSIONS["LCR"]}
        )

        db.session.execute(
            text("""
                UPDATE regulatory_document_versions
                SET extraction_status = 'COMPLETED',
                    updated_at = NOW()
                WHERE version_id = CAST(:version_id AS UUID)
            """),
            {"version_id": VERSIONS["NSFR"]}
        )

        db.session.commit()

    except Exception as exc:
        db.session.rollback()

        for version_id in VERSIONS.values():
            try:
                write_ingestion_log(
                    version_id,
                    "FAILED",
                    {"stage": "CLAUSE_VALIDATION"},
                    str(exc)[:4000]
                )
                db.session.commit()
            except Exception:
                db.session.rollback()

        raise

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_file": str(INPUT_FILE),
        "input_pages": len(pages),
        "identified_clauses": len(clauses),
        "inserted_in_this_run": inserted,
        "existing_or_duplicate": existing,
        "skipped_pages": skipped_pages,
        "standard_counts": counts,
        "versions": VERSIONS,
    }

    REPORT_FILE.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\n" + "=" * 65)
    print("BASEL CLAUSE INGESTION SUMMARY")
    print("=" * 65)
    print("Input pages:", len(pages))
    print("Identified clauses:", len(clauses))
    print("Inserted:", inserted)
    print("Existing / duplicate:", existing)
    print("Skipped pages:", len(skipped_pages))
    print("Report:", REPORT_FILE)
    print("Database transaction: COMMITTED")


if __name__ == "__main__":
    app = create_app()

    with app.app_context():
        main()
