import json
import os
import sys
from pathlib import Path
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

SEEN_FILE = Path(__file__).with_name("seen.json")
TELEGRAM_LIMIT = 4000  # Telegram refuse au-delà de 4096 caractères

# Mots-clés cibles orientés Agent Builder, Agentic et Product IA
KEYWORDS = ["Agent Builder", "Agentic", "AI Product", "Adoption IA", "Product Manager IA"]


def quote(kw):
    return f'"{kw}"' if " " in kw else kw


def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": msg, "disable_web_page_preview": True}
    try:
        resp = requests.post(url, json=payload, timeout=10)
    except requests.RequestException as e:
        # On n'affiche pas l'exception : elle contient l'URL, donc le token
        raise RuntimeError(f"Envoi Telegram impossible ({type(e).__name__})") from None
    if resp.status_code != 200:
        raise RuntimeError(f"Envoi Telegram refusé ({resp.status_code}) : {resp.text}")


def parse_jobs(html):
    soup = BeautifulSoup(html, "html.parser")
    for card in soup.find_all("li"):
        title_tag = card.find("h3", class_="base-search-card__title")
        link_tag = card.find("a", class_="base-card__full-link")
        company_tag = card.find("h4", class_="base-search-card__subtitle")
        time_tag = card.find("time")
        loc_tag = card.find("span", class_="job-search-card__location")

        title = title_tag.get_text(strip=True) if title_tag else ""
        company = company_tag.get_text(strip=True) if company_tag else ""
        link = link_tag.get("href", "").split("?")[0] if link_tag else ""

        if "linkedin.com/jobs/view" not in link:
            continue
        if "onepoint" not in company.lower() and "onepoint" not in title.lower():
            continue

        yield {
            "title": title,
            "date": (time_tag.get("datetime") or time_tag.get_text(strip=True)) if time_tag else "Ce mois-ci",
            "location": loc_tag.get_text(strip=True) if loc_tag else "France",
            "url": link,
        }


def fetch_linkedin_jobs_past_month():
    """Retourne (offres, nombre de recherches en échec) sur les 30 derniers jours."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    }
    base_url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    jobs = {}
    failures = 0

    for kw in KEYWORDS:
        params = {
            "keywords": f"onepoint {quote(kw)}",
            "location": "France",
            "geoId": "105015875",
            "f_TPR": "r2592000",  # 30 derniers jours
            "start": 0,
        }
        try:
            r = requests.get(base_url, params=params, headers=headers, timeout=8)
            if r.status_code != 200:
                raise RuntimeError(f"statut HTTP {r.status_code}")
            for job in parse_jobs(r.text):
                jobs.setdefault(job["url"], job)
        except Exception as e:
            failures += 1
            print(f"Erreur requête LinkedIn pour '{kw}': {e}")

    return list(jobs.values()), failures


def load_seen():
    if not SEEN_FILE.exists():
        return set()
    return set(json.loads(SEEN_FILE.read_text(encoding="utf-8")))


def save_seen(seen):
    SEEN_FILE.write_text(json.dumps(sorted(seen), indent=2) + "\n", encoding="utf-8")


def build_messages(blocks):
    """Regroupe des blocs (texte, url) en messages sous la limite Telegram."""
    messages, text, urls = [], "", []
    for block, url in blocks:
        block = block[:TELEGRAM_LIMIT]
        if text and len(text) + len(block) + 2 > TELEGRAM_LIMIT:
            messages.append((text, urls))
            text, urls = "", []
        text = f"{text}\n\n{block}" if text else block
        if url:
            urls.append(url)
    if text:
        messages.append((text, urls))
    return messages


def footer():
    query = "onepoint (" + " OR ".join(quote(k) for k in KEYWORDS) + ")"
    search = "https://www.linkedin.com/jobs/search/?" + urlencode(
        {"keywords": query, "location": "France", "geoId": "105015875", "f_TPR": "r2592000"}
    )
    return (
        "─────────────────────\n"
        "👉 Page Emplois de Onepoint :\nhttps://www.linkedin.com/company/onepoint/jobs/\n\n"
        f"🔍 Recherche en direct (France, 30 derniers jours) :\n{search}"
    )


def run_veille():
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        sys.exit("Erreur : secrets Telegram manquants.")

    jobs, failures = fetch_linkedin_jobs_past_month()

    if failures == len(KEYWORDS):
        send_telegram("⚠️ Veille Onepoint : toutes les recherches LinkedIn ont échoué. Voir les logs GitHub Actions.")
        sys.exit("Toutes les recherches LinkedIn ont échoué.")

    seen = load_seen()
    new_jobs = [j for j in jobs if j["url"] not in seen]

    if new_jobs:
        blocks = [(f"🚨 {len(new_jobs)} nouvelle(s) offre(s) Onepoint sur LinkedIn :", None)]
        for i, j in enumerate(new_jobs, start=1):
            blocks.append(
                (f"{i}. 🎯 {j['title']} ({j['location']})\n📅 {j['date']}\n🔗 {j['url']}", j["url"])
            )
    else:
        blocks = [("ℹ️ Veille Onepoint : aucune nouvelle offre aujourd'hui.", None)]

    if failures:
        blocks.append((f"⚠️ {failures} recherche(s) sur {len(KEYWORDS)} en échec : liste peut-être incomplète.", None))
    blocks.append((footer(), None))

    for text, urls in build_messages(blocks):
        send_telegram(text)
        # Mémorisé seulement après un envoi réussi
        seen.update(urls)
        save_seen(seen)

    print(f"{len(new_jobs)} nouvelle(s) offre(s) transmise(s).")


if __name__ == "__main__":
    run_veille()
