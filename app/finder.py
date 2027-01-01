import asyncio
import base64
import html
import json
import math
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, quote_plus, unquote, urlencode, urljoin, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS

from app.config import logger


def _get_finder_config_file() -> Path:
    env_val = os.getenv("STATE_FILE")
    if env_val:
        return Path(env_val).parent / "finder_config.json"
    if Path("/data").is_dir() and os.access("/data", os.W_OK):
        return Path("/data/finder_config.json")
    return Path(__file__).resolve().parent.parent / "data" / "finder_config.json"


CONFIG_FILE = _get_finder_config_file()
CONFIG_BACKUP_FILE = CONFIG_FILE.with_name(f"{CONFIG_FILE.name}.bak")
_TRAWL_SEMAPHORE = threading.Semaphore(2)

AVAILABLE_ENGINES: List[Tuple[str, str]] = [
    ("duckduckgo", "DuckDuckGo"),
    ("brave", "Brave"),
    ("bing", "Bing"),
    ("yandex", "Yandex"),
    ("google", "Google"),
    ("yahoo", "Yahoo"),
    ("mojeek", "Mojeek"),
    ("lite", "DDG Lite"),
]
ENGINE_LABELS: Dict[str, str] = dict(AVAILABLE_ENGINES)

DEFAULT_TRACKERS: List[str] = [
    "udp://tracker.opentrackr.org:1337/announce",
    "udp://open.stealth.si:80/announce",
    "udp://tracker.torrent.eu.org:451/announce",
    "udp://tracker.bittor.pw:1337/announce",
    "udp://public.popcorn-tracker.org:6969/announce",
    "udp://tracker.dler.org:6969/announce",
    "udp://exodus.desync.com:6969/announce",
    "udp://open.demonii.com:1337/announce",
]

DEFAULT_FINDER_CONFIG: Dict[str, Any] = {
    "search_mode": "torrent",
    "site_filter": "rapidgator.net",
    "rss_feeds": "",
    "torrent_sources": os.getenv("OMNISYM_TORRENT_SOURCES", "").strip(),
    "trawl_url": os.getenv("TRAWL_URL", "http://127.0.0.1:8191/v1"),
    "engines": ["lite", "yahoo", "yandex", "brave"],
    "safesearch": "off",
    "region": "fr-fr",
    "max_results": 25,
    "max_pages_to_scrape": 18,
    "min_similarity": 10,
    "verify_links": True,
    "timeout": 8,
    "max_workers": 8,
    "user_agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}

NOISE_WORDS: Set[str] = {
    "download", "file", "fast", "and", "secure", "rapidgator", "net",
    "http", "https", "www", "html", "rar", "zip", "mp4", "mkv", "avi",
    "1080p", "720p", "2160p", "4k", "xxx", "ktr", "torrent", "magnet",
    "free", "online", "watch", "full", "hd"
}

DIRECT_HOSTER_DOMAINS: Set[str] = {
    "rapidgator.net",
    "rg.to",
    "1fichier.com",
    "turbobit.net",
    "nitroflare.com",
    "ddownload.com",
    "katfile.com",
    "uploadgig.com",
    "fikper.com",
    "filejoker.net",
    "mega.nz",
    "mediafire.com",
    "mexashare.com",
    "hitfile.net",
    "keep2share.cc",
    "k2s.cc",
    "tezfiles.com",
}

_HOSTER_URL_PATTERN = re.compile(
    r"https?://(?:[\w-]+\.)*(?:"
    + "|".join(re.escape(d) for d in sorted(DIRECT_HOSTER_DOMAINS, key=len, reverse=True))
    + r")/[^\s\"'<>]+",
    flags=re.I,
)


def parse_site_domains(site_filter: str) -> List[str]:
    """Découpe une liste de domaines séparés par virgules/espaces en noms d'hôtes normalisés."""
    domains: List[str] = []
    for part in re.split(r"[,;\s]+", site_filter or ""):
        dom = part.strip().lower()
        if not dom:
            continue
        if dom.startswith("site:"):
            dom = dom[5:].strip()
        if "://" in dom:
            dom = urlparse(dom).netloc.lower()
        else:
            dom = dom.split("/", 1)[0]
        dom = dom.lstrip(".")
        if dom.startswith("www."):
            dom = dom[4:]
        if dom and dom not in domains:
            domains.append(dom)
    return domains


def _url_matches_domain(url: str, domain: str) -> bool:
    dom = domain.lower().lstrip(".")
    if dom.startswith("www."):
        dom = dom[4:]
    try:
        host = urlparse(url).netloc.lower()
        if ":" in host:
            host = host.split(":", 1)[0]
    except Exception:
        host = ""
    if not host:
        return dom in url.lower()
    if host == dom or host.endswith("." + dom):
        return True
    if dom == "rapidgator.net" and (host == "rg.to" or host.endswith(".rg.to")):
        return True
    return False


def _is_direct_hoster_url(url: str) -> bool:
    if re.search(r"^https?://(?:www\.)?(?:k2s\.cc|keep2share\.cc)/preview/", url, flags=re.I):
        return False
    return any(_url_matches_domain(url, hd) for hd in DIRECT_HOSTER_DOMAINS)


def extract_direct_links_from_text(text: str) -> Tuple[List[str], List[str]]:
    """Extrait d'un texte brut (extrait moteur ou HTML) les URL d'hébergeurs directs et magnets complets."""
    if not text:
        return [], []
    clean_text = html.unescape(text)
    hosters: List[str] = []
    for raw_u in _HOSTER_URL_PATTERN.findall(clean_text):
        u = raw_u.rstrip(".,;:)]\"'<>")
        if u and u not in hosters:
            hosters.append(u)
    magnets: List[str] = []
    for raw_m in re.findall(r"""magnet:\?xt=urn:btih:[a-zA-Z0-9]{32,40}[^\s"'<>]*""", clean_text, flags=re.I):
        m = enrich_magnet_trackers(raw_m.rstrip(".,;:)]\"'<>"))
        if m and m not in magnets:
            magnets.append(m)
    return hosters, magnets


def load_finder_config() -> Dict[str, Any]:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                merged = dict(DEFAULT_FINDER_CONFIG)
                merged.update(data)
                if merged.get("region") == "wt-wt":
                    merged["region"] = "fr-fr"
                if not merged.get("engines"):
                    merged["engines"] = list(DEFAULT_FINDER_CONFIG["engines"])
                if not str(merged.get("torrent_sources") or "").strip():
                    merged["torrent_sources"] = os.getenv("OMNISYM_TORRENT_SOURCES", "").strip()
                return merged
        except Exception as exc:
            logger.warning(f"Impossible de lire finder_config.json: {exc}")
    return dict(DEFAULT_FINDER_CONFIG)


def save_finder_config(cfg: Dict[str, Any]) -> None:
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists() and CONFIG_FILE.stat().st_size > 0:
        try:
            raw_existing = CONFIG_FILE.read_text(encoding="utf-8")
            parsed_existing = json.loads(raw_existing)
            if isinstance(parsed_existing, dict) and parsed_existing:
                CONFIG_BACKUP_FILE.write_text(raw_existing, encoding="utf-8")
        except Exception as exc:
            logger.warning(f"Impossible de sauvegarder finder_config.json.bak: {exc}")
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def restore_finder_config_backup() -> Optional[Dict[str, Any]]:
    if not CONFIG_BACKUP_FILE.exists() or CONFIG_BACKUP_FILE.stat().st_size == 0:
        return None
    try:
        raw_backup = CONFIG_BACKUP_FILE.read_text(encoding="utf-8")
        parsed_backup = json.loads(raw_backup)
        if not isinstance(parsed_backup, dict) or not parsed_backup:
            return None
        merged = dict(DEFAULT_FINDER_CONFIG)
        merged.update(parsed_backup)
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=2, ensure_ascii=False)
        return merged
    except Exception as exc:
        logger.warning(f"Impossible de restaurer finder_config.json.bak: {exc}")
        return None


