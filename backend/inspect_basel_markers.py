import json
import re
from collections import Counter, defaultdict
from pathlib import Path

input_file = (
    Path(__file__).parent
    / "regulatory_documents"
    / "extracted"
    / "basel_lcr_nsfr_pages.jsonl"
)

pattern = re.compile(
    r"^\s*((?:LCR|NSF)\d{2}(?:\.\d{1,2})?(?:\(\d+\))?)\s*(.*)$",
    re.IGNORECASE
)

page_counts = Counter()
marker_counts = Counter()
marker_samples = defaultdict(list)
unmatched_pages = []

with input_file.open("r", encoding="utf-8") as file:
    for line in file:
        if not line.strip():
            continue

        record = json.loads(line)
        standard = record["standard"]
        page_number = record["pdf_page_number"]

        page_counts[standard] += 1
        found = []

        for text_line in record["text"].splitlines():
            match = pattern.match(text_line)

            if match:
                reference = match.group(1).upper()
                found.append(reference)

                if len(marker_samples[standard]) < 15:
                    marker_samples[standard].append({
                        "page": page_number,
                        "reference": reference,
                        "line": text_line.strip()[:180]
                    })

        marker_counts[standard] += len(found)

        if not found:
            unmatched_pages.append({
                "standard": standard,
                "page": page_number
            })

print("=" * 65)
print("BASEL MARKER DETECTION REPORT")
print("=" * 65)

print("\nPages:")
for standard, count in sorted(page_counts.items()):
    print(f"{standard}: {count}")

print("\nLine-start markers:")
for standard, count in sorted(marker_counts.items()):
    print(f"{standard}: {count}")

print("\nSample markers:")
for standard, samples in marker_samples.items():
    print(f"\n{standard}:")
    for item in samples:
        print(item)

print("\nPages without line-start markers:", len(unmatched_pages))
print("First 20 unmatched pages:", unmatched_pages[:20])
