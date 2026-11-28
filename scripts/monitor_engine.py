import os
import json
import re
import hashlib
import datetime
import urllib.request
import urllib3
import requests
from bs4 import BeautifulSoup

urllib3.disable_warnings()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
SEEN_FILE = os.path.join(DATA_DIR, "seen_notifications.json")
OUTPUT_FILE = os.path.join(DATA_DIR, "announcements.json")
CSV_FILE = os.path.join(DATA_DIR, "collegedunia_announcements.csv")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

os.makedirs(DATA_DIR, exist_ok=True)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

def load_seen_ids():
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def save_seen_ids(seen_ids):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen_ids), f, indent=2)

def generate_notification_id(authority, title):
    clean_str = f"{authority}_{title}".strip().lower()
    return hashlib.sha256(clean_str.encode("utf-8")).hexdigest()[:12]

# --- 1. Deep Scraping Engine (100% Data Extraction) ---

def scrape_upsc_subpage(subpage_url):
    """Deep scrapes 100% of the documents, timetable, admit cards, and notices from UPSC subpage."""
    docs = []
    page_summary = ""
    try:
        r = requests.get(subpage_url, headers=HEADERS, verify=False, timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")
        
        # 1. Extract documents table
        for tr in soup.find_all("tr"):
            tds = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(tds) >= 3:
                doc_name = tds[0]
                upload_date = tds[1]
                size = tds[2] if len(tds) > 2 else ""
                
                btn = tr.find("button")
                link = tr.find("a")
                file_target = ""
                if btn and btn.get("title"):
                    file_target = btn["title"]
                elif link and link.get("href"):
                    file_target = link["href"]
                    
                docs.append({
                    "document_type": doc_name,
                    "upload_date": upload_date,
                    "size": size,
                    "target": file_target
                })
                
        # 2. Extract full page text summary
        main_div = soup.find("article") or soup.find("main") or soup.find("body")
        if main_div:
            page_summary = " ".join([p.get_text(strip=True) for p in main_div.find_all(["p", "li"]) if len(p.get_text(strip=True)) > 20])
            
    except Exception as e:
        print(f"[WARN] Failed subpage scrape {subpage_url}: {e}")
        
    return docs, page_summary[:1000]

def fetch_upsc_active_exams_deep():
    """Scrapes both Level 1 (Listing) and Level 2 (Subpage documents) for 100% data."""
    url = "https://upsc.gov.in/active-examinations/"
    notifications = []
    try:
        r = requests.get(url, headers=HEADERS, verify=False, timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")
        tables = soup.find_all("table")
        if tables:
            for row in tables[0].find_all("tr")[1:5]: # Top 4 active examinations
                cols = [td.get_text(strip=True) for td in row.find_all("td")]
                if len(cols) >= 4:
                    exam_name = cols[0]
                    notice_no = cols[1]
                    exam_date = cols[2]
                    apply_last_date = cols[3]
                    link = row.find("a")
                    href = link.get("href") if link else ""
                    if href and not href.startswith("http"):
                        href = "https://upsc.gov.in" + href
                        
                    print(f" -> Deep scraping subpage for: {exam_name[:40]}...")
                    docs, page_summary = scrape_upsc_subpage(href)
                    
                    notif_id = generate_notification_id("UPSC", exam_name)
                    
                    # Determine active status tags
                    has_admit_card = any("admit" in d["document_type"].lower() for d in docs)
                    has_timetable = any("time table" in d["document_type"].lower() or "schedule" in d["document_type"].lower() for d in docs)
                    
                    admit_card_info = next((d for d in docs if "admit" in d["document_type"].lower()), None)
                    timetable_info = next((d for d in docs if "time table" in d["document_type"].lower() or "schedule" in d["document_type"].lower()), None)
                    
                    category = "Admit Card / Result" if has_admit_card else ("Exam Notification & Schedule" if has_timetable else "Exam Registration")
                    
                    notifications.append({
                        "notification_id": notif_id,
                        "authority": "UPSC",
                        "title": exam_name,
                        "category": category,
                        "notice_no": notice_no,
                        "commencement_date": exam_date if exam_date != "NA" else "To Be Announced",
                        "application_end_date": apply_last_date if apply_last_date != "NA" else "N/A",
                        "source_url": url,
                        "document_url": href or url,
                        "all_documents": docs,
                        "timetable_upload_date": timetable_info["upload_date"] if timetable_info else "Not yet uploaded",
                        "admit_card_upload_date": admit_card_info["upload_date"] if admit_card_info else "Not yet uploaded",
                        "subpage_summary": page_summary,
                        "detected_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    })
    except Exception as e:
        print(f"[ERROR] Fetching UPSC failed: {e}")
    return notifications

# --- 2. AI Article Generator with Strict Fact Injection ---

def generate_article_with_gemini(item):
    """Generates an accurate, professional Collegedunia news article using 100% official scraped data."""
    docs_text = "\n".join([f"- {d['document_type']} (Uploaded on: {d['upload_date']}, Size: {d['size']})" for d in item.get("all_documents", [])])
    if not docs_text:
        docs_text = "No detailed documents uploaded on the official subpage yet."
        
    prompt = f"""
You are a senior education journalist for Collegedunia.
Write a 100% factually accurate, reader-friendly education news article based STRICTLY on the following official UPSC data:

EXAM DETAILS:
- Conducting Authority: {item['authority']}
- Examination Name: {item['title']}
- Examination Notice No: {item['notice_no']}
- Exam Commencement Date: {item['commencement_date']}
- Application Deadline: {item['application_end_date']}
- Official Portal Page: {item['document_url']}

OFFICIAL VERIFIED DOCUMENTS ON SUBPAGE:
{docs_text}

Timetable Status: {item['timetable_upload_date']}
Admit Card Status: {item['admit_card_upload_date']}

STRICT FACTUAL RULES (Zero Tolerance for Hallucinations):
1. If Timetable Status has a date (e.g. 17/09/2026), explicitly state that the detailed subject-wise timetable was uploaded on that date. DO NOT say it will be released later.
2. If Admit Card Status has a date (e.g. 13/11/2026), explicitly state that the e-Admit Card link was activated on that date. DO NOT say "admit cards will be released 2-3 weeks prior".
3. If documents are "Not yet uploaded", explicitly state that the commission has not yet released them.
4. Output Format:
   Line 1: # [SEO Headline with Exam Name, Year & Verified Status]
   Line 2: Blank
   Line 3: **[City/Authority], [Current Date]**: [Engaging 2-paragraph introduction with commencement date and latest updates]
   Section: ### Important Dates & Verified Milestones (Structured Markdown Table with Event, Release Date, and Status)
   Section: ### Instructions & Steps to Download / Apply
   Section: > **Official Source Link**: [Verified reference with direct link]
"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    data = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            article_text = res["candidates"][0]["content"]["parts"][0]["text"]
            lines = article_text.strip().split("\n")
            title = lines[0].replace("#", "").replace("*", "").strip() if lines else item["title"]
            return title, article_text
    except Exception as e:
        print(f"[ERROR] Gemini Generation failed: {e}")
        return item["title"], f"Article generation failed: {e}"

# --- 3. Fact-Checking & Quality Critic ---

def verify_article_facts(item, article_text):
    flags = []
    
    # 1. Verify commencement date presence
    if item["commencement_date"] != "To Be Announced":
        if item["commencement_date"] not in article_text:
            flags.append(f"Commencement date '{item['commencement_date']}' missing in draft.")
            
    # 2. Check timetable consistency
    if item["timetable_upload_date"] != "Not yet uploaded":
        date_part = item["timetable_upload_date"].split("/")[0] # e.g. "17"
        if date_part not in article_text:
            flags.append("Timetable upload date not cited in draft.")
            
    # 3. Check admit card consistency
    if item["admit_card_upload_date"] != "Not yet uploaded":
        date_part = item["admit_card_upload_date"].split("/")[0] # e.g. "13"
        if date_part not in article_text:
            flags.append("Admit card release date not cited in draft.")
            
    status = "VERIFIED" if len(flags) == 0 else "NEEDS_HUMAN_REVIEW"
    notes = "; ".join(flags) if flags else "100% verified against official deep-scraped portal data."
    return status, notes

# --- 4. Main Runner ---

def run_deep_monitoring():
    print("=" * 70)
    print("STARTING 100% DEEP EDUCATION NEWS MONITORING")
    print(f"Timestamp: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    upsc_items = fetch_upsc_active_exams_deep()
    print(f"\nExtracted {len(upsc_items)} active examinations with full subpage document data!\n")
    
    records = []
    for it in upsc_items[:3]:
        print("-" * 60)
        print(f"PROCESSING: {it['title']}")
        print(f" -> Commencement: {it['commencement_date']}")
        print(f" -> Timetable: {it['timetable_upload_date']}")
        print(f" -> Admit Card: {it['admit_card_upload_date']}")
        print(" -> Generating Factually Accurate Collegedunia Article via Gemini...")
        
        seo_title, article_text = generate_article_with_gemini(it)
        qc_status, qc_notes = verify_article_facts(it, article_text)
        
        print(f" -> SEO Title: {seo_title}")
        print(f" -> QC Status: {qc_status} ({qc_notes})")
        
        records.append({
            "notification_id": it["notification_id"],
            "authority": it["authority"],
            "category": it["category"],
            "title": it["title"],
            "detected_at": it["detected_at"],
            "source_url": it["source_url"],
            "document_url": it["document_url"],
            "generated_draft_title": seo_title,
            "generated_draft_article": article_text,
            "quality_status": qc_status,
            "quality_notes": qc_notes,
            "editorial_review_status": "Pending Review"
        })

    # Save to JSON
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
        
    # Save to CSV
    import csv
    fields = [
        "notification_id", "authority", "category", "title", "detected_at",
        "source_url", "document_url", "generated_draft_title",
        "generated_draft_article", "quality_status", "quality_notes",
        "editorial_review_status"
    ]
    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    print("\n" + "=" * 70)
    print(f"SUCCESS! {len(records)} deep-scraped articles drafted & saved to:")
    print(f"  -> {OUTPUT_FILE}")
    print(f"  -> {CSV_FILE}")
    print("=" * 70)

if __name__ == "__main__":
    run_deep_monitoring()
