import requests
import re
from bs4 import BeautifulSoup
import urllib3
urllib3.disable_warnings()

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

def test_upsc():
    print("=== Testing UPSC Active Examinations ===")
    url = "https://upsc.gov.in/active-examinations/"
    r = requests.get(url, headers=headers, verify=False, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")
    tables = soup.find_all("table")
    items = []
    if tables:
        for row in tables[0].find_all("tr")[1:]:
            cols = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cols) >= 4:
                link = row.find("a")
                href = link.get("href") if link else ""
                if href and not href.startswith("http"):
                    href = "https://upsc.gov.in" + href
                items.append({
                    "authority": "UPSC",
                    "exam_name": cols[0],
                    "notice_no": cols[1],
                    "exam_date": cols[2],
                    "last_date_apply": cols[3],
                    "details_url": href
                })
    print(f"Parsed {len(items)} UPSC examinations successfully!")
    for item in items[:3]:
        print(f" -> {item['exam_name']} | Exam Date: {item['exam_date']} | Apply Till: {item['last_date_apply']}")
    return items

def test_du():
    print("\n=== Testing Delhi University Notifications ===")
    url = "https://www.du.ac.in/index.php?page=notifications"
    r = requests.get(url, headers=headers, verify=False, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")
    links = soup.find_all("a", href=re.compile(r"\.pdf|uploads", re.IGNORECASE))
    items = []
    for l in links:
        text = l.get_text(strip=True)
        href = l.get("href", "")
        if len(text) > 15:
            if not href.startswith("http"):
                href = "https://www.du.ac.in/" + href.lstrip("/")
            items.append({
                "authority": "Delhi University",
                "title": text,
                "document_url": href
            })
    print(f"Parsed {len(items)} DU notifications successfully!")
    for item in items[:3]:
        print(f" -> {item['title']} | Doc: {item['document_url']}")
    return items

if __name__ == "__main__":
    upsc_items = test_upsc()
    du_items = test_du()
