import json
import csv
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_FILE = os.path.join(BASE_DIR, "data", "announcements.json")
CSV_FILE = os.path.join(BASE_DIR, "data", "collegedunia_announcements.csv")

if not os.path.exists(JSON_FILE):
    print("No announcements.json found. Run monitor_engine.py first.")
    exit(1)

with open(JSON_FILE, "r", encoding="utf-8") as f:
    records = json.load(f)

fields = [
    "notification_id",
    "authority",
    "category",
    "title",
    "detected_at",
    "source_url",
    "document_url",
    "generated_draft_title",
    "generated_draft_article",
    "quality_status",
    "quality_notes",
    "editorial_review_status"
]

with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for r in records:
        writer.writerow(r)

print(f"Successfully exported {len(records)} records to {CSV_FILE}")