def normalize_btih(raw_hash: str) -> str:
    raw_hash = raw_hash.strip()
    if len(raw_hash) == 32:
        try:
            return base64.b32decode(raw_hash.upper()).hex().lower()
        except Exception:
            return raw_hash.lower()
    return raw_hash.lower()


def extract_btih_from_magnet(magnet_url: str) -> str:
    m = re.search(r"xt=urn:btih:([a-zA-Z0-9]{32,40})", magnet_url, flags=re.I)
    if m:
        return normalize_btih(m.group(1))
    return ""


def parse_magnet_name(magnet_url: str) -> str:
    try:
        qs = parse_qs(urlparse(magnet_url).query)
        dn = qs.get("dn", [""])[0]
        return unquote(dn).replace("+", " ").strip()
    except Exception:
        return ""


def build_magnet(btih: str, display_name: str = "") -> str:
    btih = normalize_btih(btih)
    magnet = f"magnet:?xt=urn:btih:{btih}"
    if display_name:
        magnet += f"&dn={quote_plus(display_name)}"
    for tr in DEFAULT_TRACKERS:
        magnet += f"&tr={quote_plus(tr)}"
    return magnet


def enrich_magnet_trackers(magnet_url: str) -> str:
    magnet_url = html.unescape(magnet_url).strip()
    if "&tr=" not in magnet_url.lower():
        for tr in DEFAULT_TRACKERS[:5]:
            magnet_url += f"&tr={quote_plus(tr)}"
    return magnet_url


def canonical_url_key(url: str) -> str:
    if url.lower().startswith("magnet:?"):
        btih = extract_btih_from_magnet(url)
        if btih:
            return f"btih:{btih}"
    m = re.search(r"(?:rapidgator\.net|rg\.to)/file/([a-f0-9]{16,64})", url, flags=re.I)
    if m:
        return f"rg:{m.group(1).lower()}"
    return url.strip().rstrip("/").lower()


def extract_filename_from_url(url: str) -> str:
    if url.lower().startswith("magnet:?"):
        return parse_magnet_name(url)
    path = unquote(urlparse(url).path).strip("/")
    parts = path.split("/")
    if len(parts) >= 3 and parts[0].lower() == "file":
        name = re.sub(r"\.html?$", "", parts[2], flags=re.I)
        return name.replace("_", " ")
    if parts and parts[-1].lower().endswith(".torrent"):
        return re.sub(r"\.torrent$", "", parts[-1], flags=re.I).replace("_", " ").replace(".", " ")
    return ""


def normalize_text(text: str) -> str:
    text = unquote(text or "").lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = [t for t in text.split() if t not in NOISE_WORDS and len(t) > 1]
    return " ".join(tokens)


def compute_similarity(query: str, candidate: str) -> int:
    q_norm = normalize_text(query)
    c_norm = normalize_text(candidate)
    if not q_norm or not c_norm:
        return 0

    q_tokens = set(q_norm.split())
    c_tokens = set(c_norm.split())

    token_coverage = len(q_tokens & c_tokens) / len(q_tokens) if q_tokens else 0.0
    seq_ratio = SequenceMatcher(None, q_norm, c_norm).ratio()

    score = (0.70 * token_coverage) + (0.30 * seq_ratio)
    return min(100, round(score * 100))


def _run_ddgs_call(backend: str, full_query: str, safesearch: str, region: str, max_results: int) -> List[Dict[str, Any]]:
    found = []
    with DDGS() as ddgs:
        raw = ddgs.text(
            full_query,
            region=region,
            safesearch=safesearch,
            max_results=max_results,
            backend=backend,
        )
        for item in raw or []:
            url = (item.get("href") or item.get("url") or "").strip()
            if not url:
                continue
            found.append({
                "url": url,
                "title": item.get("title", ""),
                "snippet": item.get("body", ""),
            })
    return found


def query_single_engine(
    backend: str,
    full_query: str,
    safesearch: str,
    region: str,
    max_results: int,
) -> Tuple[str, List[Dict[str, Any]], str]:
    last_error = ""
    for attempt in range(2):
        try:
            found = _run_ddgs_call(backend, full_query, safesearch, region, max_results)
            return backend, found, ""
        except Exception as exc:
            last_error = str(exc)
            if attempt == 0:
                time.sleep(0.8)

    if backend == "duckduckgo":
        try:
            found = _run_ddgs_call("lite", full_query, safesearch, region, max_results)
            return backend, found, ""
        except Exception as exc:
            last_error = str(exc)

    return backend, [], last_error


def run_parallel_engine_queries(
    queries: List[str],
    engines: List[str],
    safesearch: str,
    region: str,
    max_results: int,
) -> Tuple[List[Dict[str, Any]], Dict[str, int], Dict[str, str]]:
    safe_region = "fr-fr" if not region or region == "wt-wt" else region.strip()
    active_engines = [e for e in engines if e in ENGINE_LABELS] or ["lite"]

    merged_pages: Dict[str, Dict[str, Any]] = {}
    engine_counts: Dict[str, int] = {ENGINE_LABELS[e]: 0 for e in active_engines}
    engine_errors: Dict[str, str] = {}

    tasks = [(backend, q) for backend in active_engines for q in queries]

    with ThreadPoolExecutor(max_workers=min(3, max(1, len(tasks)))) as executor:
        futures = [
            executor.submit(query_single_engine, backend, q, safesearch, safe_region, max_results)
            for backend, q in tasks
        ]
        for fut in as_completed(futures):
            backend, items, err = fut.result()
            label = ENGINE_LABELS.get(backend, backend)
            engine_counts[label] = engine_counts.get(label, 0) + len(items)
            if err and engine_counts[label] == 0:
                engine_errors[label] = err
            elif engine_counts[label] > 0 and label in engine_errors:
                del engine_errors[label]

            for item in items:
                key = canonical_url_key(item["url"])
                if key not in merged_pages:
                    item["engines"] = [label]
                    merged_pages[key] = item
                else:
                    existing = merged_pages[key]
                    if label not in existing["engines"]:
                        existing["engines"].append(label)
                    if len(item["url"]) > len(existing["url"]):
                        existing["url"] = item["url"]
                    if len(item.get("title", "")) > len(existing.get("title", "")):
                        existing["title"] = item["title"]
                    if len(item.get("snippet", "")) > len(existing.get("snippet", "")):
                        existing["snippet"] = item["snippet"]

    return list(merged_pages.values()), engine_counts, engine_errors


