"""Recherche de stations dans le catalogue TuneIn."""
import http.client
import re
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


def _name_words(name):
    normalized = unicodedata.normalize("NFKD", name.casefold())
    return re.findall(r"\w+", "".join(c for c in normalized if not unicodedata.combining(c)))


def search_stations(query):
    query = query.strip()
    words = _name_words(query) if len(query) <= 100 else []
    if not words:
        raise ValueError("Saisissez un nom à rechercher (100 caractères maximum).")

    params = urllib.parse.urlencode({"query": query, "formats": "mp3,aac"})
    max_bytes = 1024 * 1024
    try:
        with urllib.request.urlopen(f"https://opml.radiotime.com/Search.ashx?{params}", timeout=6) as response:
            data = response.read(max_bytes + 1)
    except http.client.HTTPException as e:
        raise OSError("Réponse HTTP TuneIn incomplète ou invalide.") from e
    if len(data) > max_bytes:
        raise OSError("Réponse TuneIn trop volumineuse.")
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, LookupError, ValueError) as e:
        raise OSError("Réponse TuneIn illisible.") from e
    body = root.find("body")
    if root.tag != "opml" or root.findtext("head/status") != "200" or body is None:
        raise OSError("Réponse TuneIn invalide.")

    results = {}
    for outline in body.iter("outline"):
        station_id = outline.get("guide_id", "")
        name = outline.get("text", "").strip()
        if outline.get("type") != "audio" or not re.fullmatch(r"s[0-9]+", station_id) or not name:
            continue
        name_words = _name_words(name)
        normalized_name = " ".join(name_words)
        if all(word in normalized_name for word in words):
            station = {"name": name[:100], "url": f"tunein:{station_id}",
                       "description": outline.get("subtext", "").strip()[:160]}
            results.setdefault(station_id, (name_words != words, station))
    return [station for _, station in sorted(results.values(), key=lambda result: result[0])[:20]]
