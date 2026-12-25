from pathlib import Path
import importlib.util
import importlib.metadata
import pymupdf

from app import create_app
from extensions import db
from sqlalchemy import inspect, text

BASE = Path(__file__).parent

app = create_app()

print("=" * 70)
print("DAY 4 CONSOLIDATED ENVIRONMENT AUDIT")
print("=" * 70)

print("\n1. REGULATORY PDF FILES")
raw_dir = BASE / "regulatory_documents" / "raw"

for path in sorted(raw_dir.glob("*.pdf")):
    try:
        doc = pymupdf.open(path)
        print({
            "file": path.name,
            "pages": len(doc),
            "size_bytes": path.stat().st_size,
            "text_page_1": bool(doc[0].get_text("text").strip()),
        })
        doc.close()
    except Exception as exc:
        print({"file": path.name, "error": str(exc)})

print("\n2. PYTHON PACKAGES")
for package in [
    "Flask",
    "SQLAlchemy",
    "psycopg",
    "pypdf",
    "PyMuPDF",
    "sentence-transformers",
    "transformers",
    "torch",
    "pgvector",
    "pytest",
]:
    try:
        print(package, importlib.metadata.version(package))
    except importlib.metadata.PackageNotFoundError:
        print(package, "NOT INSTALLED")

print("\n3. MODEL DEFINITIONS")
with app.app_context():
    for model_name in [
        "RegulatoryDocument",
        "RegulatoryDocumentVersion",
        "RegulatoryClause",
        "RegulatoryIngestionLog",
    ]:
        model = db.Model.registry._class_registry.get(model_name)
        print("\nMODEL:", model_name)

        if model is None:
            print("Not found in model registry")
            continue

        print("TABLE:", model.__tablename__)

        for column in model.__table__.columns:
            print(
                column.name,
                str(column.type),
                "nullable=", column.nullable
            )

        for constraint in model.__table__.constraints:
            print("CONSTRAINT:", constraint)

print("\n4. POSTGRESQL EXTENSIONS")
with app.app_context():
    result = db.session.execute(text("""
        SELECT extname, extversion
        FROM pg_extension
        ORDER BY extname
    """))

    for row in result:
        print(row)

print("\n5. REGULATORY VERSION STATUS")
with app.app_context():
    result = db.session.execute(text("""
        SELECT
            d.document_title,
            v.version_label,
            v.verification_status,
            v.extraction_status,
            v.file_sha256,
            v.storage_uri
        FROM regulatory_document_versions v
        JOIN regulatory_documents d
          ON d.document_id = v.document_id
        ORDER BY d.document_title
    """))

    for row in result:
        print(row)

print("\n6. AUDIT COMPLETE")