def extract_torrents_from_page(page_item: Dict[str, Any], query: str, timeout: int, user_agent: str) -> List[Dict[str, Any]]:
    page_url = page_item["url"]
    engines = page_item.get("engines", [])
    page_title = page_item.get("title", "")
    extracted = []

    if page_url.lower().startswith("magnet:?"):
        clean_mag = enrich_magnet_trackers(page_url)
        extracted.append({
            "url": clean_mag,
            "kind": "magnet",
            "detected_name": parse_magnet_name(clean_mag) or page_title or "Magnet",
            "title": page_title,
            "snippet": page_item.get("snippet", ""),
            "engines": engines,
            "source_url": "" if page_item.get("is_private") else page_url,
            "alive": True,
            "verified": True,
            "status": "Magnet OK",
        })
        return extracted

    if re.search(r"\.torrent(?:\?|$)", page_url, flags=re.I):
        extracted.append({
            "url": page_url,
            "kind": "torrent",
            "detected_name": extract_filename_from_url(page_url) or page_title,
            "title": page_title,
            "snippet": page_item.get("snippet", ""),
            "engines": engines,
            "source_url": page_url,
        })
        return extracted

    is_private = bool(page_item.get("is_private"))
    if is_private:
        src_host = urlparse(page_url).netloc.lower()
        priv_snippet = page_item.get("snippet") or (f"Trouvé sur : {page_url}" if src_host else "Source torrent personnelle")
    else:
        priv_snippet = ""

    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
    }

    try:
        resp = requests.get(page_url, headers=headers, timeout=timeout, allow_redirects=True)
        if resp.status_code >= 400:
            return []

        raw_html = resp.text
        soup = BeautifulSoup(raw_html, "html.parser")
        real_title = soup.title.string.strip() if (soup.title and soup.title.string) else page_title

        seen_hashes = set()

        magnet_matches = re.findall(
            r"""magnet:\?xt=urn:btih:[a-zA-Z0-9]{32,40}[^\s"'<>]*""",
            raw_html,
            flags=re.I,
        )
        for raw_mag in magnet_matches:
            clean_mag = enrich_magnet_trackers(raw_mag)
            btih = extract_btih_from_magnet(clean_mag)
            if not btih or btih in seen_hashes:
                continue
            seen_hashes.add(btih)
            mag_name = parse_magnet_name(clean_mag) or real_title or f"Magnet {btih[:10]}"
            extracted.append({
                "url": clean_mag,
                "kind": "magnet",
                "detected_name": mag_name,
                "title": real_title,
                "snippet": priv_snippet if is_private else f"Trouvé sur : {page_url}",
                "engines": engines,
                "source_url": page_url,
                "alive": True,
                "verified": True,
                "status": "Magnet OK",
            })

        seen_torrents = set()
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"].strip()
            if re.search(r"\.torrent(?:\?|$)", href, flags=re.I):
                full_torrent_url = urljoin(page_url, href)
                if full_torrent_url in seen_torrents:
                    continue
                seen_torrents.add(full_torrent_url)
                link_text = a_tag.get_text(" ", strip=True)
                t_name = extract_filename_from_url(full_torrent_url) or link_text or real_title
                extracted.append({
                    "url": full_torrent_url,
                    "kind": "torrent",
                    "detected_name": t_name,
                    "title": real_title,
                    "snippet": priv_snippet if is_private else f"Trouvé sur : {page_url}",
                    "engines": engines,
                    "source_url": page_url,
                })

        if not extracted:
            hash_matches = re.findall(
                r"(?:info[\s_-]*hash|btih|hash)[^a-fA-F0-9]{0,20}([a-fA-F0-9]{40})\b",
                raw_html,
                flags=re.I,
            )
            for h in hash_matches:
                btih = h.lower()
                if btih in seen_hashes:
                    continue
                seen_hashes.add(btih)
                guess_name = real_title or query
                rebuilt_mag = build_magnet(btih, guess_name)
                extracted.append({
                    "url": rebuilt_mag,
                    "kind": "magnet",
                    "detected_name": guess_name,
                    "title": real_title,
                    "snippet": priv_snippet if is_private else f"InfoHash reconstruit depuis : {page_url}",
                    "engines": engines,
                    "source_url": page_url,
                    "alive": True,
                    "verified": True,
                    "status": "Hash -> Magnet",
                })

    except Exception:
        return []

    return extracted


def check_link(item: Dict[str, Any], timeout: int, user_agent: str) -> Dict[str, Any]:
    if item.get("kind") == "source_page":
        item["alive"] = True
        item["verified"] = True
        return item

    url = item["url"]
    if url.lower().startswith("magnet:?"):
        item["alive"] = True
        item["status"] = item.get("status") or "Magnet OK"
        return item

    url_name = extract_filename_from_url(url)
    if url_name and not item.get("detected_name"):
        item["detected_name"] = url_name

    headers = {
        "User-Agent": user_agent,
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
    }
    try:
        resp = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True, stream=True)
        if resp.status_code in (404, 410):
            item["alive"] = False
            item["status"] = f"HTTP {resp.status_code}"
            return item

        if resp.status_code in (403, 429, 503):
            item["alive"] = True
            item["status"] = f"Protégé (HTTP {resp.status_code})"
            return item

        if resp.status_code >= 400:
            item["alive"] = False
            item["status"] = f"HTTP {resp.status_code}"
            return item

        if item.get("kind") == "torrent" or re.search(r"\.torrent(?:\?|$)", url, flags=re.I):
            chunk = next(resp.iter_content(chunk_size=512), b"")
            ctype = resp.headers.get("Content-Type", "").lower()
            if chunk.startswith(b"d8:announce") or chunk.startswith(b"d13:announce") or "bittorrent" in ctype or "octet-stream" in ctype:
                item["alive"] = True
                item["status"] = "Torrent OK"
            else:
                item["alive"] = True
                item["status"] = "Lien .torrent"
            return item

        html_text = resp.text
        html_lower = html_text.lower()
        dead_markers = [
            "file not found",
            "error 404",
            "file was deleted",
            "the file you are looking for is not found",
            "this file has been removed",
        ]
        if any(marker in html_lower for marker in dead_markers):
            item["alive"] = False
            item["status"] = "Fichier supprimé"
            return item

        soup = BeautifulSoup(html_text, "html.parser")
        if soup.title and soup.title.string:
            page_title = soup.title.string.strip()
            page_title = re.sub(r"^Download file\s+", "", page_title, flags=re.I)
            page_title = re.sub(r"\s*-\s*Rapidgator\.net.*$", "", page_title, flags=re.I)
            if page_title and "rapidgator" not in page_title.lower() and "just a moment" not in page_title.lower():
                item["detected_name"] = page_title

        item["alive"] = True
        item["status"] = "OK"
        return item

    except requests.Timeout:
        item["alive"] = False
        item["status"] = "Timeout"
        return item
    except Exception as exc:
        item["alive"] = False
        item["status"] = f"Erreur ({type(exc).__name__})"
        return item


