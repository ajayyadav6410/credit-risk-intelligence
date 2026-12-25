import sys

from app import create_app
from regulatory.source_catalog import REGULATORY_SOURCES
from regulatory.source_registry import register_regulatory_source


def main():
    app = create_app()

    print("=" * 60)
    print("REGULATORY SOURCE REGISTRATION")
    print("=" * 60)
    print(f"Sources to register: {len(REGULATORY_SOURCES)}")

    successful = 0

    with app.app_context():
        for index, source in enumerate(REGULATORY_SOURCES, start=1):
            title = source.get("document_title", "Unknown document")

            print(f"\n[{index}/{len(REGULATORY_SOURCES)}] {title}")

            try:
                result = register_regulatory_source(source)
                print("Registration result:", repr(result))
                successful += 1

            except Exception as exc:
                print(f"FAILED: {type(exc).__name__}: {exc}")
                print("Stopping registration. Check the error before retrying.")
                raise

    print("\n" + "=" * 60)
    print(f"SUCCESSFUL REGISTRATIONS: {successful}/{len(REGULATORY_SOURCES)}")
    print("=" * 60)


if __name__ == "__main__":
    main()