import os
import requests
from bs4 import BeautifulSoup

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send_telegram(msg):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Erreur : Secrets Telegram manquants.")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": msg,
        "disable_web_page_preview": True
    }
    resp = requests.post(url, json=payload)
    print("Statut envoi Telegram :", resp.status_code)

def fetch_linkedin_jobs_past_month():
    """Interroge le flux public des offres LinkedIn ciblées sur Onepoint France (30 derniers jours)."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    base_url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"

    # Mots-clés cibles orientés Agent Builder, Agentic et Product IA
    keywords_to_search = [
        'onepoint "Agent Builder"',
        'onepoint Agentic',
        'onepoint "AI Product"',
        'onepoint "Adoption IA"',
        'onepoint "Product Manager IA"'
    ]

    jobs = []
    seen_urls = set()

    for kw in keywords_to_search:
        params = {
            "keywords": kw,
            "location": "France",
            "geoId": "105015875",
            "f_TPR": "r2592000",  # Filtre natif LinkedIn : 30 derniers jours (2 592 000 secondes)
            "start": 0
        }

        try:
            r = requests.get(base_url, params=params, headers=headers, timeout=8)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                for card in soup.find_all("li"):
                    title_tag = card.find("h3", class_="base-search-card__title")
                    link_tag = card.find("a", class_="base-card__full-link")
                    company_tag = card.find("h4", class_="base-search-card__subtitle")
                    time_tag = card.find("time")
                    loc_tag = card.find("span", class_="job-search-card__location")

                    title = title_tag.get_text(strip=True) if title_tag else ""
                    raw_link = link_tag.get("href", "") if link_tag else ""
                    company = company_tag.get_text(strip=True) if company_tag else ""
                    date_str = time_tag.get_text(strip=True) if time_tag else "Ce mois-ci"
                    location = loc_tag.get_text(strip=True) if loc_tag else "France"

                    # Nettoyage de l'URL pour garder le lien direct propre
                    clean_link = raw_link.split("?")[0] if raw_link else ""

                    if clean_link and "linkedin.com/jobs/view" in clean_link:
                        if "onepoint" in company.lower() or "onepoint" in title.lower():
                            if clean_link not in seen_urls:
                                seen_urls.add(clean_link)
                                jobs.append({
                                    "title": title,
                                    "date": date_str,
                                    "location": location,
                                    "url": clean_link
                                })
        except Exception as e:
            print(f"Erreur requête LinkedIn pour '{kw}': {e}")

    return jobs

def run_veille():
    print("Recherche des opportunités Onepoint du mois dernier sur LinkedIn...")
    month_jobs = fetch_linkedin_jobs_past_month()

    onepoint_company_jobs = "https://www.linkedin.com/company/onepoint/jobs/"
    live_search_link = "https://www.linkedin.com/jobs/search/?keywords=onepoint%20(%22Agent%20Builder%22%20OR%20Agentic%20OR%20%22AI%20Product%22%20OR%20%22Adoption%20IA%22)&location=France&geoId=105015875&f_TPR=r2592000"

    if month_jobs:
        message = f"🚨 {len(month_jobs)} offre(s) Onepoint (Agent Builder / Product IA) détectée(s) ce mois-ci sur LinkedIn :\n\n"
        for i, j in enumerate(month_jobs, start=1):
            message += f"{i}. 🎯 {j['title']} ({j['location']})\n"
            message += f"📅 Date : {j['date']}\n"
            message += f"🔗 {j['url']}\n\n"
    else:
        message = (
            "ℹ️ Veille Onepoint LinkedIn : Aucune nouvelle offre 'Agent Builder / Product IA' détectée sur les 30 derniers jours.\n\n"
            "💡 Postes types cibles à surveiller :\n"
            "• Agentic & Product Delivery Manager (F/H)\n"
            "• AI Product Builder – Product Owner / PM IA (H/F)\n"
            "• Consultant en Adoption IA Générative (H/F)\n\n"
        )

    # Liens permanents d'inspiration
    message += "─────────────────────\n"
    message += "✨ Espaces d'inspiration Onepoint LinkedIn :\n"
    message += f"👉 Page Emplois officielle de Onepoint :\n{onepoint_company_jobs}\n\n"
    message += f"🔍 Recherche en direct (France - 30 derniers jours) :\n{live_search_link}"

    send_telegram(message)
    print("Notification transmise sur Telegram !")

if __name__ == "__main__":
    run_veille()
