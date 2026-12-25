from pathlib import Path
import pymupdf

pdf_path = Path("regulatory_documents/raw/basel_framework_full.pdf")
doc = pymupdf.open(pdf_path)

print("Total pages:", len(doc))

# Inspect the likely end of NSFR chapter
for page_number in range(1328, 1343):
    page = doc.load_page(page_number - 1)
    text = page.get_text("text")

    print("\n" + "=" * 65)
    print(f"PDF PAGE {page_number}")
    print("=" * 65)
    print(text[:2200] if text.strip() else "[NO TEXT]")

doc.close()
print("\nInspection completed.")