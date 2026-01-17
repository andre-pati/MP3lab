import requests
from io import BytesIO
from PIL import Image

MB_HEADERS = {
    "User-Agent": "MP3LabAudioConverter/1.0 (youtube-first)"
}

def search_cover(artist: str, title: str) -> Image.Image | None:
    if not artist or not title:
        return None

    try:
        query = f'artist:"{artist}" AND recording:"{title}"'
        r = requests.get(
            "https://musicbrainz.org/ws/2/recording/",
            params={"query": query, "fmt": "json", "limit": 1},
            headers=MB_HEADERS,
            timeout=8,
        )
        r.raise_for_status()

        recs = r.json().get("recordings")
        if not recs:
            return None

        releases = recs[0].get("releases")
        if not releases:
            return None

        rid = releases[0]["id"]

        img = requests.get(
            f"https://coverartarchive.org/release/{rid}/front",
            timeout=8,
        )
        img.raise_for_status()

        return Image.open(BytesIO(img.content))

    except Exception:
        return None