def _detect_cloudflare_or_block(status_code: int, html_text: str = "") -> Optional[str]:
    lower = (html_text or "").lower()
    cf_markers = (
        "just a moment...",
        "attention required! | cloudflare",
        "challenges.cloudflare.com",
        "cf-browser-verification",
        "/cdn-cgi/styles/cf.errors.css",
    )
    is_cf = any(m in lower for m in cf_markers)
    if is_cf:
        return f"Protégé Cloudflare (HTTP {status_code})" if status_code >= 400 else "Protégé Cloudflare"
    if status_code in (403, 429, 503):
        return f"Accès protégé (HTTP {status_code})"
    if status_code >= 400:
        return f"HTTP {status_code}"
    return None


def _fetch_html_via_trawl(page_url: str, trawl_url: str, max_timeout_sec: int = 45) -> Tuple[Optional[str], Optional[str]]:
    """Récupère le HTML rendu d'une page via l'instance locale Trawl."""
    if not trawl_url:
        return None, None
    payload = {
        "cmd": "request.get",
        "url": page_url,
        "maxTimeout": max_timeout_sec * 1000,
    }
    try:
        with _TRAWL_SEMAPHORE:
            resp = requests.post(trawl_url, json=payload, timeout=max_timeout_sec + 10)
        if resp.status_code >= 400:
            return None, f"Trawl HTTP {resp.status_code}"
        data = resp.json()
        if data.get("status") != "ok":
            return None, data.get("message") or "Échec Trawl"
        sol = data.get("solution") or {}
        sol_status = int(sol.get("status") or 200)
        raw_html = sol.get("response") or ""
        block = _detect_cloudflare_or_block(sol_status, raw_html)
        if block:
            return None, block
        if not raw_html:
            return None, "Réponse Trawl vide"
        return raw_html, None
    except Exception as exc:
        logger.debug(f"Trawl fallback échoué pour {page_url}: {exc}")
        return None, f"Trawl ({type(exc).__name__})"


def _make_source_page_item(page_item: Dict[str, Any], status_label: str, title: Optional[str] = None) -> Dict[str, Any]:
    page_url = page_item["url"]
    return {
        "url": page_url,
        "kind": "source_page",
        "is_source_page": True,
        "source_origin": page_item.get("source_origin", ""),
        "thumbnail": page_item.get("thumbnail", ""),
        "detected_name": (title or page_item.get("title") or page_url).strip(),
        "title": (title or page_item.get("title") or "").strip(),
        "snippet": page_item.get("snippet", ""),
        "engines": list(page_item.get("engines", [])),
        "source_url": page_url,
        "alive": True,
        "verified": True,
        "status": status_label,
    }


def _extract_links_from_html(
    raw_html: str,
    page_url: str,
    fallback_title: str,
    engines: List[str],
    thumbnail: str = "",
    source_origin: str = "",
) -> Tuple[List[Dict[str, Any]], str]:
    """Extrait les liens hébergeurs/torrents/magnets d'un HTML en priorisant #download."""
    soup = BeautifulSoup(raw_html, "html.parser")
    real_title = soup.title.string.strip() if (soup.title and soup.title.string) else fallback_title
    real_title = re.sub(r"\s*\|\s*NABLOG.*$", "", real_title, flags=re.I).strip() or fallback_title

    extracted: List[Dict[str, Any]] = []
    seen_keys: Set[str] = set()

    dl_container = soup.find("div", id="download")
    scopes = [dl_container, soup] if dl_container is not None else [soup]

    for scope in scopes:
        for a_tag in scope.find_all("a", href=True):
            href = urljoin(page_url, a_tag["href"].strip())
            if _is_direct_hoster_url(href):
                k = canonical_url_key(href)
                if k not in seen_keys:
                    seen_keys.add(k)
                    link_txt = a_tag.get_text(" ", strip=True)
                    extracted.append({
                        "url": href,
                        "kind": "hoster",
                        "source_origin": source_origin,
                        "thumbnail": thumbnail,
                        "detected_name": extract_filename_from_url(href) or real_title or link_txt or href,
                        "title": real_title,
                        "snippet": f"Trouvé sur : {page_url}",
                        "engines": engines,
                        "source_url": page_url,
                    })
            elif re.search(r"\.torrent(?:\?|$)", href, flags=re.I):
                k = canonical_url_key(href)
                if k not in seen_keys:
                    seen_keys.add(k)
                    link_txt = a_tag.get_text(" ", strip=True)
                    extracted.append({
                        "url": href,
                        "kind": "torrent",
                        "source_origin": source_origin,
                        "thumbnail": thumbnail,
                        "detected_name": extract_filename_from_url(href) or link_txt or real_title,
                        "title": real_title,
                        "snippet": f"Trouvé sur : {page_url}",
                        "engines": engines,
                        "source_url": page_url,
                    })

        scope_html = str(scope)
        html_hosters, html_magnets = extract_direct_links_from_text(scope_html)
        for u in html_hosters:
            k = canonical_url_key(u)
            if k not in seen_keys:
                seen_keys.add(k)
                extracted.append({
                    "url": u,
                    "kind": "hoster",
                    "source_origin": source_origin,
                    "thumbnail": thumbnail,
                    "detected_name": extract_filename_from_url(u) or real_title or u,
                    "title": real_title,
                    "snippet": f"Trouvé sur : {page_url}",
                    "engines": engines,
                    "source_url": page_url,
                })
        for m in html_magnets:
            k = canonical_url_key(m)
            if k not in seen_keys:
                seen_keys.add(k)
                extracted.append({
                    "url": m,
                    "kind": "magnet",
                    "source_origin": source_origin,
                    "thumbnail": thumbnail,
                    "detected_name": parse_magnet_name(m) or real_title or "Magnet",
                    "title": real_title,
                    "snippet": f"Trouvé sur : {page_url}",
                    "engines": engines,
                    "source_url": page_url,
                    "alive": True,
                    "verified": True,
                    "status": "Magnet OK",
                })

        if extracted and scope is dl_container:
            break

    return extracted, real_title


