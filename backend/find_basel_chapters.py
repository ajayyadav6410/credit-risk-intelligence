from pathlib import Path
import fitz

pdf_path = Path("regulatory_documents/raw/basel_framework_full.pdf")

print("Opening PDF...", flush=True)

doc = fitz.open(pdf_path)

targets = [
    "Liquidity Coverage Ratio",
    "Net Stable Funding Ratio",
    "LCR10",
    "LCR20",
    "LCR30",
    "LCR40",
    "NSF10",
    "NSF20",
    "NSF30",
    "NSF99",
]

print("PDF:", pdf_path.name)
print("Total pages:", len(doc))
print("Starting targeted search...", flush=True)

for page_index in range(len(doc)):
    page = doc.load_page(page_index)
    page_text = page.get_text("text")

    for target in targets:
        if target.lower() in page_text.lower():
            print(
                f"FOUND: {target} | PDF page: {page_index + 1}",
                flush=True
            )

    if (page_index + 1) % 25 == 0:
        print(
            f"Scanned {page_index + 1}/{len(doc)} pages",
            flush=True
        )

print("Search completed.", flush=True)
doc.close()