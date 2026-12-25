
from pathlib import Path
from pypdf import PdfReader

folder = Path("regulatory_documents/raw")

files = [
    "basel_lcr_standard.pdf",
    "basel_nsfr_standard.pdf",
]

for filename in files:
    path = folder / filename

    print("\n" + "=" * 60)
    print("FILE:", filename)

    if not path.exists():
        print("ERROR: File not found")
        continue

    try:
        reader = PdfReader(str(path))

        print("PAGES:", len(reader.pages))

        metadata = reader.metadata
        print("TITLE:", metadata.title if metadata else None)

        first_page = reader.pages[0].extract_text() or ""

        print("\nFIRST PAGE TEXT:")
        print(first_page[:2000])

    except Exception as error:
        print("PDF ERROR:", type(error).__name__, str(error))
