import os
import json
from ddgs import DDGS
import requests
from bs4 import BeautifulSoup
import urllib3
from dotenv import load_dotenv

# Load environment variables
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
    """
    print(f"🔍 Searching the web for: '{query}'...")
    results = []
    try:
        with DDGS(proxy=PROXY_URL, verify=False) as ddgs:
            search_results = list(ddgs.text(query, max_results=max_results))
            for r in search_results:
                results.append({
                    "title": r.get("title"),
                    "link": r.get("href"),
                    "snippet": r.get("body")
                })
    except Exception as e:
        print(f"Error during web search: {e}")
    return results


def scrape_page_content(url: str) -> str:
    """
    Scrapes the webpage for main text content AND the featured thumbnail/image URL.
    Returns a JSON string containing clean text and the featured image URL.
    """
    print(f"📖 Scraping page content and images from: {url}...")
    result = {"text": "No content found.", "featured_image": None}
    
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        proxies = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None
        
        response = requests.get(url, headers=headers, proxies=proxies, verify=False, timeout=10)
        response.encoding = response.apparent_encoding  
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 1. Try to find the high-quality featured image of the article (og:image or twitter:image)
            og_image = soup.find("meta", property="og:image")
            twitter_image = soup.find("meta", name="twitter:image")
            
            featured_image = None
            if og_image and og_image.get("content"):
                featured_image = og_image.get("content")
            elif twitter_image and twitter_image.get("content"):
                featured_image = twitter_image.get("content")
            else:
                # Fallback: scan for the first large img tag (ignoring icons, small flags, logos)
                for img in soup.find_all("img"):
                    src = img.get("src")
                    if src and src.startswith("http") and not any(x in src.lower() for x in [".gif", "logo", "icon", "avatar"]):
                        featured_image = src
                        break
                        
            # 2. Extract and sanitize text content
            for script in soup(["script", "style"]):
                script.extract()
            text = soup.get_text()
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            clean_text = '\n'.join(chunk for chunk in chunks if chunk)
            
            result["text"] = clean_text[:2000]
            result["featured_image"] = featured_image
            
    except Exception as e:
        result["text"] = f"Could not read webpage content: {e}"
        
    return json.dumps(result, ensure_ascii=False)