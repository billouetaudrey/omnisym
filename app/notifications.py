import asyncio
import hashlib
import html
import json
import logging
import os
import re
import socket
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from app.alldebrid import alldebrid_upload_file, alldebrid_upload_magnet
from app.bencode import parse_magnet_uri, parse_torrent_bytes, sanitize_filename
from app.config import STATE_FILE
from app.state import resolve_service, save_state, settings_db, state_lock, torrents_db

logger = logging.getLogger("OmniSym.Notifications")


def _clean_title_for_imdb(raw_name: str) -> str:
    """Nettoie un nom de fichier/média pour construire une recherche IMDb pertinente."""
    s = Path(str(raw_name or "")).stem if "." in str(raw_name or "") else str(raw_name or "")
    s = re.sub(r"[._]+", " ", s)
    s = re.sub(
        r"\b(?:2160p|1080p|720p|480p|4k|uhd|hdr|dv|webrip|web-dl|web|bluray|bdrip|brrip|hdtv|remux|x264|x265|h264|h265|hevc|av1|multi|vf2|vff|truefrench|french|vo|vostfr|ddp5|aac|ac3|dts|atmos)\b.*",
        "",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\bS\d{1,2}E\d{1,2}\b.*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"[\[\]()-]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or str(raw_name or "Media").strip()


def _detect_lan_base_url(port: int = 6505) -> str:
    """Détecte une adresse IP locale joignable pour construire un lien vers OmniSym."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.3)
        try:
            sock.connect(("1.1.1.1", 80))
            ip = sock.getsockname()[0]
        finally:
            sock.close()
        if ip and not ip.startswith("127."):
            return f"http://{ip}:{port}"
    except Exception:
        pass
    return f"http://127.0.0.1:{port}"


def _is_valid_telegram_button_url(url: str) -> bool:
    """Telegram refuse les URLs loopback (localhost/127.0.0.1) dans les boutons inline_keyboard."""
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False
        host = (parsed.hostname or "").lower()
        return host not in ("127.0.0.1", "localhost", "0.0.0.0", "::1")
    except Exception:
        return False


class TelegramNotifier:
    def __init__(self):
        self._client: Optional[httpx.AsyncClient] = None
        self._detected_base_url: str = ""
        self._dead_alert_batches: Dict[str, Dict[str, Any]] = {}
        self._dead_cache_file: Path = Path(
            os.getenv("DEAD_LINK_NOTIFY_CACHE_FILE") or (STATE_FILE.parent / "dead_link_notified.json")
        )
        self._dead_notified_at: Optional[Dict[str, float]] = None

    def set_detected_web_base_url(self, base_url: str) -> None:
        clean = str(base_url or "").strip().rstrip("/")
        if not clean.lower().startswith(("http://", "https://")):
            return
        if not self._detected_base_url or _is_valid_telegram_button_url(clean):
            self._detected_base_url = clean

    def get_scanner_url(self) -> str:
        configured = str(settings_db.get("omnisym_public_url", "") or "").strip().rstrip("/")
        if configured.lower().startswith(("http://", "https://")):
            return f"{configured}/?tab=scanner"
        if self._detected_base_url:
            return f"{self._detected_base_url}/?tab=scanner"
        port = int(os.getenv("PORT", "6505") or 6505)
        return f"{_detect_lan_base_url(port)}/?tab=scanner"

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=10.0)
        return self._client

    async def send_message(
        self,
        text: str,
        parse_mode: str = "HTML",
        disable_web_page_preview: bool = True,
        reply_markup: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Envoie un message Telegram si configuré et activé."""
        enabled = settings_db.get("telegram_enabled", False)
        bot_token = str(settings_db.get("telegram_bot_token", "")).strip()
        chat_id = str(settings_db.get("telegram_chat_id", "")).strip()

        if not enabled or not bot_token or not chat_id:
            return False

        return await self._dispatch(
            bot_token,
            chat_id,
            text,
            parse_mode,
            disable_web_page_preview,
            reply_markup=reply_markup,
        )

    async def send_message_get_id(
        self,
        text: str,
        parse_mode: str = "HTML",
        disable_web_page_preview: bool = True,
    ) -> Optional[int]:
        """Envoie un message Telegram et retourne le message_id si disponible."""
        enabled = settings_db.get("telegram_enabled", False)
        bot_token = str(settings_db.get("telegram_bot_token", "")).strip()
        chat_id = str(settings_db.get("telegram_chat_id", "")).strip()

        if not enabled or not bot_token or not chat_id:
            return None

        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": disable_web_page_preview,
        }
        client = self._get_client()
        try:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                msg_id = data.get("result", {}).get("message_id")
                return int(msg_id) if msg_id else None
            else:
                logger.warning(f"Échec Telegram send_message_get_id (status {resp.status_code}): {resp.text}")
                return None
        except Exception as e:
            logger.warning(f"Erreur Telegram send_message_get_id: {e}")
            return None

    async def edit_message(
        self,
        message_id: int,
        text: str,
        parse_mode: str = "HTML",
        disable_web_page_preview: bool = True,
        reply_markup: Optional[Dict[str, Any]] = None,
        target_chat_id: Optional[str] = None,
    ) -> bool:
        enabled = settings_db.get("telegram_enabled", False)
        bot_token = str(settings_db.get("telegram_bot_token", "")).strip()
        chat_id = str(target_chat_id or settings_db.get("telegram_chat_id", "")).strip()

        if not enabled or not bot_token or not chat_id or not message_id:
            return False

        retry_map = getattr(self, "_edit_retry_until", None)
        if retry_map is None:
            retry_map = {}
            self._edit_retry_until = retry_map
        if time.monotonic() < retry_map.get(chat_id, 0.0):
            return False

        url = f"https://api.telegram.org/bot{bot_token}/editMessageText"
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": disable_web_page_preview,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        client = self._get_client()
        try:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                return True
            if "message is not modified" in resp.text:
                return True
            if resp.status_code == 400 and reply_markup is not None:
                # Repli sans bouton URL si Telegram rejette l'URL dans inline_keyboard
                payload.pop("reply_markup", None)
                resp2 = await client.post(url, json=payload)
                if resp2.status_code == 200 or "message is not modified" in resp2.text:
                    return True
            if resp.status_code == 429:
                retry_after = 15
                try:
                    retry_after = max(1, int(resp.json().get("parameters", {}).get("retry_after", 15)))
                except Exception:
                    pass
                retry_map[chat_id] = max(retry_map.get(chat_id, 0.0), time.monotonic() + retry_after + 1.0)
                logger.warning(f"Telegram 429 sur chat {chat_id} : pause des éditions pendant {retry_after}s (msg {message_id})")
                return False
            logger.warning(f"Échec édition message Telegram {message_id} (status {resp.status_code}): {resp.text}")
            return False
        except Exception as e:
            logger.warning(f"Erreur édition message Telegram {message_id}: {e}")
            return False

    async def _dispatch(
        self,
        bot_token: str,
        chat_id: str,
        text: str,
        parse_mode: str = "HTML",
        disable_web_page_preview: bool = True,
        reply_markup: Optional[Dict[str, Any]] = None,
    ) -> bool:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": disable_web_page_preview,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        client = self._get_client()
        try:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                logger.info("Notification Telegram transmise avec succès.")
                return True
            if resp.status_code == 400 and reply_markup is not None and "inline_keyboard" in reply_markup:
                stripped_rows = [
                    [btn for btn in row if "url" not in btn]
                    for row in reply_markup["inline_keyboard"]
                ]
                stripped_rows = [row for row in stripped_rows if row]
                if stripped_rows:
                    payload["reply_markup"] = {"inline_keyboard": stripped_rows}
                else:
                    payload.pop("reply_markup", None)
                resp2 = await client.post(url, json=payload)
                if resp2.status_code == 200:
                    logger.info("Notification Telegram transmise (repli sans bouton URL).")
                    return True
            logger.warning(f"Échec notification Telegram (status {resp.status_code}): {resp.text}")
            return False
        except Exception as e:
            logger.warning(f"Erreur lors de l'envoi de la notification Telegram: {e}")
            return False

    async def answer_callback_query(
        self,
        bot_token: str,
        callback_query_id: str,
        text: str = "",
        show_alert: bool = False,
    ) -> None:
        if not bot_token or not callback_query_id:
            return
        try:
            client = self._get_client()
            await client.post(
                f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                json={
                    "callback_query_id": callback_query_id,
                    "text": text[:200],
                    "show_alert": show_alert,
                },
            )
        except Exception as e:
            logger.debug(f"Erreur answerCallbackQuery Telegram: {e}")

    async def test_notification(
        self, bot_token: Optional[str] = None, chat_id: Optional[str] = None
    ) -> Dict[str, Any]:
        token = str(bot_token if bot_token is not None and bot_token != "" else settings_db.get("telegram_bot_token", "")).strip()
        cid = str(chat_id if chat_id is not None and chat_id != "" else settings_db.get("telegram_chat_id", "")).strip()

        if not token or not cid:
            return {"ok": False, "error": "Token de bot ou Chat ID manquant"}

        msg = (
            "🔔 <b>OmniSym — Test de Notification Telegram</b>\n\n"
            "✅ <b>Connexion réussie !</b>\n"
            "La liaison entre OmniSym et votre bot Telegram est opérationnelle.\n"
            "Vous recevrez désormais les notifications sélectionnées (scans, liens morts, téléchargements, etc.)."
        )
        ok = await self._dispatch(token, cid, msg)
        if ok:
            return {"ok": True, "message": "Notification de test envoyée avec succès !"}
        else:
            return {
                "ok": False,
                "error": "Échec de l'envoi vers Telegram. Vérifiez le Token du bot, le Chat ID et que vous avez bien démarré la conversation avec le bot (/start).",
            }

    async def notify_scan_start(self, is_full: bool = False, paths: Optional[List[Any]] = None):
        if not settings_db.get("telegram_notify_scan_start", True):
            return
        scan_type = "Scan complet forcé ⚡" if is_full else "Scan incrémental rapide 🔄"
        paths_str = ", ".join(str(p) for p in (paths or [])) if paths else "Tous les dossiers"
        text = (
            f"🔍 <b>OmniSym — Début du Scan de Médiathèque</b>\n\n"
            f"• <b>Type</b> : {scan_type}\n"
            f"• <b>Dossiers</b> : <code>{html.escape(paths_str)}</code>"
        )
        await self.send_message(text)

    async def notify_scan_complete(self, stats: Dict[str, Any], duration: float = 0.0):
        if not settings_db.get("telegram_notify_scan_complete", True):
            return
        dead = int(stats.get("dead_symlinks", 0))
        total_mags = int(stats.get("total_magnets", 0))
        dups = int(stats.get("duplicates", 0))
        unlinked = int(stats.get("unlinked", 0))
        local_links = int(stats.get("local_links", 0))

        status_emoji = "⚠️" if dead > 0 else "✅"
        dur_str = f" en {duration:.1f}s" if duration > 0 else ""

        text = (
            f"{status_emoji} <b>OmniSym — Scan de Médiathèque Terminé{dur_str}</b>\n\n"
            f"• <b>Fichiers analysés</b> : {local_links}\n"
            f"• <b>Liens morts détectés</b> : <b>{dead}</b>\n"
            f"• <b>Total magnets cloud</b> : {total_mags}\n"
            f"• <b>Doublons cloud</b> : {dups}\n"
            f"• <b>Magnets non symlinkés</b> : {unlinked}"
        )
        await self.send_message(text)

    def _format_dead_links_body(
        self,
        dead_count: int,
        dead_samples: Optional[List[Dict[str, Any]]] = None,
        scanner_url: str = "",
    ) -> str:
        text = (
            f"⚠️ <b>OmniSym — {dead_count} Lien(s) Mort(s) Détecté(s) !</b>\n\n"
            f"Des fichiers de votre médiathèque pointent vers des cibles Debrid inexistantes ou supprimées."
        )
        if dead_samples:
            text += "\n\n<b>Exemples :</b>\n"
            for item in dead_samples[:5]:
                raw_title = str(item.get("media_title") or item.get("filename") or "Fichier")
                name = html.escape(raw_title)
                imdb_id = str(item.get("imdb_id") or "").strip()
                tvdb_id = str(item.get("tvdb_id") or "").strip()
                if imdb_id:
                    full_imdb = imdb_id if imdb_id.lower().startswith("tt") else f"tt{imdb_id}"
                    imdb_url = f"https://www.imdb.com/title/{urllib.parse.quote(full_imdb)}/"
                else:
                    clean_q = _clean_title_for_imdb(raw_title)
                    if item.get("year") and str(item.get("year")) not in clean_q:
                        clean_q = f"{clean_q} {item['year']}"
                    imdb_url = f"https://www.imdb.com/find/?q={urllib.parse.quote_plus(clean_q)}"

                links_str = f' [<a href="{html.escape(imdb_url)}">IMDb</a>]'
                if tvdb_id:
                    links_str += f' [<a href="https://thetvdb.com/dereferrer/series/{urllib.parse.quote(tvdb_id)}">TVDb</a>]'
                text += f"• <code>{name}</code>{links_str}\n"
            if dead_count > 5:
                text += f"<i>... et {dead_count - 5} autre(s).</i>\n"

        if scanner_url:
            text += f'\n📁 <a href="{html.escape(scanner_url)}">Ouvrir la Médiathèque OmniSym</a>'
        return text

    def _build_dead_links_keyboard(self, alert_id: str, scanner_url: str, include_actions: bool = True) -> Optional[Dict[str, Any]]:
        rows: List[List[Dict[str, str]]] = []
        if include_actions:
            rows.append([
                {"text": "🗑️ Purger", "callback_data": f"dl:prg:{alert_id}"},
                {"text": "🔍 Rechercher (*arr)", "callback_data": f"dl:res:{alert_id}"},
            ])
        if _is_valid_telegram_button_url(scanner_url):
            rows.append([{"text": "📁 Médiathèque OmniSym", "url": scanner_url}])
        return {"inline_keyboard": rows} if rows else None

    @staticmethod
    def _dead_link_key(item: Any) -> str:
        if isinstance(item, dict):
            raw = item.get("path") or item.get("id") or item.get("target") or item.get("filename") or ""
            s = str(raw).strip()
            if not s:
                return ""
            return os.path.normpath(s) if item.get("path") else s
        s = str(item or "").strip()
        return os.path.normpath(s) if s else ""

    @staticmethod
    def _get_dead_link_cooldown_seconds() -> float:
        try:
            hours = float(settings_db.get("dead_link_notify_cooldown_hours", 24))
        except (TypeError, ValueError):
            hours = 24.0
        return max(0.0, hours) * 3600.0

    def _load_dead_link_cache(self) -> Dict[str, float]:
        if self._dead_notified_at is not None:
            return self._dead_notified_at
        cache: Dict[str, float] = {}
        if self._dead_cache_file.exists():
            try:
                raw = json.loads(self._dead_cache_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for k, v in raw.items():
                        if k and isinstance(v, (int, float)):
                            cache[str(k)] = float(v)
            except Exception as exc:
                logger.warning(f"[TG] Impossible de lire {self._dead_cache_file} : {exc}")
        self._dead_notified_at = cache
        return self._dead_notified_at

    def _save_dead_link_cache(self) -> None:
        if self._dead_notified_at is None:
            return
        try:
            self._dead_cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp_file = self._dead_cache_file.with_suffix(".tmp")
            tmp_file.write_text(
                json.dumps(self._dead_notified_at, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(tmp_file, self._dead_cache_file)
        except Exception as exc:
            logger.warning(f"[TG] Impossible d'écrire {self._dead_cache_file} : {exc}")

    def reconcile_dead_links_cache(self, current_dead: Optional[List[Dict[str, Any]]]) -> int:
        """Supprime du cache les liens qui ne sont plus morts (redevenus valides ou purgés)."""
        cache = self._load_dead_link_cache()
        if not cache:
            return 0
        active_keys = {
            k for k in (self._dead_link_key(it) for it in (current_dead or [])) if k
        }
        stale_keys = [k for k in cache if k not in active_keys]
        if not stale_keys:
            return 0
        for k in stale_keys:
            cache.pop(k, None)
        self._save_dead_link_cache()
        return len(stale_keys)

    def forget_dead_links(self, paths_or_items: Optional[List[Any]]) -> int:
        """Retire explicitement du cache des liens morts purgés."""
        if not paths_or_items:
            return 0
        cache = self._load_dead_link_cache()
        if not cache:
            return 0
        removed = 0
        for entry in paths_or_items:
            k = self._dead_link_key(entry)
            if k and k in cache:
                cache.pop(k, None)
                removed += 1
        if removed:
            self._save_dead_link_cache()
        return removed

    async def notify_dead_links_detected(self, dead_count: int, dead_samples: Optional[List[Dict[str, Any]]] = None):
        if not settings_db.get("telegram_notify_dead_link", True):
            return
        if dead_count <= 0:
            return

        now = time.time()
        notified_keys: List[str] = []
        notify_items: Optional[List[Dict[str, Any]]] = dead_samples
        notify_count = dead_count

        if dead_samples:
            cache = self._load_dead_link_cache()
            cooldown_sec = self._get_dead_link_cooldown_seconds()
            to_notify: List[Dict[str, Any]] = []
            for item in dead_samples:
                key = self._dead_link_key(item)
                if not key:
                    to_notify.append(item)
                    continue
                last_ts = cache.get(key)
                if last_ts is None or cooldown_sec <= 0 or (now - last_ts) >= cooldown_sec:
                    to_notify.append(item)
                    notified_keys.append(key)
            if not to_notify:
                logger.debug(
                    f"[TG] Notification liens morts ignorée : {len(dead_samples)} lien(s) déjà notifié(s) dans le cooldown."
                )
                return
            notify_items = to_notify
            notify_count = len(to_notify)

        alert_id = uuid.uuid4().hex[:8]
        snapshot = [dict(it) for it in (notify_items or [])]
        self._dead_alert_batches[alert_id] = {
            "count": notify_count,
            "items": snapshot,
            "paths": [str(it.get("path")) for it in snapshot if it.get("path")],
            "created_at": now,
            "busy": False,
        }
        if len(self._dead_alert_batches) > 40:
            oldest_keys = sorted(self._dead_alert_batches, key=lambda k: self._dead_alert_batches[k].get("created_at", 0))[:15]
            for k in oldest_keys:
                self._dead_alert_batches.pop(k, None)

        scanner_url = self.get_scanner_url()
        text = self._format_dead_links_body(notify_count, notify_items, scanner_url)
        text += "\n💡 <i>Choisissez une action directe ci-dessous :</i>"
        reply_markup = self._build_dead_links_keyboard(alert_id, scanner_url, include_actions=True)
        sent = await self.send_message(text, reply_markup=reply_markup)
        if sent and notified_keys:
            cache = self._load_dead_link_cache()
            for key in notified_keys:
                cache[key] = now
            self._save_dead_link_cache()

    async def send_to_chat(self, target_chat_id: str, text: str, reply_markup: Optional[Dict[str, Any]] = None) -> bool:
        bot_token = str(settings_db.get("telegram_bot_token", "")).strip()
        cid = str(target_chat_id or settings_db.get("telegram_chat_id", "")).strip()
        if not settings_db.get("telegram_enabled", False) or not bot_token or not cid:
            return False
        return await self._dispatch(bot_token, cid, text, reply_markup=reply_markup)

    async def _is_authorized_tg_sender(self, bot_token: str, cfg_chat_id: str, sender_chat_id: str, sender_user_id: str, chat_type: str = "") -> bool:
        if not cfg_chat_id:
            return False
        auth = getattr(self, "_auth_tg_users", None)
        if auth is None:
            self._auth_tg_users = auth = set()
        owner = str(settings_db.get("telegram_owner_id") or "").strip()
        if owner:
            auth.add(owner)
        if sender_chat_id == cfg_chat_id:
            if sender_user_id and sender_user_id not in auth:
                auth.add(sender_user_id)
                async with state_lock:
                    settings_db["telegram_owner_id"] = sender_user_id
                    save_state()
            return True
        if chat_type == "private" and sender_user_id:
            if sender_user_id in auth:
                return True
            if cfg_chat_id.startswith("-"):
                try:
                    async with httpx.AsyncClient(timeout=10.0) as c:
                        r = await c.get(
                            f"https://api.telegram.org/bot{bot_token}/getChatMember",
                            params={"chat_id": cfg_chat_id, "user_id": sender_user_id},
                        )
                    logger.info(f"Telegram getChatMember({sender_user_id}) -> {r.status_code}: {r.text[:160]}")
                    if r.status_code == 200 and r.json().get("result", {}).get("status") in ("creator", "administrator", "member", "restricted"):
                        auth.add(sender_user_id)
                        async with state_lock:
                            settings_db["telegram_owner_id"] = sender_user_id
                            save_state()
                        return True
                except Exception as exc:
                    logger.warning(f"Erreur Telegram getChatMember: {exc}")
        logger.info(f"Message Telegram ignoré (chat={sender_chat_id}, type={chat_type}, user={sender_user_id})")
        return False

    def _get_tg_service_names(self) -> List[str]:
        try:
            import app.state as _st
            if hasattr(_st, "get_services_config"):
                cfg = _st.get_services_config()
                if isinstance(cfg, dict):
                    return list(cfg.keys())
        except Exception:
            pass
        svcs = settings_db.get("services")
        if isinstance(svcs, dict):
            return list(svcs.keys())
        if isinstance(svcs, list):
            out = []
            for it in svcs:
                if isinstance(it, dict):
                    n = str(it.get("name") or it.get("category") or it.get("id") or "").strip()
                    if n:
                        out.append(n)
                elif isinstance(it, str) and it.strip():
                    out.append(it.strip())
            if out:
                return out
        return []

    async def _prompt_tg_service(self, chat_id: str) -> None:
        svcs = list(self._get_tg_service_names())
        rows, row = [], []
        for s in svcs:
            row.append({"text": f"📂 {s}", "callback_data": f"tgdl:svc:{s}"})
            if len(row) == 2:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        rows.append([{"text": "❌ Annuler", "callback_data": "tgdl:cancel"}])
        cmds = "\n".join(f"• <code>/service {html.escape(s)}</code>" for s in svcs)
        await self.send_to_chat(
            chat_id,
            "📂 <b>Choisis le service de destination :</b>\nAppuie sur un bouton ou réponds avec :\n" + cmds,
            reply_markup={"inline_keyboard": rows},
        )

    def _get_default_tg_service(self) -> str:
        val = str(settings_db.get("telegram_default_service") or "").strip()
        if not val:
            return ""
        svcs = self._get_tg_service_names()
        return next((s for s in svcs if s.lower() == val.lower()), "")

    def _extract_tg_custom_dir(self, text: str):
        s = (text or "").lstrip()
        m = re.match(r'^(?:"([^"]+)"|“([^”]+)”|«\s*([^»]+?)\s*»|\'([^\']+)\')(?:\s+(.*))?$', s, re.S)
        if not m:
            return "", text
        folder = next((g for g in m.groups()[:4] if g is not None), "").strip()
        rest = (m.group(5) or "").strip()
        return folder, rest

    async def handle_tgdl_message(self, client: httpx.AsyncClient, bot_token: str, chat_id: str, text: str, doc: Any) -> bool:
        sessions = getattr(self, "_tg_dl_sessions", None)
        if sessions is None:
            self._tg_dl_sessions = sessions = {}
        sess = sessions.get(chat_id)
        parts = text.split(None, 1) if text else []
        cmd = parts[0].split("@")[0].lower() if parts else ""
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("/help", "/aide", "/start"):
            svcs = ", ".join(f"<code>{html.escape(s)}</code>" for s in self._get_tg_service_names())
            def_svc = self._get_default_tg_service()
            def_line = f"⭐ <b>Service par défaut :</b> <code>{html.escape(def_svc)}</code>\n" if def_svc else "⭐ <b>Service par défaut :</b> <i>Aucun (demande à chaque envoi)</i>\n"
            direct_target = def_svc or "torrent-direct"
            try:
                await client.post(
                    f"https://api.telegram.org/bot{bot_token}/setMyCommands",
                    json={"commands": [
                        {"command": "dl", "description": "Télécharger ([service] [\"dossier\"] <lien>)"},
                        {"command": "default", "description": "Voir ou définir le service par défaut"},
                        {"command": "services", "description": "Lister les services et dossiers"},
                        {"command": "annuler", "description": "Annuler l'action en cours"},
                        {"command": "help", "description": "Afficher l'aide détaillée"},
                    ]},
                )
            except Exception:
                pass
            await self.send_to_chat(
                chat_id,
                "🤖 <b>OmniSym — Commandes Telegram</b>\n\n"
                "• <code>/dl &lt;lien&gt;</code> — Télécharge sur le service par défaut\n"
                "• <code>/dl \"Mes Films\" &lt;lien&gt;</code> — Sous-dossier dans <code>DL/</code>\n"
                "• <code>/dl \"/mnt/12T/Dossier\" &lt;lien&gt;</code> — Chemin absolu libre\n"
                "• <code>/dl &lt;service&gt; [\"dossier\"] &lt;lien&gt;</code> — Force service et/ou dossier\n"
                "• <code>/dl [service] [\"dossier\"]</code> — Mode interactif (envoie ensuite lien ou <code>.torrent</code>)\n"
                "• <code>/default</code> — Affiche le service par défaut actuel\n"
                "• <code>/default &lt;service&gt;</code> — Définit le service par défaut (<code>/default off</code> pour retirer)\n"
                "• <code>/services</code> — Liste les services et leurs dossiers\n"
                "• <code>/annuler</code> — Annule l'action en cours\n"
                "• <code>/help</code> — Affiche cette aide\n\n"
                f"{def_line}"
                f"📂 <b>Services actifs :</b> {svcs or 'Aucun'}\n"
                f"💡 <i>Un lien ou .torrent envoyé seul part dans <code>{html.escape(direct_target)}</code>.</i>",
            )
            return True

        if cmd == "/default":
            svcs = list(self._get_tg_service_names())
            if not arg:
                cur = self._get_default_tg_service()
                opts = ", ".join(f"<code>{html.escape(s)}</code>" for s in svcs) or "Aucun"
                if cur:
                    m, d = resolve_service(cur)
                    await self.send_to_chat(
                        chat_id,
                        f"⭐ <b>Service par défaut actuel :</b> <code>{html.escape(cur)}</code> ({m}) → <code>{html.escape(str(d))}</code>\n"
                        f"• Changer : <code>/default &lt;service&gt;</code>\n"
                        f"• Désactiver : <code>/default off</code>\n"
                        f"📂 Disponibles : {opts}",
                    )
                else:
                    await self.send_to_chat(
                        chat_id,
                        f"ℹ️ Aucun service par défaut configuré (le bot demande à chaque envoi).\n"
                        f"• Définir : <code>/default &lt;service&gt;</code>\n"
                        f"📂 Disponibles : {opts}",
                    )
                return True
            if arg.lower() in ("off", "none", "aucun", "reset", "clear"):
                async with state_lock:
                    settings_db["telegram_default_service"] = ""
                    save_state()
                await self.send_to_chat(chat_id, "✅ Service par défaut désactivé : le bot redemandera le service à chaque <code>/dl</code>.")
                return True
            matched = next((s for s in svcs if s.lower() == arg.lower()), None)
            if not matched:
                opts = ", ".join(f"<code>{html.escape(s)}</code>" for s in svcs) or "Aucun"
                await self.send_to_chat(chat_id, f"❌ Service inconnu : <code>{html.escape(arg)}</code>\nDisponibles : {opts}")
                return True
            async with state_lock:
                settings_db["telegram_default_service"] = matched
                save_state()
            m, d = resolve_service(matched)
            await self.send_to_chat(
                chat_id,
                f"⭐ <b>Service par défaut enregistré :</b> <code>{html.escape(matched)}</code> ({m}) → <code>{html.escape(str(d))}</code>",
            )
            return True

        if cmd == "/services":
            def_svc = self._get_default_tg_service()
            lines = [
                f"• <code>{html.escape(s)}</code>{' ⭐' if s == def_svc else ''} ({m}) → <code>{html.escape(str(d))}</code>"
                for s in self._get_tg_service_names()
                for m, d in [resolve_service(s)]
            ]
            await self.send_to_chat(chat_id, "📂 <b>Services OmniSym :</b>\n\n" + ("\n".join(lines) if lines else "Aucun service configuré."))
            return True

        if cmd in ("/cancel", "/annuler"):
            sessions.pop(chat_id, None)
            await self.send_to_chat(chat_id, "❌ Opération annulée.")
            return True

        if cmd == "/dl":
            svcs = list(self._get_tg_service_names())
            explicit_svc = ""
            custom_dir, rest_arg = self._extract_tg_custom_dir(arg)
            if rest_arg:
                sub_parts = rest_arg.split(None, 1)
                cand = sub_parts[0].strip()
                matched_svc = next((s for s in svcs if s.lower() == cand.lower()), None)
                if matched_svc:
                    explicit_svc = matched_svc
                    rest_arg = sub_parts[1].strip() if len(sub_parts) > 1 else ""
                    if not custom_dir:
                        custom_dir, rest_arg = self._extract_tg_custom_dir(rest_arg)

            mags = re.findall(r"(magnet:\?[^\s\"'<>]+)", rest_arg, re.I)
            urls = [u for u in re.findall(r"(https?://[^\s\"'<>]+)", rest_arg, re.I) if not u.lower().endswith(".torrent")]
            target_svc = explicit_svc or self._get_default_tg_service()

            if mags or urls:
                payload = {"magnets": mags, "urls": urls, "custom_dir": custom_dir}
                if target_svc:
                    await self._execute_tg_download(client, chat_id, target_svc, payload)
                else:
                    sessions[chat_id] = {"step": "awaiting_service", **payload}
                    await self._prompt_tg_service(chat_id)
            else:
                sessions[chat_id] = {"step": "awaiting_link", "target_service": target_svc, "custom_dir": custom_dir}
                hints = []
                if target_svc:
                    hints.append(f"service : <code>{html.escape(target_svc)}</code>")
                if custom_dir:
                    hints.append(f"dossier : <code>{html.escape(custom_dir)}</code>")
                hint_str = f" ({', '.join(hints)})" if hints else ""
                await self.send_to_chat(chat_id, f"🔗 <b>Quel lien veux-tu télécharger ?</b>{hint_str}\nEnvoie l'URL DDL, le <code>magnet:?</code> ou un <code>.torrent</code> (ou /annuler).")
            return True

        if cmd == "/service":
            if not sess or sess.get("step") != "awaiting_service":
                await self.send_to_chat(chat_id, "⚠️ Aucun lien en attente. Envoie d'abord <code>/dl &lt;lien&gt;</code>.")
                return True
            if not arg:
                await self._prompt_tg_service(chat_id)
                return True
            svcs = list(self._get_tg_service_names())
            matched = next((s for s in svcs if s.lower() == arg.lower()), None)
            if not matched:
                opts = ", ".join(f"<code>{html.escape(s)}</code>" for s in svcs)
                await self.send_to_chat(chat_id, f"❌ Service inconnu : <code>{html.escape(arg)}</code>\nDisponibles : {opts}")
                return True
            sessions.pop(chat_id, None)
            await self._execute_tg_download(client, chat_id, matched, sess)
            return True

        if sess and sess.get("step") == "awaiting_link":
            target_svc = sess.get("target_service") or self._get_default_tg_service()
            extra_dir, clean_text = self._extract_tg_custom_dir(text)
            custom_dir = extra_dir or str(sess.get("custom_dir") or "")
            if doc and doc.get("file_name", "").lower().endswith(".torrent"):
                fi = await client.get(f"https://api.telegram.org/bot{bot_token}/getFile?file_id={doc.get('file_id')}")
                if fi.status_code == 200:
                    fp = fi.json().get("result", {}).get("file_path")
                    dl = await client.get(f"https://api.telegram.org/file/bot{bot_token}/{fp}")
                    if dl.status_code == 200:
                        payload = {"torrent": (doc.get("file_name"), dl.content), "custom_dir": custom_dir}
                        if target_svc:
                            sessions.pop(chat_id, None)
                            await self._execute_tg_download(client, chat_id, target_svc, payload)
                        else:
                            sessions[chat_id] = {"step": "awaiting_service", **payload}
                            await self._prompt_tg_service(chat_id)
                        return True
            mags = re.findall(r"(magnet:\?[^\s\"'<>]+)", clean_text, re.I)
            urls = [u for u in re.findall(r"(https?://[^\s\"'<>]+)", clean_text, re.I) if not u.lower().endswith(".torrent")]
            if mags or urls:
                payload = {"magnets": mags, "urls": urls, "custom_dir": custom_dir}
                if target_svc:
                    sessions.pop(chat_id, None)
                    await self._execute_tg_download(client, chat_id, target_svc, payload)
                else:
                    sessions[chat_id] = {"step": "awaiting_service", **payload}
                    await self._prompt_tg_service(chat_id)
            else:
                await self.send_to_chat(chat_id, "⚠️ Aucun lien valide détecté. Envoie une URL, un <code>magnet:?</code> ou /annuler.")
            return True
        return False

    async def _handle_tgdl_callback(self, bot_token: str, chat_id: str, cb_id: str, msg_id: Any, data: str) -> None:
        sessions = getattr(self, "_tg_dl_sessions", None) or {}
        if data == "tgdl:cancel":
            sessions.pop(chat_id, None)
            await self.answer_callback_query(bot_token, cb_id, "Annulé")
            if msg_id:
                await self.edit_message(int(msg_id), "❌ Téléchargement annulé.", reply_markup={"inline_keyboard": []}, target_chat_id=chat_id)
            return
        if data.startswith("tgdl:svc:"):
            svc = data.split(":", 2)[2]
            sess = sessions.pop(chat_id, None)
            if not sess:
                await self.answer_callback_query(bot_token, cb_id, "Session expirée, renvoyez /dl.")
                return
            await self.answer_callback_query(bot_token, cb_id, f"Lancement sur {svc}...")
            if msg_id:
                await self.edit_message(int(msg_id), f"⏳ Lancement sur <b>{html.escape(svc)}</b>...", reply_markup={"inline_keyboard": []}, target_chat_id=chat_id)
            await self._execute_tg_download(self._get_client(), chat_id, svc, sess)

    async def _execute_tg_download(self, client: httpx.AsyncClient, chat_id: str, cat: str, sess: Dict[str, Any]) -> None:
        cfg_mode, configured_dir = resolve_service(cat)
        custom_dir = str(sess.get("custom_dir") or "").strip()
        if custom_dir:
            if custom_dir.startswith("/"):
                configured_dir = Path(custom_dir)
            else:
                safe_parts = [part for part in Path(custom_dir).parts if part not in ("", ".", "..")]
                if safe_parts:
                    configured_dir = Path(settings_db["download_base_dir"]).joinpath(*safe_parts)
        configured_dir.mkdir(parents=True, exist_ok=True)
        if sess.get("torrent"):
            fname, raw_bytes = sess["torrent"]
            info_hash, parsed_name = parse_torrent_bytes(raw_bytes)
            ad_data = await alldebrid_upload_file(client, fname, raw_bytes)
            ad_id = int(ad_data["id"]) if str(ad_data.get("id")).isdigit() else ad_data.get("id")
            ad_name = ad_data.get("name") or parsed_name
            info_hash = str(ad_data.get("hash") or info_hash).strip().lower()
            async with state_lock:
                torrents_db[info_hash] = {
                    "hash": info_hash, "ad_id": ad_id, "name": ad_name, "magnet_uri": "",
                    "category": cat, "transfer_mode": cfg_mode, "save_path": str(configured_dir),
                    "content_path": str(configured_dir / sanitize_filename(ad_name)),
                    "linked_paths": [], "size": int(ad_data.get("size") or 0), "progress": 0.0,
                    "state": "downloading", "added_on": int(time.time()), "completion_on": -1,
                    "deleted_on_ad": False, "error_msg": "", "is_debrided": bool(ad_data.get("ready")),
                    "debrid_cached": bool(ad_data.get("ready")), "seeders": 0,
                    "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                }
                save_state()
            await self.send_to_chat(chat_id, f"⚡ <b>.torrent lancé ({html.escape(cat)}) !</b>\n• <code>{html.escape(ad_name)}</code>\n• <b>Dossier</b> : <code>{html.escape(str(configured_dir))}</code>")
        for mag in sess.get("magnets") or []:
            try:
                info_hash, parsed_name = parse_magnet_uri(mag)
                ad_data = await alldebrid_upload_magnet(client, mag)
                ad_id = int(ad_data["id"]) if str(ad_data.get("id")).isdigit() else ad_data.get("id")
                ad_name = ad_data.get("name") or parsed_name
                info_hash = str(ad_data.get("hash") or info_hash).strip().lower()
                async with state_lock:
                    torrents_db[info_hash] = {
                        "hash": info_hash, "ad_id": ad_id, "name": ad_name, "magnet_uri": mag,
                        "category": cat, "transfer_mode": cfg_mode, "save_path": str(configured_dir),
                        "content_path": str(configured_dir / sanitize_filename(ad_name)),
                        "linked_paths": [], "size": int(ad_data.get("size") or 0), "progress": 0.0,
                        "state": "downloading", "added_on": int(time.time()), "completion_on": -1,
                        "deleted_on_ad": False, "error_msg": "", "is_debrided": bool(ad_data.get("ready")),
                        "debrid_cached": bool(ad_data.get("ready")), "seeders": 0,
                        "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                    }
                    save_state()
                await self.send_to_chat(chat_id, f"⚡ <b>Magnet lancé ({html.escape(cat)}) !</b>\n• <code>{html.escape(ad_name)}</code>\n• <b>Dossier</b> : <code>{html.escape(str(configured_dir))}</code>")
            except Exception as exc:
                await self.send_to_chat(chat_id, f"❌ <b>Erreur magnet :</b> <code>{html.escape(str(exc))}</code>")
        for u in sess.get("urls") or []:
            try:
                info_hash = hashlib.sha1(u.encode("utf-8")).hexdigest()
                raw_fname = Path(u.split("?")[0]).name or "fichier_ddl"
                async with state_lock:
                    torrents_db[info_hash] = {
                        "hash": info_hash, "ad_id": "DDL", "name": sanitize_filename(raw_fname) or "fichier_ddl",
                        "category": cat, "transfer_mode": "download", "save_path": str(configured_dir),
                        "content_path": str(configured_dir / sanitize_filename(raw_fname)),
                        "linked_paths": [], "size": 0, "progress": 0.0, "state": "resolving",
                        "added_on": int(time.time()), "completion_on": -1, "deleted_on_ad": False,
                        "missing_count": 0, "is_ddl": True, "original_url": u, "password": "",
                        "download_url": "", "error_msg": "",
                    }
                    save_state()
                await self.send_to_chat(chat_id, f"⚡ <b>DDL lancé ({html.escape(cat)}) !</b>\n• <b>Fichier</b> : <code>{html.escape(raw_fname)}</code>\n• <b>Dossier</b> : <code>{html.escape(str(configured_dir))}</code>")
            except Exception as exc:
                await self.send_to_chat(chat_id, f"❌ <b>Erreur DDL :</b> <code>{html.escape(str(exc))}</code>")

    async def handle_callback_query(
        self,
        bot_token: str,
        chat_id: str,
        cb: Dict[str, Any],
    ) -> None:
        cb_id = str(cb.get("id") or "")
        cb_msg = cb.get("message") or {}
        sender_chat_id = str(cb_msg.get("chat", {}).get("id", ""))
        sender_user_id = str(cb.get("from", {}).get("id", ""))
        sender_chat_type = str(cb_msg.get("chat", {}).get("type", ""))
        if not await self._is_authorized_tg_sender(bot_token, chat_id, sender_chat_id, sender_user_id, sender_chat_type):
            return

        data = str(cb.get("data") or "").strip()
        msg_id = cb_msg.get("message_id")
        if data.startswith("tgdl:"):
            await self._handle_tgdl_callback(bot_token, sender_chat_id, cb_id, msg_id, data)
            return
        if data.startswith("cf:"):
            await self._handle_conflict_callback(bot_token, sender_chat_id, cb_id, msg_id, data)
            return
        if not data.startswith("dl:"):
            await self.answer_callback_query(bot_token, cb_id)
            return

        parts = data.split(":", 2)
        if len(parts) != 3:
            await self.answer_callback_query(bot_token, cb_id, "Action invalide.")
            return

        action, alert_id = parts[1], parts[2]
        batch = self._dead_alert_batches.get(alert_id)
        if batch and batch.get("busy"):
            await self.answer_callback_query(bot_token, cb_id, "Action déjà en cours...")
            return

        from app.scanner import scanner_service

        if batch:
            batch["busy"] = True
            items = list(batch.get("items") or [])
            target_paths = list(batch.get("paths") or [])
        else:
            items = list(scanner_service.dead_symlinks or [])
            target_paths = [str(it.get("path")) for it in items if it.get("path")]

        scanner_url = self.get_scanner_url()
        base_header = self._format_dead_links_body(len(items) or (batch.get("count", 0) if batch else 0), items, scanner_url)

        try:
            if action == "prg":
                await self.answer_callback_query(bot_token, cb_id, "🗑️ Purge des liens morts en cours...")
                res = await scanner_service.clean_dead_symlinks(target_paths if target_paths else None, delete_from_arr=False)
                deleted = int(res.get("deleted") or 0)
                deleted_ad = int(res.get("deleted_ad") or 0)
                arr_matched = [it for it in items if it.get("media_id")]
                summary = f"\n\n✅ <b>Purge terminée :</b> {deleted} lien(s) mort(s) supprimé(s) sur disque"
                if deleted_ad > 0:
                    summary += f", {deleted_ad} magnet(s) orphelin(s) purgé(s) sur AllDebrid"
                summary += "."

                next_rows: List[List[Dict[str, str]]] = []
                if arr_matched:
                    next_rows.append([{"text": "🗑️ Supprimer aussi dans *arr", "callback_data": f"dl:delarr:{alert_id}"}])
                if _is_valid_telegram_button_url(scanner_url):
                    next_rows.append([{"text": "📁 Médiathèque OmniSym", "url": scanner_url}])
                rm = {"inline_keyboard": next_rows} if next_rows else {"inline_keyboard": []}
                if msg_id:
                    await self.edit_message(int(msg_id), base_header + summary, reply_markup=rm)

            elif action == "delarr":
                await self.answer_callback_query(bot_token, cb_id, "🗑️ Suppression dans Radarr / Sonarr...")
                arr_matched = [it for it in items if it.get("media_id")]
                arr_deleted = await scanner_service.delete_dead_items_from_arr(arr_matched)
                summary = f"\n\n🗑️ <b>Suppression *arr terminée :</b> {arr_deleted} média(s) supprimé(s) dans Radarr / Sonarr."
                rm = {"inline_keyboard": [[{"text": "📁 Médiathèque OmniSym", "url": scanner_url}]]} if _is_valid_telegram_button_url(scanner_url) else {"inline_keyboard": []}
                if msg_id:
                    await self.edit_message(int(msg_id), base_header + summary, reply_markup=rm)

            elif action == "res":
                await self.answer_callback_query(bot_token, cb_id, "🔍 Relance des recherches dans *arr...")
                matched_dead = [it for it in items if it.get("media_id")]
                unmatched_paths = [str(it.get("path")) for it in items if not it.get("media_id") and it.get("path")]

                if not matched_dead:
                    summary = "\n\n⚠️ <b>Aucun lien mort associé à Radarr / Sonarr.</b> Utilisez 🗑️ Purger pour supprimer les liens locaux."
                    rm = self._build_dead_links_keyboard(alert_id, scanner_url, include_actions=True)
                    if msg_id:
                        await self.edit_message(int(msg_id), base_header + summary, reply_markup=rm)
                    return

                success_count = 0
                cleaned_paths: List[str] = []
                for it in matched_dead:
                    res = await scanner_service.trigger_research_arr(
                        it.get("media_type", ""),
                        int(it["media_id"]),
                        it.get("path"),
                        it.get("media_instance"),
                    )
                    if res.get("status") == "success":
                        success_count += 1
                        if it.get("path"):
                            cleaned_paths.append(str(it["path"]))

                if cleaned_paths:
                    await scanner_service.clean_dead_symlinks(cleaned_paths, delete_from_arr=False)

                summary = f"\n\n🔍 <b>Recherche *arr relancée :</b> {success_count}/{len(matched_dead)} média(s) recherché(s) et purgé(s) du disque."
                next_rows = []
                if unmatched_paths:
                    if batch is not None:
                        batch["items"] = [it for it in items if not it.get("media_id")]
                        batch["paths"] = unmatched_paths
                    summary += f"\nℹ️ {len(unmatched_paths)} lien(s) non associé(s) à *arr restent en attente."
                    next_rows.append([{"text": f"🗑️ Purger les {len(unmatched_paths)} restant(s)", "callback_data": f"dl:prg:{alert_id}"}])
                if _is_valid_telegram_button_url(scanner_url):
                    next_rows.append([{"text": "📁 Médiathèque OmniSym", "url": scanner_url}])
                rm = {"inline_keyboard": next_rows} if next_rows else {"inline_keyboard": []}
                if msg_id:
                    await self.edit_message(int(msg_id), base_header + summary, reply_markup=rm)

            else:
                await self.answer_callback_query(bot_token, cb_id, "Action inconnue.")
        except Exception as exc:
            logger.warning(f"Erreur traitement callback Telegram '{data}': {exc}")
            await self.answer_callback_query(bot_token, cb_id, f"Erreur : {exc}", show_alert=True)
        finally:
            if batch:
                batch["busy"] = False

    async def notify_dead_links_cleaned(self, cleaned_count: int, deleted_arr: bool = False):
        if not settings_db.get("telegram_notify_clean_dead", True):
            return
        arr_info = " (et supprimés dans Radarr / Sonarr)" if deleted_arr else ""
        text = (
            f"🗑️ <b>OmniSym — Nettoyage de Liens Morts</b>\n\n"
            f"• <b>{cleaned_count}</b> lien(s) mort(s) supprimé(s){arr_info}."
        )
        await self.send_message(text)

    @staticmethod
    def render_ascii_progress_bar(pct: float, length: int = 10) -> str:
        """Génère une barre de progression ASCII : [████░░░░░░]."""
        pct = max(0.0, min(1.0, float(pct)))
        filled = int(round(pct * length))
        empty = max(0, length - filled)
        return "█" * filled + "░" * empty

    @staticmethod
    def _format_duration(total_seconds: float) -> str:
        if total_seconds is None or total_seconds < 0:
            return "--"
        sec = int(total_seconds)
        if sec < 60:
            return f"{sec}s"
        m = sec // 60
        s = sec % 60
        if m < 60:
            return f"{m}m {s:02d}s"
        h = m // 60
        rem_m = m % 60
        return f"{h}h {rem_m:02d}m"

    def format_progress_message(
        self,
        name: str,
        category: str,
        mode: str,
        bytes_copied: int,
        total_expected: int,
        instant_speed: float,
        eta_seconds: int = 0,
        elapsed_seconds: int = 0,
        waiting_slot: bool = False,
    ) -> str:
        pct_fraction = (bytes_copied / total_expected) if total_expected > 0 else 0.0
        pct_fraction = max(0.0, min(1.0, pct_fraction))
        pct_int = int(round(pct_fraction * 100))
        pbar = self.render_ascii_progress_bar(pct_fraction, length=10)

        cur_size_str = self._format_size(bytes_copied)
        total_size_str = self._format_size(total_expected) if total_expected > 0 else "--"
        speed_str = self._format_speed(int(instant_speed)) if instant_speed > 0 else "--"
        eta_str = self._format_duration(eta_seconds) if eta_seconds > 0 else "--"
        elapsed_str = self._format_duration(elapsed_seconds) if elapsed_seconds > 0 else "0s"

        text = (
            f"📥 <b>OmniSym — Téléchargement en cours</b>\n\n"
            f"• <b>Nom</b> : <code>{html.escape(str(name))}</code>\n"
            f"• <b>Catégorie</b> : <code>{html.escape(str(category or 'Aucune'))}</code>\n"
            f"• <b>Progression</b> : <code>[{pbar}] {pct_int}%</code>\n"
            f"• <b>Taille</b> : <b>{cur_size_str}</b> / {total_size_str}\n"
            f"• <b>Vitesse</b> : <b>{speed_str}</b>\n"
            f"• <b>Temps</b> : ⏱️ Écoulé : {elapsed_str} | ⏳ Restant : {eta_str}"
        )
        return text

    def format_complete_message(
        self,
        name: str,
        category: str,
        mode: str,
        size_bytes: int = 0,
        duration: float = 0.0,
        avg_speed: int = 0,
    ) -> str:
        mode_badge = "📥 Téléchargement réel" if mode == "download" else "🔗 Symlink"
        size_str = self._format_size(size_bytes)
        speed_str = self._format_speed(avg_speed) if avg_speed > 0 else ""
        dur_str = self._format_duration(duration) if duration > 0 else ""

        details = []
        if size_bytes > 0:
            details.append(f"• <b>Taille</b> : <b>{size_str}</b>")
        if dur_str:
            details.append(f"• <b>Durée</b> : {dur_str}")
        if speed_str and mode == "download":
            details.append(f"• <b>Vitesse moyenne</b> : <b>{speed_str}</b>")

        details_txt = "\n".join(details)
        if details_txt:
            details_txt = "\n" + details_txt

        text = (
            f"✅ <b>OmniSym — Récupération Terminée</b>\n\n"
            f"• <b>Nom</b> : <code>{html.escape(str(name))}</code>\n"
            f"• <b>Catégorie</b> : <code>{html.escape(str(category or 'Aucune'))}</code>\n"
            f"• <b>Mode</b> : {mode_badge}{details_txt}"
        )
        return text

    async def notify_download_complete(
        self,
        name: str,
        category: str,
        mode: str,
        size_bytes: int = 0,
        duration: float = 0.0,
        avg_speed: int = 0,
    ):
        if not settings_db.get("telegram_notify_download_complete", True):
            return
        text = self.format_complete_message(name, category, mode, size_bytes, duration, avg_speed)
        await self.send_message(text)

    async def notify_file_conflict(
        self,
        item_hash: str,
        name: str,
        files: List[Dict[str, Any]],
        total: Optional[int] = None,
    ) -> None:
        if not settings_db.get("telegram_enabled", False):
            return
        cnt = int(total or len(files) or 1)
        preview_lines = [
            f"• <code>{html.escape(str(f.get('name') or f.get('dst') or ''))}</code>"
            for f in (files or [])[:5]
            if f.get("name") or f.get("dst")
        ]
        if cnt > 5:
            preview_lines.append(f"• <i>(+{cnt - 5} autre(s))</i>")
        files_block = "\n".join(preview_lines) if preview_lines else "• <i>Fichier existant</i>"
        text = (
            f"⚠️ <b>OmniSym — Conflit : fichier déjà existant</b>\n\n"
            f"📦 <b>Élément</b> : {html.escape(str(name))}\n"
            f"📄 <b>Fichier(s)</b> :\n{files_block}\n\n"
            f"Choisissez une action :"
        )
        h = str(item_hash).strip().lower()
        reply_markup = {
            "inline_keyboard": [
                [
                    {"text": "📝 Renommer", "callback_data": f"cf:rename:{h}"},
                    {"text": "⏭️ Ignorer", "callback_data": f"cf:skip:{h}"},
                    {"text": "♻️ Écraser", "callback_data": f"cf:overwrite:{h}"},
                ]
            ]
        }
        await self.send_message(text, reply_markup=reply_markup)

    async def _handle_conflict_callback(
        self,
        bot_token: str,
        chat_id: str,
        cb_id: str,
        msg_id: Optional[int],
        data: str,
    ) -> None:
        parts = data.split(":", 2)
        if len(parts) != 3:
            await self.answer_callback_query(bot_token, cb_id, "Action invalide.")
            return
        action, item_hash = parts[1].strip().lower(), parts[2].strip().lower()
        if action not in ("rename", "skip", "overwrite"):
            await self.answer_callback_query(bot_token, cb_id, "Action inconnue.")
            return
        labels = {"rename": "📝 Renommer", "skip": "⏭️ Ignorer", "overwrite": "♻️ Écraser"}
        item_name = item_hash[:8]
        found = False
        async with state_lock:
            item = torrents_db.get(item_hash)
            if item:
                found = True
                item_name = str(item.get("name") or item_hash[:8])
                item["conflict_action"] = action
                item.pop("conflict_info", None)
                item["error_msg"] = ""
                item["state"] = "queued" if item.get("is_ddl") else "checkingDL"
                item["restart_nonce"] = int(item.get("restart_nonce") or 0) + 1
                save_state()
        if not found:
            await self.answer_callback_query(bot_token, cb_id, "Élément introuvable dans la file.")
            return
        from app.worker import wake_worker
        wake_worker()
        await self.answer_callback_query(bot_token, cb_id, f"Action appliquée : {labels[action]}")
        if msg_id:
            await self.edit_message(
                msg_id,
                f"✅ <b>Conflit résolu</b>\n📦 {html.escape(item_name)}\n➡️ Action : <b>{labels[action]}</b>",
                reply_markup={"inline_keyboard": []},
                target_chat_id=chat_id,
            )

    async def notify_error(self, title: str, message: str):
        if not settings_db.get("telegram_notify_error", True):
            return
        text = (
            f"❌ <b>OmniSym — Erreur Détectée</b>\n\n"
            f"• <b>Contexte</b> : {html.escape(str(title))}\n"
            f"• <b>Détails</b> : <code>{html.escape(str(message))}</code>"
        )
        await self.send_message(text)

    async def notify_disk_space_low(self, alerts: List[Dict[str, Any]], threshold_gb: float):
        if not settings_db.get("telegram_notify_disk_space", True):
            return
        if not alerts:
            return
        lines = []
        for vol in alerts:
            lbl = html.escape(str(vol.get("label") or vol.get("path") or "Volume"))
            path = html.escape(str(vol.get("path") or ""))
            free_str = self._format_size(int(vol.get("free_bytes") or 0))
            tot_str = self._format_size(int(vol.get("total_bytes") or 0))
            pct = vol.get("used_pct", 0)
            lines.append(
                f"• <b>{lbl}</b> (<code>{path}</code>)\n"
                f"  Libre : <b>{free_str}</b> / {tot_str} ({pct}% utilisé)"
            )
        thresh_label = f"{int(threshold_gb)}" if float(threshold_gb).is_integer() else f"{threshold_gb:.1f}"
        text = (
            f"⚠️ <b>OmniSym — Alerte Espace Disque Faible !</b>\n\n"
            f"L'espace libre est passé sous le seuil configuré de <b>{thresh_label} Go</b> :\n\n"
            + "\n".join(lines)
        )
        await self.send_message(text)

    @staticmethod
    def _format_size(b: int) -> str:
        if b <= 0:
            return "0 B"
        val = float(b)
        for unit in ["B", "Ko", "Mo", "Go", "To"]:
            if val < 1024.0:
                return f"{val:.2f} {unit}"
            val /= 1024.0
        return f"{val:.2f} Po"

    @staticmethod
    def _format_speed(bps: int) -> str:
        if bps <= 0:
            return "0 Mo/s"
        mbs = bps / (1024 * 1024)
        if mbs < 1:
            return f"{(bps / 1024):.1f} Ko/s"
        return f"{mbs:.2f} Mo/s"


notifier = TelegramNotifier()


class TelegramProgressTracker:
    """Suivi et mise à jour dynamique de la progression d'un téléchargement sur Telegram."""

    def __init__(
        self,
        name: str,
        category: str,
        mode: str,
        total_expected: int,
        loop: asyncio.AbstractEventLoop,
    ):
        self.name = name
        self.category = category
        self.mode = mode
        self.total_expected = total_expected
        self.loop = loop
        self.waiting_slot = False
        self.message_id: Optional[int] = None
        self.last_update_time: float = 0.0
        self.last_pct: float = -1.0
        self.start_time: float = time.time()
        self.is_updating: bool = False
        self.closed: bool = False

    async def init_message(self) -> None:
        if not settings_db.get("telegram_notify_progress", True):
            return
        initial_text = notifier.format_progress_message(
            name=self.name,
            category=self.category,
            mode=self.mode,
            bytes_copied=0,
            total_expected=self.total_expected,
            instant_speed=0.0,
            eta_seconds=0,
            elapsed_seconds=0,
        )
        self.message_id = await notifier.send_message_get_id(initial_text)
        self.last_update_time = time.time()

    def update_progress(self, bytes_copied: int, total_expected: int, instant_speed: float, waiting_slot: bool = False) -> None:
        if not self.message_id or self.closed:
            return
        now = time.time()
        pct = (bytes_copied / total_expected) if total_expected > 0 else 0.0
        time_elapsed = now - self.last_update_time
        pct_jump = abs(pct - self.last_pct)

        # Régulation Telegram : au moins 3s entre deux requêtes, ou saut de 10%
        slot_changed = bool(waiting_slot) != bool(self.waiting_slot)
        self.waiting_slot = bool(waiting_slot)
        if time_elapsed < 3.0 and not slot_changed:
            return
        if time_elapsed >= 4.5 or pct_jump >= 0.10:
            if not self.is_updating:
                self.is_updating = True
                self.last_update_time = now
                self.last_pct = pct
                rem_bytes = max(0, total_expected - bytes_copied)
                eta = int(rem_bytes / instant_speed) if instant_speed > 0 else 0
                elapsed = max(0, int(now - self.start_time))

                asyncio.run_coroutine_threadsafe(
                    self._dispatch_edit(bytes_copied, total_expected, instant_speed, eta, elapsed),
                    self.loop,
                )

    async def _dispatch_edit(
        self,
        bytes_copied: int,
        total_expected: int,
        instant_speed: float,
        eta: int,
        elapsed: int,
    ) -> None:
        try:
            if self.message_id and not self.closed:
                text = notifier.format_progress_message(
                    name=self.name,
                    category=self.category,
                    mode=self.mode,
                    bytes_copied=bytes_copied,
                    total_expected=total_expected,
                    instant_speed=instant_speed,
                    eta_seconds=eta,
                    elapsed_seconds=elapsed,
                    waiting_slot=self.waiting_slot,
                )
                await notifier.edit_message(self.message_id, text)
        except Exception as e:
            logger.debug(f"TelegramProgressTracker edit: {e}")
        finally:
            self.is_updating = False

    async def complete(self, total_copied: int, duration: float, avg_speed: int) -> None:
        self.closed = True
        if not settings_db.get("telegram_notify_download_complete", True):
            return
        if self.message_id:
            text = notifier.format_complete_message(
                name=self.name,
                category=self.category,
                mode=self.mode,
                size_bytes=total_copied,
                duration=duration,
                avg_speed=avg_speed,
            )
            ok = await notifier.edit_message(self.message_id, text)
            if not ok:
                await notifier.send_message(text)
        else:
            await notifier.notify_download_complete(
                name=self.name,
                category=self.category,
                mode=self.mode,
                size_bytes=total_copied,
                duration=duration,
                avg_speed=avg_speed,
            )

    async def fail(self, error_message: str) -> None:
        self.closed = True
        if self.message_id:
            text = (
                f"❌ <b>OmniSym — Téléchargement Interrompu</b>\n\n"
                f"• <b>Nom</b> : <code>{html.escape(str(self.name))}</code>\n"
                f"• <b>Erreur</b> : <code>{html.escape(str(error_message))}</code>"
            )
            await notifier.edit_message(self.message_id, text)


async def run_telegram_listener() -> None:
    """Écoute en tâche de fond les messages Telegram entrants pour ajouter automatiquement les liens partagés."""
    last_update_id = 0
    logger.info("Module d'écoute Telegram en tâche de fond actif.")

    while True:
        try:
            enabled = settings_db.get("telegram_enabled", False)
            bot_token = str(settings_db.get("telegram_bot_token", "")).strip()
            chat_id = str(settings_db.get("telegram_chat_id", "")).strip()

            if not enabled or not bot_token or not chat_id:
                await asyncio.sleep(8)
                continue

            url = f"https://api.telegram.org/bot{bot_token}/getUpdates"
            params = {"offset": last_update_id + 1, "timeout": 15}

            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    for upd in data.get("result", []):
                        last_update_id = max(last_update_id, upd.get("update_id", 0))
                        cb = upd.get("callback_query")
                        if cb:
                            await notifier.handle_callback_query(bot_token, chat_id, cb)
                            continue
                        msg = upd.get("message") or upd.get("channel_post")
                        if not msg:
                            continue

                        # Sécurité stricte : ignorer les messages qui ne viennent pas du chat_id autorisé
                        sender_chat_id = str(msg.get("chat", {}).get("id", ""))
                        sender_chat_type = str(msg.get("chat", {}).get("type", ""))
                        sender_user_id = str((msg.get("from") or {}).get("id", ""))
                        if not await notifier._is_authorized_tg_sender(bot_token, chat_id, sender_chat_id, sender_user_id, sender_chat_type):
                            continue

                        text = str(msg.get("text") or msg.get("caption") or "").strip()
                        if text:
                            logger.info(f"Telegram msg reçu (chat={sender_chat_id}): {text[:40]}")
                        doc = msg.get("document")
                        if await notifier.handle_tgdl_message(client, bot_token, sender_chat_id, text, doc):
                            continue

                        cat = notifier._get_default_tg_service() or "torrent-direct"
                        cfg_mode, configured_dir = resolve_service(cat)
                        configured_dir.mkdir(parents=True, exist_ok=True)

                        # Cas 1 : Fichier .torrent envoyé sur Telegram
                        if doc and doc.get("file_name", "").lower().endswith(".torrent"):
                            file_id = doc.get("file_id")
                            f_info_resp = await client.get(f"https://api.telegram.org/bot{bot_token}/getFile?file_id={file_id}")
                            if f_info_resp.status_code == 200:
                                file_path = f_info_resp.json().get("result", {}).get("file_path")
                                dl_resp = await client.get(f"https://api.telegram.org/file/bot{bot_token}/{file_path}")
                                if dl_resp.status_code == 200:
                                    raw_bytes = dl_resp.content
                                    info_hash, parsed_name = parse_torrent_bytes(raw_bytes)
                                    ad_data = await alldebrid_upload_file(client, doc.get("file_name"), raw_bytes)
                                    ad_id = ad_data.get("id")
                                    if str(ad_id).isdigit():
                                        ad_id = int(ad_id)
                                    ad_name = ad_data.get("name") or parsed_name
                                    real_hash = str(ad_data.get("hash") or "").strip().lower()
                                    if real_hash:
                                        info_hash = real_hash
                                    async with state_lock:
                                        torrents_db[info_hash] = {
                                            "hash": info_hash,
                                            "ad_id": ad_id,
                                            "name": ad_name,
                                            "magnet_uri": "",
                                            "category": cat,
                                            "transfer_mode": cfg_mode,
                                            "save_path": str(configured_dir),
                                            "content_path": str(configured_dir / sanitize_filename(ad_name)),
                                            "linked_paths": [],
                                            "size": int(ad_data.get("size") or 0),
                                            "progress": 0.0,
                                            "state": "downloading",
                                            "added_on": int(time.time()),
                                            "completion_on": -1,
                                            "deleted_on_ad": False,
                                            "error_msg": "",
                                            "is_debrided": bool(ad_data.get("ready", False)),
                                            "debrid_cached": bool(ad_data.get("ready", False)),
                                            "seeders": 0,
                                            "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                                        }
                                        save_state()
                                    await notifier.send_to_chat(sender_chat_id, f"⚡ <b>Fichier .torrent reçu via Telegram !</b>\n\n• <b>Nom</b> : <code>{html.escape(ad_name)}</code>\n• <b>Mode</b> : {cfg_mode}")

                        # Cas 2 : Magnet ou Lien URL dans le texte
                        if text:
                            magnets = re.findall(r"(magnet:\?[^\s\"'<>]+)", text, re.IGNORECASE)
                            for mag in magnets:
                                try:
                                    info_hash, parsed_name = parse_magnet_uri(mag)
                                    ad_data = await alldebrid_upload_magnet(client, mag)
                                    ad_id = ad_data.get("id")
                                    if str(ad_id).isdigit():
                                        ad_id = int(ad_id)
                                    ad_name = ad_data.get("name") or parsed_name
                                    real_hash = str(ad_data.get("hash") or "").strip().lower()
                                    if real_hash:
                                        info_hash = real_hash
                                    async with state_lock:
                                        torrents_db[info_hash] = {
                                            "hash": info_hash,
                                            "ad_id": ad_id,
                                            "name": ad_name,
                                            "magnet_uri": mag,
                                            "category": cat,
                                            "transfer_mode": cfg_mode,
                                            "save_path": str(configured_dir),
                                            "content_path": str(configured_dir / sanitize_filename(ad_name)),
                                            "linked_paths": [],
                                            "size": int(ad_data.get("size") or 0),
                                            "progress": 0.0,
                                            "state": "downloading",
                                            "added_on": int(time.time()),
                                            "completion_on": -1,
                                            "deleted_on_ad": False,
                                            "error_msg": "",
                                            "is_debrided": bool(ad_data.get("ready", False)),
                                            "debrid_cached": bool(ad_data.get("ready", False)),
                                            "seeders": 0,
                                            "cloud_status": "Débridé (Cache)" if ad_data.get("ready") else "En attente débridage",
                                        }
                                        save_state()
                                    await notifier.send_to_chat(sender_chat_id, f"⚡ <b>Magnet reçu via Telegram !</b>\n\n• <b>Nom</b> : <code>{html.escape(ad_name)}</code>\n• <b>Statut</b> : En cours de débridage ({cfg_mode})")
                                except Exception as exc:
                                    await notifier.send_to_chat(sender_chat_id, f"❌ <b>Erreur ajout magnet :</b> <code>{html.escape(str(exc))}</code>")

                            urls = [u for u in re.findall(r"(https?://[^\s\"'<>]+)", text, re.IGNORECASE) if not u.lower().endswith(".torrent")]
                            for u in urls:
                                try:
                                    custom_ddl_dir = settings_db.get("ddl_download_dir")
                                    ddl_save_dir = Path(custom_ddl_dir) if custom_ddl_dir else configured_dir
                                    ddl_save_dir.mkdir(parents=True, exist_ok=True)
                                    info_hash = hashlib.sha1(u.encode("utf-8")).hexdigest()
                                    raw_fname = Path(u.split("?")[0]).name or "fichier_ddl"
                                    async with state_lock:
                                        torrents_db[info_hash] = {
                                            "hash": info_hash,
                                            "ad_id": "DDL",
                                            "name": sanitize_filename(raw_fname) or "fichier_ddl",
                                            "category": cat,
                                            "transfer_mode": "download",
                                            "save_path": str(ddl_save_dir),
                                            "content_path": str(ddl_save_dir / sanitize_filename(raw_fname)),
                                            "linked_paths": [],
                                            "size": 0,
                                            "progress": 0.0,
                                            "state": "resolving",
                                            "added_on": int(time.time()),
                                            "completion_on": -1,
                                            "deleted_on_ad": False,
                                            "missing_count": 0,
                                            "is_ddl": True,
                                            "original_url": u,
                                            "password": "",
                                            "download_url": "",
                                            "error_msg": "",
                                        }
                                        save_state()
                                    await notifier.send_to_chat(sender_chat_id, f"⚡ <b>Lien DDL reçu via Telegram !</b>\n\n• <b>Fichier</b> : <code>{html.escape(raw_fname)}</code>\n• <b>Statut</b> : Résolution lancée")
                                except Exception as exc:
                                    await notifier.send_to_chat(sender_chat_id, f"❌ <b>Erreur ajout DDL :</b> <code>{html.escape(str(exc))}</code>")
                else:
                    logger.warning(f"Erreur HTTP getUpdates Telegram ({resp.status_code}): {resp.text[:200]}")
                    await asyncio.sleep(5)
        except asyncio.CancelledError:
            logger.info("Arrêt de l'écouteur Telegram.")
            break
        except Exception as e:
            logger.error(f"Erreur listener Telegram: {e}", exc_info=True)
            await asyncio.sleep(6)


    async def notify_delete_audit(self, audit_entry: Dict[str, Any]) -> None:
        if not self.enabled:
            return
        try:
            aid = audit_entry.get("audit_id", "-")
            mode = audit_entry.get("delete_mode", "-")
            status = audit_entry.get("status", "-")
            count = len(audit_entry.get("hashes") or [])
            msg = (
                f"🗑️ *Audit suppression OmniSym* (`{aid}`)\n"
                f"• Statut : *{status}* | Mode : `{mode}` ({count} élément(s))"
            )
            await self.send_message(msg)
        except Exception as exc:
            logger.debug(f"[TG] notify_delete_audit ignoré : {exc}")
