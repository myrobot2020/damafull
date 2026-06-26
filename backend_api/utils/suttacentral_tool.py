import re
import urllib.request
import urllib.parse
from html.parser import HTMLParser
from typing import Optional
from ..utils.debug import dbg

class HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip_depth += 1
        if tag in ("p", "br", "div", "section", "article", "h1", "h2", "h3", "li"):
            self._parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag in ("p", "div", "section", "article", "li"):
            self._parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth > 0:
            return
        t = (data or "").strip()
        if not t:
            return
        self._parts.append(t + " ")

    def text(self) -> str:
        s = "".join(self._parts)
        s = re.sub(r"[ \t]+\n", "\n", s)
        s = re.sub(r"\n{3,}", "\n\n", s)
        s = re.sub(r"[ \t]{2,}", " ", s)
        return s.strip()

def fetch_suttacentral_text(sutta_id: str) -> Optional[str]:
    """
    Fetch raw text translation from SuttaCentral for a given sutta ID.
    Supports ids like 'AN 3.47', 'MN 10', etc.
    """
    slug = sutta_id.lower().strip().replace(" ", "")
    # Normalize slug structure for SC (e.g. an3.47)
    if not slug.startswith("an") and not slug.startswith("mn") and not slug.startswith("sn") and not slug.startswith("dn"):
        # Default fallback if book prefix is missing
        pass
        
    url = f"https://suttacentral.net/{slug}/en/sujato?lang=en&layout=plain&reference=none"
    dbg("H2", "suttacentral_tool.py", f"Fetching live translation from SuttaCentral: {url}")
    
    try:
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) DamaChat/1.0'}
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            html = response.read().decode('utf-8', errors='ignore')
            
        parser = HTMLTextExtractor()
        parser.feed(html)
        text = parser.text()
        
        # Simple heuristic to extract main discourse body (strip headers if possible)
        if text:
            dbg("H2", "suttacentral_tool.py", f"Successfully fetched live translation from SuttaCentral for {sutta_id} ({len(text)} chars)")
            return text
    except Exception as e:
        dbg("H2", "suttacentral_tool.py", f"Failed to fetch live translation for {sutta_id}: {e}")
        
    return None
