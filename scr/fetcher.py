import os
import uuid
import json
import requests
import feedparser
from bs4 import BeautifulSoup
from weasyprint import HTML
from datetime import datetime

RSS_URL = "https://www.tagesschau.de/infoservices/alle-meldungen-100~rss2.xml"
ARCHIVE_DIR = "News_Archive"

def fetch_weather():
    print("Ziehe Wetterdaten für Regensburg...")
    wttr_img_url = "https://wttr.in/Regensburg_0tqp_lang=de.png"
    om_url = "https://api.open-meteo.com/v1/forecast?latitude=49.0134&longitude=12.1016&hourly=temperature_2m,precipitation_probability,weathercode&timezone=Europe%2FBerlin&forecast_days=1"
    
    html = f"""
    <div class="weather-section">
        <h1>Wetter Regensburg ({datetime.now().strftime('%d.%m.%Y')})</h1>
        <img src="{wttr_img_url}" class="weather-main-img" alt="Wetter Vorhersage" />
        <h2>Stündlicher Verlauf</h2>
        <div class="weather-grid">
    """
    
    try:
        res = requests.get(om_url, timeout=5).json()
        times = res['hourly']['time']
        temps = res['hourly']['temperature_2m']
        precip = res['hourly']['precipitation_probability']
        
        target_hours = ["08:00", "10:00", "12:00", "14:00", "16:00", "18:00"]
        blocks_generated = 0
        
        for i, time_str in enumerate(times):
            hour = time_str.split("T")[1]
            if hour in target_hours:
                if blocks_generated == 2:
                    html += '</div><div class="page-break"></div><div class="weather-grid">'
                
                html += f"""
                <div class="weather-box">
                    <h3>{hour} Uhr</h3>
                    <p class="temp">{temps[i]} °C</p>
                    <p class="rain">Regenrisiko: {precip[i]}%</p>
                </div>
                """
                blocks_generated += 1
                
    except Exception as e:
        html += f"<p>Fehler beim Abrufen der stündlichen Wetterdaten: {e}</p>"
        
    html += '</div></div><div class="page-break"></div>'
    return html

def get_news_html():
    print("Ziehe Nachrichten...")
    feed = feedparser.parse(RSS_URL)
    top_entries = feed.entries 
    
    html = f"""
    <html>
    <head>
        <style>
            @page {{ size: A4; margin: 15mm 20mm; }}
            body {{ font-family: 'Georgia', serif; color: black; line-height: 1.4; }}
            h1 {{ font-size: 28pt; border-bottom: 2px solid black; padding-bottom: 10px; margin-bottom: 30px; }}
            h2 {{ font-size: 20pt; margin-bottom: 5px; line-height: 1.2; }}
            .page-break {{ page-break-after: always; }}
            .weather-main-img {{ width: 100%; max-width: 600px; margin-bottom: 30px; }}
            .weather-grid {{ display: block; width: 100%; }}
            .weather-box {{ border: 2px solid #000; padding: 15px; margin-bottom: 20px; border-radius: 8px; page-break-inside: avoid; }}
            .weather-box h3 {{ margin: 0 0 10px 0; font-size: 18pt; }}
            .weather-box .temp {{ font-size: 24pt; font-weight: bold; margin: 5px 0; }}
            .article {{ margin-bottom: 50px; page-break-inside: avoid; }}
            .date {{ font-size: 10pt; color: #444; font-style: italic; margin-bottom: 15px; border-bottom: 1px solid #ccc; padding-bottom: 5px; }}
            p {{ font-size: 12pt; text-align: justify; margin-bottom: 10px; }}
            .news-image {{ max-width: 100%; height: auto; margin-bottom: 15px; }}
            .toc {{ margin-bottom: 30px; }}
            .toc h2 {{ font-size: 22pt; margin-bottom: 15px; border: none; }}
            .toc-list {{ list-style: none; padding: 0; }}
            .toc-list a {{ font-size: 14pt; text-decoration: none; color: black; display: block; margin-bottom: 12px; font-weight: bold; }}
            .toc-list a::after {{ content: leader('.') target-counter(attr(href), page); }}
        </style>
    </head>
    <body>
    """
    
    html += fetch_weather()
    
    print("Erstelle Inhaltsverzeichnis...")
    html += '<div class="toc"><h2>Nachrichten Übersicht</h2><ul class="toc-list">'
    for i, entry in enumerate(top_entries):
        html += f'<li><a href="#article-{i}">{entry.title}</a></li>'
    html += '</ul></div><div class="page-break"></div>'
    
    for i, entry in enumerate(top_entries):
        image_html = ""
        if hasattr(entry, 'content'):
            soup_rss = BeautifulSoup(entry.content[0].value, 'html.parser')
            img_tag = soup_rss.find('img')
            if img_tag and img_tag.has_attr('src'):
                image_html = f'<img src="{img_tag["src"]}" class="news-image"/>'
        
        full_text_html = ""
        try:
            res = requests.get(entry.link, timeout=5)
            soup_page = BeautifulSoup(res.text, 'html.parser')
            paragraphs = soup_page.find_all('p', class_=lambda c: c and 'textabsatz' in c)
            if paragraphs:
                for p in paragraphs:
                    full_text_html += f"<p>{p.get_text(strip=True)}</p>"
            else:
                full_text_html = f"<p><i>(Nur Kurzmeldung)</i><br/>{entry.description}</p>"
        except Exception:
            full_text_html = f"<p><i>Fehler beim Laden.</i></p>"

        html += f"""
        <div class="article" id="article-{i}">
            <h2>{entry.title}</h2>
            <div class="date">{entry.published}</div>
            {image_html}
            {full_text_html}
        </div>
        """
        
    html += "</body></html>"
    return html

def build_local_archive(html_content):
    print("Generiere PDF im Archiv...")
    doc_uuid = str(uuid.uuid4())
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    
    HTML(string=html_content).write_pdf(f"{ARCHIVE_DIR}/{doc_uuid}.pdf")
    
    metadata = {
        "deleted": False, "lastModified": str(int(datetime.now().timestamp() * 1000)),
        "metadatamodified": False, "modified": False, "parent": "", 
        "pinned": False, "synced": False, "type": "DocumentType",
        "visibleName": f"News {datetime.now().strftime('%d.%m.')}"
    }
    with open(f"{ARCHIVE_DIR}/{doc_uuid}.metadata", "w") as f: json.dump(metadata, f)
        
    content = {
        "extraMetadata": {}, "fileType": "pdf", "pageCount": 0,
        "transform": {"m11": 1, "m12": 0, "m21": 0, "m22": 1, "mx": 0, "my": 0}
    }
    with open(f"{ARCHIVE_DIR}/{doc_uuid}.content", "w") as f: json.dump(content, f)
    
    print(f"✅ Tages-News fertig gespeichert unter: {doc_uuid}")

def run_fetch():
    """Wird von der main.py aufgerufen"""
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    html = get_news_html()
    build_local_archive(html)