import csv
import sys
from pathlib import Path
from uuid import UUID
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from extensions import db
from models import (
    Portfolio,
    Counterparty,
    CreditFacility,
    PortfolioFacility,
    DailyExposure,
    RepaymentLedger,
)


DATA_DIR = Path(__file__).resolve().parent.parent / "datasets"


def read_csv(filename):
    path = DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing dataset: {path}")

    with path.open("r", newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError(f"Dataset is empty: {filename}")

    return rows


def to_uuid(value):
    return UUID(str(value))


def to_date(value):
    return date.fromisoformat(value)


def to_decimal(value):
    return Decimal(str(value))


def to_bool(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def insert_if_missing(model, key_name, rows, transform):
    inserted = 0
    skipped = 0

    for row in rows:
        key = transform_key(row[key_name])

        existing = db.session.execute(
            select(model).where(getattr(model, key_name) == key)
        ).scalar_one_or_none()

        if existing is not None:
            skipped += 1
            continue

        db.session.add(transform(row))
        inserted += 1

    db.session.flush()
    print(f"{model.__tablename__}: {inserted} inserted, {skipped} skipped")


def transform_key(value):
    return to_uuid(value)


def ingest():
    datasets = {
        "portfolios": read_csv("portfolios.csv"),
        "counterparties": read_csv("counterparties.csv"),
        "credit_facilities": read_csv("credit_facilities.csv"),
        "portfolio_facilities": read_csv("portfolio_facilities.csv"),
        "daily_exposures": read_csv("daily_exposures.csv"),
        "repayment_ledger": read_csv("repayment_ledger.csv"),
    }

    app = create_app()

    with app.app_context():
        try:
            print("\nSTARTING SYNTHETIC DATA INGESTION")
            print("All records are synthetic demonstration data.\n")

            # 1. Portfolios
            insert_if_missing(
                Portfolio, "portfolio_id", datasets["portfolios"],
                lambda r: Portfolio(
                    portfolio_id=to_uuid(r["portfolio_id"]),
                    portfolio_name=r["portfolio_name"],
                    description=r["description"] or None,
                    is_active=to_bool(r["is_active"]),
                ),
            )

            # 2. Counterparties
            insert_if_missing(
                Counterparty, "counterparty_id", datasets["counterparties"],
                lambda r: Counterparty(
                    counterparty_id=to_uuid(r["counterparty_id"]),
                    legal_name=r["legal_name"],
                    sector=r["sector"],
                    country_code=r["country_code"],
                    risk_rating=r["risk_rating"] or None,
                    is_active=to_bool(r["is_active"]),
                ),
            )

            # 3. Credit facilities
            insert_if_missing(
                CreditFacility, "facility_id", datasets["credit_facilities"],
                lambda r: CreditFacility(
                    facility_id=to_uuid(r["facility_id"]),
                    counterparty_id=to_uuid(r["counterparty_id"]),
                    facility_reference=r["facility_reference"],
                    facility_type=r["facility_type"],
                    approved_limit=to_decimal(r["approved_limit"]),
                    currency=r["currency"],
                    start_date=to_date(r["start_date"]),
                    maturity_date=to_date(r["maturity_date"]),
                    status=r["status"],
                ),
            )

            # 4. Portfolio-facility mappings
            mapping_inserted = 0
            mapping_skipped = 0

            for row in datasets["portfolio_facilities"]:
                portfolio_id = to_uuid(row["portfolio_id"])
                facility_id = to_uuid(row["facility_id"])
                key = (portfolio_id, facility_id)

                existing = db.session.get(PortfolioFacility, key)

                if existing is not None:
                    mapping_skipped += 1
                    continue

                db.session.add(
                    PortfolioFacility(
                        portfolio_id=portfolio_id,
                        facility_id=facility_id,
                    )
                )
                mapping_inserted += 1

            db.session.flush()
            print(
                "portfolio_facilities: "
                f"{mapping_inserted} inserted, {mapping_skipped} skipped"
            )

            # 5. Daily exposures
            insert_if_missing(
                DailyExposure, "exposure_id", datasets["daily_exposures"],
                lambda r: DailyExposure(
                    exposure_id=to_uuid(r["exposure_id"]),
                    facility_id=to_uuid(r["facility_id"]),
                    as_of_date=to_date(r["as_of_date"]),
                    outstanding_amount=to_decimal(r["outstanding_amount"]),
                    currency=r["currency"],
                    overdue_amount=to_decimal(r["overdue_amount"]),
                ),
            )

            # 6. Repayment ledger
            insert_if_missing(
                RepaymentLedger, "repayment_id", datasets["repayment_ledger"],
                lambda r: RepaymentLedger(
                    repayment_id=to_uuid(r["repayment_id"]),
                    facility_id=to_uuid(r["facility_id"]),
                    payment_reference=r["payment_reference"],
                    payment_date=to_date(r["payment_date"]),
                    amount=to_decimal(r["amount"]),
                    currency=r["currency"],
                    payment_status=r["payment_status"],
                ),
            )

            db.session.commit()
            print("\nSUCCESS: DATABASE TRANSACTION COMMITTED.")

        except Exception:
            db.session.rollback()
            print("\nFAILED: ALL CHANGES IN THIS TRANSACTION WERE ROLLED BACK.")
            raise


if __name__ == "__main__":
    try:
        ingest()
    except (SQLAlchemyError, ValueError, KeyError, FileNotFoundError) as error:
        print(f"\nINGESTION ERROR: {error}")
        sys.exit(1)