def extract_from_source_page(
    page_item: Dict[str, Any],
    query: str,
    timeout: int,
    user_agent: str,
    trawl_url: str = "",
) -> List[Dict[str, Any]]:
    """
    Analyse une page issue d'une recherche site:<source> ou d'un flux RSS :
    - Cas 1 : extrait les liens DDL/magnets/torrents depuis l'extrait, le HTML direct ou via Trawl.
    - Cas 2 : si la page reste inaccessible ou sans lien, retourne la page source cliquable.
    """
    page_url = page_item["url"]
    engines = list(page_item.get("engines", []))
    page_title = (page_item.get("title") or "").strip()
    snippet = page_item.get("snippet") or ""
    thumbnail = page_item.get("thumbnail") or ""
    source_origin = page_item.get("source_origin") or ""

    if page_url.lower().startswith("magnet:?") or _is_direct_hoster_url(page_url):
        kind = "magnet" if page_url.lower().startswith("magnet:?") else "hoster"
        return [{
            "url": enrich_magnet_trackers(page_url) if kind == "magnet" else page_url,
            "kind": kind,
            "source_origin": source_origin,
            "thumbnail": thumbnail,
            "detected_name": extract_filename_from_url(page_url) or page_title or page_url,
            "title": page_title,
            "snippet": snippet,
            "engines": engines,
            "source_url": page_url,
        }]

    extracted: List[Dict[str, Any]] = []
    seen_keys: Set[str] = set()

    snip_hosters, snip_magnets = extract_direct_links_from_text(f"{page_title} {snippet}")
    for u in snip_hosters:
        k = canonical_url_key(u)
        if k not in seen_keys:
            seen_keys.add(k)
            extracted.append({
                "url": u,
                "kind": "hoster",
                "source_origin": source_origin,
                "thumbnail": thumbnail,
                "detected_name": extract_filename_from_url(u) or page_title or u,
                "title": page_title,
                "snippet": f"Extrait moteur depuis : {page_url}",
                "engines": engines,
                "source_url": page_url,
            })
    for m in snip_magnets:
        k = canonical_url_key(m)
        if k not in seen_keys:
            seen_keys.add(k)
            extracted.append({
                "url": m,
                "kind": "magnet",
                "source_origin": source_origin,
                "thumbnail": thumbnail,
                "detected_name": parse_magnet_name(m) or page_title or "Magnet",
                "title": page_title,
                "snippet": f"Extrait moteur depuis : {page_url}",
                "engines": engines,
                "source_url": page_url,
                "alive": True,
                "verified": True,
                "status": "Magnet OK",
            })

    if extracted:
        return extracted

    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
    }

    raw_html = ""
    block_reason: Optional[str] = None

    try:
        resp = requests.get(page_url, headers=headers, timeout=timeout, allow_redirects=True)
        raw_html = resp.text or ""
        block_reason = _detect_cloudflare_or_block(resp.status_code, raw_html)
    except Exception as exc:
        block_reason = f"Accès direct impossible ({type(exc).__name__})"

    if block_reason and trawl_url:
        trawl_html, trawl_err = _fetch_html_via_trawl(page_url, trawl_url, max_timeout_sec=45)
        if trawl_html:
            raw_html = trawl_html
            block_reason = None
        elif trawl_err:
            block_reason = trawl_err

    if block_reason or not raw_html:
        return [_make_source_page_item(page_item, block_reason or "Page source")]

    extracted, real_title = _extract_links_from_html(
        raw_html=raw_html,
        page_url=page_url,
        fallback_title=page_title,
        engines=engines,
        thumbnail=thumbnail,
        source_origin=source_origin,
    )

    if extracted:
        return extracted
    return [_make_source_page_item(page_item, "Page source", real_title)]


def parse_rss_feeds_list(rss_feeds: str) -> List[str]:
    """Découpe une liste d'URLs de flux RSS séparées par des virgules ou retours à la ligne."""
    urls: List[str] = []
    for part in re.split(r"[,\r\n;]+", rss_feeds or ""):
        u = part.strip()
        if not u:
            continue
        if u.lower().startswith(("http://", "https://")) and u not in urls:
            urls.append(u)
    return urls


def _build_rss_page_urls(base_url: str, max_pages: int = 3) -> List[str]:
    """Génère la page 1 puis ?paged=2, ?paged=3 d'un flux RSS standard."""
    urls = [base_url]
    try:
        parsed = urlparse(base_url)
        qs = parse_qs(parsed.query, keep_blank_values=True)
        for p in range(2, max_pages + 1):
            qs_copy = dict(qs)
            qs_copy["paged"] = [str(p)]
            new_query = urlencode(qs_copy, doseq=True)
            urls.append(urlunparse(parsed._replace(query=new_query)))
    except Exception:
        pass
    return urls


def _rss_title_matches(query: str, title: str) -> bool:
    """Filtre un titre RSS selon les mots-clés de la requête."""
    if not title:
        return False
    q_tokens = [t for t in re.findall(r"[a-z0-9]+", unquote(query or "").lower()) if len(t) > 1]
    t_tokens = set(re.findall(r"[a-z0-9]+", unquote(title).lower()))
    if not q_tokens:
        return True
    matched = sum(1 for t in q_tokens if t in t_tokens)
    if len(q_tokens) <= 2:
        return matched == len(q_tokens)
    needed = max(2, math.ceil(0.70 * len(q_tokens)))
    return matched >= needed or compute_similarity(query, title) >= 55


def _extract_rss_thumbnail(item_el: Optional[ET.Element], content_html: str, desc_html: str, base_url: str) -> str:
    """Extrait l'URL d'une miniature depuis <content:encoded>, <description> ou les balises media/enclosure."""
    if item_el is not None:
        for child in item_el:
            tag_l = child.tag.lower()
            if tag_l.endswith("thumbnail") or tag_l.endswith("content") or tag_l.endswith("enclosure"):
                attr_url = (child.attrib.get("url") or "").strip()
                attr_type = (child.attrib.get("type") or "").lower()
                attr_med = (child.attrib.get("medium") or "").lower()
                if attr_url and (tag_l.endswith("thumbnail") or attr_med == "image" or attr_type.startswith("image/")):
                    full_u = urljoin(base_url, attr_url)
                    if full_u.lower().startswith(("http://", "https://")):
                        return full_u

    combined_html = html.unescape(f"{content_html or ''}\n{desc_html or ''}")
    if combined_html.strip():
        try:
            soup = BeautifulSoup(combined_html, "html.parser")
            for img in soup.find_all("img"):
                w = str(img.get("width") or "").strip()
                h = str(img.get("height") or "").strip()
                if w == "1" or h == "1":
                    continue
                src = str(img.get("src") or img.get("data-src") or img.get("data-lazy-src") or "").strip()
                if not src or src.startswith("data:"):
                    continue
                full_u = urljoin(base_url, src)
                if full_u.lower().startswith(("http://", "https://")):
                    return full_u
        except Exception:
            pass
    return ""


