import requests
from bs4 import BeautifulSoup
from datetime import datetime
import re
import sqlite3
from util import parse_czech_datetime
from adapter import TlsAdapter

# --- Config ---
CATEGORIES = [
    ("kytary", "https://hudebnibazar.cz/kytary/110000/"),
    ("baskytary", "https://hudebnibazar.cz/baskytary/120000/"),
]
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}
DB_PATH = "ads_database.db"
TABLE_NAME = "ads"
BUS_DT = datetime.now()

# --- Database ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS ads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad_id INTEGER,
            type TEXT,
            category TEXT,
            subcat TEXT,
            title TEXT,
            desc TEXT,
            url TEXT,
            price REAL,
            price_eur REAL,
            party TEXT,
            location TEXT,
            insert_dt DATETIME,
            bus_dt DATETIME
        )
        """
    )
    conn.commit()
    return conn


def get_last_scrape_time(conn, category) -> datetime | None:
    cur = conn.cursor()
    cur.execute("SELECT MAX(bus_dt) FROM ads WHERE category=?", (category,))
    row = cur.fetchone()
    return datetime.fromisoformat(row[0]) if row and row[0] else None


# --- Scraping ---
def parse_listing_page(html, category) -> list[dict]:
    """
    Parses a category overview page and returns a list of ad dicts.
    """
    soup = BeautifulSoup(html, "html.parser")
    ads = []
    for inzeratBody in soup.find_all('div', class_='InzeratBody'):
        # Type (Prodám/Koupím/Ostatní)
        type_el = inzeratBody.find(class_='label')
        type_ = type_el.get_text(strip=True) if type_el else None

        # Title and URL
        title_a = inzeratBody.find_all('a', href=True)[-1]
        url = None
        ad_id = None
        if title_a and 'ID' in title_a['href']:
            url = "https://hudebnibazar.cz" + title_a['href']
            ad_id_match = re.search(r"ID(\d+)/", url)
            ad_id = int(ad_id_match.group(1)) if ad_id_match else None

        title_el = inzeratBody.find('b')
        title = title_el.get_text(strip=True) if title_el else None

        # Description
        desc_el = inzeratBody.find(class_='InzeratText')
        desc = desc_el.get_text(strip=True) if desc_el else None
        if desc:
            # Remove all line breaks and excessive whitespace
            desc = desc.replace('\n', ' ').replace('\r', ' ')
            desc = ' '.join(desc.split())

        # Price and EUR
        price_el = inzeratBody.find(class_='InzeratCena')
        price = None
        price_eur = None
        if price_el:
            price_match = re.search(r"([\d\s]+)\s*Kč", price_el.get_text())
            price = float(price_match.group(1).replace(" ", "")) if price_match else None
            eur_el = price_el.find(class_='InzeratCenaEUR')
            if eur_el:
                eur_match = re.search(r"([\d,.]+)", eur_el.get_text())
                price_eur = float(eur_match.group(1).replace(",", ".")) if eur_match else None

        # Party and location
        party = None
        location = None
        party_loc_divs = inzeratBody.find_all('div')
        if len(party_loc_divs) >= 2:
            party_loc_text = party_loc_divs[-2].get_text(strip=True)
            if party_loc_text:
                if "-" in party_loc_text:
                    party, location = [x.strip() for x in party_loc_text.split("-", 1)]
                else:
                    party = party_loc_text

        # Date
        date_el = inzeratBody.find(class_='InzeratZarazeno')
        if not date_el:
            continue
        posted_at = parse_czech_datetime(date_el.get_text(strip=True))

        subcat = None

        # Fetch detail page for missing fields
        # 
        # no_clicks = None
        # if url:
        #     try:
        #         detail_resp = requests.get(url, headers=HEADERS, timeout=10)
        #         detail_soup = BeautifulSoup(detail_resp.text, "html.parser")
        #         # Subcategory
        #         subcat_el = detail_soup.find(class_='InzeratSubcat')
        #         subcat = subcat_el.get_text(strip=True) if subcat_el else None
        #         # Number of clicks
        #         clicks_el = detail_soup.find(class_='InzeratClicks')
        #         if clicks_el:
        #             import re
        #             clicks_match = re.search(r"(\d+)", clicks_el.get_text())
        #             no_clicks = int(clicks_match.group(1)) if clicks_match else None
        #     except Exception:
        #         pass
        
        ads.append({
            "ad_id": ad_id,
            "type": type_,
            "category": category,
            "subcat": subcat,
            "title": title,
            "desc": desc,
            "url": url,
            "price": price,
            "price_eur": price_eur,
            "party": party,
            "location": location,
            "insert_dt": posted_at,
            "bus_dt": BUS_DT
        })
    return ads

def scrape_category(session, conn, name, url):
    """
    Scrapes all overview pages for a category until the last known bus_dt.
    """
    last_scrape_time = get_last_scrape_time(conn, name)
    #last_scrape_time = datetime(2025, 7, 9, 8, 0, 0)
    print(f"Last scrape time for {name}: {last_scrape_time}", flush=True)
    page = 1
    stop = False
    all_filtered_ads = []

    while True:
        print(f"Page: {page}", flush=True)
        resp = session.get(f"{url}?p={page}", headers=HEADERS, timeout=15)
        resp.raise_for_status()
        ads = parse_listing_page(resp.text, name)

        filtered_ads = []
        older_count = 0
        older_ads = []      # Sometimes ad has randomly wrong insert_dt, if subsequent newer ads are found, we consider this an error. 
        for ad in ads:
            if ad["insert_dt"] <= last_scrape_time:
                older_count += 1
                older_ads.append(ad)
                print("Found older ad, increasing older_count to", older_count)
            else:
                older_count = 0
                older_ads.clear()
                print("Found new ad, resetting older_count to 0")
            if ad["type"].lower() != "koupím":
                filtered_ads.append(ad)
        #print(f"Filtered ads on page: {len(filtered_ads)}", flush=True)

        all_filtered_ads.extend(filtered_ads)
        print(f"Total filtered ads so far: {len(all_filtered_ads)}", flush=True)

        # If no ads found, or more than 5 consecutive ads older than last scrape time, stop and remove older ads
        if not ads or older_count > 5:
            print(f"Older ads on page: {','.join([ad['title'] for ad in older_ads])}", flush=True)
            filtered_ads = [ad for ad in filtered_ads if ad not in older_ads]
            break
        page += 1

    if all_filtered_ads:
        print(f"Inserting {len(all_filtered_ads)} ads into database", flush=True)
        cur = conn.cursor()
        # Older_ads adjustment of insert_dt 
        for ad in all_filtered_ads:
            ad["insert_dt"] = max(ad["insert_dt"], last_scrape_time)
        cur.executemany(
            '''INSERT INTO ads (
                ad_id, type, category, subcat, title, desc, url, price, price_eur, party, location, insert_dt, bus_dt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            [(
                ad["ad_id"], ad["type"], ad["category"], ad["subcat"], ad["title"], ad["desc"], ad["url"],
                ad["price"], ad["price_eur"], ad["party"], ad["location"], ad["insert_dt"], ad["bus_dt"]
            ) for ad in all_filtered_ads]
        )
        conn.commit()
        print("Database commit complete.", flush=True)
    else:
        print("No ads to insert into database.", flush=True)


if __name__ == "__main__":
    
    for name, category_url in CATEGORIES:
        conn = init_db()
        
        with requests.Session() as s:
            s.mount("https://", TlsAdapter())
            print(f"Scraping {name}...")
            scrape_category(s, conn, name, category_url)

        conn.close()


'''
TO DO:
- add more Categories
- Ad detail scraping
    - subcategory
    - no. clicks
    - 
- Desctiption cleaning (remove HTML tags, excessive whitespace)


Production:
- Logging
- Error handling (network, parsing)
- Cron jobs

- Dockerfile?
- .init file


'''