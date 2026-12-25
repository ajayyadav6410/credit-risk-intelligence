from app import create_app
from extensions import db
from sqlalchemy import inspect

app = create_app()

TABLES = [
    "regulatory_documents",
    "regulatory_document_versions",
    "regulatory_clauses",
    "regulatory_ingestion_logs",
]

with app.app_context():
    inspector = inspect(db.engine)

    for table in TABLES:
        print("\n" + "=" * 70)
        print("TABLE:", table)
        print("=" * 70)

        if not inspector.has_table(table):
            print("TABLE NOT FOUND")
            continue

        print("\nCOLUMNS:")
        for col in inspector.get_columns(table):
            print({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col["nullable"],
                "default": str(col.get("default")),
            })

        print("\nPRIMARY KEY:")
        print(inspector.get_pk_constraint(table))

        print("\nFOREIGN KEYS:")
        for fk in inspector.get_foreign_keys(table):
            print(fk)

        print("\nUNIQUE CONSTRAINTS:")
        for item in inspector.get_unique_constraints(table):
            print(item)

        print("\nCHECK CONSTRAINTS:")
        for item in inspector.get_check_constraints(table):
            print(item)

        print("\nINDEXES:")
        for item in inspector.get_indexes(table):
            print(item)