def _parse_rss_xml_items(raw_xml: str) -> List[Dict[str, Any]]:
    """Parse les <item> d'un flux RSS standard XML (ET avec repli BeautifulSoup)."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw_xml or "")
    parsed_items: List[Dict[str, Any]] = []
    try:
        root = ET.fromstring(cleaned)
        for item_el in root.findall(".//item"):
            title = ""
            link = ""
            guid = ""
            desc = ""
            content = ""
            for child in item_el:
                tag_l = child.tag.lower()
                txt = (child.text or "").strip()
                if tag_l == "title":
                    title = txt
                elif tag_l == "link":
                    link = txt
                elif tag_l == "guid":
                    guid = txt
                elif tag_l == "description":
                    desc = txt
                elif tag_l.endswith("}encoded") or tag_l == "encoded":
                    content = txt
            parsed_items.append({
                "el": item_el,
                "title": html.unescape(title),
                "link": (link or (guid if guid.lower().startswith(("http://", "https://")) else "")).strip(),
                "description": desc,
                "content": content,
            })
        return parsed_items
    except ET.ParseError:
        pass

    try:
        soup = BeautifulSoup(cleaned, "html.parser")
        for item_tag in soup.find_all("item"):
            title_t = item_tag.find("title")
            link_t = item_tag.find("link")
            guid_t = item_tag.find("guid")
            desc_t = item_tag.find("description")
            cont_t = item_tag.find(lambda tag: tag.name and tag.name.lower() in ("content:encoded", "encoded"))
            link_val = link_t.get_text(strip=True) if link_t else ""
            if not link_val and link_t and link_t.next_sibling:
                cand = str(link_t.next_sibling).strip()
                if cand.lower().startswith(("http://", "https://")):
                    link_val = cand
            if not link_val and guid_t:
                g = guid_t.get_text(strip=True)
                if g.lower().startswith(("http://", "https://")):
                    link_val = g
            parsed_items.append({
                "el": None,
                "title": html.unescape(title_t.get_text(" ", strip=True) if title_t else ""),
                "link": link_val,
                "description": desc_t.decode_contents() if desc_t else "",
                "content": cont_t.decode_contents() if cont_t else "",
            })
    except Exception:
        pass
    return parsed_items


def fetch_and_parse_rss_feed(
    feed_url: str,
    query: str,
    timeout: int,
    user_agent: str,
    max_pages: int = 3,
) -> Tuple[List[Dict[str, Any]], Optional[str], int]:
    """
    Interroge un flux RSS XML public (page 1 et ?paged=2, ?paged=3 si disponibles)
    et filtre localement les <item> correspondant aux mots-clés de query.
    """
    headers = {
        "User-Agent": user_agent,
        "Accept": "application/rss+xml, application/xml, text/xml, */*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
    }
    feed_host = urlparse(feed_url).netloc.lower() or "RSS"
    engine_lbl = f"RSS ({feed_host})"
    results: List[Dict[str, Any]] = []
    pages_fetched = 0

    for page_idx, page_url in enumerate(_build_rss_page_urls(feed_url, max_pages=max_pages), start=1):
        try:
            resp = requests.get(page_url, headers=headers, timeout=timeout, allow_redirects=True)
        except Exception as exc:
            if page_idx == 1:
                return [], f"Erreur réseau ({type(exc).__name__})", pages_fetched
            break

        raw_text = resp.text or ""
        block_reason = _detect_cloudflare_or_block(resp.status_code, raw_text)
        if block_reason:
            if page_idx == 1:
                return [], block_reason, pages_fetched
            break

        items = _parse_rss_xml_items(raw_text)
        pages_fetched += 1
        if not items:
            if page_idx == 1 and "<rss" not in raw_text.lower() and "<feed" not in raw_text.lower():
                return [], "Réponse non-XML", pages_fetched
            break

        for it in items:
            title = it["title"]
            link = it["link"]
            if not link or not _rss_title_matches(query, title):
                continue

            content_html = it["content"]
            desc_html = it["description"]
            thumb = _extract_rss_thumbnail(it["el"], content_html, desc_html, link)

            raw_text_snippet = BeautifulSoup(desc_html or content_html or "", "html.parser").get_text(" ", strip=True)
            clean_snippet = re.sub(r"\s+", " ", raw_text_snippet).strip()
            if len(clean_snippet) > 240:
                clean_snippet = clean_snippet[:237] + "..."

            direct_hosters, direct_magnets = extract_direct_links_from_text(f"{content_html}\n{desc_html}")
            if direct_hosters or direct_magnets:
                for u in direct_hosters:
                    results.append({
                        "url": u,
                        "kind": "hoster",
                        "source_origin": "rss",
                        "thumbnail": thumb,
                        "detected_name": extract_filename_from_url(u) or title or u,
                        "title": title,
                        "snippet": clean_snippet or f"Flux RSS : {link}",
                        "engines": [engine_lbl],
                        "source_url": link,
                    })
                for m in direct_magnets:
                    results.append({
                        "url": m,
                        "kind": "magnet",
                        "source_origin": "rss",
                        "thumbnail": thumb,
                        "detected_name": parse_magnet_name(m) or title or "Magnet",
                        "title": title,
                        "snippet": clean_snippet or f"Flux RSS : {link}",
                        "engines": [engine_lbl],
                        "source_url": link,
                        "alive": True,
                        "verified": True,
                        "status": "Magnet OK",
                    })
            else:
                results.append({
                    "url": link,
                    "kind": "source_page",
                    "is_source_page": True,
                    "source_origin": "rss",
                    "thumbnail": thumb,
                    "detected_name": title or link,
                    "title": title,
                    "snippet": clean_snippet or f"Article RSS : {feed_host}",
                    "engines": [engine_lbl],
                    "source_url": link,
                    "alive": True,
                    "verified": True,
                    "status": "Flux RSS",
                })

    return results, None, pages_fetched


def parse_torrent_sources(raw: str) -> List[str]:
    """Découpe une liste d'URLs/modèles de recherche torrent privés séparés par virgules ou retours à la ligne."""
    urls: List[str] = []
    for part in re.split(r"[,\r\n;]+", raw or ""):
        u = part.strip()
        if not u:
            continue
        if u.lower().startswith(("http://", "https://")) and u not in urls:
            urls.append(u)
    return urls


def _build_custom_torrent_search_url(template: str, query: str) -> str:
    """Remplace {query} dans un modèle d'URL de recherche torrent (encodage adapté chemin vs query string)."""
    from urllib.parse import quote
    clean_q = (query or "").strip()
    if "{raw_query}" in template:
        template = template.replace("{raw_query}", clean_q)
    if "{query}" in template:
        q_idx = template.find("?")
        placeholder_idx = template.find("{query}")
        encoded = quote_plus(clean_q) if (q_idx != -1 and placeholder_idx > q_idx) else quote(clean_q, safe="")
        return template.replace("{query}", encoded)
    if template.endswith(("=", "/")):
        encoded = quote_plus(clean_q) if "?" in template else quote(clean_q, safe="")
        return template + encoded
    sep = "&" if "?" in template else "?"
    return f"{template}{sep}s={quote_plus(clean_q)}"


_CUSTOM_TORRENT_NAV_SKIP = (
    "/signin", "/signup", "/login", "/register", "/logout",
    "/dmca", "/privacy", "/terms", "/contact", "/faq", "/about",
    "/home", "/trends", "/community", "/upload", "/u/", "/user/", "/profile/",
)


