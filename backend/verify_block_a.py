from app import create_app
from extensions import db
from sqlalchemy import text

app = create_app()

with app.app_context():
    print("\n1. CLAUSE COUNTS BY SOURCE")

    rows = db.session.execute(text("""
        SELECT
            d.document_title,
            v.version_label,
            COUNT(c.clause_id) AS clause_count,
            MIN(c.page_start) AS first_page,
            MAX(c.page_end) AS last_page
        FROM regulatory_document_versions v
        JOIN regulatory_documents d
          ON d.document_id = v.document_id
        LEFT JOIN regulatory_clauses c
          ON c.version_id = v.version_id
        GROUP BY d.document_title, v.version_label
        ORDER BY d.document_title
    """))

    for row in rows:
        print(row)

    print("\n2. EXTRACTION STATUS")

    rows = db.session.execute(text("""
        SELECT
            d.document_title,
            v.extraction_status,
            v.verification_status,
            v.file_sha256,
            v.file_size_bytes,
            v.storage_uri
        FROM regulatory_document_versions v
        JOIN regulatory_documents d
          ON d.document_id = v.document_id
        ORDER BY d.document_title
    """))

    for row in rows:
        print(row)

    print("\n3. INGESTION LOGS")

    rows = db.session.execute(text("""
        SELECT
            ingestion_stage,
            ingestion_status,
            COUNT(*)
        FROM regulatory_ingestion_logs
        GROUP BY ingestion_stage, ingestion_status
        ORDER BY ingestion_stage, ingestion_status
    """))

    for row in rows:
        print(row)

    print("\n4. DUPLICATE CLAUSE CHECK")

    rows = db.session.execute(text("""
        SELECT version_id, clause_reference, COUNT(*)
        FROM regulatory_clauses
        GROUP BY version_id, clause_reference
        HAVING COUNT(*) > 1
    """))

    duplicates = list(rows)
    print("Duplicate records:", len(duplicates))
    for row in duplicates:
        print(row)

    print("\n5. EMPTY CLAUSE CHECK")

    empty_count = db.session.execute(text("""
        SELECT COUNT(*)
        FROM regulatory_clauses
        WHERE TRIM(clause_text) = ''
           OR LENGTH(text_sha256) <> 64
    """)).scalar_one()

    print("Invalid clause records:", empty_count)
