import os
from ddgs import DDGS
import requests
from bs4 import BeautifulSoup
import urllib3
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Disable SSL warnings globally in console
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Retrieve local proxy configuration from environment variables
PROXY_URL = os.getenv("PROXY_URL")
if not PROXY_URL:
    PROXY_URL = None


def web_search(query: str, max_results: int = 3) -> list:
    """
    Search the web using DuckDuckGo search engine.
    Returns a list of dictionaries containing title, link, and snippet.
    """
    print(f"🔍 Searching the web for: '{query}'...")
    results = []
    try:
        # verify=False prevents SSL certificate issues often caused by proxy tools
        with DDGS(proxy=PROXY_URL, verify=False) as ddgs:
            search_results = list(ddgs.text(query, max_results=max_results))
            for r in search_results:
                results.append({
                    "title": r.get("title"),
                    "link": r.get("href"),
                    "snippet": r.get("body")
                })
    except Exception as e:
        print(f"Error during search: {e}")
    return results


def scrape_page_content(url: str) -> str:
    """
    Scrape the text content of a webpage and handle potential Persian encoding issues.
    """
    print(f"📖 Scraping page content from: {url}...")
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        proxies = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None
        
        response = requests.get(url, headers=headers, proxies=proxies, verify=False, timeout=10)
        # Fix encoding issues specifically for Persian/Arabic letters in Iranian websites
        response.encoding = response.apparent_encoding  
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            # Strip off scripts, stylesheets, and irrelevant tags
            for script in soup(["script", "style"]):
                script.extract()
            text = soup.get_text()
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            clean_text = '\n'.join(chunk for chunk in chunks if chunk)
            # Limit characters to 2000 to prevent context token overload
            return clean_text[:2000]
    except Exception as e:
        return f"Could not read page: {e}"
    return "No content found."