def fetch_custom_torrent_source_pages(
    template_url: str,
    query: str,
    timeout: int,
    user_agent: str,
    max_pages: int = 18,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[str]]:
    """
    Interroge directement une URL de recherche torrent privée configurée localement :
    retourne (liens_directs, pages_fiches_a_analyser, erreur).
    """
    search_url = _build_custom_torrent_search_url(template_url, query)
    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
    }
    try:
        resp = requests.get(search_url, headers=headers, timeout=timeout, allow_redirects=True)
    except Exception as exc:
        return [], [], f"Erreur réseau ({type(exc).__name__})"

    raw_html = resp.text or ""
    if resp.status_code >= 400:
        return [], [], f"HTTP {resp.status_code}"

    src_host = urlparse(search_url).netloc.lower() or "Source perso"
    priv_engines = [src_host]
    direct_items: List[Dict[str, Any]] = []
    seen_direct: Set[str] = set()

    for raw_mag in re.findall(r"""magnet:\?xt=urn:btih:[a-zA-Z0-9]{32,40}[^\s"'<>]*""", raw_html, flags=re.I):
        clean_mag = enrich_magnet_trackers(raw_mag)
        btih = extract_btih_from_magnet(clean_mag)
        if btih and btih not in seen_direct:
            seen_direct.add(btih)
            direct_items.append({
                "url": clean_mag,
                "kind": "magnet",
                "detected_name": parse_magnet_name(clean_mag) or query or f"Magnet {btih[:10]}",
                "title": parse_magnet_name(clean_mag) or query,
                "snippet": f"Trouvé sur : {search_url}",
                "engines": priv_engines,
                "source_url": search_url,
                "is_private": True,
                "alive": True,
                "verified": True,
                "status": "Magnet OK",
            })

    soup = BeautifulSoup(raw_html, "html.parser")
    base_parsed = urlparse(search_url)
    base_host = base_parsed.netloc.lower()
    cand_by_key: Dict[str, Dict[str, Any]] = {}

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "magnet:")):
            continue
        full_url = urljoin(search_url, href)
        if re.search(r"\.torrent(?:\?|$)", full_url, flags=re.I):
            k_tor = canonical_url_key(full_url)
            if k_tor not in seen_direct:
                seen_direct.add(k_tor)
                t_txt = a_tag.get_text(" ", strip=True)
                direct_items.append({
                    "url": full_url,
                    "kind": "torrent",
                    "detected_name": extract_filename_from_url(full_url) or t_txt or query,
                    "title": t_txt or query,
                    "snippet": "Source torrent privée",
                    "engines": priv_engines,
                    "source_url": "",
                    "is_private": True,
                })
            continue

        p_url = urlparse(full_url)
        if p_url.scheme not in ("http", "https") or p_url.netloc.lower() != base_host:
            continue
        path_l = p_url.path.lower()
        if not path_l or path_l == "/" or path_l == base_parsed.path.lower():
            continue
        if any(skip in path_l for skip in _CUSTOM_TORRENT_NAV_SKIP):
            continue
        if re.search(r"\.(?:css|js|png|jpe?g|gif|svg|webp|ico|woff2?)(?:\?|$)", path_l):
            continue

        link_text = re.sub(r"\s+", " ", a_tag.get_text(" ", strip=True))
        if not link_text:
            link_text = str(a_tag.get("title") or "").strip()

        looks_detail = bool(
            re.search(r"/(?:t|torrent|torrents|release|details|view|item)/", path_l)
            or re.search(r"(?:^|&)(?:id|tid|topic)=", p_url.query.lower())
        )
        sim = compute_similarity(query, f"{link_text} {p_url.path}")
        if not looks_detail and sim < 15:
            continue
        if len(link_text) < 4 and sim < 10:
            continue

        # Déduplication par chemin si les paramètres ne servent qu'au tracking de recherche (ex: ?sk=...&sp=...)
        has_id_query = bool(re.search(r"(?:^|&)(?:id|tid|topic|t)=", p_url.query.lower()))
        dedup_key = f"{p_url.netloc.lower()}{p_url.path}?{p_url.query}" if has_id_query else f"{p_url.netloc.lower()}{p_url.path}"
        if dedup_key not in cand_by_key:
            cand_by_key[dedup_key] = {
                "url": full_url,
                "title": link_text or query,
                "snippet": f"Trouvé sur : {full_url}",
                "engines": priv_engines,
                "is_private": True,
                "_sim": sim,
            }
        else:
            if len(link_text) > len(cand_by_key[dedup_key]["title"]) and not re.match(r"^\d+\s+(?:min|hour|day|sec)", link_text, re.I):
                cand_by_key[dedup_key]["title"] = link_text
                cand_by_key[dedup_key]["_sim"] = max(cand_by_key[dedup_key]["_sim"], sim)

    detail_pages = list(cand_by_key.values())
    detail_pages.sort(key=lambda x: x.get("_sim", 0), reverse=True)
    for d in detail_pages:
        d.pop("_sim", None)
    return direct_items, detail_pages[:max_pages], None


def build_search_queries(query: str, mode: str, site_filter: str) -> Tuple[List[str], List[str]]:
    clean_q = query.strip()
    spaced_q = re.sub(r"[._-]+", " ", clean_q).strip()

    hoster_queries = []
    torrent_queries = []
    domains = parse_site_domains(site_filter)

    if mode in ("hoster", "both"):
        if domains:
            for dom in domains:
                hoster_queries.append(f"{clean_q} site:{dom}")
        else:
            hoster_queries.append(clean_q)

    if mode in ("torrent", "both"):
        torrent_queries.append(f"{clean_q} torrent")
        torrent_queries.append(f"{spaced_q} magnet")
        if spaced_q.lower() != clean_q.lower():
            torrent_queries.append(f"{spaced_q} torrent")

    return hoster_queries, torrent_queries


def execute_finder_search(
    query: str,
    search_mode: str = "torrent",
    site_filter: str = "rapidgator.net",
    rss_feeds: Optional[str] = None,
    use_private_sources: bool = True,
    engines: Optional[List[str]] = None,
    region: str = "fr-fr",
    safesearch: str = "off",
    max_results: int = 25,
    max_pages_to_scrape: int = 18,
    min_similarity: int = 10,
    verify_links: bool = True,
    timeout: int = 8,
    user_agent: Optional[str] = None,
    max_workers: int = 8,
) -> Dict[str, Any]:
    cfg = load_finder_config()
    ua = user_agent or cfg.get("user_agent") or DEFAULT_FINDER_CONFIG["user_agent"]
    active_engines = engines or cfg.get("engines") or DEFAULT_FINDER_CONFIG["engines"]
    eff_rss_raw = rss_feeds if rss_feeds is not None else str(cfg.get("rss_feeds") or "")
    rss_urls = parse_rss_feeds_list(eff_rss_raw)
    torrent_source_templates = parse_torrent_sources(str(cfg.get("torrent_sources") or "")) if use_private_sources else []
    trawl_url = str(cfg.get("trawl_url") or DEFAULT_FINDER_CONFIG["trawl_url"]).strip()

    site_domains = parse_site_domains(site_filter)
    hoster_queries, torrent_queries = build_search_queries(query, search_mode, site_filter)

    merged_candidates: Dict[str, Dict[str, Any]] = {}
    engine_counts: Dict[str, int] = {}
    engine_errors: Dict[str, str] = {}
    pages_scanned = 0
    source_pages_to_inspect: List[Dict[str, Any]] = []

    def _merge_candidate(cand: Dict[str, Any]) -> None:
        key = canonical_url_key(cand["url"])
        if key not in merged_candidates:
            merged_candidates[key] = cand
        else:
            existing = merged_candidates[key]
            for eng in cand.get("engines", []):
                if eng not in existing.get("engines", []):
                    existing.setdefault("engines", []).append(eng)
            if len(cand["url"]) > len(existing["url"]):
                existing["url"] = cand["url"]
            if len(cand.get("snippet", "")) > len(existing.get("snippet", "")):
                existing["snippet"] = cand["snippet"]
            if not existing.get("thumbnail") and cand.get("thumbnail"):
                existing["thumbnail"] = cand["thumbnail"]
            if not existing.get("source_origin") and cand.get("source_origin"):
                existing["source_origin"] = cand["source_origin"]

    if rss_urls and search_mode in ("hoster", "both"):
        with ThreadPoolExecutor(max_workers=min(4, len(rss_urls))) as executor:
            rss_futures = {
                executor.submit(fetch_and_parse_rss_feed, r_url, query, timeout, ua, 3): r_url
                for r_url in rss_urls
            }
            for fut in as_completed(rss_futures):
                r_url = rss_futures[fut]
                r_host = urlparse(r_url).netloc.lower() or r_url
                try:
                    rss_items, rss_err, rss_pages = fut.result()
                    pages_scanned += rss_pages
                    lbl = f"RSS ({r_host})"
                    engine_counts[lbl] = engine_counts.get(lbl, 0) + len(rss_items)
                    if rss_err:
                        engine_errors[lbl] = rss_err
                    for found_item in rss_items:
                        if found_item.get("is_source_page") and trawl_url:
                            source_pages_to_inspect.append(found_item)
                        else:
                            _merge_candidate(found_item)
                except Exception as exc:
                    engine_errors[f"RSS ({r_host})"] = str(exc)

    if hoster_queries:
        h_items, h_counts, h_errors = run_parallel_engine_queries(
            hoster_queries, active_engines, safesearch, region, max_results
        )
        for k, v in h_counts.items():
            engine_counts[k] = engine_counts.get(k, 0) + v
        engine_errors.update(h_errors)

        for item in h_items:
            if site_domains and not any(_url_matches_domain(item["url"], dom) for dom in site_domains):
                continue
            if _is_direct_hoster_url(item["url"]) or item["url"].lower().startswith("magnet:?"):
                pages_scanned += 1
                item["kind"] = "magnet" if item["url"].lower().startswith("magnet:?") else "hoster"
                _merge_candidate(item)
            else:
                source_pages_to_inspect.append(item)

    if source_pages_to_inspect:
        dedup_pages: Dict[str, Dict[str, Any]] = {}
        for p in source_pages_to_inspect:
            k = canonical_url_key(p["url"])
            if k not in dedup_pages:
                dedup_pages[k] = p
        pages_list = list(dedup_pages.values())
        pages_list.sort(
            key=lambda p: (
                0 if p.get("source_origin") == "rss" else 1,
                -compute_similarity(query, f"{p.get('title', '')} {p['url']} {p.get('snippet', '')}"),
            )
        )
        pages_to_check = pages_list[:max_pages_to_scrape]
        pages_scanned += len(pages_to_check)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(extract_from_source_page, page, query, timeout, ua, trawl_url)
                for page in pages_to_check
            ]
            for fut in as_completed(futures):
                for found_item in fut.result():
                    _merge_candidate(found_item)

    if torrent_queries:
        t_pages, t_counts, t_errors = run_parallel_engine_queries(
            torrent_queries, active_engines, safesearch, region, max_results
        )
        for k, v in t_counts.items():
            engine_counts[k] = engine_counts.get(k, 0) + v
        for k, v in t_errors.items():
            if engine_counts.get(k, 0) == 0:
                engine_errors[k] = v

        t_pages.sort(
            key=lambda p: compute_similarity(query, f"{p.get('title', '')} {p['url']} {p.get('snippet', '')}"),
            reverse=True,
        )
        pages_to_visit = t_pages[:max_pages_to_scrape]
        pages_scanned += len(pages_to_visit)

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(extract_torrents_from_page, page, query, timeout, ua)
                for page in pages_to_visit
            ]
            for fut in as_completed(futures):
                for found_item in fut.result():
                    _merge_candidate(found_item)

    if torrent_source_templates and search_mode in ("torrent", "both"):
        priv_pages_to_visit: List[Dict[str, Any]] = []
        priv_limit = max(max_pages_to_scrape, max_results, 40)
        with ThreadPoolExecutor(max_workers=min(4, len(torrent_source_templates))) as executor:
            src_futures = {
                executor.submit(fetch_custom_torrent_source_pages, tpl, query, timeout, ua, priv_limit): tpl
                for tpl in torrent_source_templates
            }
            for fut in as_completed(src_futures):
                tpl = src_futures[fut]
                src_host = urlparse(tpl).netloc.lower() or "Source perso"
                try:
                    direct_it, detail_pages, src_err = fut.result()
                    pages_scanned += 1
                    for d_item in direct_it:
                        _merge_candidate(d_item)
                    priv_pages_to_visit.extend(detail_pages)
                    engine_counts[src_host] = engine_counts.get(src_host, 0) + len(direct_it) + len(detail_pages)
                    if src_err and engine_counts.get(src_host, 0) == 0:
                        engine_errors[src_host] = src_err
                except Exception as exc:
                    engine_errors[src_host] = str(exc)

        if priv_pages_to_visit:
            priv_to_scrape = priv_pages_to_visit[:priv_limit]
            pages_scanned += len(priv_to_scrape)
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = [
                    executor.submit(extract_torrents_from_page, page, query, timeout, ua)
                    for page in priv_to_scrape
                ]
                for fut in as_completed(futures):
                    for found_item in fut.result():
                        _merge_candidate(found_item)

    candidates_list = list(merged_candidates.values())
    checked_items = []

    if verify_links and candidates_list:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(check_link, item, timeout, ua) for item in candidates_list]
            for fut in as_completed(futures):
                res = fut.result()
                res["verified"] = True
                checked_items.append(res)
    else:
        for item in candidates_list:
            if item.get("kind") == "source_page":
                item["alive"] = True
                item["verified"] = True
                checked_items.append(item)
                continue
            url_name = extract_filename_from_url(item["url"])
            if url_name and not item.get("detected_name"):
                item["detected_name"] = url_name
            item["alive"] = True
            item["verified"] = item.get("verified", False)
            item["status"] = item.get("status", "Non testé")
            checked_items.append(item)

    final_results = []
    rejected_results = []

    for item in checked_items:
        display_name = item.get("detected_name") or item.get("title") or item["url"]
        combined_text = f"{display_name} {item.get('title', '')} {item.get('snippet', '')} {item['url']}"
        score = compute_similarity(query, combined_text)
        is_src_page = item.get("kind") == "source_page" or bool(item.get("is_source_page"))

        entry = {
            "url": item["url"],
            "kind": item.get("kind", "hoster"),
            "is_source_page": is_src_page,
            "source_origin": item.get("source_origin", ""),
            "thumbnail": item.get("thumbnail", ""),
            "display_name": display_name,
            "snippet": item.get("snippet", ""),
            "similarity": score,
            "verified": item.get("verified", False),
            "status": item.get("status", ""),
            "engines": item.get("engines", []),
        }

        if not item.get("alive", False) and not is_src_page:
            entry["reject_reason"] = item.get("status") or "Lien mort"
            rejected_results.append(entry)
        elif score < min_similarity:
            entry["reject_reason"] = f"Score {score}% < {min_similarity}%"
            rejected_results.append(entry)
        else:
            final_results.append(entry)

    final_results.sort(key=lambda x: (0 if not x.get("is_source_page") else 1, -x["similarity"]))
    rejected_results.sort(key=lambda x: x["similarity"], reverse=True)

    return {
        "pages_scanned": pages_scanned,
        "engine_counts": engine_counts,
        "engine_errors": engine_errors,
        "results": final_results,
        "rejected": rejected_results,
    }


async def run_finder_search_async(**kwargs) -> Dict[str, Any]:
    return await asyncio.to_thread(execute_finder_search, **kwargs)
