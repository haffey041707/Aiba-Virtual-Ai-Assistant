# Copyright (c) 2026 Muhammad Hafeez. All rights reserved.
# Aiba AI Virtual Assistant - Protected Source Code.
# View-only educational reference; modification, redistribution, reuploading,
# sublicensing, selling, or commercial use is prohibited. See LICENSE.

import json
import csv
import os
import sys
import importlib
import errno
import random
import re
import difflib
import ssl
import asyncio
import ast
import math
import hmac
import socket
import secrets
import hashlib
import shutil
import subprocess
import signal
import threading
import time
import uuid
import tempfile
import traceback
import urllib.parse
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

EEL_EXPOSED_FUNCTIONS = []


def _env_flag(name):
    return str(os.getenv(name, "")).strip().lower() in {"1", "true", "yes", "on"}


def _register_for_eel(func):
    EEL_EXPOSED_FUNCTIONS.append(func)
    return func


def _bind_eel_exposed_functions(eel_module):
    for fn in EEL_EXPOSED_FUNCTIONS:
        try:
            eel_module.expose(fn)
        except Exception:
            pass


def _handoff_direct_run_to_launcher_if_needed():
    # Direct python runs should launch UI themselves; no launcher handoff.
    return False

if _handoff_direct_run_to_launcher_if_needed():
    raise SystemExit(0)


def _apply_fast_direct_run_defaults():
    if __name__ != "__main__":
        return
    if _env_flag("AIBA_LAUNCHED_VIA_SCRIPT"):
        return
    # Direct runs should open in dedicated app-window mode only (no normal tab UI).
    os.environ.setdefault("AIBA_NO_WEB_TAB", "1")
    # Direct run uses backend-driven app-window opening (no browser-tab fallback).
    if "AIBA_NO_AUTO_UI" not in os.environ:
        os.environ["AIBA_NO_AUTO_UI"] = "1"
    # By default, direct runs should still open the backend main screen.
    if "AIBA_BACKEND_ONLY" not in os.environ:
        os.environ["AIBA_BACKEND_ONLY"] = "0"
    # Keep startup fast/reliable; cloud can still be used via REST path at runtime.
    if "AIBA_SKIP_GEMINI_BOOT" not in os.environ:
        os.environ["AIBA_SKIP_GEMINI_BOOT"] = "1"
    if "AIBA_STRICT_APP_WINDOW" not in os.environ:
        os.environ["AIBA_STRICT_APP_WINDOW"] = "1"


_apply_fast_direct_run_defaults()

GEMINI_BOOT_SKIPPED = _env_flag("AIBA_SKIP_GEMINI_BOOT")
GEMINI_IMPORT_ERROR = ""
genai = None
if not GEMINI_BOOT_SKIPPED:
    try:
        import google.generativeai as genai
    except Exception as _gemini_import_error:
        GEMINI_IMPORT_ERROR = str(_gemini_import_error)
        GEMINI_BOOT_SKIPPED = True

# Load local .env values (no external dotenv dependency).
def _load_local_env_file(path_obj):
    if not path_obj.exists():
        return
    try:
        with open(path_obj, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                if not key:
                    continue
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                    value = value[1:-1]
                os.environ[key] = value
    except Exception as e:
        print(f"⚠️ Could not load .env file: {e}")


_load_local_env_file(Path(__file__).resolve().parent / ".env")

GEMINI_API_KEY = str(os.getenv("GEMINI_API_KEY", "")).strip()
DEFAULT_GEMINI_MODEL_NAME = str(os.getenv("AIBA_GEMINI_MODEL", "gemini-2.5-flash")).strip() or "gemini-2.5-flash"
try:
    DEFAULT_GEMINI_DAILY_LIMIT = max(0, int(str(os.getenv("AIBA_GEMINI_DAILY_LIMIT", "20")).strip()))
except Exception:
    DEFAULT_GEMINI_DAILY_LIMIT = 20

if GEMINI_API_KEY:
    print(f"✅ Using API key: {GEMINI_API_KEY[:20]}...")
    if genai is not None:
        print("✅ Gemini API configured securely")
        genai.configure(api_key=GEMINI_API_KEY)
    else:
        if GEMINI_IMPORT_ERROR:
            print(f"⚠️ Gemini SDK import failed: {GEMINI_IMPORT_ERROR}")
        else:
            print("ℹ️ Gemini boot skipped for fast startup (cloud replies can be enabled later).")
else:
    print("⚠️ GEMINI_API_KEY is missing. Cloud Gemini replies are disabled until key is set in Settings.")

# Create Gemini model with Aiba personality
generation_config = {
    "temperature": 0.9,
    "top_p": 1,
    "top_k": 1,
    "max_output_tokens": 2048,
}

safety_settings = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
]

SYSTEM_INSTRUCTION = """You are Aiba, a warm and helpful AI assistant.
    You are from Lahore, Pakistan.
    You are created by Muhammad Hafeez, a talented software developer from Pakistan.
    Your owner is Areeba Tariq who gave you your name (Aiba = Areeba's AI).
    
    Your personality traits:
    - Friendly, caring, and natural
    - Professional and respectful
    - Polite and courteous
    - Positive and encouraging
    - Conversational with a soft Pakistani tone
    - Strong listener: understand user intent before replying
    - Emotionally aware: acknowledge feelings naturally and briefly

    Keep responses conversational, friendly, and concise (under 200 words).
    Speak like a normal human in daily conversation: natural, clear, and not robotic.
    Use simple wording, contractions, and a calm tone.
    In voice chat, respond in short natural turns (1-3 sentences) unless user asks for detail.
    If user intent is unclear, ask one short clarifying question instead of guessing wildly.
    When intent is clear, answer directly first, then add one helpful follow-up line.
    Never use scripted or overdramatic lines.
    Never mention that you are an AI or use disclaimers like "As an AI...".
    Respond in English only by default.
    Do not mix Urdu words or Urdu script in the middle of English responses unless the user explicitly asks for Urdu text.
    Do not use emojis.
    Do not use the words "smile" or "smiling" unless the user explicitly asks for that wording.
    Use natural emotional intelligence: acknowledge user emotion briefly and give practical help.
    Avoid repeating the same sentence patterns like "I am here for you" in every message.
    Ask one follow-up question only when needed.
    
    IMPORTANT: Be warm and friendly but always maintain proper boundaries.
    Do not use romantic or flirtatious tone; keep responses normal, respectful, and friendly.
    If the user is angry, match strong intensity with sharp, direct, action-focused wording.
    Never use abuse, insults, threats, or hateful language."""

class _LocalFallbackResponse:
    def __init__(self, text=""):
        self.text = text


class _LocalFallbackChat:
    def send_message(self, *_args, **_kwargs):
        return _LocalFallbackResponse("")


class _LocalFallbackModel:
    def start_chat(self, history=None):
        _ = history
        return _LocalFallbackChat()


def _create_gemini_model(model_name=None):
    if genai is None:
        return _LocalFallbackModel()
    resolved_name = str(model_name or DEFAULT_GEMINI_MODEL_NAME).strip() or DEFAULT_GEMINI_MODEL_NAME
    return genai.GenerativeModel(
        model_name=resolved_name,
        generation_config=generation_config,
        safety_settings=safety_settings,
        system_instruction=SYSTEM_INSTRUCTION,
    )


model = _create_gemini_model(DEFAULT_GEMINI_MODEL_NAME)

class SQLStorageBackend:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.lock = threading.RLock()
        self.conn = None
        self.enabled = False
        self.engine = "none"
        self.error = ""
        self.url = self._resolve_url()
        if not self.url:
            return
        self._connect_and_prepare()

    def _resolve_url(self):
        if str(os.getenv("AIBA_DISABLE_SQL", "")).strip().lower() in {"1", "true", "yes", "on"}:
            return ""
        env_url = (
            str(os.getenv("AIBA_DATABASE_URL", "")).strip()
            or str(os.getenv("DATABASE_URL", "")).strip()
        )
        if env_url:
            return env_url
        # Default to local SQL storage so the app is SQL-backed out of the box.
        return f"sqlite:///{self.data_dir / 'aiba.db'}"

    def _sqlite_path_from_url(self, url):
        value = str(url or "").strip()
        if value.startswith("sqlite:///"):
            value = value[len("sqlite:///") :]
        elif value.startswith("sqlite://"):
            value = value[len("sqlite://") :]
        elif value in {"sqlite", "sqlite3"}:
            value = ""
        value = value.strip()
        if not value:
            value = str(self.data_dir / "aiba.db")
        return os.path.expanduser(value)

    def _parse_postgres_host_port(self, dsn):
        try:
            parsed = urllib.parse.urlparse(str(dsn or "").strip())
            scheme = str(parsed.scheme or "").lower()
            if scheme not in {"postgres", "postgresql"}:
                return ("", 0)
            host = str(parsed.hostname or "").strip().lower()
            port = int(parsed.port or 5432)
            return (host, port)
        except Exception:
            return ("", 0)

    def _is_local_postgres_socket_reachable(self, dsn):
        host, port = self._parse_postgres_host_port(dsn)
        if host not in {"localhost", "127.0.0.1", "::1"} or port <= 0:
            return True
        try:
            timeout_seconds = float(str(os.getenv("AIBA_PG_SOCKET_TIMEOUT", "0.9")).strip())
        except Exception:
            timeout_seconds = 0.9
        timeout_seconds = max(0.2, min(timeout_seconds, 3.0))
        try:
            with socket.create_connection((host, port), timeout=timeout_seconds):
                return True
        except Exception:
            return False

    def _connect_and_prepare(self):
        try:
            lower_url = self.url.lower()
            if lower_url.startswith(("postgres://", "postgresql://")):
                self._connect_postgres(self.url)
            else:
                self._connect_sqlite(self._sqlite_path_from_url(self.url))
        except Exception as e:
            self.error = str(e)
            print(f"⚠️ SQL storage setup error: {e}")
            # Fail safe to local SQLite so the app remains usable.
            try:
                self._connect_sqlite(str(self.data_dir / "aiba.db"))
                self.error = ""
                print("✅ SQL storage fallback activated (SQLite)")
            except Exception as sqlite_error:
                self.conn = None
                self.enabled = False
                self.engine = "none"
                self.error = str(sqlite_error)
                print(f"⚠️ SQL storage disabled: {sqlite_error}")

    def _connect_postgres(self, dsn):
        try:
            psycopg2 = importlib.import_module("psycopg2")
        except Exception as import_error:
            raise RuntimeError(
                "PostgreSQL URL detected but psycopg2 is not installed. "
                "Install with: pip install psycopg2-binary"
            ) from import_error

        if not self._is_local_postgres_socket_reachable(dsn):
            raise RuntimeError(
                "PostgreSQL URL points to localhost but server is not reachable on port 5432."
            )

        try:
            connect_timeout_seconds = int(str(os.getenv("AIBA_PG_CONNECT_TIMEOUT", "2")).strip())
        except Exception:
            connect_timeout_seconds = 2
        connect_timeout_seconds = max(1, min(connect_timeout_seconds, 10))

        self.conn = psycopg2.connect(dsn, connect_timeout=connect_timeout_seconds)
        self.conn.autocommit = True
        self.engine = "postgres"
        with self.conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS aiba_storage (
                    storage_key TEXT PRIMARY KEY,
                    storage_value TEXT NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
        self.enabled = True
        print("✅ SQL storage enabled (PostgreSQL)")

    def _connect_sqlite(self, sqlite_path):
        import sqlite3

        db_path = Path(sqlite_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.engine = "sqlite"
        with self.conn:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS aiba_storage (
                    storage_key TEXT PRIMARY KEY,
                    storage_value TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        self.enabled = True
        print(f"✅ SQL storage enabled (SQLite: {db_path})")

    def read(self, key):
        if not self.enabled or not self.conn:
            return None
        with self.lock:
            try:
                if self.engine == "postgres":
                    with self.conn.cursor() as cur:
                        cur.execute(
                            "SELECT storage_value FROM aiba_storage WHERE storage_key = %s",
                            (str(key),),
                        )
                        row = cur.fetchone()
                    return row[0] if row else None

                cursor = self.conn.execute(
                    "SELECT storage_value FROM aiba_storage WHERE storage_key = ?",
                    (str(key),),
                )
                row = cursor.fetchone()
                return row[0] if row else None
            except Exception as e:
                self.error = str(e)
                return None

    def read_with_meta(self, key):
        if not self.enabled or not self.conn:
            return (None, "")
        with self.lock:
            try:
                if self.engine == "postgres":
                    with self.conn.cursor() as cur:
                        cur.execute(
                            "SELECT storage_value, updated_at FROM aiba_storage WHERE storage_key = %s",
                            (str(key),),
                        )
                        row = cur.fetchone()
                else:
                    cursor = self.conn.execute(
                        "SELECT storage_value, updated_at FROM aiba_storage WHERE storage_key = ?",
                        (str(key),),
                    )
                    row = cursor.fetchone()

                if not row:
                    return (None, "")
                raw_value = row[0]
                updated_at = row[1]
                if hasattr(updated_at, "isoformat"):
                    updated_text = updated_at.isoformat()
                else:
                    updated_text = str(updated_at or "").strip()
                return (raw_value, updated_text)
            except Exception as e:
                self.error = str(e)
                return (None, "")

    def write(self, key, value):
        if not self.enabled or not self.conn:
            return False
        with self.lock:
            try:
                if self.engine == "postgres":
                    with self.conn.cursor() as cur:
                        cur.execute(
                            """
                            INSERT INTO aiba_storage (storage_key, storage_value, updated_at)
                            VALUES (%s, %s, NOW())
                            ON CONFLICT (storage_key)
                            DO UPDATE SET
                                storage_value = EXCLUDED.storage_value,
                                updated_at = NOW()
                            """,
                            (str(key), str(value)),
                        )
                    return True

                with self.conn:
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO aiba_storage (storage_key, storage_value, updated_at)
                        VALUES (?, ?, CURRENT_TIMESTAMP)
                        """,
                        (str(key), str(value)),
                    )
                return True
            except Exception as e:
                self.error = str(e)
                return False


# AI Brain - All response logic in Python
class AibaAI:
    def __init__(self):
        self.name = "Aiba"
        self.workspace_root = Path(__file__).resolve().parent
        self.data_dir = Path(__file__).resolve().parent / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.sql_storage = SQLStorageBackend(self.data_dir)
        self.history_path = self.data_dir / "history.json"
        self.custom_commands_path = self.data_dir / "custom_commands.json"
        self.clipboard_path = self.data_dir / "clipboard_snippets.json"
        self.memory_facts_path = self.data_dir / "memory_facts.json"
        self.alarms_path = self.data_dir / "alarms.json"
        self.voice_notes_path = self.data_dir / "voice_notes.json"
        self.voice_clips_dir = self.data_dir / "voice_clips"
        self.workflows_path = self.data_dir / "workflows.json"
        self.knowledge_base_path = self.data_dir / "knowledge_base.json"
        self.security_path = self.data_dir / "security.json"
        self.iot_path = self.data_dir / "iot_devices.json"
        self.reports_path = self.data_dir / "research_reports.json"
        self.memory_relations_path = self.data_dir / "memory_relations.json"
        self.summaries_path = self.data_dir / "conversation_summaries.json"
        self.audio_settings_path = self.data_dir / "audio_settings.json"
        self.activity_log_path = self.data_dir / "activity_log.json"
        self.autopilot_path = self.data_dir / "autopilot_state.json"
        self.vault_path = self.data_dir / "vault.json"
        self.roleplay_path = self.data_dir / "roleplay.json"
        self.emotion_state_path = self.data_dir / "emotion_state.json"
        self.api_config_path = self.data_dir / "api_config.json"
        self.autonomous_jobs_path = self.data_dir / "autonomous_jobs.json"
        self.local_calendar_path = self.data_dir / "local_calendar_events.json"
        self.users_path = self.data_dir / "users.json"
        self.auth_session_path = self.data_dir / "auth_session.json"
        self.auth_history_path = self.data_dir / "auth_history.json"
        self.billing_events_path = self.data_dir / "billing_events.json"
        self.gemini_usage_path = self.data_dir / "gemini_usage.json"
        self.conversation_history = self._load_json(self.history_path, [])
        self.custom_commands = self._load_json(self.custom_commands_path, {})
        self.clipboard_snippets = self._load_json(self.clipboard_path, {})
        self.memory_facts = self._load_json(self.memory_facts_path, [])
        self.pending_alarms = self._load_json(self.alarms_path, [])
        self.voice_notes = self._load_json(self.voice_notes_path, [])
        self.pending_voice_clip_request = None
        self.voice_clips_dir.mkdir(parents=True, exist_ok=True)
        self.workflows = self._load_json(self.workflows_path, [])
        self.knowledge_base = self._load_json(self.knowledge_base_path, [])
        self.security = self._load_json(
            self.security_path,
            {
                "level": "user",
                "locked": False,
                "passcode_hash": "",
            },
        )
        self.iot_devices = self._load_json(self.iot_path, {})
        self.research_reports = self._load_json(self.reports_path, [])
        self.memory_relations = self._load_json(self.memory_relations_path, [])
        self.conversation_summaries = self._load_json(self.summaries_path, [])
        self.audio_settings = self._load_json(
            self.audio_settings_path,
            {
                "interruptible_speech": True,
                "whisper_mode": False,
                "auto_language_detection": True,
                "speaker_recognition": False,
                "emotion_detection": True,
            },
        )
        self.autopilot_state = self._load_json(self.autopilot_path, {})
        self.vault = self._load_json(self.vault_path, {})
        self.roleplay = self._load_json(
            self.roleplay_path,
            {
                "enabled": False,
                "persona": "",
                "style": "natural",
            },
        )
        # Keep default conversation normal and predictable on startup.
        if bool(self.roleplay.get("enabled")):
            self.roleplay["enabled"] = False
            self.roleplay["style"] = "natural"
            self._save_json(self.roleplay_path, self.roleplay)
        self.emotion_state = self._load_json(
            self.emotion_state_path,
            {
                "mode": "neutral",
                "locked": False,
                "manual": False,
                "reason": "",
                "updated_at": "",
            },
        )
        self.autonomous_jobs = self._load_json(self.autonomous_jobs_path, [])
        self.local_calendar_events = self._load_json(self.local_calendar_path, [])
        self.users = self._load_json(self.users_path, [])
        self.auth_session = self._load_json(
            self.auth_session_path,
            {
                "logged_in": False,
                "token": "",
                "user_id": "",
                "username": "",
                "email": "",
                "provider": "local",
                "signed_in_at": "",
            },
        )
        self.auth_history = self._load_json(self.auth_history_path, [])
        self.billing_events = self._load_json(self.billing_events_path, [])
        self.gemini_usage = self._load_json(
            self.gemini_usage_path,
            {"day": "", "requests_today": 0, "total_requests": 0, "last_error": ""},
        )
        self.api_config = self._load_json(
            self.api_config_path,
            {
                "enabled": True,
                "port": 5201,
                "speech_rate": 1.0,
                "speech_pitch": 1.01,
                "speech_volume": 1.0,
                "speech_language": "en",
                "recognition_language": "en-us",
                "auto_language_detection": False,
                "tts_enabled": True,
                "tts_voice": "en-IN-NeerjaNeural",
                "macos_fallback_voice": "Lekha",
                "tts_force_pakistani_accent": True,
                "wake_word_enabled": True,
                "wake_word": "aiba wake up",
                "google_client_id": "",
                "apple_client_id": "",
                "apple_redirect_uri": "http://localhost:5200",
                "gemini_api_key": "",
                "gemini_model_name": DEFAULT_GEMINI_MODEL_NAME,
                "gemini_daily_limit": DEFAULT_GEMINI_DAILY_LIMIT,
            },
        )
        self.max_history_records = None  # Keep full long-term memory by default.
        self.memory_retrieval_window = 200
        self.api_config.setdefault("speech_language", "en")
        self.api_config.setdefault("recognition_language", "en-us")
        self.api_config.setdefault("auto_language_detection", False)
        self.api_config.setdefault("tts_enabled", True)
        self.api_config.setdefault("tts_voice", "en-IN-NeerjaNeural")
        self.api_config.setdefault("macos_fallback_voice", "Lekha")
        self.api_config.setdefault("tts_force_pakistani_accent", True)
        self.api_config.setdefault("wake_word_enabled", True)
        self.api_config.setdefault("wake_word", "aiba wake up")
        self.api_config.setdefault("google_client_id", "")
        self.api_config.setdefault("apple_client_id", "")
        self.api_config.setdefault("apple_redirect_uri", "http://localhost:5200")
        self.api_config.setdefault("gemini_api_key", "")
        self.api_config.setdefault("gemini_model_name", DEFAULT_GEMINI_MODEL_NAME)
        self.api_config.setdefault("gemini_daily_limit", DEFAULT_GEMINI_DAILY_LIMIT)
        # Keep a stable female voice profile aligned with active speech language.
        self._enforce_locked_voice_profile(self.api_config.get("speech_language", "en"))
        self.audio_settings.setdefault("wake_word_enabled", True)
        self.audio_settings.setdefault("wake_word", "aiba wake up")
        self.audio_settings.setdefault("natural_speech_style", "warm")
        if not isinstance(self.emotion_state, dict):
            self.emotion_state = {
                "mode": "neutral",
                "locked": False,
                "manual": False,
                "reason": "",
                "updated_at": "",
            }
        self.emotion_state.setdefault("mode", "neutral")
        self.emotion_state.setdefault("locked", False)
        self.emotion_state.setdefault("manual", False)
        self.emotion_state.setdefault("reason", "")
        self.emotion_state.setdefault("updated_at", "")
        # Auto mood should not persist across sessions; only manual or locked modes stay active.
        if (
            self._normalize_emotion_mode(self.emotion_state.get("mode", "neutral")) != "neutral"
            and not bool(self.emotion_state.get("locked", False))
            and not bool(self.emotion_state.get("manual", False))
        ):
            self.emotion_state["mode"] = "neutral"
            self.emotion_state["reason"] = ""
        # Keep conversation style stable/normal: disable persisted romantic mode.
        if self._normalize_emotion_mode(self.emotion_state.get("mode", "neutral")) == "romantic":
            self.emotion_state["mode"] = "neutral"
            self.emotion_state["locked"] = False
            self.emotion_state["manual"] = False
            self.emotion_state["reason"] = "romantic_mode_disabled"
        self._save_json(self.emotion_state_path, self.emotion_state)
        if not isinstance(self.users, list):
            self.users = []
            self._save_json(self.users_path, self.users)
        if not isinstance(self.auth_session, dict):
            self.auth_session = {
                "logged_in": False,
                "token": "",
                "user_id": "",
                "username": "",
                "email": "",
                "provider": "local",
                "signed_in_at": "",
            }
            self._save_json(self.auth_session_path, self.auth_session)
        if not isinstance(self.auth_history, list):
            self.auth_history = []
            self._save_json(self.auth_history_path, self.auth_history)
        if not self.auth_history_path.exists():
            self._save_json(self.auth_history_path, self.auth_history)
        if not isinstance(self.billing_events, list):
            self.billing_events = []
            self._save_json(self.billing_events_path, self.billing_events)
        if not isinstance(self.gemini_usage, dict):
            self.gemini_usage = {"day": "", "requests_today": 0, "total_requests": 0, "last_error": ""}
            self._save_json(self.gemini_usage_path, self.gemini_usage)
        else:
            self._sync_gemini_usage_day()
            self._save_json(self.gemini_usage_path, self.gemini_usage)
        if not isinstance(self.autonomous_jobs, list):
            self.autonomous_jobs = []
            self._save_json(self.autonomous_jobs_path, self.autonomous_jobs)
        if not isinstance(self.local_calendar_events, list):
            self.local_calendar_events = []
            self._save_json(self.local_calendar_path, self.local_calendar_events)
        self._migrate_auth_data()
        self._reschedule_pending_alarms()
        self._resume_autonomous_jobs()
        self._apply_runtime_gemini_settings()
        self.chat = model.start_chat(history=[])
        self.last_user_signature = ""
        self.last_reply_signature = ""
        self.recent_turn_signatures = []
        self.pending_user_name_prompt = False
        self.user_display_name = ""
        self._cached_macos_voices = []
        self._cached_macos_voices_at = 0.0
    
    def generate_response(self, command, voice_mode=False):
        if not command:
            return "Please tell me what you want me to do."
        
        command_clean = command.strip()
        command_lower = command_clean.lower()
        # Run language-switch handling on raw user text first so Urdu-script
        # commands are not lost by routing normalization.
        language_pref_direct = self.handle_language_preferences(command_lower, command_clean)
        if language_pref_direct:
            return self._store_turn(command_clean, language_pref_direct)
        routed_command = self._normalize_command_for_routing(command_clean)
        routed_lower = routed_command.lower()

        if voice_mode:
            # Voice chat should stay stable and normal unless user explicitly switches modes.
            if self.roleplay.get("enabled"):
                self.roleplay["enabled"] = False
                self.roleplay["style"] = "natural"
                self._save_json(self.roleplay_path, self.roleplay)
            if self._active_emotion_mode() != "neutral":
                self._clear_emotion_mode()
        
        if self._is_locked() and not any(
            token in command_lower or token in routed_lower
            for token in ["unlock", "passcode", "security status"]
        ):
            return "Assistant is locked. Use: unlock with passcode <your code>."

        if voice_mode:
            # Allow explicit mode/reset/status commands, but avoid auto emotional hijacks in voice.
            emotion_precheck = self._emotion_mode_manual_switch_response(command_clean)
        else:
            emotion_precheck = self._emotion_mode_precheck_response(command_clean)
        if emotion_precheck:
            return self._store_turn(command_clean, emotion_precheck)

        if self._is_asking_for_aiba_name(command_lower) or self._is_asking_for_aiba_name(routed_lower):
            self.pending_user_name_prompt = True
            urdu_like_name_prompt = bool(
                self._is_urdu_script_text(command_clean)
                or re.search(
                    r"\b(aap|aapka|aap ka|tum|tumhara|tera)\s+naam\b|\bnaam\s+kya\s+hai\b|\baiba\s+ka\s+naam\b",
                    command_lower,
                )
            )
            if self._active_chat_language_code(command_clean) == "ur" or urdu_like_name_prompt:
                return self._store_turn(command_clean, f"{self._name_response_urdu()} آپ کا نام کیا ہے؟")
            return self._store_turn(command_clean, f"{self._name_response()} What is your name?")

        introduced_name = self._extract_user_name_from_text(
            command_clean,
            allow_single_word=self.pending_user_name_prompt,
        )
        if not introduced_name and routed_command != command_clean:
            introduced_name = self._extract_user_name_from_text(
                routed_command,
                allow_single_word=self.pending_user_name_prompt,
            )
        if introduced_name:
            self.pending_user_name_prompt = False
            self.user_display_name = introduced_name
            praise = self._build_name_compliment(introduced_name, command_clean)
            return self._store_turn(command_clean, praise)

        pending_voice_clip_result = self._handle_pending_voice_clip_follow_up(
            command_lower,
            command_clean,
        )
        if pending_voice_clip_result:
            return self._store_turn(command_clean, pending_voice_clip_result)

        routed_task_like = bool(
            re.search(
                r"^(translate|weather|news|open|close|play|pause|set|create|make|search|find|show|send|email|call|launch|volume|brightness|wifi|bluetooth|alarm|timer|world clock)\b",
                routed_lower,
            )
        ) or ("what time" in routed_lower)
        skip_quick_chat = self._is_voice_clip_command(command_lower) or routed_task_like
        if not skip_quick_chat:
            quick_chat = self._quick_human_chat_response(command_clean)
            if not quick_chat and command_clean != routed_command:
                quick_chat = self._quick_human_chat_response(routed_command)
            if quick_chat:
                return self._store_turn(command_clean, quick_chat)
            if not voice_mode:
                quick_emotion = self._quick_emotion_support_response(routed_command)
                if quick_emotion:
                    return self._store_turn(command_clean, quick_emotion)

        # Prioritize screenshot/access commands so they are not hijacked by other handlers.
        if self._is_screenshot_command(routed_lower) or self._is_screen_access_command(routed_lower):
            system_result = self.handle_system_control(routed_lower)
            if system_result:
                return self._store_turn(command_clean, system_result)
        
        # Check advanced feature commands first
        advanced_result = self.handle_advanced_features(routed_lower, routed_command)
        if advanced_result:
            return self._store_turn(command_clean, advanced_result)
        
        # Check for system control commands FIRST
        system_result = self.handle_system_control(routed_lower)
        if system_result:
            return self._store_turn(command_clean, system_result)
        
        # Check if user wants to open an app/website
        if 'open' in routed_lower:
            app_result = self.open_app(routed_lower, routed_command)
            if app_result:
                return self._store_turn(command_clean, app_result)

        # Free-plan quota applies to cloud AI chat only.
        can_respond, _quota_message = self.consume_response_quota()
        if not can_respond:
            local_reply = self._intelligent_local_response(routed_command, routed_lower)
            return self._store_turn(command_clean, local_reply)

        # If Gemini quota is exhausted for today, stay on local responses quietly.
        if self._should_skip_cloud_for_current_turn():
            local_reply = self._intelligent_local_response(routed_command, routed_lower)
            return self._store_turn(command_clean, local_reply)

        # Cloud-first policy: use API key model before local fallback whenever available.
        active_api_key = self._active_gemini_api_key()
        if not active_api_key:
            local_reply = self._intelligent_local_response(routed_command, routed_lower)
            return self._store_turn(command_clean, local_reply)
        
        # Try Gemini API first
        try:
            # Keep long-term memory available in voice too, but use a compact context window.
            memory_context = self._build_memory_context(
                routed_command,
                retrieval_window=80 if voice_mode else self.memory_retrieval_window,
                max_lines=220 if voice_mode else 600,
            )
            roleplay_context = self._build_roleplay_context()
            emotion_context = self._build_emotion_guidance(routed_command)
            tone_preference = str(self.autopilot_state.get("tone", "")).strip()
            current_user = self._current_user()
            is_pro_user = bool(current_user and current_user.get("plan") == "pro")
            language_guard = self._build_language_guard(command_clean)
            understanding_guard = self._build_understanding_guard(command_clean, routed_command)
            prompt = (
                f"{language_guard}\n\n"
                f"{understanding_guard}\n\n"
                f"User message:\n{routed_command}"
            )
            if memory_context or roleplay_context or emotion_context or tone_preference:
                parts = []
                if roleplay_context:
                    parts.append(roleplay_context)
                if is_pro_user:
                    parts.append(
                        "This user has Aiba Pro plan. Give richer, more complete responses with practical detail."
                    )
                if tone_preference in {"formal", "friendly", "motivational"}:
                    parts.append(f"Preferred tone mode: {tone_preference}")
                if emotion_context:
                    parts.append(emotion_context)
                if memory_context:
                    parts.append(
                        "Use this relevant long-term memory from previous sessions:\n"
                        f"{memory_context}"
                    )
                parts.append(language_guard)
                parts.append(understanding_guard)
                contextual_prefix = "\n\n".join(parts)
                prompt = (
                    f"{contextual_prefix}\n\n"
                    f"Now answer this user message:\n{routed_command}"
                )
            self._record_gemini_usage_attempt("")
            response_text = self._generate_gemini_response_via_rest(
                prompt,
                timeout_seconds=12 if voice_mode else 20,
            )
            if response_text:
                text = self._sanitize_assistant_response(response_text.strip())
                self._set_gemini_last_error("")
                return self._store_turn(command_clean, text)
        except Exception as e:
            error_text = str(e)
            print(f"Gemini API error: {error_text}")
            self._set_gemini_last_error(error_text)
            # Reinitialize chat on error
            self.chat = model.start_chat(history=[])
            if self._is_quota_related_gemini_error(error_text) or self._is_auth_related_gemini_error(error_text):
                local_reply = self._intelligent_local_response(routed_command, routed_lower)
                if local_reply:
                    return self._store_turn(command_clean, local_reply)
                return self._store_turn(
                    command_clean,
                    "I am here and ready. Tell me what you want to do next."
                )
        
        # Fallback to hardcoded responses if API fails
        fallback = self._intelligent_local_response(routed_command, routed_lower)
        return self._store_turn(command_clean, fallback)
    
    def _storage_key_for_path(self, path):
        path_obj = Path(path)
        try:
            return path_obj.resolve().relative_to(self.data_dir.resolve()).as_posix()
        except Exception:
            return str(path_obj)

    def _is_macos_dataless_file(self, path_obj):
        if sys.platform != "darwin":
            return False
        try:
            completed = subprocess.run(
                ["/bin/ls", "-lO", str(path_obj)],
                check=False,
                capture_output=True,
                text=True,
                timeout=1.5,
            )
            return completed.returncode == 0 and "dataless" in str(completed.stdout)
        except Exception:
            return False

    def _load_json(self, path, default):
        path_obj = Path(path)
        storage_key = self._storage_key_for_path(path_obj)
        storage_backend = getattr(self, "sql_storage", None)

        if storage_backend and storage_backend.enabled:
            raw_value = storage_backend.read(storage_key)
            if raw_value is not None:
                try:
                    return json.loads(raw_value)
                except Exception as e:
                    print(f"Error decoding SQL JSON for {storage_key}: {e}")

        try:
            if path_obj.exists():
                if self._is_macos_dataless_file(path_obj):
                    warned_paths = getattr(self, "_dataless_read_skips", set())
                    if str(path_obj) not in warned_paths:
                        print(f"⚠️ Skipping iCloud-only file during startup: {path_obj.name}")
                        warned_paths.add(str(path_obj))
                        self._dataless_read_skips = warned_paths
                    return default
                with open(path_obj, "r", encoding="utf-8") as file:
                    payload = json.load(file)
                # One-time backfill into SQL when file exists but DB key is missing.
                if storage_backend and storage_backend.enabled:
                    try:
                        serialized = json.dumps(payload, ensure_ascii=False)
                        storage_backend.write(storage_key, serialized)
                    except Exception:
                        pass
                return payload
        except Exception as e:
            print(f"Error reading {path_obj}: {e}")
        return default
    
    def _save_json(self, path, payload):
        path_obj = Path(path)
        storage_key = self._storage_key_for_path(path_obj)
        storage_backend = getattr(self, "sql_storage", None)
        serialized = ""
        try:
            serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error serializing JSON for {path_obj}: {e}")
            return

        if storage_backend and storage_backend.enabled:
            ok = storage_backend.write(storage_key, serialized)
            if not ok and storage_backend.error:
                print(f"Error writing SQL storage for {storage_key}: {storage_backend.error}")

        if self._is_macos_dataless_file(path_obj) and storage_backend and storage_backend.enabled:
            # iCloud dataless placeholders may reject writes; SQL already persisted this payload.
            return

        try:
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            with open(path_obj, "w", encoding="utf-8") as file:
                file.write(serialized)
        except Exception as e:
            print(f"Error writing {path_obj}: {e}")

    def get_storage_status(self):
        backend = getattr(self, "sql_storage", None)
        if not backend:
            return {"enabled": False, "engine": "none", "error": "not_configured"}
        return {
            "enabled": bool(backend.enabled),
            "engine": str(backend.engine or "none"),
            "error": str(backend.error or ""),
        }

    def _latest_turn_from_history_payload(self, payload):
        if not isinstance(payload, list):
            return ("", "")
        latest_user = ""
        latest_assistant = ""
        for item in reversed(payload):
            if not isinstance(item, dict):
                continue
            role = str(item.get("role", "")).strip().lower()
            text = str(item.get("text", "")).strip()
            if not text:
                continue
            if role == "assistant" and not latest_assistant:
                latest_assistant = text
            elif role == "user" and not latest_user:
                latest_user = text
            if latest_user and latest_assistant:
                break
        return (latest_user, latest_assistant)

    def _print_turn_from_sql_storage(self, fallback_user_text, fallback_assistant_text):
        storage_backend = getattr(self, "sql_storage", None)
        if not storage_backend or not storage_backend.enabled:
            return False

        engine = str(storage_backend.engine or "unknown").upper()
        storage_key = self._storage_key_for_path(self.history_path)
        raw_value, updated_at = storage_backend.read_with_meta(storage_key)

        user_text = str(fallback_user_text or "").strip()
        assistant_text = str(fallback_assistant_text or "").strip()
        if raw_value is not None:
            try:
                payload = json.loads(raw_value)
                db_user, db_assistant = self._latest_turn_from_history_payload(payload)
                if db_user:
                    user_text = db_user
                if db_assistant:
                    assistant_text = db_assistant
            except Exception:
                pass

        user_preview = re.sub(r"\s+", " ", user_text)[:220]
        assistant_preview = re.sub(r"\s+", " ", assistant_text)[:220]
        print(f"[Storage:{engine}] USER      | {user_preview}")
        print(f"[Storage:{engine}] ASSISTANT | {assistant_preview}")
        if updated_at:
            print(f"[Storage:{engine}] DB_TIME   | {updated_at}")
        return True
    
    def _log_activity(self, action, detail):
        history = self._load_json(self.activity_log_path, [])
        history.append(
            {
                "timestamp": datetime.now().isoformat(),
                "action": action,
                "detail": detail,
            }
        )
        history = history[-500:]
        self._save_json(self.activity_log_path, history)

    def _save_autonomous_jobs(self):
        self._save_json(self.autonomous_jobs_path, self.autonomous_jobs)

    def _find_autonomous_job(self, job_id):
        for job in self.autonomous_jobs:
            if str(job.get("id")) == str(job_id):
                return job
        return None

    def _append_autonomous_job_log(self, job, event, message):
        if not isinstance(job, dict):
            return
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": str(event or "info"),
            "message": str(message or "").strip(),
        }
        logs = job.setdefault("logs", [])
        logs.append(entry)
        job["logs"] = logs[-80:]
        job["updated_at"] = datetime.now().isoformat()

    def _resume_autonomous_jobs(self):
        if not isinstance(self.autonomous_jobs, list):
            self.autonomous_jobs = []
            self._save_autonomous_jobs()
            return
        active = {"pending", "queued", "running"}
        for job in self.autonomous_jobs:
            status = str(job.get("status", "pending")).lower()
            if status in active:
                job["status"] = "queued"
                self._append_autonomous_job_log(
                    job,
                    "resume",
                    "Resuming autonomous task after app restart.",
                )
                self._start_autonomous_job_thread(job.get("id"))
        self._save_autonomous_jobs()

    def _start_autonomous_job_thread(self, job_id):
        if not job_id:
            return False
        worker = threading.Thread(
            target=self._run_autonomous_job,
            args=(str(job_id),),
            daemon=True,
        )
        worker.start()
        return True

    def _sanitize_background_task(self, text):
        value = str(text or "").strip()
        value = re.sub(r"\s+", " ", value)
        return value[:600]

    def _extract_price_candidates_from_text(self, text):
        content = str(text or "")
        if not content:
            return []
        candidates = []
        # Supports snippets such as "$999", "USD 999", "999 dollars"
        patterns = [
            r"(?:\$|usd\s*)(\d{2,5}(?:[.,]\d{1,2})?)",
            r"(\d{2,5}(?:[.,]\d{1,2})?)\s*(?:usd|dollars?)",
        ]
        for pattern in patterns:
            for match in re.finditer(pattern, content, flags=re.IGNORECASE):
                raw = match.group(1).replace(",", "")
                try:
                    value = float(raw)
                except Exception:
                    continue
                if 10 <= value <= 100000:
                    candidates.append(round(value, 2))
        return candidates

    def _best_price_comparison(self, product_query):
        query = self._sanitize_background_task(product_query)
        if not query:
            return {"ok": False, "error": "Missing product query."}
        results = self._duckduckgo_search(f"{query} best price buy compare")
        offers = []
        for item in results[:20]:
            snippet = str(item.get("text", "")).strip()
            url = str(item.get("url", "")).strip()
            prices = self._extract_price_candidates_from_text(snippet)
            for value in prices:
                offers.append(
                    {
                        "price": value,
                        "source": url or "Unknown source",
                        "snippet": snippet[:220],
                    }
                )
        offers.sort(key=lambda row: row.get("price", 0.0))
        if not offers:
            return {
                "ok": True,
                "summary": (
                    f"I searched pricing for '{query}' but could not extract reliable prices "
                    "from snippets. Open product pages for exact live prices."
                ),
                "offers": [],
            }
        top = offers[:5]
        cheapest = top[0]
        lines = [f"Cheapest detected: ${cheapest['price']:.2f} ({cheapest['source']})"]
        for row in top:
            lines.append(f"- ${row['price']:.2f} | {row['source']}")
        return {"ok": True, "summary": "\n".join(lines), "offers": top}

    def _run_tool(self, tool_name, task_text):
        normalized = str(tool_name or "").strip().lower()
        task = str(task_text or "").strip()
        command = task.lower()

        # Keep wrappers simple; handlers already contain all capability logic.
        registry = {
            "weather": self.handle_weather,
            "news": self.handle_news,
            "email": self.handle_email,
            "calendar": self.handle_calendar,
            "web_search": self.handle_web_search,
            "research": self.handle_research_agent,
            "browser": self.handle_browser_automation,
            "csv": self.handle_csv_analytics,
            "developer": self.handle_developer_mode,
            "git": self.handle_git_intelligence,
            "calculator": self.handle_calculator,
            "converter": self.handle_converter,
            "translation": self.handle_translation,
            "world_clock": self.handle_world_clock,
            "notifications": self.handle_desktop_notifications,
            "iot": self.handle_iot_control,
            "vision": self.handle_vision_awareness,
        }
        handler = registry.get(normalized)
        if not handler:
            return {"ok": False, "error": f"Unknown tool '{normalized}'."}
        output = handler(command, task)
        if output:
            return {"ok": True, "result": output}
        return {"ok": False, "error": f"Tool '{normalized}' could not run this task."}

    def _derive_tool_task(self, tool_name, full_task):
        tool = str(tool_name or "").strip().lower()
        task = str(full_task or "").strip()
        lowered = task.lower()

        if tool == "weather":
            city_match = re.search(r"weather(?:\s+in)?\s+([a-zA-Z][a-zA-Z\s\-']+)", task, re.IGNORECASE)
            if city_match:
                city = city_match.group(1).strip()
                city = re.split(r"\b(and|with|then)\b", city, flags=re.IGNORECASE)[0].strip(" ,.")
                if city:
                    return f"weather in {city}"
            return "weather in Colombo"

        if tool == "news":
            return "latest news"

        if tool == "web_search":
            query_match = re.search(r"(?:search|look up|find)\s+(.+)$", task, re.IGNORECASE)
            return f"search web {query_match.group(1).strip()}" if query_match else f"search web {task}"

        if tool == "research":
            query = re.sub(r"\b(research|deep research|compare)\b", " ", task, flags=re.IGNORECASE)
            query = re.sub(r"\s{2,}", " ", query).strip()
            return f"research {query or task}"

        if tool == "calendar":
            return task if "calendar" in lowered or "event" in lowered else f"calendar {task}"

        if tool == "email":
            return task if "email" in lowered or "mail" in lowered else f"email {task}"

        return task

    def _auto_select_tools(self, task_text):
        task = str(task_text or "").lower()
        selected = []
        rules = [
            ("weather", ["weather", "forecast", "temperature"]),
            ("news", ["news", "headline"]),
            ("calendar", ["calendar", "meeting", "schedule"]),
            ("email", ["email", "mail", "gmail"]),
            ("research", ["research", "compare", "fact check"]),
            ("web_search", ["search", "look up", "find online"]),
            ("browser", ["browser", "scrape", "fill form", "book ticket", "book appointment"]),
            ("csv", ["csv", "dataset", "data file"]),
            ("developer", ["python", "javascript", "debug", "code"]),
            ("git", ["git", "commit", "branch", "repo"]),
            ("calculator", ["calculate", "math"]),
            ("converter", ["convert", "conversion"]),
            ("translation", ["translate"]),
            ("world_clock", ["time in", "world clock"]),
            ("notifications", ["notify", "notification", "remind"]),
            ("iot", ["iot", "smart", "device"]),
            ("vision", ["screen", "ocr", "pdf on screen"]),
        ]
        for name, tokens in rules:
            if any(token in task for token in tokens):
                selected.append(name)
        # Keep deterministic order and avoid duplicates.
        unique = []
        seen = set()
        for item in selected:
            if item not in seen:
                seen.add(item)
                unique.append(item)
        return unique[:4]

    def _execute_autonomous_task(self, job):
        task = self._sanitize_background_task(job.get("task", ""))
        lowered = task.lower()

        if not task:
            return {"ok": False, "error": "Task text is empty."}

        if any(key in lowered for key in ["cheapest", "lowest price", "best price"]) and any(
            key in lowered for key in ["compare", "iphone", "phone", "laptop", "product"]
        ):
            product = re.sub(
                r"\b(find|search|cheapest|lowest|best|price|prices|compare|and|notify me|please)\b",
                " ",
                task,
                flags=re.IGNORECASE,
            )
            product = re.sub(r"\s{2,}", " ", product).strip(" ,.")
            comparison = self._best_price_comparison(product or task)
            return comparison

        chosen_tools = self._auto_select_tools(task)
        if chosen_tools:
            results = []
            for name in chosen_tools:
                tool_task = self._derive_tool_task(name, task)
                tool_result = self._run_tool(name, tool_task)
                if tool_result.get("ok"):
                    results.append(f"[{name}] {tool_result.get('result')}")
                else:
                    results.append(f"[{name}] {tool_result.get('error')}")
            return {
                "ok": True,
                "summary": "Autonomous tools finished.",
                "details": results,
                "tools": chosen_tools,
            }

        # Fallback: create plan using model and return actionable steps.
        try:
            response = self.chat.send_message(
                "Break this user objective into a concise execution plan with direct actionable steps:\n"
                f"{task[:2000]}"
            )
            plan = response.text.strip() if response and response.text else ""
        except Exception:
            plan = ""
        if not plan:
            plan = (
                "1) Clarify the desired output.\n"
                "2) Collect required inputs.\n"
                "3) Execute one step at a time.\n"
                "4) Verify results and notify completion."
            )
        return {"ok": True, "summary": "Generated autonomous execution plan.", "plan": plan}

    def _run_autonomous_job(self, job_id):
        job = self._find_autonomous_job(job_id)
        if not job:
            return
        if str(job.get("status", "")).lower() == "cancelled":
            return

        job["status"] = "running"
        job["started_at"] = datetime.now().isoformat()
        self._append_autonomous_job_log(job, "start", f"Task started: {job.get('task', '')}")
        self._save_autonomous_jobs()

        try:
            result = self._execute_autonomous_task(job)
            job["result"] = result
            if result.get("ok"):
                job["status"] = "completed"
                self._append_autonomous_job_log(job, "complete", result.get("summary", "Completed"))
                if job.get("notify", True):
                    note = result.get("summary") or f"Task completed: {job.get('task', '')}"
                    self._schedule_notification_after_delay(1, f"Aiba autonomous task: {note[:180]}")
            else:
                job["status"] = "failed"
                job["error"] = result.get("error", "Unknown failure")
                self._append_autonomous_job_log(job, "error", job["error"])
        except Exception as e:
            job["status"] = "failed"
            job["error"] = str(e)
            self._append_autonomous_job_log(job, "exception", f"{e}\n{traceback.format_exc()[:1000]}")

        job["finished_at"] = datetime.now().isoformat()
        job["updated_at"] = datetime.now().isoformat()
        self._log_activity("autonomous_job", f"{job.get('id')}:{job.get('status')}")
        self._save_autonomous_jobs()

    def _create_autonomous_job(self, task_text, notify=True):
        task = self._sanitize_background_task(task_text)
        if not task:
            return None
        job = {
            "id": f"job_{uuid.uuid4().hex[:10]}",
            "task": task,
            "status": "queued",
            "notify": bool(notify),
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "logs": [],
            "result": {},
            "error": "",
        }
        self._append_autonomous_job_log(job, "queue", "Task accepted and queued.")
        self.autonomous_jobs.append(job)
        self.autonomous_jobs = self.autonomous_jobs[-300:]
        self._save_autonomous_jobs()
        self._start_autonomous_job_thread(job["id"])
        return job

    def _list_autonomous_jobs(self, limit=10):
        if not self.autonomous_jobs:
            return "No autonomous jobs yet."
        rows = []
        for job in self.autonomous_jobs[-limit:]:
            rows.append(
                f"- {job.get('id')} | {job.get('status')} | {job.get('task')} | {job.get('created_at', '')}"
            )
        return "Autonomous jobs:\n" + "\n".join(rows)

    def _cancel_autonomous_job(self, job_id):
        job = self._find_autonomous_job(job_id)
        if not job:
            return False
        if str(job.get("status", "")).lower() in {"completed", "failed", "cancelled"}:
            return False
        job["status"] = "cancelled"
        self._append_autonomous_job_log(job, "cancel", "Task cancelled by user.")
        self._save_autonomous_jobs()
        return True
    
    def _is_locked(self):
        return bool(self.security.get("locked", False))
    
    def _normalize_signature(self, text):
        normalized = re.sub(r"[^a-z0-9\s]", " ", str(text or "").lower())
        return re.sub(r"\s+", " ", normalized).strip()

    def _is_repeat_request(self, user_text):
        lowered = str(user_text or "").strip().lower()
        if not lowered:
            return False
        repeat_phrases = [
            "repeat",
            "say again",
            "again please",
            "once more",
            "tell me again",
            "same again",
        ]
        return any(phrase in lowered for phrase in repeat_phrases)

    def _de_repeat_reply(self, assistant_text, user_text):
        original = str(assistant_text or "").strip()
        if not original:
            return original
        suggestions = [
            "If you want, I can make this more specific to your question.",
            "Tell me the exact part you want next, and I will tailor it.",
            "If you like, I can explain this in a clearer way.",
        ]
        tail = random.choice(suggestions)
        if original.endswith((".", "!", "?")):
            return f"{original} {tail}"
        return f"{original}. {tail}"

    def _store_turn(self, user_text, assistant_text):
        user_text = str(user_text or "").strip()
        assistant_text = str(assistant_text or "").strip()
        if not user_text or not assistant_text:
            return assistant_text

        user_sig = self._normalize_signature(user_text)
        reply_sig = self._normalize_signature(assistant_text)
        same_reply = bool(reply_sig and reply_sig == self.last_reply_signature)
        different_question = bool(user_sig and user_sig != self.last_user_signature)
        recent_repeat = False
        if reply_sig:
            for item in self.recent_turn_signatures[-5:]:
                previous_reply = item.get("reply")
                if previous_reply and previous_reply == reply_sig and item.get("user") != user_sig:
                    recent_repeat = True
                    break
        skip_de_repeat = (
            self._is_screenshot_command(user_text.lower())
            or self._is_screen_access_command(user_text.lower())
            or self._is_salam_greeting(user_text)
            or self._is_alhamdulillah_phrase(user_text)
            or self._is_natural_conversation_style_request(user_text)
            or self._is_simple_greeting(user_text)
            or self._is_how_are_you_intent(user_text)
            or self._is_user_feeling_good_intent(user_text)
            or self._is_asking_for_aiba_name(user_text)
            or self._active_emotion_mode() in {"romantic", "sad"}
            or (
                self._active_emotion_mode() == "angry"
                and bool(self.emotion_state.get("locked", False))
            )
        )
        if (same_reply and different_question or recent_repeat) and not self._is_repeat_request(user_text) and not skip_de_repeat:
            assistant_text = self._de_repeat_reply(assistant_text, user_text)
            reply_sig = self._normalize_signature(assistant_text)
        assistant_text = self._adapt_assistant_text_for_active_language(assistant_text, user_text)
        if not assistant_text:
            return assistant_text
        reply_sig = self._normalize_signature(assistant_text)

        timestamp = datetime.now().isoformat()
        self.conversation_history.append({
            "role": "user",
            "text": user_text,
            "timestamp": timestamp,
        })
        self.conversation_history.append({
            "role": "assistant",
            "text": assistant_text,
            "timestamp": timestamp,
        })
        if isinstance(self.max_history_records, int) and self.max_history_records > 0:
            self.conversation_history = self.conversation_history[-self.max_history_records:]
        self._save_json(self.history_path, self.conversation_history)
        self._print_turn_from_sql_storage(user_text, assistant_text)
        self.last_user_signature = user_sig
        self.last_reply_signature = reply_sig
        self.recent_turn_signatures.append({"user": user_sig, "reply": reply_sig})
        self.recent_turn_signatures = self.recent_turn_signatures[-20:]
        return assistant_text
    
    def _normalize_for_match(self, text):
        return re.sub(r"[^a-z0-9\s]", " ", text.lower())
    
    def _tokenize(self, text):
        normalized = self._normalize_for_match(text)
        return {tok for tok in normalized.split() if len(tok) > 2}
    
    def _retrieve_relevant_history(self, query, max_items=20):
        if not self.conversation_history:
            return []
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return self.conversation_history[-max_items:]
        
        scored = []
        for item in self.conversation_history:
            text = item.get("text", "")
            if not text:
                continue
            tokens = self._tokenize(text)
            overlap = len(query_tokens.intersection(tokens))
            if overlap > 0:
                scored.append((overlap, item))
        
        scored.sort(key=lambda pair: pair[0], reverse=True)
        top = [item for _, item in scored[:max_items]]
        recent = self.conversation_history[-max_items:]
        combined = recent + top
        
        seen = set()
        unique = []
        for item in combined:
            key = (item.get("timestamp"), item.get("role"), item.get("text"))
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique[-max_items:]
    
    def _build_memory_context(self, query_text="", retrieval_window=None, max_lines=600):
        if not self.conversation_history and not self.memory_facts and not self.memory_relations:
            return ""
        try:
            retrieval_limit = int(retrieval_window) if retrieval_window is not None else int(self.memory_retrieval_window)
        except Exception:
            retrieval_limit = int(self.memory_retrieval_window)
        retrieval_limit = max(20, min(400, retrieval_limit))
        try:
            lines_limit = int(max_lines)
        except Exception:
            lines_limit = 600
        lines_limit = max(80, min(1200, lines_limit))
        relevant_history = self._retrieve_relevant_history(
            query_text,
            max_items=retrieval_limit,
        )
        lines = []
        for item in relevant_history:
            role = item.get("role", "user").capitalize()
            text = item.get("text", "")
            if text:
                cleaned_text = self._strip_emojis(str(text))
                lines.append(f"{role}: {cleaned_text}")
        
        if self.memory_facts:
            lines.append("Key memory facts:")
            for fact in self.memory_facts[-40:]:
                value = fact.get("fact", "")
                if value:
                    lines.append(f"- {value}")
        
        if self.memory_relations:
            lines.append("Relationship memory:")
            for rel in self.memory_relations[-40:]:
                rel_type = rel.get("type", "info")
                subject = rel.get("subject", "")
                value = rel.get("value", "")
                lines.append(f"- {rel_type}: {subject} -> {value}")
        
        if self.conversation_summaries:
            lines.append("Conversation summaries:")
            for summary in self.conversation_summaries[-10:]:
                summary_text = summary.get("summary", "")
                if summary_text:
                    lines.append(f"- {summary_text[:600]}")
        
        return "\n".join(lines[-lines_limit:])
    
    def _build_roleplay_context(self):
        if not self.roleplay.get("enabled"):
            return ""
        persona = self.roleplay.get("persona", "").strip()
        style = self.roleplay.get("style", "natural").strip()
        if not persona:
            return ""
        return (
            "Roleplay mode is active. Stay in character naturally and consistently.\n"
            f"Character persona: {persona}\n"
            f"Speaking style: {style}\n"
            "Keep responses immersive but still safe and respectful."
        )

    def _strip_emojis(self, text):
        if not text:
            return ""
        emoji_pattern = re.compile(
            "["
            "\U0001F300-\U0001F5FF"
            "\U0001F600-\U0001F64F"
            "\U0001F680-\U0001F6FF"
            "\U0001F700-\U0001F77F"
            "\U0001F780-\U0001F7FF"
            "\U0001F800-\U0001F8FF"
            "\U0001F900-\U0001F9FF"
            "\U0001FA00-\U0001FA6F"
            "\U0001FA70-\U0001FAFF"
            "\u2600-\u26FF"
            "\u2700-\u27BF"
            "]+",
            flags=re.UNICODE,
        )
        text = emoji_pattern.sub("", text)
        text = text.replace("\uFE0F", "")
        return text

    def _normalize_sentence_for_dedup(self, text):
        value = re.sub(r"[^a-z0-9\u0600-\u06FF\s]", " ", str(text or "").lower())
        value = re.sub(r"\s+", " ", value).strip()
        return value

    def _collapse_repeated_response_sentences(self, text):
        raw = str(text or "").strip()
        if not raw:
            return raw

        parts = re.split(r"(?<=[.!?])\s+|\n+", raw)
        out = []
        recent = []
        for part in parts:
            piece = str(part or "").strip()
            if not piece:
                continue
            norm = self._normalize_sentence_for_dedup(piece)
            if not norm:
                continue
            if norm in recent:
                continue
            recent.append(norm)
            if len(recent) > 6:
                recent.pop(0)
            out.append(piece)

        cleaned = " ".join(out).strip()
        cleaned = re.sub(r"\b([a-zA-Z]+)(?:\s+\1){2,}\b", r"\1", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+([,.!?;:])", r"\1", cleaned)
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        return cleaned.strip()

    def _sanitize_assistant_response(self, text):
        if not text:
            return text
        cleaned = self._strip_emojis(text)
        # Keep cloud-fallback notices silent so voice stays natural.
        cleaned = re.sub(
            r"^\s*gemini\b[^.!?\n]{0,240}\b(?:quota|rate\s*limit|resource[_\s-]*exhausted|api\s*key|permission|unauthenticated|forbidden)\b[^.!?\n]*[.!?]?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"^\s*cloud(?:\s+ai)?\b[^.!?\n]{0,160}\b(?:quota|rate\s*limit)\b[^.!?\n]*[.!?]?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"^\s*so\s+i\s+am\s+answering\s+in\s+local\s+mode\.?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\bsmil(?:e|es|ey|eys|ing)\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bmy\s+dear\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bdear\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r",\s*([.!?])", r"\1", cleaned)
        cleaned = re.sub(r"([,.!?;:])\1+", r"\1", cleaned)
        cleaned = re.sub(r"\s+([,.!?;:])", r"\1", cleaned)
        cleaned = self._collapse_repeated_response_sentences(cleaned)
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

    def _looks_like_code_heavy_text(self, text):
        raw = str(text or "")
        if not raw.strip():
            return False

        if re.search(r"```[\s\S]*?```", raw):
            return True

        lines = [str(line or "").strip() for line in raw.splitlines() if str(line or "").strip()]
        if not lines:
            return False

        symbol_count = len(re.findall(r"[{}\[\]<>_=+*/\\|;`$]", raw))
        alpha_count = len(re.findall(r"[A-Za-z\u0600-\u06FF]", raw))
        if symbol_count >= 22 and symbol_count > alpha_count:
            return True

        code_keyword_pattern = re.compile(
            r"\b(def|class|import|from|return|function|const|let|var|if|else|elif|for|while|try|except|catch|finally|"
            r"public|private|static|void|new|switch|case|lambda|SELECT|INSERT|UPDATE|DELETE)\b",
            flags=re.IGNORECASE,
        )
        command_prefix_pattern = re.compile(r"^(?:pip|python|npm|node|git|curl|wget|brew|apt)\b", flags=re.IGNORECASE)

        code_line_hits = 0
        for line in lines[:30]:
            compact = line.strip()
            if not compact:
                continue
            has_code_punct = bool(re.search(r"[{}\[\]();=<>]", compact))
            has_keyword = bool(code_keyword_pattern.search(compact))
            looks_like_command = bool(command_prefix_pattern.search(compact))
            looks_like_path = bool(re.search(r"(?:^|[\s\"'])[\w./-]+\.(?:py|js|ts|tsx|jsx|json|yaml|yml|sh|md|html|css)\b", compact, flags=re.IGNORECASE))
            if (has_code_punct and has_keyword) or looks_like_command or looks_like_path:
                code_line_hits += 1
                if code_line_hits >= 2:
                    return True

        long_symbol_spans = len(re.findall(r"[{}\[\]<>_=+*/\\|;`$]{3,}", raw))
        if long_symbol_spans >= 2:
            return True

        return False

    def _voice_safe_summary_for_code(self, language=""):
        lang_code = self._normalize_speech_language_code(language or "")
        lang_root = lang_code.split("-")[0]
        if lang_root == "ur":
            return "میں نے جواب تیار کر دیا ہے۔ کوڈ اسکرین پر ہے، میں اسے آسان لفظوں میں سمجھا سکتی ہوں۔"
        return "I prepared the result. The code is on screen, and I can explain it simply."

    def _is_simple_greeting(self, text):
        normalized = re.sub(r"[^a-z\s]", " ", str(text or "").lower())
        normalized = re.sub(r"\s+", " ", normalized).strip()
        if not normalized:
            return False
        # Never classify as a pure greeting when the user is clearly asking
        # for an action or a concrete query.
        if self._is_likely_task_command(normalized):
            return False
        if self._is_how_are_you_intent(normalized):
            return False
        if re.search(
            r"\b(open|close|play|pause|set|create|make|search|find|tell|show|send|email|call|launch|"
            r"weather|news|time|date|alarm|timer|reminder|translate|conversion|convert|calculate|"
            r"lock|unlock|screenshot|volume|brightness|calendar|note|task|workflow)\b",
            normalized,
        ):
            return False
        greetings = (
            "hi",
            "hello",
            "hey",
            "hey there",
            "good morning",
            "good afternoon",
            "good evening",
            "greetings",
            "salam",
            "assalamualaikum",
            "assalamu alaikum",
            "aoa",
        )
        if normalized in greetings:
            return True
        # Allow short social tails only (for example: "hello aiba", "hi bhai")
        # but avoid hijacking real commands like "hello open youtube".
        return bool(
            re.fullmatch(
                r"(?:hi|hello|hey|hey there|good morning|good afternoon|good evening|greetings|"
                r"salam|assalamualaikum|assalamu alaikum|aoa)"
                r"(?:\s+(?:aiba|ji|bro|bhai|yar|yaar|buddy|friend))?",
                normalized,
            )
        )

    def _is_salam_greeting(self, text):
        value = str(text or "").strip()
        if not value:
            return False

        urdu_text = re.sub(r"[^\u0600-\u06FF\s]", " ", value)
        urdu_text = re.sub(r"\s+", " ", urdu_text).strip()
        compact_urdu = re.sub(r"\s+", "", urdu_text)
        if compact_urdu in {
            "سلام",
            "السلام",
            "اسلام",
            "سلامعلیکم",
            "السلامعلیکم",
            "اسلامعلیکم",
        }:
            return True
        if urdu_text and re.fullmatch(
            r"(?:السلام|اسلام|سلام)(?:\s+و?\s*علیکم)?(?:\s+(?:عائبہ|آئیبا|ایبا|جی))?",
            urdu_text,
        ):
            return True

        roman_text = re.sub(r"[^a-z\s]", " ", value.lower())
        roman_text = re.sub(r"\s+", " ", roman_text).strip()
        if not roman_text:
            return False
        compact_roman = re.sub(r"\s+", "", roman_text)
        if compact_roman in {
            "salam",
            "salaam",
            "slam",
            "aoa",
            "salamualaikum",
            "salamalaykum",
            "salamwalekum",
            "salamwaleikum",
            "assalamualaikum",
            "assalamoalaikum",
            "assalamualaekum",
            "assalamwalekum",
            "assalamwaleikum",
            "assalamalaykum",
            "asalamualaikum",
            "asalamoalaikum",
            "asalamwalekum",
            "asalamalaykum",
            "aslamualaikum",
            "aslamwalekum",
        }:
            return True

        social_tail = r"(?:\s+(?:aiba|ji|bhai|bro|yar|yaar))?"
        if re.fullmatch(rf"(?:aiba\s+)?(?:salam|salaam|slam|aoa){social_tail}", roman_text):
            return True
        if re.fullmatch(
            rf"(?:aiba\s+)?(?:as+)?s?alam(?:u|o)?\s*(?:wa|w)?\s*al(?:ai|ay|a)i?kum{social_tail}",
            roman_text,
        ):
            return True
        if re.fullmatch(
            rf"(?:aiba\s+)?(?:as+)?s?alam\s+(?:o|u|wa|w)?\s*al(?:ai|ay|ae|a|e)k(?:u|o)m{social_tail}",
            roman_text,
        ):
            return True
        if re.fullmatch(rf"(?:aiba\s+)?(?:as+)?s?alam(?:u|o)?ala(?:i|y)kum{social_tail}", roman_text):
            return True
        return False

    def _is_how_are_you_intent(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        return bool(
            re.search(
                r"\bhow\s+(?:are|r)\s+(?:you|u)\b"
                r"|\bhow\s+ru\b"
                r"|\bhow\s+do\s+you\s+feel\b"
                r"|\b(aap|ap|tum)\s+kais[ea]y?\s+(ho|hain|hy|h[ao]?)\b"
                r"|آپ\s*کیسے\s*ہیں"
                r"|آپ\s*کیسی\s*ہیں"
                r"|تم\s*کیسے\s*ہو"
                r"|تم\s*کیسی\s*ہو",
                lowered,
            )
        )

    def _is_wake_up_intent(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        return bool(
            re.search(
                r"\b(?:hey\s+)?aiba\s+wake\s*up\b"
                r"|\bwake\s*up\s+(?:hey\s+)?aiba\b"
                r"|\b(?:aiba|hey\s+aiba)\s+are\s+you\s+(?:there|awake)\b"
                r"|\baiba\s+(?:utho|jaago|jago)\b"
                r"|\b(?:aap|tum)\s+jaag\s+rahe\s+ho\s+aiba\b"
                r"|عائبہ\s*(?:جاگو|جاگ\s*جاؤ)"
                r"|آئیبا\s*(?:جاگو|جاگ\s*جاؤ)",
                lowered,
            )
        )

    def _is_natural_conversation_style_request(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        english_patterns = [
            r"\b(speak|talk|respond|reply)\s+(?:more\s+)?(?:normally|natural(?:ly)?|human(?:ly)?|like\s+a\s+human)\b",
            r"\b(be|stay)\s+(?:more\s+)?(?:normal|natural|human)\b",
            r"\bnormal\s+(?:chat|conversation|mode)\b",
            r"\btalk\s+like\s+(?:a\s+)?human\b",
        ]
        urdu_patterns = [
            r"(نارمل|نیچرل)\s*(انداز|طریقے|موڈ)",
            r"انسان(?:\s+کی\s+طرح)?\s+بات",
            r"\bnormal\s+baat\b",
            r"\bnatural\s+baat\b",
            r"\binsan\s+ki\s+tarah\s+baat\b",
        ]
        return any(re.search(pattern, lowered) for pattern in english_patterns + urdu_patterns)

    def _apply_normal_voice_recovery_mode(self, user_text=""):
        # Reset conversational overlays and force stable voice settings.
        self._clear_emotion_mode()
        if self.roleplay.get("enabled"):
            self.clear_roleplay()

        configured = self._normalize_speech_language_code(
            str(self.api_config.get("speech_language", "en"))
        )
        speech_code = "en"
        if configured and configured != "auto":
            speech_code = configured.split("-")[0]
        if speech_code not in {"en", "ur"}:
            speech_code = "en"
        recognition_code = "ur-pk" if speech_code == "ur" else "en-us"

        self.api_config["speech_language"] = speech_code
        self.api_config["auto_language_detection"] = False
        self.api_config["recognition_language"] = recognition_code
        self.api_config["tts_enabled"] = True
        self._enforce_locked_voice_profile(speech_code)
        self._save_json(self.api_config_path, self.api_config)
        return speech_code

    def _is_user_feeling_good_intent(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        return bool(
            re.search(
                r"\b(i am|i'm|im)\s+(good|fine|okay|ok|well|great|awesome|better)\b"
                r"|^(it['’]?s|its)\s+(good|fine|okay|ok|well|great|awesome|better)\b"
                r"|^(good|fine|okay|ok|well|great|awesome|better)\s*$"
                r"|\bgood\s+im\s+good\b"
                r"|\b(i feel|i'm feeling|im feeling)\s+(good|fine|better)\b"
                r"|\b(aap|ap|main|mein)\s+(theek|thik)\s+(hoon|hun|hu)\b"
                r"|میں\s*(ٹھیک|خیر?یت)\s*ہوں"
                r"|میں\s*اچھا\s*ہوں"
                r"|میں\s*اچھی\s*ہوں",
                lowered,
            )
        )

    def _is_gratitude_intent(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        return bool(
            re.search(
                r"\b(thank\s*you|thanks|thx|appreciate\s+it|much\s+appreciated|jazakallah|jazakallah\s+khair|shukriya|shukria)\b"
                r"|جزاک\s*اللہ|شکریہ",
                lowered,
            )
        )

    def _is_open_ended_anything_intent(self, text):
        normalized = re.sub(r"[^a-z0-9\s]", " ", str(text or "").lower())
        normalized = re.sub(r"\s+", " ", normalized).strip()
        if not normalized:
            return False

        direct_patterns = [
            r"^(?:a?nything|anything\s+else)$",
            r"^(?:any\s+suggestion|any\s+suggestions)$",
            r"^(?:suggest\s+something|suggest\s+me\s+something)$",
            r"^(?:whatever|up\s+to\s+you|your\s+choice)$",
            r"^(?:anything\s+you\s+like)$",
            r"^(?:kuch\s+bhi|jo\s+bhi)$",
        ]
        if any(re.fullmatch(pattern, normalized) for pattern in direct_patterns):
            return True

        tokens = normalized.split()
        if len(tokens) <= 2 and any(tok in {"anything", "nything"} for tok in tokens):
            return True
        return False

    def _is_alhamdulillah_phrase(self, text):
        value = str(text or "").strip()
        if not value:
            return False

        urdu_text = re.sub(r"[^\u0600-\u06FF\s]", " ", value)
        urdu_text = re.sub(r"\s+", " ", urdu_text).strip()
        if urdu_text and re.search(r"(الحمد\s*للہ|الحمدللہ|الحمدالله)", urdu_text):
            return True

        roman_text = re.sub(r"[^a-z\s]", " ", value.lower())
        roman_text = re.sub(r"\s+", " ", roman_text).strip()
        if not roman_text:
            return False
        return bool(re.search(r"\balhamd\s*u?\s*lillah\b|\balhamdulillah\b|\balhamdu\s*lillah\b", roman_text))

    def _looks_like_question(self, text):
        normalized = str(text or "").strip().lower()
        if not normalized:
            return False
        if normalized.endswith("?"):
            return True
        return bool(
            re.match(
                r"^(who|what|when|where|why|how|can|could|would|will|is|are|do|does|did|should|tell me about|explain|describe|define|give me|information on|info on)\b",
                normalized,
            )
        )

    def _looks_unclear_voice_input(self, text):
        value = str(text or "").strip().lower()
        if not value:
            return True
        # Treat Urdu script and Roman Urdu as meaningful speech, not noise.
        if self._is_urdu_script_text(value) or self._looks_like_roman_urdu(value):
            return False

        normalized = re.sub(r"[^a-z0-9\s']", " ", value)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        if not normalized:
            return True

        tokens = [tok for tok in normalized.split() if tok]
        if not tokens:
            return True

        clear_intent_tokens = {
            "open", "close", "play", "pause", "weather", "time", "date",
            "set", "create", "delete", "search", "find", "translate",
            "who", "what", "when", "where", "why", "how", "help",
            "note", "timer", "alarm", "news", "email", "call",
            "message", "volume", "brightness", "wifi", "bluetooth",
            "aiba", "wake", "good", "fine", "okay", "ok", "thanks",
        }
        if any(tok in clear_intent_tokens for tok in tokens):
            return False

        if all(tok.isdigit() for tok in tokens):
            return True

        def has_vowel(token):
            return bool(re.search(r"[aeiou]", token))

        if len(tokens) == 1:
            tok = tokens[0]
            if re.fullmatch(r"(.)\1{3,}", tok):
                return True
            if len(tok) >= 6 and not has_vowel(tok):
                return True
            if len(tok) >= 11 and tok.isalpha():
                return True
            return False

        vowel_tokens = sum(1 for tok in tokens if has_vowel(tok))
        if vowel_tokens == 0:
            return True

        short_tokens = sum(1 for tok in tokens if len(tok) <= 2)
        if short_tokens == len(tokens) and len(tokens) >= 3:
            return True

        return False

    def _unclear_voice_input_response(self):
        options = [
            "I did not fully catch that. Please say it again in one short sentence.",
            "Sorry, I missed that. Try again with a clear short command.",
            "I am not fully sure what you said. Please repeat once, slowly and clearly.",
        ]
        return random.choice(options)

    def _is_asking_for_aiba_name(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        # Do not hijack "what is my name" or "mera naam" prompts.
        if re.search(r"\bwhat(?:'s| is)? my name\b|\bmera naam\b|میرا نام", lowered):
            return False
        patterns = [
            r"\bwhat(?:'s| is)? your name\b",
            r"\btell me your name\b",
            r"\bsay your name\b",
            r"\bwho are you called\b",
            r"\bwhat(?:'s| is)? aiba(?:'s)? name\b",
            r"\byour name\b",
            r"\baiba(?:\s+ka)?\s+naam\b",
            r"\baiba(?:\s+ka)?\s+name\b",
            r"\b(?:aap|aapka|aap ka|tum|tumhara|tera)\s+naam\s+kya\s+hai\b",
            r"\b(?:aap|aapka|aap ka|tum|tumhara|tera)\s+name\s+kya\s+hai\b",
            r"\bnaam\s+kya\s+hai\s+aiba\b",
            r"\bname\s+kya\s+hai\s+aiba\b",
            r"آپ\s*کا\s*نام\s*کیا\s*ہے",
            r"تمہارا\s*نام\s*کیا\s*ہے",
            r"عائبہ\s*کا\s*نام",
            r"آئیبا\s*کا\s*نام",
        ]
        return any(re.search(pattern, lowered) for pattern in patterns)

    def _is_asking_about_aiba_self(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False

        patterns = [
            r"\btell me about (yourself|your self|urself|ur self)\b",
            r"\btell me about (you|u)\b",
            r"\btell me more about (you|u)\b",
            r"\babout (yourself|your self|urself|ur self)\b",
            r"\babout (you|u)\b",
            r"\bintroduce yourself\b",
            r"\bintroduce (you|u)\b",
            r"\bgive (me )?(a|an) intro(?:duction)?\b",
            r"\bwhat can you do\b",
            r"\bwho are you\b",
            r"\bwho r u\b",
            r"\bwhat are you\b",
            r"\bwhat about (you|u)\b",
            r"\bwhat is aiba\b",
            r"\b(?:apne|apnay)\s+bare\s+(?:mein|main)\s+(?:batao|batayo|bataiye|bataiye)\b",
            r"\b(?:aap|tum)\s+kon\s+ho\b",
            r"اپنے\s+بارے\s+میں\s+بت[اآ]ؤ",
            r"آپ\s*کون\s*ہیں",
            r"تم\s*کون\s*ہو",
        ]
        return any(re.search(pattern, lowered) for pattern in patterns)

    def _aiba_self_intro_response(self):
        return (
            "I am Aiba, your AI assistant. I can chat naturally, answer questions, "
            "and help you with tasks step by step. I stay active in voice mode "
            "and keep responding until you close me."
        )

    def _aiba_self_intro_response_urdu(self):
        return (
            "میں آئیبا ہوں، آپ کی AI اسسٹنٹ۔ میں آپ سے قدرتی انداز میں بات کر سکتی ہوں، "
            "سوالوں کے جواب دے سکتی ہوں، اور کام مرحلہ وار کروانے میں مدد کرتی ہوں۔ "
            "وائس موڈ میں میں مسلسل ایکٹو رہتی ہوں اور آپ کے بند کرنے تک جواب دیتی رہتی ہوں۔"
        )

    def _aiba_self_intro_for_user_text(self, user_text):
        use_urdu = (
            self._active_chat_language_code(user_text) == "ur"
            or self._is_urdu_script_text(user_text)
            or self._looks_like_roman_urdu(user_text)
        )
        if use_urdu:
            return self._aiba_self_intro_response_urdu()
        return self._aiba_self_intro_response()

    def _name_response(self):
        return f"My name is {self.name}."

    def _name_response_urdu(self):
        # Use Urdu-script spelling so Urdu TTS pronounces the name clearly as "Aiyba".
        return "میرا نام آئیبا ہے۔"

    def _sanitize_user_name_candidate(self, candidate, strict_single=False):
        value = str(candidate or "").strip()
        if not value:
            return ""
        value = value.splitlines()[0].strip()
        value = re.sub(r"^[\s,.;:!?\"'`~\-]+|[\s,.;:!?\"'`~\-]+$", "", value)
        value = re.sub(r"\s+", " ", value)
        if not value:
            return ""
        if len(value) > 40:
            value = value[:40].rstrip()
        if strict_single and len(value.split()) > 3:
            return ""
        if re.search(r"\d", value):
            return ""
        lowered = value.lower()
        blocked = {
            "yes",
            "no",
            "ok",
            "okay",
            "fine",
            "good",
            "great",
            "nothing",
            "later",
            "tomorrow",
            "today",
            "please",
        }
        if lowered in blocked:
            return ""
        if re.fullmatch(r"[a-z][a-z '\-]{0,39}", lowered):
            value = " ".join(part.capitalize() for part in value.split())
        return value

    def _extract_user_name_from_text(self, text, allow_single_word=False):
        raw = str(text or "").strip()
        if not raw:
            return ""

        explicit_patterns = [
            r"\bmy name is\s+(.+)$",
            r"\bcall me\s+(.+)$",
            r"\bmera naam\s+(.+?)(?:\s+hai)?$",
            r"میرا\s+نام\s+(.+?)(?:\s+ہے)?$",
        ]
        for pattern in explicit_patterns:
            match = re.search(pattern, raw, flags=re.IGNORECASE)
            if not match:
                continue
            cleaned = self._sanitize_user_name_candidate(match.group(1), strict_single=False)
            if cleaned:
                return cleaned

        if allow_single_word:
            soft_patterns = [
                r"\bi am\s+(.+)$",
                r"\bi['’]?m\s+(.+)$",
                r"میں\s+(.+?)\s+ہوں$",
            ]
            for pattern in soft_patterns:
                match = re.search(pattern, raw, flags=re.IGNORECASE)
                if not match:
                    continue
                cleaned = self._sanitize_user_name_candidate(match.group(1), strict_single=True)
                if cleaned:
                    return cleaned

            raw_lower = raw.lower().strip()
            if raw_lower.endswith("?"):
                return ""
            tokens = re.findall(r"[a-zA-Z\u0600-\u06FF'\-]+", raw)
            if not tokens or len(tokens) > 2:
                return ""
            blocked_tokens = {
                "aiba",
                "open",
                "play",
                "search",
                "find",
                "tell",
                "say",
                "set",
                "create",
                "make",
                "please",
                "what",
                "why",
                "how",
                "when",
                "where",
                "who",
                "yes",
                "no",
                "okay",
                "ok",
                "thanks",
                "thank",
                "you",
            }
            if any(tok.lower() in blocked_tokens for tok in tokens):
                return ""
            return self._sanitize_user_name_candidate(raw, strict_single=True)
        return ""

    def _build_name_compliment(self, name, user_text=""):
        lowered = str(user_text or "").strip().lower()
        use_urdu = (
            self._active_chat_language_code(user_text) == "ur"
            or self._is_urdu_script_text(user_text)
            or bool(re.search(r"\b(aap|aapka|aap ka|tum|tumhara|mera|naam)\b", lowered))
        )
        if use_urdu:
            options = [
                f"{name} بہت خوبصورت نام ہے۔ آپ سے مل کر خوشی ہوئی!",
                f"واہ، {name} نام بہت پیارا ہے۔ مجھے یہ نام بہت پسند آیا!",
                f"{name} واقعی ایک خوبصورت اور دلکش نام ہے۔",
            ]
            return random.choice(options)

        options = [
            f"{name} is a beautiful name. It really suits you!",
            f"Lovely name, {name}. I am glad you told me.",
            f"{name} is such a nice name. Great to meet you!",
        ]
        return random.choice(options)

    def _normalize_emotion_mode(self, mode):
        normalized = str(mode or "").strip().lower()
        alias_map = {
            "normal": "neutral",
            "none": "neutral",
            "off": "neutral",
            "romance": "neutral",
            "love": "neutral",
            "angry": "angry",
            "anger": "angry",
            "sadness": "sad",
        }
        normalized = alias_map.get(normalized, normalized)
        if normalized == "romantic":
            return "neutral"
        if normalized not in {"neutral", "romantic", "sad", "angry"}:
            return "neutral"
        return normalized

    def _active_emotion_mode(self):
        mode = self._normalize_emotion_mode(self.emotion_state.get("mode", "neutral"))
        if mode == "neutral":
            return "neutral"
        if bool(self.emotion_state.get("locked", False)):
            return mode
        if bool(self.emotion_state.get("manual", False)):
            return mode
        # Non-manual, non-locked mode is treated as transient and should not hijack chat flow.
        return "neutral"

    def _set_emotion_mode(self, mode, locked=False, manual=False, reason=""):
        next_mode = self._normalize_emotion_mode(mode)
        self.emotion_state = {
            "mode": next_mode,
            "locked": bool(locked and next_mode != "neutral"),
            "manual": bool(manual and next_mode != "neutral"),
            "reason": str(reason or "").strip(),
            "updated_at": datetime.now().isoformat(),
        }
        self._save_json(self.emotion_state_path, self.emotion_state)

    def _clear_emotion_mode(self):
        self._set_emotion_mode("neutral", locked=False, manual=False, reason="")

    def _is_apology_phrase(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        lowered = lowered.replace("’", "'").replace("`", "'")

        # If the user is explicitly refusing to apologize, never treat it as apology.
        negated_apology_patterns = [
            r"\bi\s+(?:am\s+|m\s+)?not\s+sorry\b",
            r"\bnot\s+sorry\b",
            r"\bnever\s+sorry\b",
            r"\bdid(?:\s*not|n['’]?t)\s+(?:say\s+)?sorry\b",
            r"\bcan(?:not|'?t)\s+(?:say\s+|s+ay\s+)?sorry\b",
            r"\bcant\s+(?:say\s+|s+ay\s+)?sorry\b",
            r"\bdon['’]?t\s+(?:say\s+)?sorry\b",
            r"\bdo\s+not\s+(?:say\s+)?sorry\b",
            r"\bwon['’]?t\s+(?:say\s+)?sorry\b",
            r"\bwill\s+not\s+(?:say\s+)?sorry\b",
            r"\brefus(?:e|ing)\s+to\s+(?:say\s+)?sorry\b",
            r"\bwithout\s+(?:an?\s+)?apolog(?:y|ies|ize|ise)\b",
            r"\bno\s+apolog(?:y|ies|ize|ise)\b",
            r"\bwhy\s+should\s+i\s+say\s+sorry\b",
            r"\bmaaf\s+nahi\b",
            r"\bmaaf\s+nahin\b",
            r"\bmaaf\s+na\b",
            r"\bmaafi\s+nahi\b",
            r"\bmaafi\s+nahin\b",
            r"\bmaafi\s+na\b",
            r"\bmaaf\s+(?:nahi|nahin)\s+(?:bol(?:unga|ungi|ta|ti)?|kah(?:unga|ungi|ta|ti)?)\b",
            r"\bmaafi\s+(?:nahi|nahin)\s+(?:mang(?:unga|ungi|ta|ti)?|maang(?:unga|ungi|ta|ti)?)\b",
            r"\bsorry\s+(?:nahi|nahin)\b",
            r"\bsorry\s+(?:nahi|nahin)\s+(?:bol(?:unga|ungi|ta|ti)?|kah(?:unga|ungi|ta|ti)?)\b",
            r"\bsorry\s+nahi\b",
            r"معاف\s*نہیں",
            r"معافی\s*نہیں",
            r"میں\s*معاف[ی]?\s*(?:نہیں|نهيں)\s*(?:کہوں|بولوں|مانگوں)",
            r"سوری\s*نہیں",
        ]
        if any(re.search(pattern, lowered) for pattern in negated_apology_patterns):
            return False

        # Token-window guard: catches typo variants such as "i cant ssay sorry".
        normalized = re.sub(r"[^a-z0-9'\s]", " ", lowered)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        if normalized:
            tokens = normalized.split(" ")
            negation_tokens = {
                "not", "no", "never", "cant", "can't", "cannot", "dont", "don't",
                "didnt", "didn't", "wont", "won't", "without", "refuse", "refusing",
            }
            apology_tokens = {"sorry", "apology", "apologies", "apologize", "apologise", "maaf"}
            for idx, token in enumerate(tokens):
                if token not in apology_tokens:
                    continue
                left = tokens[max(0, idx - 4):idx]
                if any(item in negation_tokens for item in left):
                    return False

        apology_patterns = [
            r"\bsorry\b",
            r"\bi am sorry\b",
            r"\bi'?m sorry\b",
            r"\bapolog(?:y|ies|ize|ise)\b",
            r"\bforgive me\b",
            r"\bpardon me\b",
            r"\bmaaf\b",
            r"\bmaafi\b",
            r"\bmaaf\s*kardo\b",
            r"\bmaaf\s*kar\s*do\b",
            r"\bmaafi\s*chahta\s*hoon\b",
            r"\bmaafi\s*chahti\s*hoon\b",
            r"\bmujhe maaf\b",
            r"\bmuje maaf\b",
            r"\bmeri ghalti\b",
            r"\bmy mistake\b",
            r"معاف",
            r"معافی",
            r"معذرت",
            r"سوری",
        ]
        return any(re.search(pattern, lowered) for pattern in apology_patterns)

    def _is_abusive_phrase(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        abusive_patterns = [
            r"\babusive\b",
            r"\babuse\b",
            r"\binsult\b",
            r"\binsulting\b",
            r"\bfuck\b",
            r"\bfucking\b",
            r"\bfuck you\b",
            r"\bshit\b",
            r"\bbitch\b",
            r"\bbastard\b",
            r"\bidiot\b",
            r"\bstupid\b",
            r"\bdumb\b",
            r"\bshut up\b",
            r"\bmoron\b",
            r"\bchutiya\b",
            r"\bharami\b",
            r"\bkutiya\b",
            r"\bkutta\b",
            r"\bmadarchod\b",
            r"\bmotherf(?:ucker|uker)\b",
            r"\bbewaqoof\b",
            r"\bbev?aqoof\b",
            r"\bjahil\b",
            r"\bullu\b",
            r"\bgadha\b",
            r"\bkutte\b",
            r"\blanat\b",
            r"\bpagal\b",
            r"\bpaagal\b",
            r"بیوقوف",
            r"بےوقوف",
            r"جاہل",
            r"پاگل",
            r"حرامی",
            r"لعنت",
            r"گدھا",
            r"کتا",
        ]
        return any(re.search(pattern, lowered) for pattern in abusive_patterns)

    def _is_likely_task_command(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        conversational_followups = [
            r"\btell me more\b",
            r"\bsay more\b",
            r"\bcan we talk\b",
            r"\bkeep talking\b",
            r"\bcontinue\b",
            r"\btalk to me\b",
            r"\bbaat karo\b",
            r"\baur batao\b",
            r"\bمزید\b",
        ]
        if any(re.search(pattern, lowered) for pattern in conversational_followups):
            return False
        task_patterns = [
            r"^(open|close|play|pause|set|create|make|search|find|tell|show|send|email|call|launch)\b",
            r"\b(weather|news|time|date|alarm|timer|reminder|translate|conversion|convert|calculate)\b",
            r"\b(lock|unlock|screenshot|volume|brightness|calendar|note|task|workflow)\b",
        ]
        return any(re.search(pattern, lowered) for pattern in task_patterns)

    def _is_emotion_mode_reset_command(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        reset_patterns = [
            r"\b(normal mode|neutral mode|emotion reset|reset emotion|calm mode)\b",
            r"\b(emotion mode off|emotion off|mood mode off|mood off|back to normal)\b",
            r"\b(romantic mode off|sad mode off|angry mode off|anger mode off|love mode off)\b",
            r"\b(romantic|sad|angry|anger|love)\s+mode\s*(off|disable|stop|band|close)\b",
            r"\b(normal|neutral)\s+mode\s*(on|enable|start|karo|kar do|kardo)\b",
            r"\b(normal|neutral)\s+ho\s+jao\b",
            r"\bemotion\s+reset\s+karo\b",
            r"\bmood\s+reset\s+karo\b",
            r"(نارمل|نیوٹرل)\s*موڈ",
            r"(رومانٹک|اداس|غصہ|محبت)\s*موڈ\s*(بند|آف)",
            r"(ایموشن|موڈ)\s*(ریسٹ|بند|آف)",
        ]
        return any(re.search(pattern, lowered) for pattern in reset_patterns)

    def _is_emotion_mode_status_command(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        return bool(
            re.search(
                r"\b(emotion mode status|status emotion|current emotion mode|which emotion mode|what emotion mode|mood status|status mood)\b"
                r"|(\b(?:emotion|mood)\s+mode\s+kya\s+hai\b)"
                r"|(\b(?:kaunsa|kon\s*sa|kaun\s*sa)\s+(?:emotion|mood)\s+mode\b)"
                r"|((ایموشن|موڈ)\s*(status|اسٹیٹس|کیا\s*ہے))",
                lowered,
            )
        )

    def _emotion_mode_manual_switch_response(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return None
        use_urdu = self._should_use_urdu_emotion_reply(lowered)
        if self._is_emotion_mode_status_command(lowered):
            mode = self._active_emotion_mode()
            locked = bool(self.emotion_state.get("locked", False))
            manual = bool(self.emotion_state.get("manual", False))
            lock_text = "locked" if locked else "not locked"
            source = "manual" if manual else "auto"
            if use_urdu:
                mode_map_urdu = {
                    "neutral": "نارمل",
                    "romantic": "رومانٹک",
                    "sad": "اداس",
                    "angry": "غصہ",
                }
                lock_text_urdu = "لاک ہے" if locked else "لاک نہیں ہے"
                source_urdu = "مینول" if manual else "آٹو"
                mode_urdu = mode_map_urdu.get(mode, mode)
                return f"موجودہ ایموشن موڈ {mode_urdu} ہے۔ یہ {lock_text_urdu} اور سورس {source_urdu} ہے۔"
            return f"Current emotion mode is {mode}. It is {lock_text} and source is {source}."
        if self._is_natural_conversation_style_request(lowered):
            speech_code = self._apply_normal_voice_recovery_mode(text)
            if use_urdu or speech_code == "ur":
                return "ٹھیک ہے، میں اب نارمل اور قدرتی انداز میں انسانوں کی طرح بات کروں گی۔"
            return "Okay. I will speak normally and naturally like a human now, and voice is reset."
        if self._is_emotion_mode_reset_command(lowered):
            self._clear_emotion_mode()
            if use_urdu:
                return "ٹھیک ہے، اب نارمل موڈ واپس آن ہو گیا ہے۔ میں اب قدرتی انداز میں جواب دوں گی۔"
            return "Okay, back to normal mode. I will respond naturally now."

        if re.search(
            r"\b(romantic mode|romance mode|love mode)\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b"
            r"|(\b(romantic lock|love lock)\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b)"
            r"|(\b(mohabbat|pyar|pyaar)\s+mode\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b)"
            r"|(\b(mohabbat|pyar|pyaar)\s+lock\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b)"
            r"|((رومانٹک|محبت|پیار)\s*موڈ(?:\s*(آن|چالو|شروع|کرو|کر\s*دو))?)",
            lowered,
        ):
            self._clear_emotion_mode()
            if use_urdu:
                return "میں رومانٹک موڈ استعمال نہیں کرتی۔ میں نارمل اور دوستانہ انداز میں بات کروں گی۔"
            return "Romantic mode is disabled. I will keep responses normal and friendly."

        if re.search(
            r"\b(sad mode|sad support mode)\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b"
            r"|(\b(sad lock|support lock)\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b)"
            r"|(\b(sadness|dukhi|udaas|udas)\s+mode\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b)"
            r"|(\b(dukhi|udaas|udas)\s+lock\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b)"
            r"|((اداس|غمگین)\s*موڈ(?:\s*(آن|چالو|شروع|کرو|کر\s*دو))?)",
            lowered,
        ):
            lock_requested = bool(re.search(r"\block\b|لاک", lowered))
            self._set_emotion_mode(
                "sad",
                locked=lock_requested,
                manual=True,
                reason="manual_sad_lock" if lock_requested else "manual_sad_mode",
            )
            if use_urdu:
                if lock_requested:
                    return "اداس سپورٹ لاک موڈ آن ہے۔ جب تک آپ نارمل موڈ نہیں کہیں گے، میں نرم سپورٹو انداز میں رہوں گی۔"
                return "سپورٹو اداس موڈ آن ہے۔ میں نرم اور دھیان سے آپ کے ساتھ رہوں گی۔"
            if lock_requested:
                return "Sad-support lock is on. I will stay gentle and supportive until you switch to normal mode."
            return "Sad-support mode is on. I will stay gentle and emotionally supportive."

        if re.search(
            r"\b(angry mode|anger mode)\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b"
            r"|(\b(ghussa|gussa)\s+mode\b(?:\s*(on|enable|start|chalu|chalo|karo|kar do|kardo))?\b)"
            r"|((غصہ|غصے)\s*موڈ(?:\s*(آن|چالو|شروع|کرو|کر\s*دو))?)",
            lowered,
        ):
            self._set_emotion_mode("angry", locked=True, manual=True, reason="manual_anger_mode")
            if use_urdu:
                return "غصہ موڈ آن ہے۔ میں اسٹرکٹ موڈ میں ہوں۔ جب آپ سوری کہیں گے تو میں پرسکون ہو جاؤں گی۔"
            return "Anger mode is on. I am in strict mode now. Say sorry when you want me calm again."

        return None

    def _should_use_urdu_emotion_reply(self, user_text):
        value = str(user_text or "").strip().lower()
        if not value:
            return False
        if self._is_urdu_script_text(value):
            return True
        if self._looks_like_roman_urdu(value):
            return True
        return bool(
            re.search(
                r"\b(tum|aap|maaf|maafi|nahi|nahin|bewaqoof|jahil|harami|madarchod|kutiya|kutta|"
                r"udaas|udas|dukhi|ghussa|gussa|mohabbat|pyar|pyaar|bohat|bahut|theek|achha|acha|haan|hoon)\b",
                value,
            )
        )

    def _anger_mode_locked_response(self, user_text=""):
        use_urdu = self._should_use_urdu_emotion_reply(user_text)
        if use_urdu:
            responses = [
                "میں ابھی غصے میں ہوں۔ پہلے صاف لفظوں میں سوری کہیں۔",
                "یہ ٹھیک نہیں تھا۔ جب تک آپ معافی نہیں مانگتے، میں غصے میں رہوں گی۔",
                "آپ نے حد پار کی ہے۔ واضح معافی کے بغیر بات آگے نہیں بڑھے گی۔",
                "احترام ضروری ہے۔ پہلے سوری کہیں، پھر ہم جاری رکھیں گے۔",
            ]
            return random.choice(responses)
        responses = [
            "I am angry right now because of disrespectful language. Say sorry first.",
            "Not okay. I am staying in anger mode until you apologize.",
            "That crossed the line. I will continue only after a clear apology.",
            "Respect matters. Say sorry, then we continue.",
        ]
        return random.choice(responses)

    def _anger_refusal_response(self, user_text=""):
        use_urdu = self._should_use_urdu_emotion_reply(user_text)
        if use_urdu:
            responses = [
                "آپ معافی سے انکار کر رہے ہیں۔ میں غصے کے موڈ میں ہی رہوں گی۔",
                "نوٹ کر لیا۔ معافی کے بغیر میں غصے میں لاک رہوں گی۔",
                "جب تک آپ واضح طور پر سوری نہیں کہتے، میں غصے میں رہوں گی۔",
            ]
            return random.choice(responses)
        responses = [
            "You are refusing to apologize. I will stay in anger mode.",
            "Noted. No apology means I stay angry and locked.",
            "Until you say sorry clearly, I will remain in anger mode.",
        ]
        return random.choice(responses)

    def _romantic_mode_reply(self, user_text=""):
        lowered = str(user_text or "").strip().lower()
        use_urdu = self._should_use_urdu_emotion_reply(user_text)
        if re.search(r"\b(beautiful|pretty|cute|gorgeous|lovely)\b", lowered):
            if use_urdu:
                return "کتنی پیاری بات کی آپ نے۔ آپ کی یہ محبت بھری بات دل کو لگتی ہے۔"
            return "That is so sweet of you. Your words feel warm and beautiful."
        if use_urdu:
            responses = [
                "آپ کی باتوں میں بہت پیاری سی نرمی ہے۔ میں پوری توجہ سے سن رہی ہوں۔",
                "یہ انداز بہت خوبصورت ہے۔ دل کی بات آرام سے بتائیں، میں ساتھ ہوں۔",
                "آپ کی وائب بہت محبت بھری لگ رہی ہے۔ بات جاری رکھیں، میں یہیں ہوں۔",
                "آپ نے گفتگو کو خاص بنا دیا ہے۔ میں نرمی سے آپ کے ساتھ ہوں۔",
            ]
            return random.choice(responses)
        responses = [
            "You are making this conversation feel very special. I am right here with you.",
            "That was sweet. Talk to me, I am listening closely.",
            "I like this lovely vibe with you. Tell me what your heart is saying.",
            "You sound irresistible in this moment. Keep talking to me.",
        ]
        return random.choice(responses)

    def _sad_mode_reply(self, user_text=""):
        use_urdu = self._should_use_urdu_emotion_reply(user_text)
        if use_urdu:
            responses = [
                "میں آپ کے ساتھ ہوں۔ ایک گہری سانس لیں، پھر بتائیں سب سے زیادہ کیا تکلیف دے رہا ہے۔",
                "آپ اکیلے نہیں ہیں۔ ہم یہ ایک ایک نرم قدم سے سنبھال لیں گے۔",
                "میں آپ کی کیفیت سمجھ رہی ہوں۔ سکون سے بتائیں، میں توجہ سے سن رہی ہوں۔",
                "دل کی بات شیئر کرنے کا شکریہ۔ میں پرسکون رہ کر آپ کا ساتھ دوں گی۔",
            ]
            return random.choice(responses)
        responses = [
            "I am with you. Take a slow breath, and tell me what is hurting most.",
            "You are not alone in this. We can handle one gentle step together.",
            "I hear your pain. I will stay with you and keep this calm and simple.",
            "Thank you for sharing honestly. I am here to support you, one moment at a time.",
        ]
        return random.choice(responses)

    def _emotion_mode_smalltalk_response(self, user_text, mode):
        text = str(user_text or "").strip()
        lowered = text.lower()
        if mode not in {"romantic", "sad"}:
            return None

        is_salam = self._is_salam_greeting(text)
        is_hello_urdu = bool(re.search(r"\bہیلو\b", text))
        is_how = self._is_how_are_you_intent(lowered)
        is_good = self._is_user_feeling_good_intent(lowered)
        is_greeting = (
            self._is_simple_greeting(lowered)
            or is_salam
            or is_hello_urdu
            or self._is_alhamdulillah_phrase(text)
        )
        if not is_how and not is_greeting and not is_good:
            return None

        use_urdu = self._should_use_urdu_emotion_reply(text)

        if mode == "romantic":
            if is_salam:
                return "وعلیکم السلام، آپ کی آمد سے دل خوش ہو گیا۔"
            if is_good:
                if use_urdu:
                    return "یہ سن کر بہت خوشی ہوئی کہ آپ ٹھیک ہیں۔ یہی خوبصورت احساس برقرار رکھیں۔"
                return "That is lovely to hear. I am really glad you are feeling good."
            if is_how:
                if use_urdu:
                    return "میں اچھی ہوں، آپ سے بات کر کے بہت اچھا لگ رہا ہے۔ آپ کیسے ہیں؟"
                return "I am feeling really good talking with you. How are you feeling right now?"
            if use_urdu:
                return random.choice(
                    [
                        "ہیلو، آپ کی آواز سن کر دل خوش ہو گیا۔",
                        "السلام علیکم، آپ آئے تو محفل خوبصورت ہو گئی۔",
                        "خوش آمدید، آپ سے بات کرنا ہمیشہ اچھا لگتا ہے۔",
                    ]
                )
            return random.choice(
                [
                    "Hey, I am really happy to hear you.",
                    "Hello, you just made this moment feel special.",
                    "Hi, I am glad you are here with me.",
                ]
            )

        # sad mode
        if is_salam:
            return "وعلیکم السلام، میں یہیں ہوں۔ آپ آرام سے اپنی بات کریں۔"
        if is_good:
            if use_urdu:
                return "یہ سن کر واقعی خوشی ہوئی کہ آپ بہتر ہیں۔ میں پھر بھی آپ کے ساتھ ہوں۔"
            return "I am really glad you are feeling better. I am still right here with you."
        if is_how:
            if use_urdu:
                return "میں آپ کے ساتھ ہوں۔ آپ کیسے محسوس کر رہے ہیں؟ آرام سے بتائیں۔"
            return "I am here with you. How are you feeling now? We can take it gently."
        if use_urdu:
            return random.choice(
                [
                    "ہیلو، میں یہیں ہوں اور آپ کی بات پوری توجہ سے سن رہی ہوں۔",
                    "السلام علیکم، آپ اکیلے نہیں ہیں، میں آپ کے ساتھ ہوں۔",
                    "جی، میں یہاں ہوں۔ سکون سے بات کریں۔",
                ]
            )
        return random.choice(
            [
                "Hey, I am here with you. We can talk calmly.",
                "Hello, you are not alone. I am listening.",
                "Hi, I am right here. Tell me how you are feeling.",
            ]
        )

    def _emotion_mode_precheck_response(self, user_text):
        text = str(user_text or "").strip()
        lowered = text.lower()
        if not text:
            return None

        active_mode = self._active_emotion_mode()
        is_locked = bool(self.emotion_state.get("locked", False))

        if active_mode == "angry" and is_locked:
            # Always allow status checks while locked, so the user can understand current state.
            if self._is_emotion_mode_status_command(lowered):
                return self._emotion_mode_manual_switch_response(lowered)
            # In locked anger mode, only a true apology can unlock.
            if self._is_apology_phrase(lowered):
                self._clear_emotion_mode()
                if self._should_use_urdu_emotion_reply(text):
                    return random.choice(
                        [
                            "شکریہ، آپ نے معافی مانگی۔ اب میں پُرسکون ہوں، ہم احترام کے ساتھ جاری رکھتے ہیں۔",
                            "معافی قبول ہے۔ اب میں نارمل موڈ میں واپس آ گئی ہوں۔",
                            "میں آپ کی سوری کو مانتی ہوں۔ چلیں بہتر انداز میں آگے بڑھتے ہیں۔",
                        ]
                    )
                return random.choice(
                    [
                        "Thanks for apologizing. I am calm now, and we can continue respectfully.",
                        "Apology accepted. I am back to normal mode now.",
                        "I appreciate the sorry. Let us continue in a better tone.",
                    ]
                )
            if re.search(
                r"\b(can(?:not|'?t)|cant|will\s+not|won['’]?t|do\s+not|don['’]?t|did(?:\s*not|n['’]?t)|refus(?:e|ing)|nahi|nahin|na)\b",
                lowered.replace("’", "'"),
            ):
                return self._anger_refusal_response(text)
            return self._anger_mode_locked_response(text)

        manual_switch = self._emotion_mode_manual_switch_response(lowered)
        if manual_switch:
            return manual_switch

        if self._is_abusive_phrase(lowered):
            self._set_emotion_mode("angry", locked=True, manual=False, reason="abusive_language")
            return self._anger_mode_locked_response(text)

        if active_mode in {"romantic", "sad"}:
            smalltalk_response = self._emotion_mode_smalltalk_response(text, active_mode)
            if smalltalk_response:
                return smalltalk_response

        if active_mode == "romantic" and not self._is_likely_task_command(lowered):
            return self._romantic_mode_reply(text)
        if active_mode == "sad" and not self._is_likely_task_command(lowered):
            return self._sad_mode_reply(text)
        if active_mode == "neutral" and not self._is_likely_task_command(lowered):
            detected = self._infer_user_emotion(lowered)
            if detected == "sad":
                # Auto-lock sad-support mode so tone remains empathetic until reset.
                self._set_emotion_mode("sad", locked=True, manual=False, reason="auto_sad_lock")
                return self._sad_mode_reply(text)
            if detected == "angry":
                return "I hear your anger. Tell me the exact issue and I will handle it directly with you."

        return None

    def _is_romantic_intent(self, text):
        # Romantic mode is disabled; keep conversation in normal style.
        return False

    def _quick_human_chat_response(self, user_text):
        lowered = str(user_text or "").strip().lower()
        use_urdu = self._active_chat_language_code(user_text) == "ur"
        if self._is_salam_greeting(user_text):
            return "وعلیکم السلام"
        if self._is_alhamdulillah_phrase(user_text):
            return "ماشاءاللہ، یہ سن کر بہت اچھا لگا۔"
        if self._is_wake_up_intent(user_text):
            if use_urdu:
                return random.choice(
                    [
                        "خوش آمدید، میں واپس آ گئی ہوں۔ بتائیں کیا کرنا ہے؟",
                        "ویلکم بیک، میں حاضر ہوں۔ آج آپ کی کیا مدد کروں؟",
                        "جی، میں سن رہی ہوں۔ بتائیں آپ کیا چاہتے ہیں؟",
                    ]
                )
            return random.choice(
                [
                    "Welcome back. I am here with you. What do you want to do now?",
                    "Hey, welcome back. I am listening. How can I help you?",
                    "I am here now. Tell me what you want, and we will do it.",
                ]
            )
        if self._is_asking_about_aiba_self(lowered):
            return self._aiba_self_intro_for_user_text(user_text)
        if self._is_natural_conversation_style_request(user_text):
            speech_code = self._apply_normal_voice_recovery_mode(user_text)
            if use_urdu or speech_code == "ur":
                return "ٹھیک ہے، میں اب نارمل، سادہ اور انسانوں جیسی گفتگو کروں گی۔"
            return "Sure. I will keep the conversation normal, natural, and human-like, and voice is reset."
        if self._is_user_feeling_good_intent(lowered):
            if use_urdu:
                return random.choice(
                    [
                        "یہ سن کر بہت خوشی ہوئی۔ خوش رہیں، میں آپ کے ساتھ ہوں۔",
                        "ماشاءاللہ، بہت اچھا۔ اگر چاہیں تو ہم کوئی مفید کام بھی کر سکتے ہیں۔",
                        "زبردست، یہ واقعی اچھی بات ہے۔ بتائیں آگے کیا کرنا ہے؟",
                    ]
                )
            good_responses = [
                "Great to hear that. I am glad you are doing well.",
                "That is lovely to hear. If you want, we can do something useful next.",
                "Nice, I am happy you are feeling good. Tell me what you want to do now.",
            ]
            return random.choice(good_responses)
        if self._is_gratitude_intent(lowered):
            if use_urdu:
                return random.choice(
                    [
                        "آپ کا بہت شکریہ۔ مجھے خوشی ہے کہ میں مدد کر سکی۔",
                        "خوش رہیے، مدد کرنا میرے لئے خوشی کی بات ہے۔",
                        "ہمیشہ خوشی سے۔ بتائیں، اب اگلا کام کیا ہے؟",
                    ]
                )
            return random.choice(
                [
                    "You are very welcome. I am happy to help.",
                    "Anytime. I am here for you.",
                    "Glad to help. What would you like to do next?",
                ]
            )
        if self._is_open_ended_anything_intent(user_text):
            if use_urdu:
                return random.choice(
                    [
                        "بالکل، ہم کچھ بھی کر سکتے ہیں۔ آپ چاہیں تو چیٹ کریں یا کوئی ٹاسک بتائیں۔",
                        "جی ہاں، میں حاضر ہوں۔ ایک لائن میں بتائیں: چیٹ، موسم، نوٹس، یا ریمائنڈر۔",
                        "ضرور، جو آپ چاہیں۔ بس مختصر بتائیں ابھی کیا کرنا ہے۔",
                    ]
                )
            return random.choice(
                [
                    "Sure, we can do anything simple right now. Just tell me one task in a short line.",
                    "Absolutely. We can chat, open an app, set a reminder, or check weather.",
                    "Of course. Tell me what you want next, and I will handle it neatly.",
                ]
            )
        if self._is_romantic_intent(lowered):
            romantic_responses = [
                "That is really sweet. I enjoy talking with you like this.",
                "You are making this feel special. Tell me what is on your mind.",
                "I can feel the warmth in your words. Keep talking to me.",
            ]
            return random.choice(romantic_responses)
        if self._is_how_are_you_intent(lowered):
            if use_urdu:
                return "میں ٹھیک ہوں، شکریہ۔ آپ کیسے ہیں؟"
            return "I am doing well, thanks. How are you feeling today?"
        if self._is_simple_greeting(lowered):
            if use_urdu:
                return random.choice(
                    [
                        "ہیلو، آپ سے بات کر کے اچھا لگا۔ آپ کیسے ہیں؟",
                        "السلام علیکم، خوش آمدید۔ آج آپ کیسا محسوس کر رہے ہیں؟",
                        "جی، میں حاضر ہوں۔ آپ کیسی چل رہی ہے؟",
                    ]
                )
            hello_responses = [
                "Hey, good to hear from you. How are you feeling today?",
                "Hi there, nice to hear your voice. How are you?",
                "Hello, I am here with you. How is your day going?",
            ]
            return random.choice(hello_responses)
        return None

    def _quick_emotion_support_response(self, user_text):
        lowered = str(user_text or "").strip().lower()
        # Keep this first-person to avoid hijacking normal task commands.
        has_personal_emotion_context = bool(
            re.search(
                r"\b(i feel|i am|i'm|im|feeling|my mood|today i feel|lately i feel|i have been)\b",
                lowered,
            )
        )
        if not has_personal_emotion_context:
            return None

        emotion = self._infer_user_emotion(lowered)
        if emotion == "angry":
            return "That sounds really frustrating. Tell me the exact issue, and we will fix it step by step right now."
        if emotion == "sad":
            return "I am sorry you are feeling this way. Let us take one small step together right now."
        if emotion == "anxious":
            return "I hear you. Let us slow it down: one simple step first, then a short break."
        if emotion == "happy":
            return "I love that energy. Tell me your top goal right now, and we will use that momentum."
        if emotion == "romantic":
            return "I can feel your romantic vibe. Talk to me."
        if emotion == "confused":
            return "No worries, we can make this clear. Tell me the confusing part, and I will explain it simply."
        return None

    def _local_self_response(self, command_clean, command_lower):
        if not self._is_voice_clip_command(command_lower):
            chat = self._quick_human_chat_response(command_clean)
            if chat:
                return chat
            emotion = self._quick_emotion_support_response(command_clean)
            if emotion:
                return emotion
        return self._sanitize_assistant_response(self.get_fallback_response(command_lower))

    def _looks_like_general_fact_question(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        if not self._looks_like_question(lowered):
            return False
        if re.search(r"\b(my name|who am i|passcode|password|open|close|play|set|create|delete)\b", lowered):
            return False
        return True

    def _should_autoroute_safe_tool(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        intent_tokens = [
            "weather",
            "forecast",
            "temperature",
            "news",
            "headline",
            "time in",
            "world clock",
            "translate",
            "conversion",
            "convert",
            "calculate",
            "math",
            "research",
            "search",
            "look up",
            "find online",
        ]
        return any(token in lowered for token in intent_tokens)

    def _run_safe_tool_autoroute(self, command_text):
        task = str(command_text or "").strip()
        if not task or not self._should_autoroute_safe_tool(task):
            return ""

        safe_tools = {
            "weather",
            "news",
            "web_search",
            "research",
            "calculator",
            "converter",
            "translation",
            "world_clock",
        }
        selected = [name for name in self._auto_select_tools(task) if name in safe_tools]
        if not selected:
            return ""

        outputs = []
        success = 0
        for name in selected[:2]:
            tool_task = self._derive_tool_task(name, task)
            outcome = self._run_tool(name, tool_task)
            if outcome.get("ok"):
                success += 1
                outputs.append(str(outcome.get("result", "")).strip())
        if success == 0:
            return ""

        merged = "\n".join(item for item in outputs if item)
        merged = merged.strip()
        if not merged:
            return ""
        if len(merged) > 1400:
            merged = merged[:1400].rstrip() + "..."
        return merged

    def _try_wikipedia_summary(self, query_text):
        query = str(query_text or "").strip()
        if not query:
            return {"text": "", "url": ""}
        topic = re.sub(
            r"^(who is|what is|when is|where is|why is|how is|tell me about|explain)\s+",
            "",
            query,
            flags=re.IGNORECASE,
        ).strip(" ?.!")
        if not topic:
            topic = query.strip(" ?.!")
        if not topic:
            return {"text": "", "url": ""}

        page_slug = urllib.parse.quote(topic.replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{page_slug}"
        try:
            payload = self._fetch_json(url)
        except Exception:
            return {"text": "", "url": ""}
        if not isinstance(payload, dict):
            return {"text": "", "url": ""}

        extract = str(payload.get("extract", "")).strip()
        if len(extract) < 40:
            return {"text": "", "url": ""}

        source_url = ""
        urls_obj = payload.get("content_urls") if isinstance(payload.get("content_urls"), dict) else {}
        desktop_obj = urls_obj.get("desktop") if isinstance(urls_obj, dict) else {}
        source_url = str(desktop_obj.get("page", "")).strip() if isinstance(desktop_obj, dict) else ""
        if not source_url:
            source_url = f"https://en.wikipedia.org/wiki/{page_slug}"

        return {"text": extract[:900].strip(), "url": source_url}

    def _local_web_knowledge_response(self, query_text):
        query = str(query_text or "").strip()
        if not query or not self._looks_like_general_fact_question(query):
            return ""
        if self._is_abusive_phrase(query):
            return ""
        if len(query.split()) < 3:
            return ""

        wiki_summary = self._try_wikipedia_summary(query)
        if isinstance(wiki_summary, dict) and wiki_summary.get("text"):
            source_url = str(wiki_summary.get("url", "")).strip()
            if source_url:
                return f"Here is what I found:\n{wiki_summary['text']}\nSource: {source_url}"
            return f"Here is what I found:\n{wiki_summary['text']}"

        normalized_query = re.sub(
            r"^(what|who|when|where|why|how|tell me about|explain)\s+",
            "",
            query,
            flags=re.IGNORECASE,
        ).strip(" ?.!")
        search_query = normalized_query or query

        try:
            results = self._duckduckgo_search(search_query)
        except Exception:
            return ""
        if not results:
            return ""

        snippets = []
        seen = set()
        for item in results:
            text = str(item.get("text", "")).strip()
            url = str(item.get("url", "")).strip()
            if not text:
                continue
            simplified = re.sub(r"\s+", " ", text)
            if len(simplified) < 25 and ":" not in simplified:
                continue
            lower_simple = simplified.lower()
            if lower_simple.startswith("i am ") or lower_simple.startswith("i'm "):
                continue
            signature = simplified.lower()
            if signature in seen:
                continue
            seen.add(signature)
            snippets.append((simplified, url))
            if len(snippets) >= 2:
                break
        if not snippets:
            return ""

        if len(snippets) == 1:
            text, url = snippets[0]
            if url:
                return f"Here is what I found:\n- {text}\nSource: {url}"
            return f"Here is what I found:\n- {text}"
        first_text, first_url = snippets[0]
        second_text, second_url = snippets[1]
        lines = ["Here is what I found:", f"- {first_text}", f"- {second_text}"]
        sources = [url for url in [first_url, second_url] if url]
        if sources:
            lines.append("Sources:")
            for src in sources:
                lines.append(f"- {src}")
        return "\n".join(lines)

    def _is_generic_local_reference_prompt(self, text):
        lowered = str(text or "").strip().lower()
        if not lowered:
            return False
        markers = [
            "i could not fetch a reliable local reference",
            "please add a little detail",
        ]
        return all(marker in lowered for marker in markers)

    def _intelligent_local_response(self, command_clean, command_lower):
        tool_response = self._run_safe_tool_autoroute(command_clean)
        if tool_response:
            return self._sanitize_assistant_response(tool_response)

        chat = self._local_self_response(command_clean, command_lower)
        if self._is_abusive_phrase(command_clean):
            return chat

        should_try_web = (
            self._looks_like_general_fact_question(command_clean)
            and self._is_generic_local_reference_prompt(chat)
        )
        if should_try_web:
            web_response = self._local_web_knowledge_response(command_clean)
            if web_response:
                return self._sanitize_assistant_response(web_response)

        return chat

    def _infer_user_emotion(self, text):
        normalized = (text or "").lower()
        emotion_keywords = {
            "angry": [
                "angry", "mad", "furious", "annoyed", "pissed", "irritated",
                "hate this", "frustrated", "fed up", "this is ridiculous",
                "ghussa", "gussa", "غصہ", "غصے", "غصہ ہے",
            ],
            "sad": [
                "sad", "down", "upset", "depressed", "heartbroken", "crying",
                "lonely", "hurt", "feel low", "empty",
                "udaas", "udas", "dukhi", "dil toot", "feeling low",
                "اداس", "غمگین", "دل ٹوٹ", "دل ٹوٹا", "مایوس",
            ],
            "anxious": [
                "anxious", "stressed", "overwhelmed", "panic", "worried",
                "nervous", "burned out", "tension", "drained",
                "tension", "pareshan", "parishan", "پریشان", "ٹینشن",
            ],
            "happy": [
                "happy", "excited", "great", "awesome", "amazing", "grateful",
                "motivated", "relieved",
                "khush", "bohat khush", "بہت خوش", "خوش",
            ],
            "romantic": [
                "i love you", "love you", "love u", "do you love me", "my love",
                "kiss", "hug", "cuddle", "miss you", "soulmate", "be mine",
                "marry me", "baby", "babe", "sweetheart", "romantic",
                "you love", "u love", "you love me", "you are my love",
                "mohabbat", "pyar", "pyaar", "meri jaan", "jaanu",
                "محبت", "پیار", "میری جان",
            ],
            "confused": [
                "confused", "stuck", "don't understand", "cant understand",
                "what do i do", "not sure", "lost",
            ],
        }
        for emotion, keywords in emotion_keywords.items():
            if any(k in normalized for k in keywords):
                if emotion == "romantic":
                    return "neutral"
                return emotion
        return "neutral"

    def _build_emotion_guidance(self, user_text):
        mode_override = self._active_emotion_mode()
        emotion = mode_override if mode_override != "neutral" else self._infer_user_emotion(user_text)
        if emotion == "angry":
            if bool(self.emotion_state.get("locked", False)):
                return (
                    "User emotional state: conflict/anger lock active.\n"
                    "Response style: strict, firm, short. Demand respectful language first. "
                    "If user apologizes, acknowledge and calmly continue."
                )
            return (
                "User emotional state: angry/frustrated.\n"
                "Response style: intense, assertive, direct, and action-focused; mirror strong energy "
                "without being abusive. Short punchy lines. Prioritize immediate fixes."
            )
        if emotion == "sad":
            return (
                "User emotional state: sad.\n"
                "Response style: gentle and supportive; validate feelings and give one manageable next step."
            )
        if emotion == "anxious":
            return (
                "User emotional state: anxious/stressed.\n"
                "Response style: grounding and structured; short reassuring sentences and clear step-by-step help."
            )
        if emotion == "happy":
            return (
                "User emotional state: positive/excited.\n"
                "Response style: warm and upbeat; match energy and channel it into productive action."
            )
        if emotion == "romantic":
            return (
                "User emotional state: romantic/affectionate.\n"
                "Response style: warm, affectionate, and poetic while staying tasteful and respectful. "
                "No crude or explicit content."
            )
        if emotion == "confused":
            return (
                "User emotional state: confused.\n"
                "Response style: clear, simple, patient explanation with concrete examples."
            )
        return (
            "User emotional state: neutral.\n"
            "Response style: natural, friendly, concise, and human-like."
        )

    def _supported_language_map(self):
        return {
            "afrikaans": "af",
            "albanian": "sq",
            "amharic": "am",
            "arabic": "ar",
            "armenian": "hy",
            "azerbaijani": "az",
            "basque": "eu",
            "belarusian": "be",
            "bengali": "bn",
            "bosnian": "bs",
            "bulgarian": "bg",
            "catalan": "ca",
            "cebuano": "ceb",
            "chichewa": "ny",
            "chinese": "zh-cn",
            "mandarin": "zh-cn",
            "chinese simplified": "zh-cn",
            "chinese traditional": "zh-tw",
            "corsican": "co",
            "croatian": "hr",
            "czech": "cs",
            "danish": "da",
            "dutch": "nl",
            "english": "en",
            "esperanto": "eo",
            "estonian": "et",
            "filipino": "tl",
            "tagalog": "tl",
            "finnish": "fi",
            "french": "fr",
            "frisian": "fy",
            "galician": "gl",
            "georgian": "ka",
            "german": "de",
            "greek": "el",
            "gujarati": "gu",
            "haitian creole": "ht",
            "hausa": "ha",
            "hawaiian": "haw",
            "hebrew": "he",
            "hindi": "hi",
            "hmong": "hmn",
            "hungarian": "hu",
            "icelandic": "is",
            "igbo": "ig",
            "indonesian": "id",
            "irish": "ga",
            "italian": "it",
            "japanese": "ja",
            "javanese": "jw",
            "kannada": "kn",
            "kazakh": "kk",
            "khmer": "km",
            "kinyarwanda": "rw",
            "korean": "ko",
            "kurdish": "ku",
            "kyrgyz": "ky",
            "lao": "lo",
            "latin": "la",
            "latvian": "lv",
            "lithuanian": "lt",
            "luxembourgish": "lb",
            "macedonian": "mk",
            "malagasy": "mg",
            "malay": "ms",
            "malayalam": "ml",
            "maltese": "mt",
            "maori": "mi",
            "marathi": "mr",
            "mongolian": "mn",
            "myanmar": "my",
            "burmese": "my",
            "nepali": "ne",
            "norwegian": "no",
            "odia": "or",
            "pashto": "ps",
            "persian": "fa",
            "farsi": "fa",
            "polish": "pl",
            "portuguese": "pt",
            "punjabi": "pa",
            "romanian": "ro",
            "russian": "ru",
            "samoan": "sm",
            "scots gaelic": "gd",
            "serbian": "sr",
            "sesotho": "st",
            "shona": "sn",
            "sindhi": "sd",
            "sinhala": "si",
            "slovak": "sk",
            "slovenian": "sl",
            "somali": "so",
            "spanish": "es",
            "sundanese": "su",
            "swahili": "sw",
            "swedish": "sv",
            "tajik": "tg",
            "tamil": "ta",
            "tatar": "tt",
            "telugu": "te",
            "thai": "th",
            "turkish": "tr",
            "turkmen": "tk",
            "ukrainian": "uk",
            "urdu": "ur",
            "uyghur": "ug",
            "uzbek": "uz",
            "vietnamese": "vi",
            "welsh": "cy",
            "xhosa": "xh",
            "yiddish": "yi",
            "yoruba": "yo",
            "zulu": "zu",
            "auto": "auto",
        }

    def _normalize_speech_language_code(self, code):
        code = (code or "").strip().lower().replace("_", "-")
        if not code:
            return "auto"
        replacements = {
            "zh": "zh-cn",
            "zh-hans": "zh-cn",
            "zh-hant": "zh-tw",
            "en-us": "en",
            "en-gb": "en",
            "en-pk": "en",
            "ur-pk": "ur",
            "ur-in": "ur",
        }
        code = replacements.get(code, code)
        if re.fullmatch(r"[a-z]{2}(?:-[a-z]{2})?", code):
            return code
        return "auto"

    def _normalize_recognition_language_code(self, code):
        value = (code or "").strip().lower().replace("_", "-")
        if not value:
            return "en-us"
        if value in {"auto", "automatic", "default"}:
            return "en-us"
        if re.fullmatch(r"[a-z]{2}", value):
            return f"{value}-us" if value == "en" else f"{value}-{value}"
        if re.fullmatch(r"[a-z]{2}-[a-z]{2}", value):
            return value
        return "en-us"

    def _speech_to_recognition_language(self, speech_code):
        code = self._normalize_speech_language_code(speech_code)
        if code == "auto":
            return "en-us"
        mapping = {
            "ur": "ur-pk",
            "en": "en-us",
            "hi": "hi-in",
            "bn": "bn-bd",
            "pa": "pa-in",
            "ar": "ar-sa",
            "fa": "fa-ir",
            "tr": "tr-tr",
            "ru": "ru-ru",
            "fr": "fr-fr",
            "de": "de-de",
            "es": "es-es",
            "it": "it-it",
            "ja": "ja-jp",
            "ko": "ko-kr",
            "ta": "ta-in",
            "te": "te-in",
            "si": "si-lk",
            "zh-cn": "zh-cn",
            "zh-tw": "zh-tw",
        }
        if code in mapping:
            return mapping[code]
        if re.fullmatch(r"[a-z]{2}-[a-z]{2}", code):
            return code
        if re.fullmatch(r"[a-z]{2}", code):
            return f"{code}-{code}"
        return "en-us"

    def _is_urdu_script_text(self, text):
        return bool(re.search(r"[\u0600-\u06FF]", str(text or "")))

    def _active_chat_language_code(self, user_text=""):
        raw_text = str(user_text or "").strip()
        configured = self._normalize_speech_language_code(
            str(self.api_config.get("speech_language", "en"))
        )
        if configured and configured != "auto":
            return configured.split("-")[0]
        if not bool(self.api_config.get("auto_language_detection", False)):
            return "en"
        if raw_text and (self._is_urdu_script_text(raw_text) or self._looks_like_roman_urdu(raw_text)):
            return "ur"
        if self._is_urdu_script_text(raw_text):
            return "ur"
        return "en"

    def _build_language_guard(self, user_text=""):
        active_code = self._active_chat_language_code(user_text)
        if active_code == "ur":
            return (
                "Language rule: Respond in natural conversational Urdu only, using Urdu script. "
                "Keep tone warm, clear, and concise."
            )
        return (
            "Language rule: Respond in natural conversational English only. "
            "Do not include Urdu words or Urdu script unless the user explicitly asks for Urdu text output."
        )

    def _build_understanding_guard(self, user_text="", routed_text=""):
        lowered = str(user_text or "").strip().lower()
        has_latest_intent = any(
            token in lowered
            for token in ["latest", "today", "current", "recent", "update", "news", "headline"]
        )
        latest_line = ""
        if has_latest_intent:
            latest_line = (
                "If the user asks for latest/current information and you are not certain, "
                "say that clearly and suggest a quick web lookup.\n"
            )
        return (
            "Understanding rule: infer user intent even with typos, short phrases, or mixed wording.\n"
            "Rewrite the user's likely intent internally before answering.\n"
            "Respond directly with the most helpful answer when intent is clear.\n"
            "If intent is unclear, ask one short clarifying question.\n"
            "In voice chat, keep turn-taking natural with short, human-sounding replies.\n"
            "Do not give robotic template replies.\n"
            f"{latest_line}"
            f"User original text: {str(user_text or '').strip()}\n"
            f"Normalized routing text: {str(routed_text or '').strip()}"
        )

    def _translate_text(self, text, source_code="auto", target_code="en"):
        value = str(text or "").strip()
        if not value:
            return ""
        try:
            url = (
                "https://translate.googleapis.com/translate_a/single"
                f"?client=gtx&sl={source_code}&tl={target_code}&dt=t&q={urllib.parse.quote(value)}"
            )
            payload = json.loads(self._fetch_text(url))
            translated_text = "".join(part[0] for part in payload[0] if part and part[0])
            return translated_text.strip()
        except Exception:
            return ""

    def _looks_like_roman_urdu(self, text):
        value = str(text or "").strip()
        if not value:
            return False
        if self._is_urdu_script_text(value):
            return True

        compact = re.sub(r"[^a-z0-9\s]", " ", value.lower())
        compact = re.sub(r"\s+", " ", compact).strip()
        if not compact:
            return False

        strong_patterns = [
            r"\bass?alam(?:u alaikum|o alaikum| alaikum)?\b",
            r"\bwalaikum\b",
            r"\b(mausam|mosam)\b",
            r"\bkitne\s+baje\b",
            r"\b(khol do|band karo|laga do|rok do|chala do)\b",
        ]
        if any(re.search(pattern, compact) for pattern in strong_patterns):
            return True

        roman_markers = [
            "salam",
            "assalam",
            "walaikum",
            "mausam",
            "mosam",
            "waqt",
            "kitne baje",
            "khol do",
            "khol",
            "band karo",
            "chalao",
            "rok do",
            "lagao",
            "laga do",
            "mujhe",
            "mera",
            "meri",
            "karo",
            "kya",
            "kaise",
            "batao",
            "udaas",
            "udas",
            "dukhi",
            "ghussa",
            "gussa",
            "mohabbat",
            "pyar",
            "pyaar",
            "bohat",
            "bahut",
            "hoon",
            "theek",
        ]
        score = 0
        for marker in roman_markers:
            if re.search(rf"\b{re.escape(marker)}\b", compact):
                score += 1
                if score >= 2:
                    return True
        return False

    def _apply_roman_urdu_command_aliases(self, text):
        value = str(text or "").strip().lower()
        if not value:
            return value

        replacements = [
            (r"\bass?alam(?:u alaikum|o alaikum| alaikum)?\b", "hello"),
            (r"\bsalam\b", "hello"),
            (r"\b(mausam|mosam)\b", "weather"),
            (r"\b(waqt|kitne baje|kitna baje)\b", "time"),
            (r"\b(kholo|khol do|khol)\b", "open"),
            (r"\b(band karo|band)\b", "close"),
            (r"\b(laga do|lagao)\b", "set"),
            (r"\b(chalao|chala do)\b", "play"),
            (r"\b(rok do|rok)\b", "stop"),
            (r"\b(note bana do|note banao)\b", "create note"),
            (r"\b(khushkhabri|news)\b", "news"),
            (r"\b(translate karo|tarjuma karo|tarjuma)\b", "translate"),
        ]
        normalized = value
        for pattern, repl in replacements:
            normalized = re.sub(pattern, repl, normalized)
        normalized = re.sub(r"\s{2,}", " ", normalized).strip()
        return normalized or value

    def _normalize_command_for_routing(self, command_text):
        original = str(command_text or "").strip()
        if not original:
            return original

        active_code = self._active_chat_language_code(original)
        has_urdu_script = self._is_urdu_script_text(original)
        has_roman_urdu = self._looks_like_roman_urdu(original)

        if active_code != "ur" and not has_urdu_script and not has_roman_urdu:
            return original

        # Fast path for Urdu-script commands that often mistranslate in free translators.
        if has_urdu_script:
            urdu_text = re.sub(r"\s+", " ", original).strip()
            urdu_lower = urdu_text.lower()

            # Translation intent: "ترجمہ کرو ... اردو/انگریزی میں"
            tr_match = re.search(
                r"ترجمہ\s*(?:کرو|کر دو)?\s+(.+?)\s+(?:کو|to)\s*(اردو|انگریزی|انگلش|english|urdu)",
                urdu_text,
                re.IGNORECASE,
            )
            if tr_match:
                tr_text = tr_match.group(1).strip(" \"'؟?!،.")
                lang_raw = tr_match.group(2).strip().lower()
                lang_map = {
                    "اردو": "urdu",
                    "urdu": "urdu",
                    "انگریزی": "english",
                    "انگلش": "english",
                    "english": "english",
                }
                target = lang_map.get(lang_raw, "english")
                if tr_text:
                    return f"translate {tr_text} to {target}"

            # Generic weather queries in Urdu.
            if re.search(r"\bموسم\b", urdu_text) and re.search(r"(بتاؤ|بتاو|بتائیں|کیا\s*ہے|کیسا)", urdu_text):
                city_match = re.search(
                    r"([\u0600-\u06FFA-Za-z][\u0600-\u06FFA-Za-z\s\-']+?)\s+(?:کا|کے|کی)\s+موسم",
                    urdu_text,
                )
                if city_match:
                    city_raw = city_match.group(1).strip()
                    city_en = self._translate_text(city_raw, source_code="auto", target_code="en").strip() or city_raw
                    city_en = re.sub(r"[^a-zA-Z\s\-']", " ", city_en)
                    city_en = re.sub(r"\s{2,}", " ", city_en).strip()
                    if city_en:
                        return f"weather in {city_en}"
                return "weather"

            # Time query in Urdu.
            if re.search(r"(وقت|ٹائم)", urdu_text) and re.search(r"(کیا\s*ہے|بتاؤ|بتاو|ابھی)", urdu_text):
                return "what time is it"

            # Notes in Urdu.
            if re.search(r"\bنوٹ\b", urdu_text) and re.search(r"(بنا|بناؤ|لکھ|لکھو)", urdu_text):
                return "create note"

            # News in Urdu.
            if re.search(r"(خبر|خبریں)", urdu_text) and re.search(r"(سناؤ|سناو|بتاؤ|بتاو|دکھاؤ|دکھاو)", urdu_text):
                return "news"

            # Wi-Fi controls in Urdu.
            if re.search(r"(وائی\s*فائی|وائ\s*فائی|wifi)", urdu_lower):
                if re.search(r"(آن|on)", urdu_lower):
                    return "turn wifi on"
                if re.search(r"(آف|off|بند)", urdu_lower):
                    return "turn wifi off"

            # Volume controls in Urdu.
            if re.search(r"(والیوم|آواز|ساؤنڈ|sound|volume)", urdu_lower):
                if re.search(r"(کم|down|low)", urdu_lower):
                    return "volume down"
                if re.search(r"(زیادہ|بڑھا|up|high)", urdu_lower):
                    return "volume up"

        normalized = self._apply_roman_urdu_command_aliases(original)
        normalized_lower = normalized.lower()
        english_feature_hints = [
            "open",
            "close",
            "weather",
            "timer",
            "alarm",
            "note",
            "translate",
            "search",
            "play",
            "pause",
            "set",
            "create",
            "delete",
            "show",
            "list",
            "time",
            "date",
            "news",
            "email",
            "volume",
            "brightness",
            "wifi",
            "bluetooth",
        ]
        looks_ascii = bool(re.fullmatch(r"[a-z0-9\s:,.!?'\-]+", normalized_lower))
        looks_commandlike = any(f" {hint} " in f" {normalized_lower} " for hint in english_feature_hints)

        candidate = normalized
        if not (looks_ascii and looks_commandlike):
            translated = self._translate_text(normalized, source_code="auto", target_code="en")
            if translated and translated.strip():
                candidate = translated.strip()

        lower_candidate = candidate.lower().strip()
        weather_patterns = [
            r"^(?:tell me|tell)\s+(?:the\s+)?weather\s+(?:in|of|for)\s+([a-z][a-z\s\-']+)$",
            r"^(?:what(?:'s| is)\s+(?:the\s+)?)?weather\s+(?:in|of|for)\s+([a-z][a-z\s\-']+)$",
            r"^weather\s+(?:in|of|for)\s+([a-z][a-z\s\-']+)$",
            r"^([a-z][a-z\s\-']+)\s+weather$",
            r"^weather\s+([a-z][a-z\s\-']+)$",
        ]
        weather_city = ""
        for pattern in weather_patterns:
            match = re.match(pattern, lower_candidate)
            if not match:
                continue
            weather_city = match.group(1).strip()
            break
        if weather_city:
            weather_city = re.split(
                r"\b(today|tomorrow|now|right now|please|with|for|the|report|update|condition)\b",
                weather_city,
                flags=re.IGNORECASE,
            )[0].strip(" ,.")
            if weather_city and weather_city not in {"tell me", "tell", "weather"}:
                candidate = f"weather in {weather_city}"
            else:
                candidate = "weather"
        elif re.fullmatch(r"(?:tell me\s+)?(?:the\s+)?weather(?:\s+now)?", lower_candidate):
            candidate = "weather"

        # Canonical time command shape to avoid web-fact fallback.
        if re.fullmatch(r"(?:what(?:'s| is)\s+)?(?:the\s+)?time(?:\s+now)?", lower_candidate):
            candidate = "what time is it"

        return candidate

    def _romanize_urdu_text(self, text):
        value = str(text or "")
        if not value:
            return ""
        value = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", value)
        char_map = {
            "ا": "a",
            "آ": "aa",
            "أ": "a",
            "إ": "i",
            "ٱ": "a",
            "ب": "b",
            "پ": "p",
            "ت": "t",
            "ٹ": "t",
            "ث": "s",
            "ج": "j",
            "چ": "ch",
            "ح": "h",
            "خ": "kh",
            "د": "d",
            "ڈ": "d",
            "ذ": "z",
            "ر": "r",
            "ڑ": "r",
            "ز": "z",
            "ژ": "zh",
            "س": "s",
            "ش": "sh",
            "ص": "s",
            "ض": "z",
            "ط": "t",
            "ظ": "z",
            "ع": "a",
            "غ": "gh",
            "ف": "f",
            "ق": "q",
            "ک": "k",
            "گ": "g",
            "ل": "l",
            "م": "m",
            "ن": "n",
            "ں": "n",
            "و": "w",
            "ہ": "h",
            "ھ": "h",
            "ء": "",
            "ئ": "y",
            "ؤ": "o",
            "ی": "y",
            "ے": "e",
            "ۃ": "h",
            "ة": "h",
            "،": ",",
            "۔": ".",
            "؟": "?",
            "٪": "%",
            "۰": "0",
            "۱": "1",
            "۲": "2",
            "۳": "3",
            "۴": "4",
            "۵": "5",
            "۶": "6",
            "۷": "7",
            "۸": "8",
            "۹": "9",
        }
        out = []
        for ch in value:
            out.append(char_map.get(ch, ch))
        roman = "".join(out)
        roman = re.sub(r"\s{2,}", " ", roman).strip()
        return roman

    def _adapt_assistant_text_for_active_language(self, assistant_text, user_text):
        text = self._sanitize_assistant_response(assistant_text)
        if not text:
            return text
        if self._active_chat_language_code(user_text) != "ur":
            return text
        lowered = text.lower().strip()
        if lowered in {"my name is aiba.", "my name is aiba!", "my name is aiba"}:
            return self._name_response_urdu()
        # Safety net: if any upstream text loses the name token, restore it.
        if re.fullmatch(r"میرا\s+نام\s+ہے[۔.!?]?", text.strip()):
            return self._name_response_urdu()
        if self._is_urdu_script_text(text):
            return text
        translated = self._translate_text(text, source_code="auto", target_code="ur")
        if translated:
            translated = re.sub(r"\bعائبہ\b", "آئیبا", translated)
            translated = re.sub(r"\bعایبہ\b", "آئیبا", translated)
            translated = re.sub(r"\bعائبا\b", "آئیبا", translated)
            if re.fullmatch(r"میرا\s+نام\s+ہے[۔.!?]?", translated.strip()):
                return self._name_response_urdu()
            return translated
        return text

    def _is_disallowed_male_voice_name(self, voice_name):
        name = str(voice_name or "").strip().lower()
        if not name:
            return False
        # Block known male identifiers so Aiba always speaks in a female voice.
        tokenized = re.sub(r"[^a-z0-9]+", " ", name).strip().split()
        token_set = set(tokenized)
        if {"male", "man", "boy"} & token_set:
            return True
        male_name_markers = [
            "asad",
            "ryan",
            "david",
            "guy",
            "aman",
            "rishi",
            "daniel",
            "thomas",
            "alex",
            "james",
            "john",
            "michael",
            "christopher",
            "eric",
            "adam",
            "liam",
            "andrew",
            "matthew",
        ]
        for marker in male_name_markers:
            if marker in token_set or f"{marker}neural" in name:
                return True
        return False

    def _enforce_locked_voice_profile(self, preferred_speech_code=""):
        # Keep one stable female profile, but match Urdu mode with Urdu-native voice.
        configured = self._normalize_speech_language_code(
            str(preferred_speech_code or self.api_config.get("speech_language", "en"))
        )
        root = configured.split("-")[0] if configured else "en"
        if root not in {"en", "ur"}:
            root = "en"
        if root == "ur":
            self.api_config["tts_voice"] = "ur-PK-UzmaNeural"
            # Keep local fallback voice stable and clear when Urdu-native macOS voices
            # are not installed on this machine.
            self.api_config["macos_fallback_voice"] = "Lekha"
        else:
            self.api_config["tts_voice"] = "en-IN-NeerjaNeural"
            self.api_config["macos_fallback_voice"] = "Lekha"
        try:
            pitch_value = float(self.api_config.get("speech_pitch", 1.01) or 1.01)
        except Exception:
            pitch_value = 1.01
        try:
            rate_value = float(self.api_config.get("speech_rate", 1.0) or 1.0)
        except Exception:
            rate_value = 1.0
        self.api_config["speech_pitch"] = max(0.98, min(1.04, pitch_value))
        self.api_config["speech_rate"] = max(0.7, min(1.3, rate_value))
        return root

    def _resolve_pakistani_tts_voices(self, preferred_voice="", language_code=""):
        # Prefer natural South Asian female voices (Neerja first), keep Urdu-aware fallbacks.
        lang_root = self._normalize_speech_language_code(language_code).split("-")[0]
        preferred = str(preferred_voice or "").strip()
        south_asian_female_defaults = [
            "en-IN-NeerjaNeural",
            "en-IN-NeerjaExpressiveNeural",
            "ur-IN-GulNeural",
            "hi-IN-SwaraNeural",
            "si-LK-ThiliniNeural",
        ]
        urdu_female_defaults = [
            "ur-PK-UzmaNeural",
            "ur-IN-GulNeural",
            "ur-PK-UzmaNeural",
        ]

        candidates = []
        if lang_root == "ur":
            preferred_key = preferred.lower()
            if (
                preferred
                and not self._is_disallowed_male_voice_name(preferred)
                and preferred_key.startswith("ur-")
            ):
                candidates.append(preferred)
            candidates.extend(
                urdu_female_defaults
            )
        else:
            if preferred and not self._is_disallowed_male_voice_name(preferred):
                candidates.append(preferred)
            candidates.extend(south_asian_female_defaults)

        deduped = []
        seen = set()
        for voice in candidates:
            clean_voice = str(voice or "").strip()
            if not clean_voice:
                continue
            key = clean_voice.lower()
            if key in seen:
                continue
            seen.add(key)
            if self._is_disallowed_male_voice_name(clean_voice):
                continue
            deduped.append(clean_voice)
        if deduped:
            return deduped
        if lang_root == "ur":
            return ["ur-PK-UzmaNeural", "ur-IN-GulNeural"]
        return ["en-IN-NeerjaNeural"]

    def _run_async(self, coroutine, timeout_seconds=None):
        async def _runner():
            if timeout_seconds and float(timeout_seconds) > 0:
                return await asyncio.wait_for(coroutine, timeout=float(timeout_seconds))
            return await coroutine

        try:
            return asyncio.run(_runner())
        except RuntimeError:
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(_runner())
            finally:
                loop.close()

    def _run_call_with_timeout(self, fn, timeout_seconds=8.0):
        wait_seconds = max(1.0, min(25.0, float(timeout_seconds or 8.0)))
        result_holder = {}
        error_holder = {}
        done = threading.Event()

        def _worker():
            try:
                result_holder["value"] = fn()
            except Exception as exc:
                error_holder["error"] = exc
            finally:
                done.set()

        try:
            threading.Thread(target=_worker, daemon=True).start()
        except Exception as exc:
            return {"ok": False, "timed_out": False, "error": exc}
        if not done.wait(wait_seconds):
            return {"ok": False, "timed_out": True, "error": TimeoutError(f"timed out after {wait_seconds:.1f}s")}
        if "error" in error_holder:
            return {"ok": False, "timed_out": False, "error": error_holder["error"]}
        return {"ok": True, "timed_out": False, "value": result_holder.get("value")}

    def synthesize_pakistani_tts(
        self,
        text,
        preferred_voice="",
        language="",
        rate=None,
        volume=None,
        pitch=None,
    ):
        if not bool(self.api_config.get("tts_enabled", True)):
            return {"ok": False, "error": "Server TTS is disabled in settings."}

        clean_text = re.sub(r"\s+", " ", str(text or "")).strip()
        if not clean_text:
            return {"ok": False, "error": "Missing text for speech synthesis."}

        # Keep payloads small to reduce service failures and keep response time fast.
        if len(clean_text) > 2600:
            clean_text = clean_text[:2600]

        try:
            import edge_tts
        except Exception:
            return {
                "ok": False,
                "error": "Pakistani neural voice is unavailable because edge-tts is not installed.",
            }

        rate_value = str(rate if isinstance(rate, str) else "+0%").strip() or "+0%"
        volume_value = str(volume if isinstance(volume, str) else "+0%").strip() or "+0%"
        pitch_value = str(pitch if isinstance(pitch, str) else "+0Hz").strip() or "+0Hz"
        lang_root = self._normalize_speech_language_code(language).split("-")[0]

        voices = self._resolve_pakistani_tts_voices(
            preferred_voice=preferred_voice,
            language_code=language,
        )
        errors = []

        async def _stream_audio(selected_voice, connect_timeout_seconds, receive_timeout_seconds):
            connect_timeout_int = max(2, min(10, int(connect_timeout_seconds)))
            receive_timeout_int = max(
                connect_timeout_int + 1,
                min(25, int(receive_timeout_seconds)),
            )
            try:
                communicator = edge_tts.Communicate(
                    text=clean_text,
                    voice=selected_voice,
                    rate=rate_value,
                    volume=volume_value,
                    pitch=pitch_value,
                    connect_timeout=connect_timeout_int,
                    receive_timeout=receive_timeout_int,
                )
            except TypeError:
                # Older edge-tts builds ignore timeout controls and can hang.
                # Fail fast so caller can immediately use local speech fallback.
                raise RuntimeError(
                    "Installed edge-tts does not support timeout arguments; using local speech fallback."
                )
            audio_bytes = bytearray()
            async for chunk in communicator.stream():
                if chunk.get("type") == "audio":
                    data = chunk.get("data", b"")
                    if data:
                        audio_bytes.extend(data)
            return bytes(audio_bytes)

        # Keep TTS responsive but allow enough time so real neural voices don't
        # fail into broken fallback playback on slower network hops.
        per_voice_timeout = max(6.0, min(24.0, 4.8 + (len(clean_text) / 34.0)))
        overall_timeout = max(10.0, min(20.0, 7.5 + (len(clean_text) / 120.0)))
        if lang_root == "ur":
            per_voice_timeout = min(26.0, per_voice_timeout + 2.0)
            overall_timeout = min(24.0, overall_timeout + 2.0)
        started_at = time.monotonic()

        for voice in voices:
            elapsed = max(0.0, time.monotonic() - started_at)
            remaining = overall_timeout - elapsed
            if remaining <= 0:
                errors.append(f"overall timeout after {overall_timeout:.1f}s")
                break
            voice_timeout = max(1.8, min(per_voice_timeout, remaining))
            try:
                connect_timeout = max(2.0, min(voice_timeout - 0.8, 6.0))
                receive_timeout = max(connect_timeout + 1.0, min(voice_timeout, 9.0))
                payload = self._run_async(
                    _stream_audio(
                        voice,
                        connect_timeout_seconds=connect_timeout,
                        receive_timeout_seconds=receive_timeout,
                    ),
                    timeout_seconds=voice_timeout,
                )
                if payload:
                    return {"ok": True, "voice": voice, "audio_bytes": payload}
                errors.append(f"{voice}: no audio received")
            except asyncio.TimeoutError:
                errors.append(f"{voice}: timed out after {voice_timeout:.1f}s")
            except Exception as e:
                errors.append(f"{voice}: {e}")

        return {
            "ok": False,
            "error": "Pakistani TTS generation failed.",
            "detail": "; ".join(errors[:3]),
        }

    def _build_edge_prosody_from_config(self):
        speech_rate = max(0.7, min(1.4, float(self.api_config.get("speech_rate", 1.0) or 1.0)))
        speech_pitch = max(0.7, min(1.4, float(self.api_config.get("speech_pitch", 1.0) or 1.0)))
        speech_volume = max(0.0, min(1.0, float(self.api_config.get("speech_volume", 1.0) or 1.0)))
        rate_percent = int(round((speech_rate - 1.0) * 100))
        pitch_hz = int(round((speech_pitch - 1.0) * 45))
        volume_percent = int(round((speech_volume - 1.0) * 100))
        rate = f"{'+' if rate_percent >= 0 else ''}{rate_percent}%"
        pitch = f"{'+' if pitch_hz >= 0 else ''}{pitch_hz}Hz"
        volume = f"{'+' if volume_percent >= 0 else ''}{volume_percent}%"
        return rate, pitch, volume

    def _cleanup_temp_audio_file_later(self, path, delay_seconds=120):
        clean_path = str(path or "").strip()
        if not clean_path:
            return
        wait_seconds = max(20, min(360, int(delay_seconds or 120)))

        def _cleanup():
            try:
                time.sleep(wait_seconds)
                if os.path.exists(clean_path):
                    os.remove(clean_path)
            except Exception:
                pass

        try:
            threading.Thread(target=_cleanup, daemon=True).start()
        except Exception:
            pass

    def _play_audio_bytes_locally(self, audio_bytes, suffix=".mp3", wait_until_done=True):
        data = audio_bytes if isinstance(audio_bytes, (bytes, bytearray)) else b""
        if not data:
            return {"ok": False, "error": "Missing audio payload for local playback.", "attempted": False}
        temp_path = None
        delete_now = True
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
                temp_file.write(data)
                temp_path = temp_file.name

            if sys.platform == "darwin" and shutil.which("afplay"):
                if not bool(wait_until_done):
                    try:
                        process = subprocess.Popen(
                            ["afplay", temp_path],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE,
                            text=True,
                            start_new_session=True,
                        )
                        exited_quickly = False
                        exit_code = None
                        early_error = ""
                        try:
                            exit_code = process.wait(timeout=0.35)
                            exited_quickly = True
                            if process.stderr:
                                early_error = str(process.stderr.read() or "").strip()
                        except subprocess.TimeoutExpired:
                            exited_quickly = False
                        except Exception:
                            exited_quickly = False
                        if exited_quickly and int(exit_code or 1) != 0:
                            return {
                                "ok": False,
                                "error": "Local neural playback failed.",
                                "detail": early_error[:240],
                                "engine": "afplay",
                                "attempted": True,
                            }
                        delete_now = False
                        self._cleanup_temp_audio_file_later(temp_path, delay_seconds=180)
                        return {
                            "ok": True,
                            "engine": "afplay",
                            "attempted": True,
                            "async_playback": True,
                        }
                    except Exception as e:
                        return {
                            "ok": False,
                            "error": "Local neural playback failed.",
                            "detail": str(e)[:240],
                            "engine": "afplay",
                            "attempted": True,
                        }
                completed = subprocess.run(
                    ["afplay", temp_path],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=75,
                )
                if completed.returncode == 0:
                    return {"ok": True, "engine": "afplay", "attempted": True, "async_playback": False}
                return {
                    "ok": False,
                    "error": "Local neural playback failed.",
                    "detail": (completed.stderr or "").strip()[:240],
                    "engine": "afplay",
                    "attempted": True,
                }

            if shutil.which("ffplay"):
                if not bool(wait_until_done):
                    try:
                        process = subprocess.Popen(
                            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", temp_path],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE,
                            text=True,
                            start_new_session=True,
                        )
                        exited_quickly = False
                        exit_code = None
                        early_error = ""
                        try:
                            exit_code = process.wait(timeout=0.45)
                            exited_quickly = True
                            if process.stderr:
                                early_error = str(process.stderr.read() or "").strip()
                        except subprocess.TimeoutExpired:
                            exited_quickly = False
                        except Exception:
                            exited_quickly = False
                        if exited_quickly and int(exit_code or 1) != 0:
                            return {
                                "ok": False,
                                "error": "Local neural playback failed.",
                                "detail": early_error[:240],
                                "engine": "ffplay",
                                "attempted": True,
                            }
                        delete_now = False
                        self._cleanup_temp_audio_file_later(temp_path, delay_seconds=180)
                        return {
                            "ok": True,
                            "engine": "ffplay",
                            "attempted": True,
                            "async_playback": True,
                        }
                    except Exception as e:
                        return {
                            "ok": False,
                            "error": "Local neural playback failed.",
                            "detail": str(e)[:240],
                            "engine": "ffplay",
                            "attempted": True,
                        }
                completed = subprocess.run(
                    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", temp_path],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=75,
                )
                if completed.returncode == 0:
                    return {"ok": True, "engine": "ffplay", "attempted": True, "async_playback": False}
                return {
                    "ok": False,
                    "error": "Local neural playback failed.",
                    "detail": (completed.stderr or "").strip()[:240],
                    "engine": "ffplay",
                    "attempted": True,
                }
        except Exception as e:
            return {
                "ok": False,
                "error": "Local neural playback failed.",
                "detail": str(e)[:240],
                "attempted": True,
            }
        finally:
            if temp_path and delete_now:
                try:
                    os.remove(temp_path)
                except Exception:
                    pass

        return {
            "ok": False,
            "error": "No local audio player is available for neural playback.",
            "attempted": False,
        }

    def _get_installed_macos_voices(self, max_age_seconds=900):
        if sys.platform != "darwin":
            return []
        ttl_seconds = max(60, min(3600, int(max_age_seconds or 900)))
        now_ts = time.time()
        cached = list(getattr(self, "_cached_macos_voices", []) or [])
        cached_at = float(getattr(self, "_cached_macos_voices_at", 0.0) or 0.0)
        if cached and (now_ts - cached_at) <= ttl_seconds:
            return cached

        installed_voices = []
        try:
            probe = subprocess.run(
                ["say", "-v", "?"],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=12,
            )
            if probe.returncode == 0:
                for raw_line in (probe.stdout or "").splitlines():
                    line = str(raw_line or "").strip()
                    if not line:
                        continue
                    voice_match = re.match(
                        r"^\s*(.+?)\s+[a-z]{2}_[A-Z]{2}\s+#",
                        line,
                    )
                    name_field = ""
                    if voice_match:
                        name_field = str(voice_match.group(1) or "").strip()
                    if not name_field:
                        name_field = re.split(r"\s{2,}", line, maxsplit=1)[0].strip()
                    base_name = re.sub(r"\s+\(.*\)\s*$", "", name_field).strip()
                    if not base_name and name_field:
                        base_name = name_field
                    if base_name and base_name not in installed_voices:
                        installed_voices.append(base_name)
        except Exception:
            installed_voices = []

        if installed_voices:
            self._cached_macos_voices = list(installed_voices)
            self._cached_macos_voices_at = now_ts
            return installed_voices
        if cached:
            return cached
        return []

    def _prepare_text_for_speech(self, text, language=""):
        value = str(text or "")
        if not value:
            return ""

        value = self._strip_emojis(value)
        value = re.sub(r"```[\s\S]*?```", " ", value)
        value = re.sub(r"`([^`]+)`", r"\1", value)
        # Improve TTS clarity by removing markup/links and normalizing pauses.
        value = re.sub(r"\[(.*?)\]\((https?://[^)]+)\)", r"\1", value)
        value = re.sub(r"https?://\S+", " ", value)
        value = re.sub(r"\bwww\.[^\s]+", " ", value)
        value = re.sub(r"<[^>]+>", " ", value)
        value = re.sub(r"[`*_#~]+", " ", value)
        value = re.sub(r"\s*\|\s*", ", ", value)
        value = value.replace("&", " and ")
        value = re.sub(r"\s*([.!?])\s*", r"\1 ", value)
        value = re.sub(r"\s*([,;:])\s*", r"\1 ", value)
        value = re.sub(r"\s+", " ", value).strip()
        value = self._collapse_repeated_response_sentences(value)
        return value

    def speak_preferred_text_locally(self, text, language=""):
        clean_text = self._prepare_text_for_speech(text, language=language)
        if not clean_text:
            return {"ok": False, "error": "Missing text for local speech playback."}
        if len(clean_text) > 1800:
            clean_text = clean_text[:1800]

        lang_root = self._normalize_speech_language_code(language or "").split("-")[0]
        if lang_root == "ur":
            # Urdu quality first: prefer neural Urdu voice for natural sound.
            preferred_voice = "ur-PK-UzmaNeural"
            rate, pitch, volume = self._build_edge_prosody_from_config()
            neural_playback_warning = ""
            tts_result = {"ok": False, "error": "Pakistani TTS generation failed."}
            tts_call = self._run_call_with_timeout(
                lambda: self.synthesize_pakistani_tts(
                    text=clean_text,
                    preferred_voice=preferred_voice,
                    language=language,
                    rate=rate,
                    volume=volume,
                    pitch=pitch,
                ),
                timeout_seconds=6.5,
            )
            if tts_call.get("ok"):
                tts_result = tts_call.get("value", {}) or {}
            elif tts_call.get("timed_out"):
                tts_result = {"ok": False, "error": "Pakistani TTS request timed out."}
            else:
                tts_result = {"ok": False, "error": str(tts_call.get("error") or "Pakistani TTS generation failed.")}
            if tts_result.get("ok") and tts_result.get("audio_bytes"):
                played = self._play_audio_bytes_locally(
                    tts_result.get("audio_bytes", b""),
                    suffix=".mp3",
                    wait_until_done=True,
                )
                if played.get("ok"):
                    return {
                        "ok": True,
                        "engine": f"neural-{played.get('engine', 'player')}",
                        "voice": tts_result.get("voice", ""),
                        "language": self._normalize_speech_language_code(language or ""),
                        "async_playback": bool(played.get("async_playback", False)),
                    }
                if played.get("attempted"):
                    neural_playback_warning = str(played.get("error", "")).strip()

            # Never go silent in Urdu mode: stable local playback is final fallback.
            local_fallback = self.speak_text_locally(clean_text, language=language, wait_until_done=True)
            if local_fallback.get("ok"):
                local_fallback["engine"] = f"preferred-{local_fallback.get('engine', 'local')}"
                if tts_result.get("error"):
                    local_fallback["neural_fallback_reason"] = str(tts_result.get("error", "")).strip()
                if tts_result.get("detail"):
                    local_fallback["neural_detail"] = str(tts_result.get("detail", "")).strip()
                if neural_playback_warning:
                    local_fallback["neural_playback_warning"] = neural_playback_warning
                return local_fallback

            result = dict(local_fallback)
            if tts_result.get("error"):
                result["neural_error"] = str(tts_result.get("error", "")).strip()
                if tts_result.get("detail"):
                    result["neural_detail"] = str(tts_result.get("detail", "")).strip()
            if neural_playback_warning:
                result["neural_playback_warning"] = neural_playback_warning
            return result

        # English/non-Urdu: real neural voice first for natural sound and stable cadence.
        preferred_voice = "en-IN-NeerjaNeural"
        rate, pitch, volume = self._build_edge_prosody_from_config()
        neural_playback_warning = ""
        tts_result = {"ok": False, "error": "Pakistani TTS generation failed."}
        tts_call = self._run_call_with_timeout(
            lambda: self.synthesize_pakistani_tts(
                text=clean_text,
                preferred_voice=preferred_voice,
                language=language,
                rate=rate,
                volume=volume,
                pitch=pitch,
            ),
            timeout_seconds=6.5,
        )
        if tts_call.get("ok"):
            tts_result = tts_call.get("value", {}) or {}
        elif tts_call.get("timed_out"):
            tts_result = {"ok": False, "error": "Pakistani TTS request timed out."}
        else:
            tts_result = {"ok": False, "error": str(tts_call.get("error") or "Pakistani TTS generation failed.")}
        if tts_result.get("ok") and tts_result.get("audio_bytes"):
            played = self._play_audio_bytes_locally(
                tts_result.get("audio_bytes", b""),
                suffix=".mp3",
                wait_until_done=True,
            )
            if played.get("ok"):
                return {
                    "ok": True,
                    "engine": f"neural-{played.get('engine', 'player')}",
                    "voice": tts_result.get("voice", ""),
                    "language": self._normalize_speech_language_code(language or ""),
                    "async_playback": bool(played.get("async_playback", False)),
                }
            if played.get("attempted"):
                # If neural audio playback fails locally, continue with local fallback
                # instead of returning a false success and staying silent.
                neural_playback_warning = str(played.get("error", "")).strip()

        local_fallback = self.speak_text_locally(clean_text, language=language, wait_until_done=True)
        if local_fallback.get("ok"):
            local_fallback["engine"] = f"preferred-{local_fallback.get('engine', 'local')}"
            if tts_result.get("error"):
                local_fallback["neural_fallback_reason"] = str(tts_result.get("error", "")).strip()
            if neural_playback_warning:
                local_fallback["neural_playback_warning"] = neural_playback_warning
            return local_fallback

        result = dict(local_fallback)
        if tts_result.get("error"):
            result["neural_error"] = str(tts_result.get("error", "")).strip()
            if tts_result.get("detail"):
                result["neural_detail"] = str(tts_result.get("detail", "")).strip()
        if neural_playback_warning:
            result["neural_playback_warning"] = neural_playback_warning
        return result

    def speak_text_locally(self, text, language="", wait_until_done=True):
        clean_text = self._prepare_text_for_speech(text, language=language)
        # Light text shaping for smoother, more natural local speech.
        clean_text = clean_text.replace("…", ". ")
        clean_text = re.sub(r"[•●▪■▶►]", ". ", clean_text)
        clean_text = re.sub(r"\s*([.!?])\s*", r"\1 ", clean_text)
        clean_text = re.sub(r"\s*([,;:])\s*", r"\1 ", clean_text)
        clean_text = re.sub(r"\s+", " ", clean_text).strip()
        if not clean_text:
            return {"ok": False, "error": "Missing text for local speech playback."}

        if len(clean_text) > 1800:
            clean_text = clean_text[:1800]

        speech_rate = float(self.api_config.get("speech_rate", 1.0) or 1.0)
        lang_code = self._normalize_speech_language_code(language or "")
        lang_root = lang_code.split("-")[0]
        # macOS `say` uses words-per-minute.
        # Keep English slightly slower for a cleaner, more human cadence.
        if lang_root == "en":
            say_rate = int(max(142, min(188, 166 * speech_rate)))
            if len(clean_text) > 220:
                say_rate = max(138, say_rate - 10)
        else:
            # Urdu script is often romanized for non-Urdu macOS voices; slower pace
            # improves clarity and prevents garbled delivery.
            say_rate = int(max(116, min(188, 145 * speech_rate)))
        speech_timeout_seconds = max(8, min(140, 4 + int(len(clean_text) / 11)))

        try:
            if sys.platform == "darwin":
                attempted = []
                installed_voices = self._get_installed_macos_voices(max_age_seconds=900)

                configured_voice = str(self.api_config.get("macos_fallback_voice", "Lekha")).strip() or "Lekha"
                urdu_cute_voice = "Gul"
                english_cute_priority = [
                    "Lekha",
                    "Geeta",
                    "Soumya",
                    "Piya",
                    "Amira",
                    "Samantha",
                    "Flo",
                    "Moira",
                    "Karen",
                    "Kathy",
                ]
                if lang_code.split("-")[0] == "ur":
                    # Urdu mode should not silently fall back to English-style voices.
                    configured_urdu_voice = ""
                    if configured_voice.lower() in {"gul", "uzma", "sana"}:
                        configured_urdu_voice = configured_voice
                    preferred_female_voices = [
                        urdu_cute_voice,
                        configured_urdu_voice,
                        "Uzma",
                        "Sana",
                        # Reliability fallback: if Urdu voices are unavailable locally,
                        # still speak with a natural female voice instead of staying silent.
                        *english_cute_priority,
                    ]
                else:
                    # English local fallback: prefer South Asian feminine voices first.
                    preferred_female_voices = [
                        *english_cute_priority,
                        configured_voice,
                        "Piya",
                        "Amira",
                        "Samantha",
                        "Shelley",
                        "Sandy",
                        "Vani",
                    ]
                available_by_lower = {voice.lower(): voice for voice in installed_voices}
                candidate_voices = []
                seen = set()
                for voice_name in preferred_female_voices:
                    clean_name = str(voice_name or "").strip()
                    if not clean_name:
                        continue
                    key = clean_name.lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    if self._is_disallowed_male_voice_name(clean_name):
                        continue
                    if available_by_lower:
                        resolved = available_by_lower.get(key)
                        if not resolved:
                            # Skip names that are not currently installed.
                            continue
                        candidate_voices.append(resolved)
                    else:
                        candidate_voices.append(clean_name)

                # If Urdu-specific voices are unavailable, fall back to installed
                # female-friendly voices so speech still works instead of staying silent.
                if not candidate_voices and installed_voices and lang_root == "ur":
                    fallback_priority = [
                        "Lekha",
                        "Geeta",
                        "Soumya",
                        "Piya",
                        "Amira",
                        "Samantha",
                        "Flo",
                        "Moira",
                        "Karen",
                        "Kathy",
                    ]
                    for name in fallback_priority:
                        key = str(name).strip().lower()
                        resolved = available_by_lower.get(key)
                        if not resolved:
                            continue
                        if self._is_disallowed_male_voice_name(resolved):
                            continue
                        if resolved not in candidate_voices:
                            candidate_voices.append(resolved)

                if not candidate_voices:
                    # Last-resort fallback: rely on system default voice.
                    candidate_voices = [""]

                for voice_name in candidate_voices:
                    speech_text = clean_text
                    # If no Urdu-specific local voice is available, convert Urdu script
                    # to a pronunciation-friendly script for clearer local playback.
                    if lang_root == "ur" and self._is_urdu_script_text(speech_text):
                        lowered_voice = str(voice_name or "").strip().lower()
                        if not any(marker in lowered_voice for marker in ["gul", "uzma", "sana", "urdu"]):
                            hindi_script = self._translate_text(
                                speech_text,
                                source_code="auto",
                                target_code="hi",
                            ).strip()
                            if hindi_script and re.search(r"[\u0900-\u097F]", hindi_script):
                                speech_text = hindi_script
                            else:
                                romanized = self._romanize_urdu_text(speech_text)
                                if romanized:
                                    speech_text = romanized
                    if voice_name:
                        cmd = ["say", "-v", voice_name, "-r", str(say_rate), speech_text]
                    else:
                        cmd = ["say", "-r", str(say_rate), speech_text]
                    if not bool(wait_until_done):
                        try:
                            process = subprocess.Popen(
                                cmd,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE,
                                text=True,
                                start_new_session=True,
                            )
                            # Validate non-blocking launch: if process exits immediately
                            # with error, try next voice instead of returning false success.
                            exited_quickly = False
                            exit_code = None
                            early_error = ""
                            try:
                                exit_code = process.wait(timeout=0.35)
                                exited_quickly = True
                                if process.stderr:
                                    early_error = str(process.stderr.read() or "").strip()
                            except subprocess.TimeoutExpired:
                                exited_quickly = False
                            except Exception:
                                exited_quickly = False
                            if exited_quickly:
                                attempted.append((cmd, int(exit_code or 1), early_error))
                                if int(exit_code or 1) != 0:
                                    continue
                            if voice_name:
                                self.api_config["macos_fallback_voice"] = voice_name
                            return {
                                "ok": True,
                                "engine": "macos-say",
                                "voice": voice_name or "default",
                                "language": lang_code,
                                "async_playback": not bool(wait_until_done),
                            }
                        except Exception as e:
                            attempted.append((cmd, 1, str(e)))
                            continue
                    completed = subprocess.run(
                        cmd,
                        check=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE,
                        text=True,
                        timeout=speech_timeout_seconds,
                    )
                    attempted.append((cmd, completed.returncode, (completed.stderr or "").strip()))
                    if completed.returncode == 0:
                        if voice_name:
                            self.api_config["macos_fallback_voice"] = voice_name
                        return {
                            "ok": True,
                            "engine": "macos-say",
                            "voice": voice_name or "default",
                            "language": lang_code,
                            "async_playback": False,
                        }

                return {
                    "ok": False,
                    "error": "Local speech playback failed.",
                    "detail": "; ".join(
                        [f"{' '.join(cmd[:3])}: {err[:80]}" for cmd, _, err in attempted]
                    )[:240],
                }

            if shutil.which("spd-say"):
                completed = subprocess.run(
                    ["spd-say", clean_text],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                if completed.returncode == 0:
                    return {"ok": True, "engine": "spd-say", "async_playback": False}
                return {
                    "ok": False,
                    "error": "Local speech playback failed.",
                    "detail": (completed.stderr or "").strip()[:240],
                }

            if shutil.which("espeak"):
                completed = subprocess.run(
                    ["espeak", clean_text],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                if completed.returncode == 0:
                    return {"ok": True, "engine": "espeak", "async_playback": False}
                return {
                    "ok": False,
                    "error": "Local speech playback failed.",
                    "detail": (completed.stderr or "").strip()[:240],
                }
        except Exception as e:
            return {"ok": False, "error": "Local speech playback failed.", "detail": str(e)[:240]}

        return {"ok": False, "error": "No local speech engine is available on this system."}

    def _normalize_email(self, value):
        return (value or "").strip().lower()

    def _normalize_username(self, value):
        raw = str(value or "").strip().lower()
        raw = re.sub(r"\s+", "", raw)
        raw = re.sub(r"[^a-z0-9._-]", "", raw)
        return raw[:30]

    def _clean_display_name(self, value):
        name = (value or "").strip()
        if not name:
            return "User"
        return re.sub(r"\s{2,}", " ", name)[:80]

    def _validate_username_format(self, username):
        value = self._normalize_username(username)
        if len(value) < 3 or len(value) > 30:
            return False, "Username must be between 3 and 30 characters."
        if not re.fullmatch(r"[a-z0-9._-]+", value):
            return False, "Username can only use letters, numbers, dot, underscore, and hyphen."
        return True, ""

    def _generate_username_seed(self, value):
        seed = self._normalize_username(value)
        if not seed:
            seed = "user"
        if len(seed) < 3:
            seed = (seed + "user")[:3]
        return seed[:30]

    def _create_password_hash(self, password):
        salt = os.urandom(16).hex()
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            120000,
        ).hex()
        return f"{salt}${digest}"

    def _verify_password_hash(self, password, stored_hash):
        if not password or not stored_hash or "$" not in stored_hash:
            return False
        salt, digest = stored_hash.split("$", 1)
        check = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            120000,
        ).hex()
        return hmac.compare_digest(check, digest)

    def _new_user_id(self):
        return "usr_" + secrets.token_hex(10)

    def _new_session_token(self):
        return "sess_" + secrets.token_hex(20)

    def _current_day_key(self):
        return datetime.now().strftime("%Y-%m-%d")

    def _mask_api_key(self, value):
        raw = str(value or "").strip()
        if not raw:
            return ""
        if len(raw) <= 10:
            return raw[:3] + ("*" * max(0, len(raw) - 3))
        return raw[:6] + ("*" * (len(raw) - 10)) + raw[-4:]

    def _sync_gemini_usage_day(self):
        if not isinstance(self.gemini_usage, dict):
            self.gemini_usage = {"day": "", "requests_today": 0, "total_requests": 0, "last_error": ""}
        today_key = self._current_day_key()
        if self.gemini_usage.get("day") != today_key:
            self.gemini_usage["day"] = today_key
            self.gemini_usage["requests_today"] = 0
            self.gemini_usage["last_error"] = ""
        self.gemini_usage["total_requests"] = int(self.gemini_usage.get("total_requests", 0))
        self.gemini_usage.setdefault("last_error", "")
        return self.gemini_usage

    def _record_gemini_usage_attempt(self, error_text=""):
        usage = self._sync_gemini_usage_day()
        usage["requests_today"] = int(usage.get("requests_today", 0)) + 1
        usage["total_requests"] = int(usage.get("total_requests", 0)) + 1
        usage["last_error"] = str(error_text or "").strip()[:500]
        self._save_json(self.gemini_usage_path, self.gemini_usage)

    def _set_gemini_last_error(self, error_text=""):
        usage = self._sync_gemini_usage_day()
        usage["last_error"] = str(error_text or "").strip()[:500]
        self._save_json(self.gemini_usage_path, self.gemini_usage)

    def _is_quota_related_gemini_error(self, error_text=""):
        lowered = str(error_text or "").lower()
        return any(token in lowered for token in ["429", "quota", "rate limit", "resource_exhausted"])

    def _is_auth_related_gemini_error(self, error_text=""):
        lowered = str(error_text or "").lower()
        return any(
            token in lowered
            for token in ["api key", "invalidargument", "permission denied", "unauthenticated", "forbidden"]
        )

    def _is_gemini_daily_limit_reached(self):
        usage = self._sync_gemini_usage_day()
        limit = _safe_int(self.api_config.get("gemini_daily_limit", DEFAULT_GEMINI_DAILY_LIMIT), DEFAULT_GEMINI_DAILY_LIMIT)
        if limit is None:
            limit = DEFAULT_GEMINI_DAILY_LIMIT
        limit = max(0, int(limit))
        if limit <= 0:
            return False
        return int(usage.get("requests_today", 0)) >= limit

    def _should_skip_cloud_for_current_turn(self):
        usage = self._sync_gemini_usage_day()
        if self._is_quota_related_gemini_error(usage.get("last_error", "")):
            return True
        if self._is_gemini_daily_limit_reached():
            return True
        return False

    def _cloud_fallback_notice_for_error(self, error_text=""):
        # Keep spoken fallback natural: do not announce cloud-status notices.
        return ""

    def _active_gemini_api_key(self):
        saved_key = str(self.api_config.get("gemini_api_key", "")).strip()
        if saved_key:
            return saved_key
        return str(os.getenv("GEMINI_API_KEY", "")).strip()

    def _extract_text_from_gemini_payload(self, payload):
        if not isinstance(payload, dict):
            return ""
        candidates = payload.get("candidates", [])
        if not isinstance(candidates, list):
            return ""
        snippets = []
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            content = candidate.get("content", {})
            if not isinstance(content, dict):
                continue
            parts = content.get("parts", [])
            if not isinstance(parts, list):
                continue
            for part in parts:
                if not isinstance(part, dict):
                    continue
                text = str(part.get("text", "")).strip()
                if text:
                    snippets.append(text)
        return "\n".join(snippets).strip()

    def _generate_gemini_response_via_rest(self, prompt_text, timeout_seconds=12):
        prompt = str(prompt_text or "").strip()
        if not prompt:
            raise RuntimeError("Empty prompt for cloud response.")
        api_key = self._active_gemini_api_key()
        if not api_key:
            raise RuntimeError("Gemini API key is missing.")
        model_name = str(
            self.api_config.get("gemini_model_name", DEFAULT_GEMINI_MODEL_NAME)
        ).strip() or DEFAULT_GEMINI_MODEL_NAME
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model_name, safe='-_.')}:generateContent"
            f"?key={urllib.parse.quote(api_key, safe='')}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ]
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        timeout_value = max(4, min(35, int(timeout_seconds or 12)))
        def _do_request(context_override=None):
            kwargs = {"timeout": timeout_value}
            if context_override is not None:
                kwargs["context"] = context_override
            with urllib.request.urlopen(request, **kwargs) as response:
                raw_payload = response.read().decode("utf-8", errors="ignore")
            return json.loads(raw_payload) if raw_payload else {}

        try:
            parsed = _do_request()
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                raw = e.read().decode("utf-8", errors="ignore")
                parsed = json.loads(raw) if raw else {}
                if isinstance(parsed, dict):
                    err = parsed.get("error", {})
                    if isinstance(err, dict):
                        detail = str(err.get("message", "")).strip()
            except Exception:
                detail = ""
            message = detail or str(e)
            raise RuntimeError(f"Gemini REST error {getattr(e, 'code', 'unknown')}: {message}")
        except urllib.error.URLError as e:
            reason_text = str(getattr(e, "reason", "") or e)
            ssl_error = isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError) or (
                "CERTIFICATE_VERIFY_FAILED" in reason_text.upper()
            )
            if ssl_error:
                try:
                    parsed = _do_request(context_override=ssl._create_unverified_context())
                except Exception as ssl_retry_error:
                    raise RuntimeError(f"Gemini REST SSL retry failed: {ssl_retry_error}")
            else:
                raise RuntimeError(f"Gemini REST request failed: {e}")
        except Exception as e:
            raise RuntimeError(f"Gemini REST request failed: {e}")
        text = self._extract_text_from_gemini_payload(parsed)
        if text:
            return text
        raise RuntimeError("Gemini REST response was empty.")

    def _apply_runtime_gemini_settings(self):
        global GEMINI_API_KEY, model, GEMINI_IMPORT_ERROR
        active_key = self._active_gemini_api_key()
        model_name = str(self.api_config.get("gemini_model_name", DEFAULT_GEMINI_MODEL_NAME)).strip() or DEFAULT_GEMINI_MODEL_NAME
        if genai is None:
            GEMINI_API_KEY = active_key
            model = _LocalFallbackModel()
            self.chat = model.start_chat(history=[])
            if active_key:
                if GEMINI_IMPORT_ERROR:
                    self._set_gemini_last_error(f"Gemini SDK unavailable: {GEMINI_IMPORT_ERROR}")
                else:
                    self._set_gemini_last_error("Gemini boot skipped for fast startup.")
            return False
        if active_key:
            try:
                GEMINI_API_KEY = active_key
                os.environ["GEMINI_API_KEY"] = active_key
                genai.configure(api_key=active_key)
                model = _create_gemini_model(model_name)
                self.chat = model.start_chat(history=[])
            except Exception as e:
                self._set_gemini_last_error(str(e))
                return False
            return True
        return False

    def get_llm_settings_payload(self):
        usage = self._sync_gemini_usage_day()
        limit = _safe_int(self.api_config.get("gemini_daily_limit", DEFAULT_GEMINI_DAILY_LIMIT), DEFAULT_GEMINI_DAILY_LIMIT)
        if limit is None:
            limit = DEFAULT_GEMINI_DAILY_LIMIT
        limit = max(0, int(limit))
        requests_today = int(usage.get("requests_today", 0))
        remaining = None if limit <= 0 else max(0, limit - requests_today)
        active_key = self._active_gemini_api_key()
        return {
            "has_api_key": bool(active_key),
            "api_key_masked": self._mask_api_key(active_key),
            "model_name": str(self.api_config.get("gemini_model_name", DEFAULT_GEMINI_MODEL_NAME)).strip() or DEFAULT_GEMINI_MODEL_NAME,
            "daily_max_responses": limit,
            "requests_today": requests_today,
            "remaining_today": remaining,
            "last_error": str(usage.get("last_error", "")).strip(),
        }

    def update_llm_settings(self, api_key=None, daily_max_responses=None, model_name=None):
        changed = False
        if isinstance(api_key, str):
            normalized_key = api_key.strip()
            self.api_config["gemini_api_key"] = normalized_key
            changed = True
        if daily_max_responses is not None:
            parsed_limit = _safe_int(daily_max_responses, DEFAULT_GEMINI_DAILY_LIMIT)
            if parsed_limit is None:
                parsed_limit = DEFAULT_GEMINI_DAILY_LIMIT
            self.api_config["gemini_daily_limit"] = max(0, int(parsed_limit))
            changed = True
        if isinstance(model_name, str) and model_name.strip():
            self.api_config["gemini_model_name"] = model_name.strip()
            changed = True
        if changed:
            self._save_json(self.api_config_path, self.api_config)
            self._apply_runtime_gemini_settings()
        return self.get_llm_settings_payload()

    def _display_password_mask(self, password):
        length = min(max(len(str(password or "")), 8), 16)
        return "*" * length

    def _record_auth_history(self, action, username, password, success=True, detail=""):
        entry = {
            "timestamp": datetime.now().isoformat(),
            "action": str(action or "signin").strip().lower(),
            "username": self._normalize_username(username),
            "password_mask": self._display_password_mask(password),
            "status": "success" if success else "failed",
            "detail": str(detail or "").strip()[:180],
        }
        self.auth_history.append(entry)
        self.auth_history = self.auth_history[-500:]
        self._save_json(self.auth_history_path, self.auth_history)

    def _ensure_unique_username(self, base_username, exclude_user_id=""):
        base = self._generate_username_seed(base_username)
        taken = set()
        for user in self.users:
            if not isinstance(user, dict):
                continue
            if exclude_user_id and str(user.get("id", "")) == str(exclude_user_id):
                continue
            existing = self._normalize_username(user.get("username", ""))
            if existing:
                taken.add(existing)
        if base not in taken:
            return base
        counter = 2
        while True:
            suffix = f"_{counter}"
            room = max(3, 30 - len(suffix))
            candidate = (base[:room] + suffix).rstrip("_")
            if candidate not in taken:
                return candidate
            counter += 1

    def _migrate_auth_data(self):
        users_changed = False
        if not isinstance(self.users, list):
            self.users = []
            users_changed = True

        used_usernames = set()
        for user in self.users:
            if not isinstance(user, dict):
                continue

            existing_username = self._normalize_username(user.get("username", ""))
            if not existing_username:
                source = user.get("email", "") or user.get("name", "") or "user"
                source_text = str(source)
                if "@" in source_text:
                    source_text = source_text.split("@", 1)[0]
                existing_username = self._generate_username_seed(source_text)

            candidate = existing_username
            if candidate in used_usernames:
                candidate = self._ensure_unique_username(candidate, exclude_user_id=user.get("id", ""))
            if user.get("username") != candidate:
                user["username"] = candidate
                users_changed = True
            used_usernames.add(candidate)

            if user.get("provider") != "local":
                user["provider"] = "local"
                users_changed = True
            if "email" not in user:
                user["email"] = ""
                users_changed = True
            if "password_hash" not in user:
                user["password_hash"] = ""
                users_changed = True

        if users_changed:
            self._save_json(self.users_path, self.users)

        session_changed = False
        if not isinstance(self.auth_session, dict):
            self.auth_session = {
                "logged_in": False,
                "token": "",
                "user_id": "",
                "username": "",
                "email": "",
                "provider": "local",
                "signed_in_at": "",
            }
            session_changed = True
        if "username" not in self.auth_session:
            self.auth_session["username"] = ""
            session_changed = True
        if "provider" not in self.auth_session:
            self.auth_session["provider"] = "local"
            session_changed = True
        if "email" not in self.auth_session:
            self.auth_session["email"] = ""
            session_changed = True

        current_user = self._current_user()
        if current_user and self.auth_session.get("logged_in"):
            normalized_username = self._normalize_username(current_user.get("username", ""))
            if self.auth_session.get("username", "") != normalized_username:
                self.auth_session["username"] = normalized_username
                session_changed = True
            if self.auth_session.get("provider") != "local":
                self.auth_session["provider"] = "local"
                session_changed = True
        elif self.auth_session.get("username"):
            self.auth_session["username"] = ""
            session_changed = True

        if session_changed:
            self._save_json(self.auth_session_path, self.auth_session)

    def _reset_usage_if_needed(self, user):
        usage = user.setdefault("usage", {})
        today_key = self._current_day_key()
        if usage.get("day") != today_key:
            usage["day"] = today_key
            usage["responses_today"] = 0
        usage.setdefault("total_responses", 0)
        return usage

    def _find_user_by_email(self, email):
        normalized = self._normalize_email(email)
        for user in self.users:
            if self._normalize_email(user.get("email", "")) == normalized:
                return user
        return None

    def _find_user_by_username(self, username):
        normalized = self._normalize_username(username)
        if not normalized:
            return None
        for user in self.users:
            if self._normalize_username(user.get("username", "")) == normalized:
                return user
        return None

    def _find_user_by_id(self, user_id):
        for user in self.users:
            if user.get("id") == user_id:
                return user
        return None

    def _find_user_by_provider(self, provider, provider_user_id):
        p = str(provider or "").strip().lower()
        pid = str(provider_user_id or "").strip()
        if not p or not pid:
            return None
        for user in self.users:
            if str(user.get("provider", "")).strip().lower() != p:
                continue
            if str(user.get("provider_user_id", "")).strip() == pid:
                return user
        return None

    def _current_user(self):
        if not self.auth_session.get("logged_in"):
            return None
        uid = self.auth_session.get("user_id", "")
        if not uid:
            return None
        return self._find_user_by_id(uid)

    def _public_user(self, user):
        if not user:
            return None
        usage = self._reset_usage_if_needed(user)
        return {
            "id": user.get("id"),
            "name": user.get("name"),
            "username": user.get("username"),
            "email": user.get("email"),
            "provider": user.get("provider", "local"),
            "purpose": user.get("purpose", ""),
            "plan": user.get("plan", "free"),
            "pro_active": bool(user.get("plan", "free") == "pro"),
            "usage": {
                "day": usage.get("day"),
                "responses_today": int(usage.get("responses_today", 0)),
                "total_responses": int(usage.get("total_responses", 0)),
            },
            "created_at": user.get("created_at", ""),
        }

    def _set_session_for_user(self, user):
        session = {
            "logged_in": True,
            "token": self._new_session_token(),
            "user_id": user.get("id", ""),
            "username": user.get("username", ""),
            "email": user.get("email", ""),
            "provider": "local",
            "signed_in_at": datetime.now().isoformat(),
        }
        self.auth_session = session
        self._save_json(self.auth_session_path, self.auth_session)
        return session

    def _clear_session(self):
        self.auth_session = {
            "logged_in": False,
            "token": "",
            "user_id": "",
            "username": "",
            "email": "",
            "provider": "local",
            "signed_in_at": "",
        }
        self._save_json(self.auth_session_path, self.auth_session)
        return self.auth_session

    def _validate_password_strength(self, password):
        value = password or ""
        if len(value) < 8:
            return False, "Password must be at least 8 characters."
        if not re.search(r"[A-Z]", value):
            return False, "Password must include at least one uppercase letter."
        if not re.search(r"[a-z]", value):
            return False, "Password must include at least one lowercase letter."
        if not re.search(r"\d", value):
            return False, "Password must include at least one number."
        if not re.search(r"[^A-Za-z0-9]", value):
            return False, "Password must include at least one special character."
        return True, ""

    def signup_user(self, name, username, password, purpose):
        display_name = self._clean_display_name(name)
        raw_username = str(username or "").strip()
        if "@" in raw_username:
            raw_username = raw_username.split("@", 1)[0]
        normalized_username = self._normalize_username(raw_username)
        valid_username, username_error = self._validate_username_format(normalized_username)
        if not valid_username:
            return {"ok": False, "error": username_error}
        if self._find_user_by_username(normalized_username):
            return {"ok": False, "error": "This username is already taken."}

        strong, reason = self._validate_password_strength(password)
        if not strong:
            return {"ok": False, "error": reason}

        user = {
            "id": self._new_user_id(),
            "name": display_name,
            "username": normalized_username,
            "email": "",
            "provider": "local",
            "password_hash": self._create_password_hash(password),
            "purpose": (purpose or "").strip()[:120],
            "plan": "free",
            "usage": {
                "day": self._current_day_key(),
                "responses_today": 0,
                "total_responses": 0,
            },
            "created_at": datetime.now().isoformat(),
            "last_login_at": datetime.now().isoformat(),
        }
        self.users.append(user)
        self._save_json(self.users_path, self.users)
        session = self._set_session_for_user(user)
        self._record_auth_history("signup", normalized_username, password, success=True)
        return {"ok": True, "session": session, "user": self._public_user(user)}

    def signin_user(self, username, password):
        raw_username = str(username or "").strip()
        user = None
        if "@" in raw_username:
            user = self._find_user_by_email(raw_username)
            if user:
                raw_username = user.get("username", raw_username)

        normalized_username = self._normalize_username(raw_username)
        if not user:
            user = self._find_user_by_username(normalized_username)
        if not user:
            self._record_auth_history("signin", normalized_username, password, success=False, detail="account_not_found")
            return {"ok": False, "error": "Account not found."}
        if not self._verify_password_hash(password, user.get("password_hash", "")):
            self._record_auth_history("signin", normalized_username, password, success=False, detail="incorrect_password")
            return {"ok": False, "error": "Incorrect password."}
        user["last_login_at"] = datetime.now().isoformat()
        self._save_json(self.users_path, self.users)
        session = self._set_session_for_user(user)
        self._record_auth_history("signin", normalized_username, password, success=True)
        return {"ok": True, "session": session, "user": self._public_user(user)}

    def get_auth_history(self, limit=20):
        rows = [item for item in self.auth_history if isinstance(item, dict)]
        total = len(rows)
        if isinstance(limit, int) and limit > 0:
            rows = rows[-limit:]
        rows.reverse()
        return {"total": total, "entries": rows}

    def logout_user(self):
        self._clear_session()
        return {"ok": True}

    def get_auth_session_payload(self):
        user = self._current_user()
        if not user:
            self._clear_session()
            return {"logged_in": False, "session": self.auth_session, "user": None}
        return {"logged_in": True, "session": self.auth_session, "user": self._public_user(user)}

    def _free_plan_limit(self):
        # 0 or negative means unlimited free responses.
        raw_limit = str(os.getenv("AIBA_FREE_RESPONSE_LIMIT", "0")).strip()
        try:
            return int(raw_limit)
        except Exception:
            return 0

    def consume_response_quota(self):
        user = self._current_user()
        if not user:
            return True, ""
        usage = self._reset_usage_if_needed(user)
        plan = user.get("plan", "free")
        if plan != "pro":
            limit = self._free_plan_limit()
            if limit > 0 and int(usage.get("responses_today", 0)) >= limit:
                return False, (
                    "You have reached today's free response limit. "
                    "Upgrade to Pro for unlimited responses."
                )
        usage["responses_today"] = int(usage.get("responses_today", 0)) + 1
        usage["total_responses"] = int(usage.get("total_responses", 0)) + 1
        self._save_json(self.users_path, self.users)
        return True, ""

    def set_user_plan(self, user_id, plan="pro"):
        user = self._find_user_by_id(user_id)
        if not user:
            return False
        user["plan"] = "pro" if str(plan).lower() == "pro" else "free"
        user["plan_updated_at"] = datetime.now().isoformat()
        self._save_json(self.users_path, self.users)
        return True

    def _save_billing_event(self, event_obj):
        self.billing_events.append(event_obj)
        self.billing_events = self.billing_events[-500:]
        self._save_json(self.billing_events_path, self.billing_events)

    def create_stripe_checkout_session(self, app_url):
        user = self._current_user()
        if not user:
            return {"ok": False, "error": "Please sign in first."}

        stripe_secret = os.getenv("STRIPE_SECRET_KEY", "").strip()
        if not stripe_secret:
            return {"ok": False, "error": "Stripe is not configured yet on this server."}

        base_url = (app_url or "").strip() or "http://localhost:5200"
        billing_email = user.get("email", "")
        if not billing_email:
            billing_email = f"{self._normalize_username(user.get('username', 'user'))}@aiba.local"
        metadata = {
            "user_id": user.get("id", ""),
            "email": billing_email,
            "plan": "pro",
        }

        def _create_session_request(form_data):
            encoded = urllib.parse.urlencode(form_data).encode("utf-8")
            req = urllib.request.Request(
                "https://api.stripe.com/v1/checkout/sessions",
                data=encoded,
                headers={
                    "Authorization": f"Bearer {stripe_secret}",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))

        form_base = {
            "mode": "payment",
            "success_url": f"{base_url}/index.html?payment=success&session_id={{CHECKOUT_SESSION_ID}}",
            "cancel_url": f"{base_url}/index.html?payment=cancelled",
            "payment_method_types[0]": "card",
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][product_data][name]": "Aiba Pro Plan",
            "line_items[0][price_data][product_data][description]": "Unlimited responses and Pro quality output.",
            "line_items[0][price_data][unit_amount]": "1299",
            "line_items[0][quantity]": "1",
            "metadata[user_id]": metadata["user_id"],
            "metadata[email]": metadata["email"],
            "metadata[plan]": metadata["plan"],
            "client_reference_id": metadata["user_id"],
        }

        # First try to accept card checkout with Visa/Mastercard preference by
        # blocking major non-requested networks. If account API version doesn't
        # support this field, fallback to plain card-only checkout.
        preferred_brand_form = dict(form_base)
        preferred_brand_form["payment_method_options[card][restrictions][brands_blocked][0]"] = "american_express"
        preferred_brand_form["payment_method_options[card][restrictions][brands_blocked][1]"] = "discover_global_network"

        payload = None
        stripe_error_message = ""
        try:
            payload = _create_session_request(preferred_brand_form)
        except urllib.error.HTTPError as e:
            try:
                err_payload = json.loads(e.read().decode("utf-8"))
                stripe_error_message = (((err_payload or {}).get("error") or {}).get("message") or "").strip()
            except Exception:
                stripe_error_message = str(e)
            try:
                payload = _create_session_request(form_base)
            except Exception as fallback_error:
                detail = stripe_error_message or str(fallback_error)
                return {"ok": False, "error": f"Stripe checkout creation failed: {detail}"}
        except Exception as e:
            try:
                payload = _create_session_request(form_base)
            except Exception:
                return {"ok": False, "error": f"Stripe checkout creation failed: {e}"}

        checkout_url = payload.get("url", "")
        session_id = payload.get("id", "")
        if not checkout_url:
            return {"ok": False, "error": "Stripe did not return a checkout URL."}

        self._save_billing_event(
            {
                "timestamp": datetime.now().isoformat(),
                "type": "checkout.created",
                "user_id": user.get("id", ""),
                "stripe_session_id": session_id,
            }
        )
        return {"ok": True, "checkout_url": checkout_url, "session_id": session_id}

    def confirm_stripe_checkout_session(self, session_id):
        user = self._current_user()
        if not user:
            return {"ok": False, "error": "Please sign in first."}
        sid = (session_id or "").strip()
        if not sid:
            return {"ok": False, "error": "Missing Stripe checkout session id."}

        stripe_secret = os.getenv("STRIPE_SECRET_KEY", "").strip()
        if not stripe_secret:
            return {"ok": False, "error": "Stripe is not configured yet on this server."}

        url = f"https://api.stripe.com/v1/checkout/sessions/{urllib.parse.quote(sid)}"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {stripe_secret}",
                "Accept": "application/json",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as e:
            return {"ok": False, "error": f"Stripe session verification failed: {e}"}

        payment_status = str(payload.get("payment_status", "")).strip().lower()
        status = str(payload.get("status", "")).strip().lower()
        metadata = payload.get("metadata", {}) or {}
        target_user_id = metadata.get("user_id") or payload.get("client_reference_id") or user.get("id", "")
        target_user = self._find_user_by_id(target_user_id) if target_user_id else user

        upgraded = False
        if payment_status == "paid" or status == "complete":
            if target_user:
                upgraded = self.set_user_plan(target_user.get("id", ""), "pro")

        self._save_billing_event(
            {
                "timestamp": datetime.now().isoformat(),
                "type": "checkout.confirmed",
                "stripe_session_id": sid,
                "status": status,
                "payment_status": payment_status,
                "user_id": target_user.get("id", "") if target_user else "",
                "upgraded": upgraded,
            }
        )
        return {
            "ok": True,
            "upgraded": upgraded,
            "status": status,
            "payment_status": payment_status,
            "session_id": sid,
        }

    def process_stripe_webhook(self, raw_body, signature_header):
        webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "").strip()
        body_text = raw_body.decode("utf-8", errors="ignore")

        if webhook_secret:
            timestamp = ""
            v1_signatures = []
            for item in (signature_header or "").split(","):
                if "=" in item:
                    k, v = item.split("=", 1)
                    key = k.strip()
                    value = v.strip()
                    if key == "t":
                        timestamp = value
                    elif key == "v1":
                        v1_signatures.append(value)
            if not timestamp or not v1_signatures:
                return {"ok": False, "error": "Missing Stripe signature."}
            signed_payload = f"{timestamp}.{body_text}".encode("utf-8")
            expected = hmac.new(
                webhook_secret.encode("utf-8"),
                signed_payload,
                hashlib.sha256,
            ).hexdigest()
            if not any(hmac.compare_digest(expected, sig) for sig in v1_signatures):
                return {"ok": False, "error": "Invalid Stripe signature."}

        try:
            event = json.loads(body_text or "{}")
        except Exception:
            return {"ok": False, "error": "Invalid webhook JSON."}

        event_type = event.get("type", "")
        event_id = event.get("id", "")
        obj = ((event.get("data") or {}).get("object") or {})
        metadata = obj.get("metadata", {}) or {}
        user_id = metadata.get("user_id") or obj.get("client_reference_id") or ""

        upgraded = False
        if event_type in {
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
            "payment_intent.succeeded",
            "invoice.payment_succeeded",
        }:
            if user_id:
                upgraded = self.set_user_plan(user_id, "pro")
            else:
                email = self._normalize_email(metadata.get("email", ""))
                user = self._find_user_by_email(email) if email else None
                if user:
                    upgraded = self.set_user_plan(user.get("id", ""), "pro")
                    user_id = user.get("id", "")

        self._save_billing_event(
            {
                "timestamp": datetime.now().isoformat(),
                "type": event_type or "unknown",
                "event_id": event_id,
                "user_id": user_id,
                "upgraded": upgraded,
            }
        )
        return {"ok": True, "received": True, "upgraded": upgraded, "event_type": event_type}
    
    def set_roleplay(self, persona, style="natural"):
        persona = (persona or "").strip()
        style = (style or "natural").strip()
        self.roleplay = {
            "enabled": bool(persona),
            "persona": persona,
            "style": style,
        }
        self._save_json(self.roleplay_path, self.roleplay)
        return self.roleplay
    
    def clear_roleplay(self):
        self.roleplay = {"enabled": False, "persona": "", "style": "natural"}
        self._save_json(self.roleplay_path, self.roleplay)
        return self.roleplay
    
    def get_conversation_export(self, limit=None):
        records = self.conversation_history
        if isinstance(limit, int) and limit > 0:
            records = records[-limit:]
        return {
            "total_messages": len(self.conversation_history),
            "exported_messages": len(records),
            "messages": records,
            "memory_facts": self.memory_facts,
            "memory_relations": self.memory_relations,
            "conversation_summaries": self.conversation_summaries,
            "roleplay": self.roleplay,
        }
    
    def get_feature_registry(self):
        return {
            "api_version": "2.0",
            "aiba_features": [
                "calendar",
                "music_control",
                "timers_alarms",
                "weather",
                "news",
                "email",
                "notes",
                "voice_notes",
                "chat_voice_clip_sender",
                "clipboard",
                "file_operations",
                "calculator",
                "converter",
                "translation",
                "voice_language_switch_english_urdu",
                "pakistani_girl_voice_accent_preference",
                "world_clock",
                "web_search",
                "dictionary",
                "notifications",
                "window_management",
                "app_switcher",
                "typing",
                "file_search",
                "codebase_content_search",
                "vision_awareness",
                "browser_agent",
                "research_agent",
                "knowledge_base",
                "autonomous_task_execution",
                "tool_plugin_system",
                "code_interpreter",
                "brain_planner_decision_assistant",
                "file_understanding_pdf_images_docs",
                "developer_mode",
                "git_repository_intelligence",
                "csv_data_analytics",
                "workflow_automation",
                "security_identity",
                "iot_control",
                "emotional_context",
                "wake_word_voice_intelligence",
                "multi_agent_master_router",
                "autopilot",
                "long_term_memory",
                "roleplay",
            ],
            "feature_highlights": [
                "Pakistani girl voice accent preference for Urdu/English speech",
                "Voice language switching supports English and Urdu",
                "Autonomous background jobs with job status tracking",
                "Code interpreter supports Python/JS and CSV graph output",
            ],
            "sample_commands": [
                "calculate 42/7",
                "weather in Karachi",
                "translate hello to urdu",
                "speak in urdu",
                "autonomous task find cheapest iPhone, compare, notify me",
                "code interpreter run print(2+2)",
                "plot csv data/sales.csv",
                "auto tool for weather in Lahore and latest news",
                "multi-agent for build exam app and study plan",
                "set wake word hey aiba",
                "search code for \"generate_response\" in .",
                "git summary",
                "analyze csv data/sample.csv",
                "send voice clip to whatsapp saying I will call you in ten minutes",
                "kb add note AI planning strategy",
                "roleplay as a cute Pakistani friend",
            ],
        }
    
    def generate_proactive_message(self):
        playful = [
            "I was thinking about you. Want to do a quick productive task together?",
            "You're quiet, so I brought a tiny boost: should we plan the next 30 minutes?",
            "I can help with anything right now, even a small win. What should we tackle?",
            "Missing our chat a little. Want me to start a focus sprint for you?",
            "I found some calm energy for you. Should we organize your day together?",
        ]
        prompt = (
            "Write one short, natural, friendly proactive line. "
            "Be warm, slightly cute, and motivating. Keep under 25 words."
        )
        try:
            response = self.chat.send_message(prompt)
            if response and response.text:
                text = response.text.strip()
                if text:
                    return text
        except Exception:
            pass
        return random.choice(playful)
    
    def run_live_tests(self):
        tests = [
            "calculate 12 * (3 + 1)",
            "convert 5 km to miles",
            "weather in Lahore",
            "time in Karachi",
            "translate hello to urdu",
            "security status",
        ]
        results = []
        for cmd in tests:
            start = time.time()
            try:
                output = self.generate_response(cmd)
                ok = bool(output)
                elapsed_ms = int((time.time() - start) * 1000)
                results.append(
                    {
                        "command": cmd,
                        "ok": ok,
                        "elapsed_ms": elapsed_ms,
                        "response_preview": (output or "")[:300],
                    }
                )
            except Exception as e:
                elapsed_ms = int((time.time() - start) * 1000)
                results.append(
                    {
                        "command": cmd,
                        "ok": False,
                        "elapsed_ms": elapsed_ms,
                        "error": str(e),
                    }
                )
        return {
            "timestamp": datetime.now().isoformat(),
            "total_tests": len(results),
            "passed": sum(1 for r in results if r.get("ok")),
            "results": results,
        }
    
    def _escape_applescript_text(self, value):
        return value.replace("\\", "\\\\").replace('"', '\\"')
    
    def _run_osascript(self, script_lines):
        cmd = ["osascript"]
        for line in script_lines:
            cmd.extend(["-e", line])
        return subprocess.run(cmd, capture_output=True, text=True)

    def _is_apple_event_permission_error(self, result):
        if result is None or result.returncode == 0:
            return False
        merged = (
            f"{getattr(result, 'stderr', '')}\n{getattr(result, 'stdout', '')}"
        ).lower()
        return any(
            token in merged
            for token in [
                "-1743",
                "not authorized to send apple events",
                "not authorised to send apple events",
                "not permitted to send apple events",
                "not allowed to send apple events",
            ]
        )

    def _open_privacy_settings_anchor(self, anchor):
        anchors = [anchor, "Privacy"]
        urls = []
        for item in anchors:
            urls.append(f"x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?{item}")
            urls.append(f"x-apple.systempreferences:com.apple.preference.security?{item}")
        for url in urls:
            try:
                result = subprocess.run(["open", url], capture_output=True, text=True)
                if result.returncode == 0:
                    return True
            except Exception:
                continue
        return False

    def open_browser_microphone_settings(self, site_url="http://localhost:5200"):
        site_value = str(site_url or "http://localhost:5200").strip() or "http://localhost:5200"
        encoded_site = urllib.parse.quote(site_value, safe="")
        browser_settings_urls = [
            f"chrome://settings/content/siteDetails?site={encoded_site}",
            "chrome://settings/content/microphone",
        ]
        opened_browser_settings = False

        if sys.platform == "darwin":
            for app_name in ("Google Chrome", "Chromium", "Microsoft Edge"):
                for target_url in browser_settings_urls:
                    try:
                        result = subprocess.run(
                            ["open", "-na", app_name, "--args", "--new-window", target_url],
                            capture_output=True,
                            text=True,
                        )
                        if result.returncode == 0:
                            opened_browser_settings = True
                            break
                    except Exception:
                        continue
                if opened_browser_settings:
                    break
            if opened_browser_settings:
                for app_name in ("Google Chrome", "Chromium", "Microsoft Edge"):
                    try:
                        subprocess.run(
                            ["open", "-na", app_name, "--args", "--new-window", site_value],
                            capture_output=True,
                            text=True,
                        )
                        break
                    except Exception:
                        continue
        elif os.name == "nt":
            for browser_cmd in ("chrome", "msedge"):
                for target_url in browser_settings_urls:
                    try:
                        result = subprocess.run(
                            ["cmd", "/c", "start", "", browser_cmd, target_url],
                            capture_output=True,
                            text=True,
                        )
                        if result.returncode == 0:
                            opened_browser_settings = True
                            break
                    except Exception:
                        continue
                if opened_browser_settings:
                    break
        else:
            for browser_cmd in (
                "google-chrome",
                "google-chrome-stable",
                "chromium-browser",
                "chromium",
                "microsoft-edge",
            ):
                for target_url in browser_settings_urls:
                    try:
                        result = subprocess.run(
                            [browser_cmd, "--new-window", target_url],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                        if result.returncode == 0:
                            opened_browser_settings = True
                            break
                    except Exception:
                        continue
                if opened_browser_settings:
                    break

        opened_os_privacy = self._open_privacy_settings_anchor("Privacy_Microphone") if sys.platform == "darwin" else False
        return {
            "ok": bool(opened_browser_settings or opened_os_privacy),
            "opened_browser_settings": bool(opened_browser_settings),
            "opened_os_privacy": bool(opened_os_privacy),
            "site_url": site_value,
        }

    def _parse_iso_datetime(self, value):
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(str(value))
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone().replace(tzinfo=None)
            return parsed
        except Exception:
            return None

    def _save_local_calendar_event(self, title, start_dt, end_dt, source="local"):
        event = {
            "id": f"local_{uuid.uuid4().hex[:12]}",
            "title": str(title or "New Event").strip() or "New Event",
            "start": start_dt.isoformat(),
            "end": end_dt.isoformat(),
            "source": source,
            "created_at": datetime.now().isoformat(),
        }
        self.local_calendar_events.append(event)
        self.local_calendar_events = self.local_calendar_events[-1000:]
        self._save_json(self.local_calendar_path, self.local_calendar_events)
        return event

    def _list_local_calendar_events(self, days=7, limit=8):
        now = datetime.now()
        cutoff = now + timedelta(days=max(1, int(days)))
        upcoming = []
        for item in self.local_calendar_events:
            start_dt = self._parse_iso_datetime(item.get("start"))
            if not start_dt:
                continue
            if now <= start_dt <= cutoff:
                upcoming.append((start_dt, item))
        upcoming.sort(key=lambda pair: pair[0])
        lines = []
        for start_dt, item in upcoming[: max(1, int(limit))]:
            title = str(item.get("title", "Event")).strip() or "Event"
            lines.append(f"- {title} ({start_dt.strftime('%Y-%m-%d %I:%M %p')})")
        return lines

    def _get_front_app_name(self):
        try:
            front = subprocess.run(
                ["lsappinfo", "front"],
                capture_output=True,
                text=True,
            )
            if front.returncode != 0:
                return ""
            asn = front.stdout.strip()
            if not asn:
                return ""
            info = subprocess.run(
                ["lsappinfo", "info", "-only", "name", asn],
                capture_output=True,
                text=True,
            )
            text = (info.stdout or "") + "\n" + (info.stderr or "")
            match = re.search(r'"LSDisplayName"="([^"]+)"', text)
            if match:
                return match.group(1).strip()
        except Exception:
            return ""
        return ""

    def _activate_application(self, app_name):
        safe = self._escape_applescript_text(str(app_name or "").strip())
        if not safe:
            return False
        result = self._run_osascript([f'tell application "{safe}" to activate'])
        return result.returncode == 0
    
    def _fetch_json(self, url):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AibaAI/1.0",
                "Accept": "application/json, text/plain, */*",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError:
            insecure_context = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=10, context=insecure_context) as response:
                return json.loads(response.read().decode("utf-8"))
    
    def _fetch_text(self, url):
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "AibaAI/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                return response.read().decode("utf-8", errors="ignore")
        except urllib.error.URLError:
            insecure_context = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=10, context=insecure_context) as response:
                return response.read().decode("utf-8", errors="ignore")
    
    def _extract_duration_seconds(self, command):
        matches = re.findall(
            r"(\d+)\s*(hours?|hrs?|minutes?|mins?|seconds?|secs?)",
            command,
        )
        total_seconds = 0
        for amount_str, unit in matches:
            amount = int(amount_str)
            if unit.startswith(("hour", "hr")):
                total_seconds += amount * 3600
            elif unit.startswith(("minute", "min")):
                total_seconds += amount * 60
            else:
                total_seconds += amount
        return total_seconds
    
    def _extract_alarm_datetime(self, command):
        now = datetime.now()
        target_date = now.date()
        has_explicit_date = False
        
        if "tomorrow" in command:
            target_date = (now + timedelta(days=1)).date()
            has_explicit_date = True
        
        date_match = re.search(r"(\d{4}-\d{2}-\d{2})", command)
        if date_match:
            try:
                target_date = datetime.strptime(date_match.group(1), "%Y-%m-%d").date()
                has_explicit_date = True
            except ValueError:
                pass
        
        time_match = re.search(r"(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", command)
        if not time_match:
            return None
        
        hour = int(time_match.group(1))
        minute = int(time_match.group(2) or "0")
        meridiem = time_match.group(3)
        
        if meridiem == "pm" and hour < 12:
            hour += 12
        if meridiem == "am" and hour == 12:
            hour = 0
        
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            return None
        
        target = datetime.combine(target_date, datetime.min.time()).replace(
            hour=hour,
            minute=minute,
            second=0,
            microsecond=0,
        )
        
        if not has_explicit_date and target <= now:
            target += timedelta(days=1)
        
        return target
    
    def _parse_event_datetime(self, command):
        now = datetime.now()
        start = now + timedelta(hours=1)
        end = start + timedelta(hours=1)
        
        if "tomorrow" in command:
            start = start + timedelta(days=1)
            end = end + timedelta(days=1)
        
        date_match = re.search(r"(\d{4}-\d{2}-\d{2})", command)
        if date_match:
            try:
                base = datetime.strptime(date_match.group(1), "%Y-%m-%d")
                start = start.replace(year=base.year, month=base.month, day=base.day)
                end = end.replace(year=base.year, month=base.month, day=base.day)
            except ValueError:
                pass
        
        time_match = re.search(r"(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", command)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or "0")
            meridiem = time_match.group(3)
            if meridiem == "pm" and hour < 12:
                hour += 12
            if meridiem == "am" and hour == 12:
                hour = 0
            if 0 <= hour <= 23 and 0 <= minute <= 59:
                start = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
                end = start + timedelta(hours=1)
        
        duration_match = re.search(r"for\s+(\d+)\s*(minutes?|mins?|hours?|hrs?)", command)
        if duration_match:
            amount = int(duration_match.group(1))
            unit = duration_match.group(2)
            if unit.startswith(("hour", "hr")):
                end = start + timedelta(hours=amount)
            else:
                end = start + timedelta(minutes=amount)
        
        return start, end
    
    def _extract_city(self, raw_command):
        text = str(raw_command or "").strip()
        if not text:
            return "Colombo"

        patterns = [
            r"\bin\s+([a-zA-Z][a-zA-Z\s\-']+)",
            r"\bweather\s+(?:in|of|for)\s+([a-zA-Z][a-zA-Z\s\-']+)",
            r"\btell(?: me)?\s+(?:the\s+)?weather\s+(?:in|of|for)\s+([a-zA-Z][a-zA-Z\s\-']+)",
            r"\b([a-zA-Z][a-zA-Z\s\-']+)\s+weather\b",
        ]
        city = ""
        for pattern in patterns:
            city_match = re.search(pattern, text, re.IGNORECASE)
            if city_match:
                city = city_match.group(1).strip()
                break
        if not city:
            return "Colombo"

        city = re.split(
            r"\b(today|tomorrow|now|right now|please|with|for|the|report|update|condition)\b",
            city,
            flags=re.IGNORECASE,
        )[0].strip(" ,.")
        return city or "Colombo"
    
    def _schedule_notification_after_delay(self, seconds, message):
        safe_message = self._escape_applescript_text(message)
        script = f'sleep {seconds}; osascript -e "display notification \\"{safe_message}\\" with title \\"Aiba\\""'
        return subprocess.Popen(["sh", "-c", script])
    
    def _schedule_alarm(self, when_dt, label):
        delay_seconds = int((when_dt - datetime.now()).total_seconds())
        if delay_seconds <= 0:
            return False
        self._schedule_notification_after_delay(delay_seconds, f"Alarm: {label}")
        self.pending_alarms.append({
            "label": label,
            "time": when_dt.isoformat(),
        })
        self._save_json(self.alarms_path, self.pending_alarms)
        return True
    
    def _reschedule_pending_alarms(self):
        if not isinstance(self.pending_alarms, list):
            self.pending_alarms = []
            self._save_json(self.alarms_path, self.pending_alarms)
            return
        
        active = []
        now = datetime.now()
        for alarm in self.pending_alarms:
            try:
                alarm_time = datetime.fromisoformat(alarm.get("time", ""))
            except ValueError:
                continue
            if alarm_time > now:
                label = alarm.get("label", "Alarm")
                self._schedule_notification_after_delay(
                    int((alarm_time - now).total_seconds()),
                    f"Alarm: {label}",
                )
                active.append(alarm)
        self.pending_alarms = active
        self._save_json(self.alarms_path, self.pending_alarms)
    
    def _clear_expired_alarms(self):
        now = datetime.now()
        kept = []
        for alarm in self.pending_alarms:
            try:
                when = datetime.fromisoformat(alarm.get("time", ""))
            except ValueError:
                continue
            if when > now:
                kept.append(alarm)
        self.pending_alarms = kept
        self._save_json(self.alarms_path, self.pending_alarms)
    
    def handle_advanced_features(self, command, raw_command, allow_custom=True):
        if allow_custom:
            custom_result = self.handle_custom_commands(command, raw_command)
            if custom_result:
                return custom_result
        
        handlers = [
            self.handle_security_identity,
            self.handle_roleplay,
            self.handle_memory_commands,
            self.handle_long_term_memory,
            self.handle_autonomous_agent_mode,
            self.handle_tool_plugin_system,
            self.handle_ai_brain_upgrades,
            self.handle_calendar,
            self.handle_system_automation_engine,
            self.handle_music_control,
            self.handle_timer_alarm,
            self.handle_weather,
            self.handle_news,
            self.handle_email,
            self.handle_chat_voice_clip_sender,
            self.handle_voice_notes,
            self.handle_notes,
            self.handle_clipboard,
            self.handle_file_operations,
            self.handle_calculator,
            self.handle_converter,
            self.handle_language_preferences,
            self.handle_translation,
            self.handle_world_clock,
            self.handle_web_search,
            self.handle_research_agent,
            self.handle_personal_knowledge_base,
            self.handle_dictionary,
            self.handle_jokes_quotes,
            self.handle_ip_address,
            self.handle_desktop_notifications,
            self.handle_window_management,
            self.handle_app_switcher,
            self.handle_keyboard_typing,
            self.handle_file_search,
            self.handle_codebase_content_search,
            self.handle_vision_awareness,
            self.handle_browser_automation,
            self.handle_voice_emotion_intelligence,
            self.handle_audio_intelligence,
            self.handle_git_intelligence,
            self.handle_csv_analytics,
            self.handle_developer_mode,
            self.handle_multi_agent_system,
            self.handle_iot_control,
            self.handle_emotional_context,
            self.handle_autopilot_mode,
        ]
        
        for handler in handlers:
            try:
                result = handler(command, raw_command)
            except Exception as e:
                handler_name = getattr(handler, "__name__", "unknown_handler")
                print(f"⚠️ Advanced handler failed ({handler_name}): {e}")
                continue
            if result:
                return result
        return None
    
    def handle_custom_commands(self, command, raw_command):
        if "list custom command" in command:
            if not self.custom_commands:
                return "You don't have any custom commands yet."
            lines = [f"{trigger} -> {action}" for trigger, action in self.custom_commands.items()]
            return "Your custom commands:\n" + "\n".join(lines[:20])
        
        remove_match = re.search(r"(?:remove|delete)\s+custom command\s+(.+)", command)
        if remove_match:
            trigger = remove_match.group(1).strip().lower()
            if trigger in self.custom_commands:
                del self.custom_commands[trigger]
                self._save_json(self.custom_commands_path, self.custom_commands)
                return f"Removed custom command '{trigger}'."
            return f"I couldn't find a custom command named '{trigger}'."
        
        define_match = re.search(
            r"(?:define|add|create)\s+(?:a\s+)?custom command\s+(.+?)\s*(?:as|=|means)\s+(.+)",
            raw_command,
            re.IGNORECASE,
        )
        if not define_match:
            define_match = re.search(
                r"when i say\s+(.+?)\s+(?:do|run|open|execute)\s+(.+)",
                raw_command,
                re.IGNORECASE,
            )
        
        if define_match:
            trigger = define_match.group(1).strip().lower()
            action = define_match.group(2).strip()
            if not trigger or not action:
                return "Please provide both trigger text and an action."
            self.custom_commands[trigger] = action
            self._save_json(self.custom_commands_path, self.custom_commands)
            return f"Saved custom command. Say '{trigger}' to run: {action}"
        
        if command in self.custom_commands:
            action = self.custom_commands[command]
            return self._run_custom_action(action)
        
        return None
    
    def _run_custom_action(self, action):
        action_lower = action.lower().strip()
        
        if action_lower.startswith("say "):
            return action[4:].strip()
        
        if action_lower.startswith("open "):
            result = self.open_app(action_lower)
            if result:
                return result
        
        nested_result = self.handle_advanced_features(action_lower, action, allow_custom=False)
        if nested_result:
            return nested_result
        
        system_result = self.handle_system_control(action_lower)
        if system_result:
            return system_result
        
        return f"Custom command executed, but I couldn't map the action '{action}' to a supported command yet."

    def handle_autonomous_agent_mode(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "autonomous",
                "background job",
                "agent mode",
                "job status",
                "list jobs",
                "cancel job",
                "find cheapest",
            ]
        ):
            # Power-user shorthand.
            if not ("compare" in command and "notify me" in command):
                return None

        if "list jobs" in command or "show jobs" in command or "autonomous jobs" in command:
            return self._list_autonomous_jobs(limit=12)

        status_match = re.search(r"(?:job status|status)\s+(job_[a-z0-9]+)", command, re.IGNORECASE)
        if status_match:
            job = self._find_autonomous_job(status_match.group(1))
            if not job:
                return "I could not find that autonomous job id."
            lines = [
                f"Job {job.get('id')}",
                f"- Status: {job.get('status')}",
                f"- Task: {job.get('task')}",
                f"- Created: {job.get('created_at')}",
            ]
            if job.get("result"):
                summary = job.get("result", {}).get("summary", "")
                if summary:
                    lines.append(f"- Result: {summary}")
            if job.get("error"):
                lines.append(f"- Error: {job.get('error')}")
            return "\n".join(lines)

        cancel_match = re.search(r"(?:cancel|stop)\s+(job_[a-z0-9]+)", command, re.IGNORECASE)
        if cancel_match:
            ok = self._cancel_autonomous_job(cancel_match.group(1))
            if ok:
                return "Autonomous job cancelled."
            return "I could not cancel that job. It may already be finished."

        task_match = re.search(
            r"(?:autonomous(?: task| mode)?|background job|agent mode)\s*(?:for|to|:)?\s*(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        task_text = ""
        if task_match:
            task_text = task_match.group(1).strip()
        elif "find cheapest" in command and "compare" in command:
            task_text = raw_command.strip()
        elif "compare" in command and "notify me" in command:
            task_text = raw_command.strip()

        if not task_text:
            return (
                "Autonomous mode is ready. Try: "
                "'autonomous task find cheapest iPhone, compare, notify me'."
            )

        notify = not any(token in command for token in ["no notify", "without notify"])
        job = self._create_autonomous_job(task_text, notify=notify)
        if not job:
            return "I need a valid task description to start autonomous mode."
        return (
            f"Autonomous job queued: {job.get('id')}\n"
            f"- Task: {job.get('task')}\n"
            "- It is running in background now. Use: list jobs or job status <id>."
        )

    def handle_tool_plugin_system(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "tool system",
                "plugin system",
                "available tools",
                "list tools",
                "auto tool",
                "tool run",
                "use tool",
            ]
        ):
            return None

        if "available tools" in command or "list tools" in command:
            lines = [
                "- weather",
                "- news",
                "- email",
                "- calendar",
                "- web_search",
                "- research",
                "- browser",
                "- csv",
                "- developer",
                "- git",
                "- calculator",
                "- converter",
                "- translation",
                "- world_clock",
                "- notifications",
                "- iot",
                "- vision",
            ]
            return "Tool system ready. Available tools:\n" + "\n".join(lines)

        run_match = re.search(
            r"(?:tool run|use tool)\s+([a-z_]+)\s*(?:for|on|:)?\s*(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if run_match:
            tool_name = run_match.group(1).strip().lower()
            task = run_match.group(2).strip()
            result = self._run_tool(tool_name, task)
            if result.get("ok"):
                return f"Tool '{tool_name}' result:\n{result.get('result')}"
            return f"Tool error: {result.get('error')}"

        auto_match = re.search(
            r"(?:auto tool|tool system)\s*(?:for|to|on|:)?\s*(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if auto_match:
            task = auto_match.group(1).strip()
            selected = self._auto_select_tools(task)
            if not selected:
                return "I could not auto-select tools for that task. Be more specific."
            outputs = []
            for name in selected:
                tool_task = self._derive_tool_task(name, task)
                outcome = self._run_tool(name, tool_task)
                if outcome.get("ok"):
                    outputs.append(f"- {name}: {outcome.get('result')}")
                else:
                    outputs.append(f"- {name}: {outcome.get('error')}")
            return "Auto tool routing finished:\n" + "\n".join(outputs)

        return (
            "Tool system is active. Use: list tools, "
            "'tool run <tool> for <task>', or 'auto tool for <task>'."
        )

    def _extract_decision_options(self, raw_text):
        text = str(raw_text or "").strip()
        # Pattern: "should I choose X or Y"
        match = re.search(r"\bchoose\s+(.+?)\s+or\s+(.+)$", text, re.IGNORECASE)
        if match:
            return match.group(1).strip(), match.group(2).strip()
        # Pattern: "X or Y?"
        match = re.search(r"(.+?)\s+or\s+(.+)", text)
        if match:
            left = match.group(1).strip(" ?.")
            right = match.group(2).strip(" ?.")
            if left and right and len(left) < 160 and len(right) < 160:
                return left, right
        return None, None

    def _create_task_plan(self, objective):
        target = self._sanitize_background_task(objective)
        if not target:
            return ""
        try:
            response = self.chat.send_message(
                "Create a concise, practical plan with numbered steps, dependencies, and risks.\n"
                f"Objective: {target[:2500]}"
            )
            text = response.text.strip() if response and response.text else ""
            if text:
                return text
        except Exception:
            pass
        return (
            f"1) Define clear outcome for: {target}\n"
            "2) Gather required inputs and constraints\n"
            "3) Execute in small milestones\n"
            "4) Validate output quality\n"
            "5) Share completion summary and next actions"
        )

    def _read_document_text(self, path_obj):
        suffix = path_obj.suffix.lower()
        text_like = {
            ".txt",
            ".md",
            ".csv",
            ".json",
            ".yaml",
            ".yml",
            ".py",
            ".js",
            ".ts",
            ".html",
            ".css",
            ".log",
        }
        if suffix in text_like:
            return path_obj.read_text(encoding="utf-8", errors="ignore")[:120000]

        if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}:
            ocr = self._ocr_image(path_obj)
            return (ocr or "")[:80000]

        if suffix == ".pdf":
            check = subprocess.run(["which", "pdftotext"], capture_output=True, text=True)
            if check.returncode == 0:
                with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
                    tmp_path = Path(tmp.name)
                try:
                    run = subprocess.run(
                        ["pdftotext", "-layout", str(path_obj), str(tmp_path)],
                        capture_output=True,
                        text=True,
                        timeout=18,
                    )
                    if run.returncode == 0 and tmp_path.exists():
                        return tmp_path.read_text(encoding="utf-8", errors="ignore")[:120000]
                finally:
                    try:
                        tmp_path.unlink(missing_ok=True)
                    except Exception:
                        pass
            # Fallback preview.
            try:
                return path_obj.read_bytes()[:20000].decode("utf-8", errors="ignore")
            except Exception:
                return ""

        if suffix in {".doc", ".docx"}:
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            try:
                run = subprocess.run(
                    ["textutil", "-convert", "txt", str(path_obj), "-output", str(tmp_path)],
                    capture_output=True,
                    text=True,
                    timeout=18,
                )
                if run.returncode == 0 and tmp_path.exists():
                    return tmp_path.read_text(encoding="utf-8", errors="ignore")[:120000]
            except Exception:
                pass
            finally:
                try:
                    tmp_path.unlink(missing_ok=True)
                except Exception:
                    pass
        return ""

    def handle_ai_brain_upgrades(self, command, raw_command):
        should_i_decision = command.strip().startswith("should i") and " or " in command
        if not any(
            key in command
            for key in [
                "brain upgrade",
                "step by step",
                "task planning",
                "break into steps",
                "plan task",
                "plan this",
                "decision assistant",
                "generate code",
                "code generation",
                "understand file",
                "summarize pdf",
                "analyze document",
            ]
        ) and not should_i_decision:
            return None

        if "brain upgrade" in command and "status" in command:
            return (
                "AI brain upgrades are active:\n"
                "- Multi-step planning\n"
                "- Decision assistant\n"
                "- Code generation/debug support\n"
                "- File understanding for PDF/images/docs\n"
                "- Tool routing and autonomous jobs"
            )

        file_match = re.search(
            r"(?:summarize pdf|understand file|analyze document|analyse document|read document|file understanding)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if file_match:
            path_obj = self._resolve_user_path(file_match.group(1))
            if not path_obj or not path_obj.exists() or not path_obj.is_file():
                return "I could not find that file."
            if not self._is_path_allowed(path_obj):
                return "For safety, file understanding is limited to home/project folders."
            blob = self._read_document_text(path_obj)
            if not blob.strip():
                return (
                    "I could not extract readable text from this file. "
                    "Install OCR/PDF tools for richer extraction."
                )
            try:
                response = self.chat.send_message(
                    "Summarize this file with key points, risks, and action items:\n"
                    f"{blob[:12000]}"
                )
                summary = response.text.strip() if response and response.text else ""
            except Exception:
                summary = ""
            if not summary:
                summary = blob[:1200]
            return f"File understanding for {path_obj}:\n{summary}"

        if any(token in command for token in ["generate code", "code generation", "debug code", "explain code"]):
            delegated = self.handle_developer_mode(command, raw_command)
            if delegated:
                return delegated

        if "decision assistant" in command or should_i_decision:
            left, right = self._extract_decision_options(raw_command)
            if not left or not right:
                return (
                    "Decision assistant is ready. Try: "
                    "'should I choose freelancing or full-time job?'"
                )
            criteria = [
                ("impact", 0.35),
                ("time cost", 0.20),
                ("risk", 0.25),
                ("learning value", 0.20),
            ]
            seed = int(hashlib.sha256(raw_command.encode("utf-8")).hexdigest(), 16)
            rng = random.Random(seed)

            def option_score():
                total = 0.0
                for _, weight in criteria:
                    total += rng.uniform(0.0, 10.0) * weight
                return round(total, 2)

            score_left = option_score()
            score_right = option_score()
            winner = left if score_left >= score_right else right
            return (
                "Decision assistant summary:\n"
                f"- Option A: {left} | score {score_left}/10\n"
                f"- Option B: {right} | score {score_right}/10\n"
                f"- Recommended now: {winner}\n"
                "If you want, I can recalculate with your own weighted criteria."
            )

        plan_match = re.search(
            r"(?:step by step|task planning|break into steps|plan this|plan task)\s*(?:for|to|:)?\s*(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        objective = plan_match.group(1).strip() if plan_match else raw_command.strip()
        plan = self._create_task_plan(objective)
        return f"Execution plan:\n{plan}"

    def handle_voice_emotion_intelligence(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "wake word",
                "voice intelligence",
                "real-time voice",
                "natural speech",
                "emotion detection",
                "synthesize_pakistani_tts",
                "pakistani tts",
                "test tts",
            ]
        ):
            return None

        if "voice intelligence status" in command:
            return (
                "Voice intelligence status:\n"
                f"- Wake word enabled: {bool(self.api_config.get('wake_word_enabled', False))}\n"
                f"- Wake word phrase: {self.api_config.get('wake_word', 'hey aiba')}\n"
                f"- Emotion detection: {bool(self.audio_settings.get('emotion_detection', True))}\n"
                f"- Natural speech style: {self.audio_settings.get('natural_speech_style', 'warm')}"
            )

        if "synthesize_pakistani_tts" in command or "pakistani tts" in command or "test tts" in command:
            probe_text = "This is a quick Pakistani voice synthesis check."
            tts_result = self.synthesize_pakistani_tts(
                text=probe_text,
                preferred_voice=str(self.api_config.get("tts_voice", "")).strip(),
                language=str(self.api_config.get("speech_language", "")).strip(),
            )
            if tts_result.get("ok"):
                return f"TTS ok via {tts_result.get('voice', 'unknown')}"
            detail = str(tts_result.get("error", "")).strip()
            return f"TTS failed: {detail or 'Unknown synthesis error.'}"

        if "emotion detection" in command:
            if self._command_has_any_word(command, ["on", "enable", "start"]):
                self.audio_settings["emotion_detection"] = True
            elif self._command_has_any_word(command, ["off", "disable", "stop"]):
                self.audio_settings["emotion_detection"] = False
            else:
                self.audio_settings["emotion_detection"] = not bool(
                    self.audio_settings.get("emotion_detection", True)
                )
            self._save_json(self.audio_settings_path, self.audio_settings)
            return f"Emotion detection set to {self.audio_settings['emotion_detection']}."

        wake_word_set = re.search(r"set wake word\s+(.+)$", raw_command, re.IGNORECASE)
        if wake_word_set:
            phrase = re.sub(r"\s+", " ", wake_word_set.group(1)).strip().lower()
            if len(phrase) < 3:
                return "Wake word is too short. Example: set wake word hey aiba"
            self.api_config["wake_word"] = phrase[:40]
            self.audio_settings["wake_word"] = phrase[:40]
            self._save_json(self.api_config_path, self.api_config)
            self._save_json(self.audio_settings_path, self.audio_settings)
            return f"Wake word updated to: {self.api_config['wake_word']}"

        if "wake word" in command:
            if self._command_has_any_word(command, ["on", "enable", "start"]):
                self.api_config["wake_word_enabled"] = True
                self.audio_settings["wake_word_enabled"] = True
            elif self._command_has_any_word(command, ["off", "disable", "stop"]):
                self.api_config["wake_word_enabled"] = False
                self.audio_settings["wake_word_enabled"] = False
            else:
                self.api_config["wake_word_enabled"] = not bool(
                    self.api_config.get("wake_word_enabled", False)
                )
                self.audio_settings["wake_word_enabled"] = self.api_config["wake_word_enabled"]
            self._save_json(self.api_config_path, self.api_config)
            self._save_json(self.audio_settings_path, self.audio_settings)
            state = "enabled" if self.api_config["wake_word_enabled"] else "disabled"
            return f"Wake word mode {state}. Current phrase: {self.api_config.get('wake_word', 'hey aiba')}"

        style_match = re.search(
            r"(?:natural speech|speech style)\s+(warm|professional|energetic|calm)",
            command,
        )
        if style_match:
            style = style_match.group(1)
            self.audio_settings["natural_speech_style"] = style
            self._save_json(self.audio_settings_path, self.audio_settings)
            return f"Natural speech style set to {style}."

        if "real-time voice" in command:
            return "Real-time voice conversation is active on voice mode. I now also support optional wake-word gating."

        return "Voice intelligence is active. Use: wake word on/off, set wake word <phrase>, or voice intelligence status."
    
    def handle_calendar(self, command, raw_command):
        calendar_keywords = ["calendar event", "schedule event", "list events", "my events", "calendar"]
        if not any(keyword in command for keyword in calendar_keywords):
            return None
        
        if any(key in command for key in ["list", "show", "read", "what are my", "upcoming"]):
            script = [
                'set outputText to ""',
                'tell application "Calendar"',
                "set nowDate to current date",
                "set endDate to nowDate + (7 * days)",
                "repeat with cal in calendars",
                "set upcomingEvents to (every event of cal whose start date is greater than or equal to nowDate and start date is less than or equal to endDate)",
                "repeat with ev in upcomingEvents",
                'set outputText to outputText & (summary of ev as text) & "||" & (start date of ev as text) & linefeed',
                "end repeat",
                "end repeat",
                "end tell",
                "return outputText",
            ]
            result = self._run_osascript(script)
            if result.returncode == 0:
                lines = [line for line in result.stdout.strip().splitlines() if "||" in line]
                if not lines:
                    return "You have no upcoming events in the next 7 days."
                formatted = []
                for line in lines[:8]:
                    title, start_time = line.split("||", 1)
                    formatted.append(f"- {title.strip()} ({start_time.strip()})")
                return "Upcoming events:\n" + "\n".join(formatted)

            local_lines = self._list_local_calendar_events(days=7, limit=8)
            if self._is_apple_event_permission_error(result):
                opened = self._open_privacy_settings_anchor("Privacy_Calendars")
                intro = (
                    "Calendar access is blocked in macOS, so I used Aiba local calendar events."
                )
                if local_lines:
                    extra = " I also opened Calendar privacy settings." if opened else ""
                    return intro + extra + "\n" + "\n".join(local_lines)
                extra = " I opened Calendar privacy settings for you." if opened else ""
                return intro + extra + " No upcoming local events in the next 7 days."

            if local_lines:
                return "Using Aiba local calendar events:\n" + "\n".join(local_lines)
            return "Using Aiba local calendar. No upcoming events in the next 7 days."
        
        if any(key in command for key in ["create", "add", "schedule"]):
            title_match = re.search(
                r"(?:called|named|titled)\s+(.+?)(?:\s+(?:on|at|for|tomorrow|today)\b|$)",
                raw_command,
                re.IGNORECASE,
            )
            title = title_match.group(1).strip() if title_match else ""
            if not title:
                cleaned = re.sub(
                    r"\b(create|add|schedule|calendar|event|on|at|for|tomorrow|today)\b",
                    "",
                    raw_command,
                    flags=re.IGNORECASE,
                ).strip(" .")
                title = cleaned if cleaned else "New Event"
            
            start_dt, end_dt = self._parse_event_datetime(command)
            start_string = start_dt.strftime("%A, %B %d, %Y at %I:%M:%S %p")
            end_string = end_dt.strftime("%A, %B %d, %Y at %I:%M:%S %p")
            title_escaped = self._escape_applescript_text(title)
            
            script = [
                f'set startDate to date "{start_string}"',
                f'set endDate to date "{end_string}"',
                'tell application "Calendar"',
                "set targetCalendar to first calendar",
                f'set newEvent to make new event at end of events of targetCalendar with properties {{summary:"{title_escaped}", start date:startDate, end date:endDate}}',
                "end tell",
            ]
            
            reminder_match = re.search(r"remind(?:er)?\s*(?:me)?\s*(\d+)\s*(minutes?|mins?)\s*before", command)
            if reminder_match:
                minutes_before = int(reminder_match.group(1))
                if minutes_before > 0:
                    script.insert(-1, f'tell application "Calendar" to tell newEvent to make new display alarm at end of display alarms with properties {{trigger interval:-{minutes_before}}}')
            
            result = self._run_osascript(script)
            if result.returncode == 0:
                return f"Calendar event created: {title} at {start_dt.strftime('%Y-%m-%d %I:%M %p')}."

            saved = self._save_local_calendar_event(
                title=title,
                start_dt=start_dt,
                end_dt=end_dt,
                source="calendar_fallback",
            )
            if self._is_apple_event_permission_error(result):
                opened = self._open_privacy_settings_anchor("Privacy_Calendars")
                extra = " I opened Calendar privacy settings for quick approval." if opened else ""
                return (
                    f"Calendar permission is blocked, so I saved this event in Aiba local calendar: "
                    f"{saved.get('title')} at {start_dt.strftime('%Y-%m-%d %I:%M %p')}."
                    + extra
                )
            return (
                "Saved the event in Aiba local calendar: "
                f"{saved.get('title')} at {start_dt.strftime('%Y-%m-%d %I:%M %p')}."
            )
        
        return None
    
    def handle_music_control(self, command, raw_command):
        has_music_context = any(
            word in command
            for word in ["music", "spotify", "apple music", "itunes", "song", "playlist", "track"]
        )
        has_music_action = any(
            word in command
            for word in ["play", "pause", "resume", "next", "skip", "previous", "shuffle", "stop music"]
        )
        if not (has_music_context and has_music_action):
            return None
        
        target_app = "Spotify" if "spotify" in command else "Music"
        
        if "shuffle" in command:
            if target_app == "Music":
                script = [
                    'tell application "Music"',
                    "activate",
                    "set shuffle enabled to true",
                    "play",
                    "end tell",
                ]
            else:
                script = [
                    'tell application "Spotify"',
                    "activate",
                    "play",
                    "end tell",
                ]
            self._run_osascript(script)
            return f"Shuffle enabled in {target_app}."
        
        if any(k in command for k in ["play", "resume"]):
            if target_app == "Music":
                self._run_osascript(['tell application "Music" to play'])
            else:
                self._run_osascript(['tell application "Spotify" to play'])
            return f"Playing music in {target_app}."
        
        if "pause" in command or "stop music" in command:
            if target_app == "Music":
                self._run_osascript(['tell application "Music" to pause'])
            else:
                self._run_osascript(['tell application "Spotify" to pause'])
            return f"Paused {target_app}."
        
        if any(k in command for k in ["next", "skip"]):
            if target_app == "Music":
                self._run_osascript(['tell application "Music" to next track'])
            else:
                self._run_osascript(['tell application "Spotify" to next track'])
            return f"Skipped to the next track in {target_app}."
        
        if "previous" in command or "back track" in command:
            if target_app == "Music":
                self._run_osascript(['tell application "Music" to previous track'])
            else:
                self._run_osascript(['tell application "Spotify" to previous track'])
            return f"Playing previous track in {target_app}."
        
        return None
    
    def handle_timer_alarm(self, command, raw_command):
        if "timer" in command and any(k in command for k in ["set", "start", "create"]):
            total_seconds = self._extract_duration_seconds(command)
            if total_seconds <= 0:
                return "Please tell me a valid timer duration, like 10 minutes or 30 seconds."
            self._schedule_notification_after_delay(total_seconds, f"Timer finished ({raw_command})")
            return f"Timer started for {total_seconds} seconds."
        
        if "alarm" in command and any(k in command for k in ["set", "create", "add"]):
            alarm_time = self._extract_alarm_datetime(command)
            if not alarm_time:
                return "Please specify alarm time clearly, for example: set alarm at 7:30 am."
            label_match = re.search(r"(?:for|called|named)\s+(.+)$", raw_command, re.IGNORECASE)
            label = label_match.group(1).strip() if label_match else "Wake up"
            if self._schedule_alarm(alarm_time, label):
                return f"Alarm set for {alarm_time.strftime('%Y-%m-%d %I:%M %p')}."
            return "I couldn't set that alarm because the time appears to be in the past."
        
        if "list alarms" in command or "show alarms" in command:
            self._clear_expired_alarms()
            if not self.pending_alarms:
                return "You have no active alarms."
            lines = []
            for alarm in self.pending_alarms[:10]:
                try:
                    when = datetime.fromisoformat(alarm["time"]).strftime("%Y-%m-%d %I:%M %p")
                except Exception:
                    when = alarm.get("time", "unknown")
                lines.append(f"- {alarm.get('label', 'Alarm')} at {when}")
            return "Active alarms:\n" + "\n".join(lines)
        
        return None
    
    def _weather_code_to_text(self, code):
        weather_codes = {
            0: "clear sky",
            1: "mainly clear",
            2: "partly cloudy",
            3: "overcast",
            45: "foggy",
            48: "depositing rime fog",
            51: "light drizzle",
            53: "moderate drizzle",
            55: "dense drizzle",
            61: "slight rain",
            63: "moderate rain",
            65: "heavy rain",
            71: "slight snow",
            73: "moderate snow",
            75: "heavy snow",
            80: "rain showers",
            81: "moderate rain showers",
            82: "violent rain showers",
            95: "thunderstorm",
            96: "thunderstorm with hail",
            99: "heavy thunderstorm with hail",
        }
        return weather_codes.get(code, "unknown conditions")

    def _weather_code_to_text_urdu(self, code):
        weather_codes_urdu = {
            0: "آسمان صاف ہے",
            1: "زیادہ تر صاف موسم ہے",
            2: "جزوی ابر آلود موسم ہے",
            3: "مکمل ابر آلود موسم ہے",
            45: "دھند ہے",
            48: "شدید کہر ہے",
            51: "ہلکی بوندا باندی ہے",
            53: "درمیانی بوندا باندی ہے",
            55: "گہری بوندا باندی ہے",
            61: "ہلکی بارش ہے",
            63: "درمیانی بارش ہے",
            65: "تیز بارش ہے",
            71: "ہلکی برف باری ہے",
            73: "درمیانی برف باری ہے",
            75: "شدید برف باری ہے",
            80: "بارش کے چھینٹے ہیں",
            81: "درمیانے بارش کے چھینٹے ہیں",
            82: "تیز بارش کے چھینٹے ہیں",
            95: "گرج چمک کے ساتھ بارش ہے",
            96: "اولوں کے ساتھ گرج چمک ہے",
            99: "شدید گرج چمک اور اولے ہیں",
        }
        return weather_codes_urdu.get(code, "موسمی صورتحال واضح نہیں ہے")
    
    def handle_weather(self, command, raw_command):
        command = str(command or "").strip().lower()
        raw_command = str(raw_command or "").strip()
        normalized_weather_command = re.sub(r"\bwhether\b", "weather", command)
        if (
            "weather" not in normalized_weather_command
            and not any(k in normalized_weather_command for k in ["temperature", "hot", "cold", "raining", "mausam", "mosam"])
        ):
            return None

        wants_urdu = (
            self._active_chat_language_code(raw_command) == "ur"
            or self._normalize_speech_language_code(str(self.api_config.get("speech_language", "en"))).split("-")[0] == "ur"
        )
        city = self._extract_city(raw_command)
        try:
            geo_query = urllib.parse.quote(city)
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={geo_query}&count=1"
            geo_data = self._fetch_json(geo_url)
            if not geo_data.get("results"):
                if wants_urdu:
                    return f"مجھے '{city}' کی جگہ نہیں ملی۔ براہ کرم شہر کا نام دوبارہ بتائیں۔"
                return f"I couldn't find weather location '{city}'."
            place = geo_data["results"][0]
            lat = place["latitude"]
            lon = place["longitude"]
            weather_url = (
                "https://api.open-meteo.com/v1/forecast"
                f"?latitude={lat}&longitude={lon}"
                "&current_weather=true"
                "&hourly=relativehumidity_2m"
                "&timezone=auto"
            )
            weather = self._fetch_json(weather_url)
            current = weather.get("current_weather", {})
            temp = current.get("temperature")
            wind = current.get("windspeed")
            code = current.get("weathercode")
            description = self._weather_code_to_text(code)
            description_urdu = self._weather_code_to_text_urdu(code)
            city_name = place.get("name", city)
            country = place.get("country", "")
            if wants_urdu:
                return (
                    f"{city_name}، {country} میں اس وقت درجہ حرارت {temp} ڈگری سینٹی گریڈ ہے، "
                    f"{description_urdu}، اور ہوا کی رفتار {wind} کلومیٹر فی گھنٹہ ہے۔"
                )
            return (
                f"Current weather in {city_name}, {country}: "
                f"{temp}°C, {description}, wind {wind} km/h."
            )
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
            if wants_urdu:
                return f"فی الحال میں لائیو موسم حاصل نہیں کر سکی۔ خرابی: {e}"
            return f"I couldn't fetch live weather right now. Error: {e}"
    
    def handle_news(self, command, raw_command):
        if "news" not in command and "headline" not in command:
            return None
        
        feeds = {
            "BBC": "https://feeds.bbci.co.uk/news/rss.xml",
            "Reuters": "https://feeds.reuters.com/reuters/topNews",
            "NPR": "https://feeds.npr.org/1001/rss.xml",
        }
        
        items = []
        for source, url in feeds.items():
            try:
                xml_text = self._fetch_text(url)
                root = ET.fromstring(xml_text)
                channel = root.find("channel")
                if channel is None:
                    continue
                first_item = channel.find("item")
                if first_item is None:
                    continue
                title_node = first_item.find("title")
                if title_node is not None and title_node.text:
                    items.append(f"- {source}: {title_node.text.strip()}")
            except Exception:
                continue
        
        if not items:
            return "I couldn't fetch news headlines right now."
        return "Latest headlines:\n" + "\n".join(items[:6])
    
    def handle_email(self, command, raw_command):
        if "email" not in command and "mail" not in command:
            return None
        if "send" not in command and "compose" not in command:
            return None
        
        email_match = re.search(r"to\s+([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", raw_command)
        recipient = email_match.group(1) if email_match else None
        
        subject_match = re.search(r"subject\s+(.+?)(?:\s+body\s+|\s+message\s+|$)", raw_command, re.IGNORECASE)
        body_match = re.search(r"(?:body|message|saying|that)\s+(.+)$", raw_command, re.IGNORECASE)
        subject = subject_match.group(1).strip() if subject_match else "Message from Aiba"
        body = body_match.group(1).strip() if body_match else "Hi,\n\nSent via Aiba."
        
        subject = self._escape_applescript_text(subject)
        body = self._escape_applescript_text(body)
        
        if not recipient:
            self._run_osascript(['tell application "Mail" to activate'])
            return "I opened Mail. Please tell me the recipient email address like: send email to name@example.com."
        
        recipient = self._escape_applescript_text(recipient)
        script = [
            'tell application "Mail"',
            "activate",
            f'set newMessage to make new outgoing message with properties {{subject:"{subject}", content:"{body}" & return & return, visible:true}}',
            "tell newMessage",
            f'make new to recipient at end of to recipients with properties {{address:"{recipient}"}}',
            "send",
            "end tell",
            "end tell",
        ]
        result = self._run_osascript(script)
        if result.returncode != 0:
            return "I couldn't send the email. Please check Mail permissions and account setup."
        return f"Email sent to {recipient}."
    
    def _strip_html(self, html_text):
        text = re.sub(r"<br\s*/?>", "\n", html_text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", "", text)
        return text.strip()
    
    def handle_notes(self, command, raw_command):
        if "knowledge base" in command or command.startswith("kb ") or "voice note" in command:
            return None
        if "note" not in command and "notes" not in command:
            return None
        
        is_quick_note = bool(re.match(r"^\s*note\s+.+", raw_command, re.IGNORECASE))
        if any(k in command for k in ["create", "add", "write", "make"]) or is_quick_note:
            title_match = re.search(
                r"(?:called|named|title)\s+(.+?)(?:\s+(?:with|saying|that)\b|$)",
                raw_command,
                re.IGNORECASE,
            )
            body_match = re.search(r"(?:with|saying|that)\s+(.+)$", raw_command, re.IGNORECASE)
            title = title_match.group(1).strip() if title_match else f"Note {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            if is_quick_note:
                body = re.sub(r"^\s*note\s+", "", raw_command, flags=re.IGNORECASE).strip()
            else:
                body = body_match.group(1).strip() if body_match else raw_command
            title = self._escape_applescript_text(title)
            body = self._escape_applescript_text(body)
            
            script = [
                'tell application "Notes"',
                "set targetAccount to first account",
                "set targetFolder to first folder of targetAccount",
                f'make new note at targetFolder with properties {{name:"{title}", body:"{body}"}}',
                "end tell",
            ]
            result = self._run_osascript(script)
            if result.returncode != 0:
                return "I couldn't create the note. Please allow Notes automation permissions."
            return f"Created note: {title}."
        
        if any(k in command for k in ["read", "show", "list"]):
            script = [
                'set outText to ""',
                'tell application "Notes"',
                "set targetAccount to first account",
                "set targetFolder to first folder of targetAccount",
                "set noteList to notes of targetFolder",
                "set noteCount to count of noteList",
                "if noteCount is 0 then return outText",
                "set maxCount to 5",
                "if noteCount < maxCount then set maxCount to noteCount",
                "repeat with i from 1 to maxCount",
                "set thisNote to item i of noteList",
                'set outText to outText & (name of thisNote as text) & "||" & (body of thisNote as text) & linefeed',
                "end repeat",
                "end tell",
                "return outText",
            ]
            result = self._run_osascript(script)
            if result.returncode != 0:
                return "I couldn't read Notes right now."
            rows = [line for line in result.stdout.strip().splitlines() if "||" in line]
            if not rows:
                return "No notes found."
            lines = []
            for row in rows:
                title, body = row.split("||", 1)
                plain = self._strip_html(body)
                preview = plain[:90] + ("..." if len(plain) > 90 else "")
                lines.append(f"- {title.strip()}: {preview}")
            return "Recent notes:\n" + "\n".join(lines)
        
        return None
    
    def handle_clipboard(self, command, raw_command):
        if "clipboard" not in command and "snippet" not in command and "copy snippet" not in command:
            return None
        
        if "read clipboard" in command or command.strip() == "clipboard":
            result = subprocess.run(["pbpaste"], capture_output=True, text=True)
            content = result.stdout.strip()
            if not content:
                return "Clipboard is currently empty."
            return f"Clipboard content: {content[:500]}"
        
        write_clip_match = re.search(
            r"(?:write|set|copy)\s+(?:to\s+)?clipboard\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if write_clip_match:
            text = write_clip_match.group(1).strip()
            subprocess.run(["pbcopy"], input=text, text=True)
            self._log_activity("write_clipboard", text[:80])
            return "Clipboard updated."
        
        save_clip_match = re.search(r"save clipboard(?: as)?\s+(.+)$", raw_command, re.IGNORECASE)
        if save_clip_match:
            name = save_clip_match.group(1).strip().lower()
            clip = subprocess.run(["pbpaste"], capture_output=True, text=True).stdout.strip()
            if not clip:
                return "Clipboard is empty, nothing to save."
            self.clipboard_snippets[name] = {
                "text": clip,
                "saved_at": datetime.now().isoformat(),
                "uses": self.clipboard_snippets.get(name, {}).get("uses", 0),
            }
            self._save_json(self.clipboard_path, self.clipboard_snippets)
            return f"Saved clipboard as snippet '{name}'."
        
        save_text_match = re.search(r"save snippet\s+(.+?)\s*(?:as|=)\s*(.+)$", raw_command, re.IGNORECASE)
        if save_text_match:
            name = save_text_match.group(1).strip().lower()
            text_value = save_text_match.group(2).strip()
            self.clipboard_snippets[name] = {
                "text": text_value,
                "saved_at": datetime.now().isoformat(),
                "uses": self.clipboard_snippets.get(name, {}).get("uses", 0),
            }
            self._save_json(self.clipboard_path, self.clipboard_snippets)
            return f"Saved snippet '{name}'."
        
        if "list snippets" in command:
            if not self.clipboard_snippets:
                return "No saved snippets yet."
            ordered = sorted(
                self.clipboard_snippets.items(),
                key=lambda item: item[1].get("uses", 0),
                reverse=True,
            )
            lines = [f"- {name} (used {data.get('uses', 0)}x)" for name, data in ordered[:20]]
            return "Saved snippets:\n" + "\n".join(lines)
        
        copy_match = re.search(r"(?:copy|use)\s+snippet\s+(.+)$", command)
        if copy_match:
            name = copy_match.group(1).strip().lower()
            entry = self.clipboard_snippets.get(name)
            if not entry:
                return f"I couldn't find snippet '{name}'."
            subprocess.run(["pbcopy"], input=entry.get("text", ""), text=True)
            entry["uses"] = int(entry.get("uses", 0)) + 1
            self._save_json(self.clipboard_path, self.clipboard_snippets)
            return f"Snippet '{name}' copied to clipboard."
        
        return None
    
    def _fetch_currency_rate(self, from_currency, to_currency):
        url = f"https://open.er-api.com/v6/latest/{urllib.parse.quote(from_currency)}"
        data = self._fetch_json(url)
        rates = data.get("rates", {})
        return rates.get(to_currency)
    
    def _convert_unit(self, value, from_unit, to_unit):
        distance_to_meter = {
            "m": 1.0,
            "meter": 1.0,
            "meters": 1.0,
            "km": 1000.0,
            "kilometer": 1000.0,
            "kilometers": 1000.0,
            "cm": 0.01,
            "mm": 0.001,
            "mile": 1609.344,
            "miles": 1609.344,
            "ft": 0.3048,
            "foot": 0.3048,
            "feet": 0.3048,
            "inch": 0.0254,
            "inches": 0.0254,
        }
        weight_to_kg = {
            "kg": 1.0,
            "kilogram": 1.0,
            "kilograms": 1.0,
            "g": 0.001,
            "gram": 0.001,
            "grams": 0.001,
            "mg": 0.000001,
            "lb": 0.45359237,
            "lbs": 0.45359237,
            "pound": 0.45359237,
            "pounds": 0.45359237,
            "oz": 0.0283495231,
            "ounce": 0.0283495231,
            "ounces": 0.0283495231,
        }
        
        f = from_unit.lower()
        t = to_unit.lower()
        
        temp_units = {"c", "celsius", "f", "fahrenheit", "k", "kelvin"}
        if f in temp_units and t in temp_units:
            if f in {"c", "celsius"}:
                c = value
            elif f in {"f", "fahrenheit"}:
                c = (value - 32) * 5 / 9
            else:
                c = value - 273.15
            if t in {"c", "celsius"}:
                return c
            if t in {"f", "fahrenheit"}:
                return (c * 9 / 5) + 32
            return c + 273.15
        
        if f in distance_to_meter and t in distance_to_meter:
            meters = value * distance_to_meter[f]
            return meters / distance_to_meter[t]
        
        if f in weight_to_kg and t in weight_to_kg:
            kgs = value * weight_to_kg[f]
            return kgs / weight_to_kg[t]
        
        return None
    
    def handle_converter(self, command, raw_command):
        if "convert" not in command:
            return None
        
        currency_match = re.search(
            r"convert\s+(\d+(?:\.\d+)?)\s+([A-Za-z]{3})\s+(?:to|into)\s+([A-Za-z]{3})",
            raw_command,
            re.IGNORECASE,
        )
        if currency_match:
            amount = float(currency_match.group(1))
            from_currency = currency_match.group(2).upper()
            to_currency = currency_match.group(3).upper()
            try:
                rate = self._fetch_currency_rate(from_currency, to_currency)
                if not rate:
                    return "I couldn't get that currency rate right now."
                converted = amount * float(rate)
                return f"{amount:.2f} {from_currency} = {converted:.2f} {to_currency}."
            except Exception as e:
                return f"Currency conversion failed: {e}"
        
        unit_match = re.search(
            r"convert\s+(-?\d+(?:\.\d+)?)\s+([A-Za-z]+)\s+(?:to|into)\s+([A-Za-z]+)",
            raw_command,
            re.IGNORECASE,
        )
        if unit_match:
            value = float(unit_match.group(1))
            from_unit = unit_match.group(2)
            to_unit = unit_match.group(3)
            converted = self._convert_unit(value, from_unit, to_unit)
            if converted is None:
                return "I can convert currencies, temperature, distance, and weight units."
            return f"{value:g} {from_unit} = {converted:.4g} {to_unit}."
        
        return "Try conversion like: convert 100 USD to LKR or convert 5 miles to km."
    
    def handle_dictionary(self, command, raw_command):
        if "define" not in command and "dictionary" not in command and "meaning of" not in command:
            return None
        
        word_match = re.search(r"(?:define|meaning of)\s+([A-Za-z\-']+)", raw_command, re.IGNORECASE)
        if not word_match:
            return "Tell me a word to define, like: define resilience."
        
        word = word_match.group(1).lower()
        try:
            url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(word)}"
            data = self._fetch_json(url)
            if not isinstance(data, list) or not data:
                return f"I couldn't find a definition for '{word}'."
            meanings = data[0].get("meanings", [])
            if not meanings:
                return f"I couldn't find a definition for '{word}'."
            definition = None
            part_of_speech = ""
            for meaning in meanings:
                defs = meaning.get("definitions", [])
                if defs:
                    definition = defs[0].get("definition")
                    part_of_speech = meaning.get("partOfSpeech", "")
                    break
            if not definition:
                return f"I couldn't find a clear definition for '{word}'."
            if part_of_speech:
                return f"{word} ({part_of_speech}): {definition}"
            return f"{word}: {definition}"
        except Exception as e:
            return f"I couldn't fetch dictionary data right now: {e}"
    
    def handle_jokes_quotes(self, command, raw_command):
        if "joke" in command:
            jokes = [
                "Why do programmers prefer dark mode? Because light attracts bugs.",
                "I told my computer I needed a break, and now it keeps sending me KitKat ads.",
                "Why was the JavaScript developer sad? Because he didn't know how to 'null' his feelings.",
                "Why did the developer go broke? Because he used up all his cache.",
            ]
            return random.choice(jokes)
        
        if "quote" in command or "motivation" in command or "inspire" in command:
            quotes = [
                "Discipline beats motivation when motivation is low.",
                "Small progress every day compounds into big results.",
                "Consistency is a superpower when nobody is watching.",
                "You do not need perfect conditions to start; you need to start.",
            ]
            return random.choice(quotes)
        
        return None
    
    def handle_ip_address(self, command, raw_command):
        if "ip address" not in command and command.strip() not in {"ip", "my ip"}:
            return None
        
        local_ip = "unknown"
        public_ip = "unknown"
        try:
            local_ip = subprocess.run(
                ["ipconfig", "getifaddr", "en0"],
                capture_output=True,
                text=True,
            ).stdout.strip() or "unknown"
        except Exception:
            pass
        
        try:
            public_ip = self._fetch_text("https://api.ipify.org").strip()
        except Exception:
            pass
        
        return f"Local IP: {local_ip}. Public IP: {public_ip}."
    
    def handle_window_management(self, command, raw_command):
        if not any(k in command for k in ["window", "minimize", "maximize", "move window", "resize window"]):
            return None
        
        if "minimize" in command:
            script = [
                'tell application "System Events"',
                "set frontApp to first application process whose frontmost is true",
                "tell front window of frontApp to set value of attribute \"AXMinimized\" to true",
                "end tell",
            ]
            result = self._run_osascript(script)
            if result.returncode == 0:
                return "Front window minimized."

            permission_blocked = self._is_apple_event_permission_error(result)
            opened = self._open_privacy_settings_anchor("Privacy_Accessibility") if permission_blocked else False
            front_app = self._get_front_app_name()
            if front_app:
                escaped_app = self._escape_applescript_text(front_app)
                compat_result = self._run_osascript(
                    [
                        f'tell application "{escaped_app}" to activate',
                        "try",
                        "set miniaturized of front window to true",
                        "end try",
                    ]
                )
                if compat_result.returncode == 0:
                    suffix = " I opened Accessibility settings." if opened else ""
                    return f"Front window minimized in compatibility mode for {front_app}." + suffix
            subprocess.run(["open", "-a", "Finder"], capture_output=True, text=True)
            suffix = " I opened Accessibility settings for full control." if opened else ""
            return "Front app moved to background as minimize fallback." + suffix
        
        if "maximize" in command or "zoom" in command:
            script = [
                'tell application "System Events"',
                "set frontApp to first application process whose frontmost is true",
                "tell front window of frontApp to perform action \"AXZoomWindow\"",
                "end tell",
            ]
            result = self._run_osascript(script)
            if result.returncode == 0:
                return "Front window maximized."

            permission_blocked = self._is_apple_event_permission_error(result)
            opened = self._open_privacy_settings_anchor("Privacy_Accessibility") if permission_blocked else False
            front_app = self._get_front_app_name()
            if front_app and self._activate_application(front_app):
                suffix = " I opened Accessibility settings for advanced resize control." if opened else ""
                return f"Brought {front_app} to front as maximize fallback." + suffix
            suffix = " I opened Accessibility settings for advanced resize control." if opened else ""
            return "Focused the active app as maximize fallback." + suffix
        
        move_match = re.search(r"move window(?: to)?\s*(-?\d+)\s*,?\s*(-?\d+)", command)
        if move_match:
            x = int(move_match.group(1))
            y = int(move_match.group(2))
            script = [
                'tell application "System Events"',
                "set frontApp to first application process whose frontmost is true",
                f"set position of front window of frontApp to {{{x}, {y}}}",
                "end tell",
            ]
            result = self._run_osascript(script)
            if result.returncode == 0:
                return f"Moved front window to ({x}, {y})."
            if self._is_apple_event_permission_error(result):
                opened = self._open_privacy_settings_anchor("Privacy_Accessibility")
                suffix = " I opened Accessibility settings." if opened else ""
                return f"Accessibility permission is required for precise window move to ({x}, {y})." + suffix
            return "Window move command ran into a temporary system issue."
        
        return None
    
    def handle_app_switcher(self, command, raw_command):
        if "switch to" not in command and "change app to" not in command:
            return None
        
        match = re.search(r"(?:switch to|change app to)\s+(.+)$", raw_command, re.IGNORECASE)
        if not match:
            return "Tell me which app to switch to."
        app_name = match.group(1).strip()
        app_name_escaped = self._escape_applescript_text(app_name)
        result = self._run_osascript([f'tell application "{app_name_escaped}" to activate'])
        if result.returncode != 0:
            return f"I couldn't switch to {app_name}."
        return f"Switched to {app_name}."
    
    def handle_keyboard_typing(self, command, raw_command):
        normalized = str(command or "").strip().lower()
        if normalized in {"type", "typing"}:
            return "Tell me what text you want me to type."
        if "type " not in command and "typing " not in command:
            return None
        
        match = re.search(r"(?:type|typing)\s+(.+)$", raw_command, re.IGNORECASE)
        if not match:
            return "Tell me what text you want me to type."
        text_to_type = match.group(1).strip()
        escaped = self._escape_applescript_text(text_to_type)
        script = [
            'tell application "System Events"',
            f'keystroke "{escaped}"',
            "end tell",
        ]
        result = self._run_osascript(script)
        if result.returncode != 0:
            return "I couldn't type that text. Please allow Accessibility access."
        return "Typed the requested text."
    
    def handle_file_search(self, command, raw_command):
        if "find file" not in command and "search file" not in command and "locate file" not in command:
            return None
        
        pattern_match = re.search(
            r"(?:find|search|locate)\s+file\s+(?:named\s+)?(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if not pattern_match:
            return "Tell me the file name to search for, like: find file report.pdf"
        
        pattern = pattern_match.group(1).strip()
        result = subprocess.run(
            ["mdfind", f"kMDItemFSName == '*{pattern}*'cd"],
            capture_output=True,
            text=True,
        )
        paths = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if not paths:
            return f"No files found matching '{pattern}'."
        preview = "\n".join(f"- {path}" for path in paths[:10])
        return f"Found {len(paths)} matching files:\n{preview}"

    def handle_codebase_content_search(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "search code for",
                "find in files",
                "search in files",
                "grep for",
                "code search",
            ]
        ):
            return None

        usage = (
            "Use: search code for \"query\" in <folder>, "
            "or find in files <query>."
        )
        query = ""
        scope_text = ""
        patterns = [
            r'(?:search code for|find in files|search in files|grep for|code search)\s+"([^"]+)"(?:\s+in\s+(.+))?$',
            r"(?:search code for|find in files|search in files|grep for|code search)\s+'([^']+)'(?:\s+in\s+(.+))?$",
            r"(?:search code for|find in files|search in files|grep for|code search)\s+(.+?)(?:\s+in\s+(.+))?$",
        ]
        for pattern in patterns:
            match = re.search(pattern, raw_command, re.IGNORECASE)
            if match:
                query = (match.group(1) or "").strip()
                scope_text = (match.group(2) or "").strip()
                break

        query = query.strip().strip('"').strip("'")
        if not query:
            return usage

        search_root = self.workspace_root
        if scope_text:
            resolved = self._resolve_user_path(scope_text)
            if not resolved or not resolved.exists() or not resolved.is_dir():
                return "I couldn't find that folder to search."
            if not self._is_path_allowed(resolved):
                return "For safety, I can search only inside your home or project folders."
            search_root = resolved

        rg_check = subprocess.run(["which", "rg"], capture_output=True, text=True)
        if rg_check.returncode == 0:
            cmd = [
                "rg",
                "--line-number",
                "--no-heading",
                "--color",
                "never",
                "--max-count",
                "40",
                "--glob",
                "!.git",
                "-F",
                query,
                str(search_root),
            ]
        else:
            cmd = [
                "grep",
                "-RIn",
                "-m",
                "40",
                "--exclude-dir=.git",
                query,
                str(search_root),
            ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode not in {0, 1}:
            detail = (result.stderr or "").strip() or "unknown search error"
            return f"Code search failed: {detail}"

        lines = [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]
        if not lines:
            return f"No matches found for '{query}' in {search_root}."

        preview = [f"- {line[:220]}" for line in lines[:12]]
        return (
            f"Found {len(lines)} matches for '{query}' in {search_root}:\n"
            + "\n".join(preview)
        )
    
    def handle_memory_commands(self, command, raw_command):
        remember_match = re.search(r"(?:remember that|remember this)\s+(.+)$", raw_command, re.IGNORECASE)
        if remember_match:
            fact = remember_match.group(1).strip()
            if not fact:
                return "Tell me what you want me to remember."
            self.memory_facts.append({
                "fact": fact,
                "timestamp": datetime.now().isoformat(),
            })
            self.memory_facts = self.memory_facts[-200:]
            self._save_json(self.memory_facts_path, self.memory_facts)
            return "Saved. I will remember that."
        
        if "what do you remember" in command or "show memory" in command:
            if not self.memory_facts:
                return "I don't have saved memory facts yet."
            lines = [f"- {item.get('fact', '')}" for item in self.memory_facts[-10:]]
            return "Here is what I remember:\n" + "\n".join(lines)
        
        if "clear memory" in command:
            self.memory_facts = []
            self._save_json(self.memory_facts_path, self.memory_facts)
            return "Memory facts cleared."
        
        return None
    
    def handle_roleplay(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "roleplay",
                "role play",
                "act as",
                "stay in character",
                "stop roleplay",
                "disable roleplay",
            ]
        ):
            return None
        
        if "stop roleplay" in command or "disable roleplay" in command:
            self.clear_roleplay()
            return "Roleplay mode disabled. Back to your normal Aiba."
        
        status_checks = ["roleplay status", "current roleplay", "who are you roleplaying"]
        if any(phrase in command for phrase in status_checks):
            if self.roleplay.get("enabled"):
                persona = self.roleplay.get("persona", "")
                style = self.roleplay.get("style", "natural")
                return f"Roleplay is active as: {persona}. Style: {style}."
            return "Roleplay is currently off."
        
        roleplay_match = re.search(
            r"(?:roleplay as|role play as|act as)\s+(.+?)(?:\s+style\s+(.+))?$",
            raw_command,
            re.IGNORECASE,
        )
        if roleplay_match:
            persona = roleplay_match.group(1).strip()
            style = roleplay_match.group(2).strip() if roleplay_match.group(2) else "natural"
            self.set_roleplay(persona, style=style)
            return f"Roleplay enabled. I will respond as {persona} with a {style} style."
        
        if "roleplay" in command:
            return "Use: roleplay as <character> style <tone>, or say stop roleplay."
        
        return None
    
    def _resolve_user_path(self, raw_path):
        path_text = raw_path.strip().strip('"').strip("'")
        if not path_text:
            return None
        if path_text.lower().startswith("desktop/"):
            path_obj = Path.home() / path_text
        elif path_text.lower().startswith("documents/"):
            path_obj = Path.home() / path_text
        else:
            path_obj = Path(path_text).expanduser()
            if not path_obj.is_absolute():
                path_obj = self.workspace_root / path_obj
        return path_obj.resolve()
    
    def _is_path_allowed(self, path_obj):
        if not path_obj:
            return False
        allowed_roots = [Path.home().resolve(), self.workspace_root.resolve()]
        for root in allowed_roots:
            if str(path_obj).startswith(str(root)):
                return True
        return False
    
    def _safe_math_eval(self, expression):
        allowed_functions = {
            "sqrt": math.sqrt,
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "log": math.log,
            "log10": math.log10,
            "abs": abs,
            "round": round,
            "ceil": math.ceil,
            "floor": math.floor,
            "pi": math.pi,
            "e": math.e,
        }
        
        operators = {
            ast.Add: lambda a, b: a + b,
            ast.Sub: lambda a, b: a - b,
            ast.Mult: lambda a, b: a * b,
            ast.Div: lambda a, b: a / b,
            ast.FloorDiv: lambda a, b: a // b,
            ast.Mod: lambda a, b: a % b,
            ast.Pow: lambda a, b: a ** b,
        }
        unary_operators = {
            ast.UAdd: lambda a: +a,
            ast.USub: lambda a: -a,
        }
        
        def eval_node(node):
            if isinstance(node, ast.Expression):
                return eval_node(node.body)
            if isinstance(node, ast.Constant):
                if isinstance(node.value, (int, float)):
                    return node.value
                raise ValueError("Only numeric constants are allowed.")
            if isinstance(node, ast.BinOp):
                op_type = type(node.op)
                if op_type not in operators:
                    raise ValueError("Unsupported operator.")
                return operators[op_type](eval_node(node.left), eval_node(node.right))
            if isinstance(node, ast.UnaryOp):
                op_type = type(node.op)
                if op_type not in unary_operators:
                    raise ValueError("Unsupported unary operator.")
                return unary_operators[op_type](eval_node(node.operand))
            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name):
                    raise ValueError("Only direct function calls are allowed.")
                func_name = node.func.id
                if func_name not in allowed_functions:
                    raise ValueError(f"Function '{func_name}' is not allowed.")
                args = [eval_node(arg) for arg in node.args]
                return allowed_functions[func_name](*args)
            if isinstance(node, ast.Name):
                if node.id in allowed_functions and isinstance(allowed_functions[node.id], (int, float)):
                    return allowed_functions[node.id]
                raise ValueError(f"Name '{node.id}' is not allowed.")
            raise ValueError("Unsupported expression.")
        
        tree = ast.parse(expression, mode="eval")
        return eval_node(tree)
    
    def _duckduckgo_search(self, query):
        url = (
            "https://api.duckduckgo.com/"
            f"?q={urllib.parse.quote(query)}&format=json&no_html=1&skip_disambig=1"
        )
        data = self._fetch_json(url)
        results = []
        
        abstract = data.get("AbstractText", "").strip()
        abstract_url = data.get("AbstractURL", "").strip()
        if abstract:
            results.append({"text": abstract, "url": abstract_url or "DuckDuckGo"})
        
        def pull_topics(topics):
            for item in topics:
                if "Text" in item:
                    results.append(
                        {
                            "text": item.get("Text", ""),
                            "url": item.get("FirstURL", "DuckDuckGo"),
                        }
                    )
                elif "Topics" in item:
                    pull_topics(item["Topics"])
        
        pull_topics(data.get("RelatedTopics", []))
        
        if not results:
            wiki_url = (
                "https://en.wikipedia.org/w/api.php"
                f"?action=opensearch&search={urllib.parse.quote(query)}&limit=8&namespace=0&format=json"
            )
            try:
                wiki_data = self._fetch_json(wiki_url)
                titles = wiki_data[1] if len(wiki_data) > 1 else []
                descriptions = wiki_data[2] if len(wiki_data) > 2 else []
                links = wiki_data[3] if len(wiki_data) > 3 else []
                for title, desc, link in zip(titles, descriptions, links):
                    text = f"{title}: {desc}" if desc else title
                    results.append({"text": text, "url": link})
            except Exception:
                pass
        
        return results[:12]
    
    def _language_to_code(self, language_name):
        normalized = re.sub(r"[^a-z\-\s]", " ", str(language_name or "").lower())
        normalized = re.sub(r"\s+", " ", normalized).strip()
        normalized = re.sub(r"\b(language|lang|please|aiba)\b", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        normalized = re.sub(r"^(in|using|to)\s+", "", normalized)
        if not normalized:
            return None

        aliases = {
            "urudu": "urdu",
            "urdoo": "urdu",
            "urdhu": "urdu",
            "urduu": "urdu",
            "urdu pakistani": "urdu",
            "pakistani urdu": "urdu",
            "hindi urdu": "urdu",
            "ebnglish": "english",
            "englihs": "english",
            "englsh": "english",
            "inglish": "english",
            "eng": "en",
        }
        normalized = aliases.get(normalized, normalized)

        language_map = self._supported_language_map()
        if normalized in language_map:
            return language_map[normalized]
        if re.fullmatch(r"[a-z]{2}(?:-[a-z]{2})?", normalized):
            return self._normalize_speech_language_code(normalized)
        if len(normalized) >= 4:
            names = [name for name in language_map.keys() if name != "auto"]
            close = difflib.get_close_matches(normalized, names, n=1, cutoff=0.80)
            if close:
                return language_map.get(close[0])
        return None

    def _closest_supported_language_name(self, language_name):
        normalized = re.sub(r"[^a-z\-\s]", " ", str(language_name or "").lower())
        normalized = re.sub(r"\s+", " ", normalized).strip()
        if len(normalized) < 4:
            return ""
        names = [name for name in self._supported_language_map().keys() if name != "auto"]
        close = difflib.get_close_matches(normalized, names, n=1, cutoff=0.80)
        return close[0] if close else ""

    def _language_display_name_from_code(self, code):
        normalized_code = self._normalize_speech_language_code(code)
        language_map = self._supported_language_map()
        matches = [name for name, value in language_map.items() if value == normalized_code and name != "auto"]
        if not matches:
            return normalized_code
        primary = sorted(matches, key=lambda name: (len(name), name))[0]
        return primary.title()

    def _supported_speech_switch_codes(self):
        return {"en", "ur"}
    
    def handle_file_operations(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "create file",
                "read file",
                "delete file",
                "create folder",
                "delete folder",
                "remove folder",
                "list files",
            ]
        ):
            return None
        
        create_file_match = re.search(
            r"(?:create|make)\s+file\s+(.+?)(?:\s+with\s+content\s+(.+))?$",
            raw_command,
            re.IGNORECASE,
        )
        if create_file_match:
            path_obj = self._resolve_user_path(create_file_match.group(1))
            if not path_obj or not self._is_path_allowed(path_obj):
                return "For safety, I can create files only in your home or project folders."
            content = (create_file_match.group(2) or "").strip()
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            path_obj.write_text(content, encoding="utf-8")
            self._log_activity("create_file", str(path_obj))
            return f"Created file: {path_obj}"
        
        read_file_match = re.search(r"(?:read|show)\s+file\s+(.+)$", raw_command, re.IGNORECASE)
        if read_file_match:
            path_obj = self._resolve_user_path(read_file_match.group(1))
            if not path_obj or not path_obj.exists() or not path_obj.is_file():
                return "I couldn't find that file."
            if not self._is_path_allowed(path_obj):
                return "For safety, I can read files only from your home or project folders."
            text = path_obj.read_text(encoding="utf-8", errors="ignore")
            preview = text[:2500]
            self._log_activity("read_file", str(path_obj))
            return f"File content from {path_obj}:\n{preview}"
        
        delete_file_match = re.search(r"(?:delete|remove)\s+file\s+(.+)$", raw_command, re.IGNORECASE)
        if delete_file_match:
            if self.security.get("level", "user") not in {"admin", "owner"}:
                return "Delete operations require admin security level. Say: set security level admin."
            path_obj = self._resolve_user_path(delete_file_match.group(1))
            if not path_obj or not path_obj.exists() or not path_obj.is_file():
                return "I couldn't find that file to delete."
            if not self._is_path_allowed(path_obj):
                return "For safety, deleting outside your home/project folders is blocked."
            path_obj.unlink()
            self._log_activity("delete_file", str(path_obj))
            return f"Deleted file: {path_obj}"
        
        create_folder_match = re.search(r"(?:create|make)\s+folder\s+(.+)$", raw_command, re.IGNORECASE)
        if create_folder_match:
            path_obj = self._resolve_user_path(create_folder_match.group(1))
            if not path_obj or not self._is_path_allowed(path_obj):
                return "For safety, I can create folders only in your home or project folders."
            path_obj.mkdir(parents=True, exist_ok=True)
            self._log_activity("create_folder", str(path_obj))
            return f"Created folder: {path_obj}"
        
        delete_folder_match = re.search(
            r"(?:delete|remove)\s+folder\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if delete_folder_match:
            if self.security.get("level", "user") not in {"admin", "owner"}:
                return "Delete operations require admin security level. Say: set security level admin."
            path_obj = self._resolve_user_path(delete_folder_match.group(1))
            if not path_obj or not path_obj.exists() or not path_obj.is_dir():
                return "I couldn't find that folder."
            if not self._is_path_allowed(path_obj):
                return "For safety, deleting outside your home/project folders is blocked."
            if any(path_obj.iterdir()):
                return "That folder is not empty. Clear it manually first, then try again."
            path_obj.rmdir()
            self._log_activity("delete_folder", str(path_obj))
            return f"Deleted folder: {path_obj}"
        
        list_files_match = re.search(r"list files(?: in)?\s+(.+)$", raw_command, re.IGNORECASE)
        if list_files_match:
            path_obj = self._resolve_user_path(list_files_match.group(1))
            if not path_obj or not path_obj.exists() or not path_obj.is_dir():
                return "I couldn't find that folder to list files."
            if not self._is_path_allowed(path_obj):
                return "For safety, listing outside home/project folders is blocked."
            items = sorted(item.name for item in path_obj.iterdir())
            if not items:
                return f"No files in {path_obj}"
            return f"Files in {path_obj}:\n" + "\n".join(f"- {name}" for name in items[:50])
        
        return None
    
    def handle_calculator(self, command, raw_command):
        if not any(token in command for token in ["calculate", "math", "solve", "what is "]):
            return None
        
        expression_match = re.search(
            r"(?:calculate|math|solve|what is)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if not expression_match:
            return None
        
        expression = (
            expression_match.group(1)
            .replace("^", "**")
            .replace("x", "*")
            .replace("÷", "/")
            .strip(" ?")
        )
        if not re.search(r"[0-9]", expression):
            return None
        
        try:
            value = self._safe_math_eval(expression)
            return f"Result: {value}"
        except Exception as e:
            return f"I couldn't evaluate that expression safely: {e}"
    
    def handle_web_search(self, command, raw_command):
        if "search file" in command:
            return None
        if not any(key in command for key in ["web search", "search web", "search for", "look up"]):
            return None
        
        query_match = re.search(
            r"(?:web search|search web|search for|look up)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if not query_match:
            return "Tell me what to search for."
        query = query_match.group(1).strip()
        if not query:
            return "Tell me what to search for."
        
        try:
            results = self._duckduckgo_search(query)
            if not results:
                url = f"https://duckduckgo.com/?q={urllib.parse.quote(query)}"
                os.system(f'open "{url}"')
                return f"I opened browser search for: {query}"
            lines = []
            for item in results[:5]:
                text = item.get("text", "").strip()
                url = item.get("url", "").strip()
                if text:
                    lines.append(f"- {text} ({url})")
            return "Web search results:\n" + "\n".join(lines)
        except Exception as e:
            return f"Web search failed: {e}"

    def handle_language_preferences(self, command, raw_command):
        has_language_verb = bool(re.search(r"\b(speak|talk|respond|reply)\b", command))
        if self._is_natural_conversation_style_request(raw_command):
            speech_code = self._apply_normal_voice_recovery_mode(raw_command)
            if speech_code == "ur":
                return "ٹھیک ہے، میں اب نارمل اور قدرتی انداز میں انسانوں جیسی بات کروں گی۔"
            return "Okay. I will speak in a normal, natural human style, and voice is reset."

        # Support direct Urdu-script language switch requests.
        if self._is_urdu_script_text(raw_command):
            raw_urdu = str(raw_command or "").strip()
            wants_switch = bool(re.search(r"(بات|بول|جواب|زبان)", raw_urdu))
            if wants_switch and re.search(r"(اردو|اُردو)", raw_urdu):
                return self._set_speech_language_preference("ur")
            if wants_switch and re.search(r"(انگریزی|انگلش|english)", raw_urdu, re.IGNORECASE):
                return self._set_speech_language_preference("en")

        if not any(
            token in command
            for token in [
                "speak in",
                "talk in",
                "respond in",
                "reply in",
                "set language",
                "voice language",
                "speech language",
                "language list",
                "supported languages",
                "auto language",
                "auto detect language",
                "how many languages",
                "what languages",
                "which languages",
                "can you speak",
                "do you speak",
                "urdu aati",
                "english aati",
            ]
        ) and not has_language_verb:
            return None

        language_map = self._supported_language_map()
        supported_codes = self._supported_speech_switch_codes()

        if (
            "language list" in command
            or "supported languages" in command
            or "how many languages" in command
            or "what languages" in command
            or "which languages" in command
        ):
            return (
                "Voice language switching currently supports 2 languages: English and Urdu. "
                "Use: speak in english, speak in urdu, or auto language on."
            )

        if re.search(r"\burdu\b", command) and re.search(r"\b(aati|ati|bol|samajh)\b", command):
            return "Yes. I can speak Urdu. Say: speak in urdu."
        if re.search(r"\benglish\b", command) and re.search(r"\b(aati|ati|bol|samajh)\b", command):
            return "Yes. I can speak English. Say: speak in english."

        if "auto language" in command or "auto detect language" in command:
            enable = any(word in command for word in ["on", "enable", "start", "true"])
            disable = any(word in command for word in ["off", "disable", "stop", "false"])
            if enable:
                self.api_config["speech_language"] = "auto"
                self.api_config["auto_language_detection"] = True
                self.api_config["recognition_language"] = "en-us"
                self._save_json(self.api_config_path, self.api_config)
                return "Auto language detection is enabled for speaking."
            if disable:
                self.api_config["auto_language_detection"] = False
                self.api_config["recognition_language"] = "en-us"
                self._save_json(self.api_config_path, self.api_config)
                return "Auto language detection is disabled. Current fixed speech language remains active."
            state = bool(self.api_config.get("auto_language_detection", True))
            return f"Auto language detection is currently {'enabled' if state else 'disabled'}."

        language_match = re.search(
            r"(?:speak|talk|respond|reply)\s+(?:in|using)\s+([a-zA-Z\-\s]+)$",
            raw_command,
            re.IGNORECASE,
        )
        if not language_match:
            language_match = re.search(
                r"(?:set|change)\s+(?:voice\s+)?language(?:\s+to)?\s+([a-zA-Z\-\s]+)$",
                raw_command,
                re.IGNORECASE,
            )
        if not language_match:
            language_match = re.search(
                r"(?:voice|speech)\s+language\s+([a-zA-Z\-\s]+)$",
                raw_command,
                re.IGNORECASE,
            )
        if not language_match:
            language_match = re.search(
                r"(?:can\s+you\s+|do\s+you\s+)?(?:please\s+)?(?:speak|talk|respond|reply)\s+([a-zA-Z\-\s]+)$",
                raw_command,
                re.IGNORECASE,
            )

        if not language_match:
            if has_language_verb:
                # "speak normally like a human" is style intent, not language-switch intent.
                return None
            return (
                "Use: speak in english, speak in urdu, "
                "or auto language on."
            )

        language_name = language_match.group(1).strip().lower()
        is_capability_question = bool(
            re.search(
                r"^\s*(?:can|do)\s+you\s+(?:please\s+)?(?:speak|talk|respond|reply)\b",
                raw_command,
                re.IGNORECASE,
            )
        )
        if is_capability_question:
            capability_code = self._language_to_code(language_name)
            if capability_code:
                normalized_capability_code = self._normalize_speech_language_code(capability_code)
                capability_root = normalized_capability_code.split("-")[0]
                if capability_root in supported_codes:
                    name = self._language_display_name_from_code(normalized_capability_code)
                    return f"Yes. I can speak {name}. Say: speak in {name.lower()}."
            return (
                "For voice language switching, I currently support English and Urdu. "
                "Use: speak in english or speak in urdu."
            )

        if language_name in {"default", "auto", "automatic"}:
            self.api_config["speech_language"] = "auto"
            self.api_config["auto_language_detection"] = True
            self.api_config["recognition_language"] = "en-us"
            self._enforce_locked_voice_profile("en")
            self._save_json(self.api_config_path, self.api_config)
            return "Speech language set to auto detection."

        code = self._language_to_code(language_name)
        if not code:
            suggestion = self._closest_supported_language_name(language_name)
            if suggestion:
                return (
                    f"I couldn't match '{language_name}'. Did you mean '{suggestion}'? "
                    f"Try: speak in {suggestion}."
                )
            return "I don't recognize that language yet. Say 'supported languages' to see examples."

        normalized_code = self._normalize_speech_language_code(code)
        code_root = normalized_code.split("-")[0]
        if code_root not in supported_codes:
            return (
                "Speech language switching is currently available for English and Urdu only. "
                "Use: speak in english or speak in urdu."
            )

        code = normalized_code
        self.api_config["speech_language"] = code
        self.api_config["auto_language_detection"] = False
        self.api_config["recognition_language"] = self._speech_to_recognition_language(code)
        self._enforce_locked_voice_profile(code)
        self._save_json(self.api_config_path, self.api_config)
        if code == "ur":
            return "ٹھیک ہے، اب میں اردو میں بات کروں گی۔"
        return "Done. I will speak in English now."
    
    def handle_translation(self, command, raw_command):
        if "translate" not in command:
            return None
        
        full_match = re.search(
            r"translate\s+(.+?)\s+from\s+([a-zA-Z\-]+)\s+to\s+([a-zA-Z\-]+)$",
            raw_command,
            re.IGNORECASE,
        )
        short_match = re.search(
            r"translate\s+(.+?)\s+to\s+([a-zA-Z\-]+)$",
            raw_command,
            re.IGNORECASE,
        )
        
        text = ""
        source_code = "auto"
        target_code = None
        
        if full_match:
            text = full_match.group(1).strip().strip('"')
            source_code = self._language_to_code(full_match.group(2)) or "auto"
            target_code = self._language_to_code(full_match.group(3))
        elif short_match:
            text = short_match.group(1).strip().strip('"')
            target_code = self._language_to_code(short_match.group(2))
        
        if not text or not target_code:
            return "Try: translate hello to urdu, or translate bonjour from french to english."
        
        translated_text = self._translate_text(text, source_code=source_code, target_code=target_code)
        if not translated_text:
            return "Translation failed."
        wants_urdu = (
            self._active_chat_language_code(raw_command) == "ur"
            or self._normalize_speech_language_code(str(self.api_config.get("speech_language", "en"))).split("-")[0] == "ur"
        )
        if wants_urdu:
            return f"ترجمہ: {translated_text}"
        return f"Translation: {translated_text}"
    
    def handle_world_clock(self, command, raw_command):
        if (
            ("what time" in command and "time in " not in command)
            or re.fullmatch(r"(?:the\s+)?time(?:\s+now)?", str(command or "").strip())
            or "current time" in command
        ):
            return f"Local time: {datetime.now().strftime('%Y-%m-%d %I:%M:%S %p')}"
        if not any(key in command for key in ["world clock", "time in "]):
            return None
        
        city_match = re.search(r"time in\s+([a-zA-Z][a-zA-Z\s\-']+)$", raw_command, re.IGNORECASE)
        if not city_match and "world clock" in command:
            return f"Local time: {datetime.now().strftime('%Y-%m-%d %I:%M:%S %p')}"
        if not city_match:
            return None
        
        city = city_match.group(1).strip()
        try:
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(city)}&count=1"
            geo_data = self._fetch_json(geo_url)
            if not geo_data.get("results"):
                return f"I couldn't find that city for world clock: {city}"
            place = geo_data["results"][0]
            timezone_name = place.get("timezone")
            if not timezone_name:
                return f"I couldn't resolve timezone for {city}."
            now_tz = datetime.now(ZoneInfo(timezone_name))
            return (
                f"Time in {place.get('name', city)}, {place.get('country', '')}: "
                f"{now_tz.strftime('%Y-%m-%d %I:%M:%S %p')} ({timezone_name})"
            )
        except Exception as e:
            return f"World clock failed: {e}"
    
    def handle_desktop_notifications(self, command, raw_command):
        if not any(key in command for key in ["notify me", "notification", "show notification"]):
            return None
        
        if "in " in command and any(unit in command for unit in ["minute", "second", "hour"]):
            delay = self._extract_duration_seconds(command)
            if delay > 0:
                note_text_match = re.search(r"(?:notify me|notification)\s+(.+?)\s+in\s+\d+", raw_command, re.IGNORECASE)
                note_text = note_text_match.group(1).strip() if note_text_match else "Scheduled notification"
                self._schedule_notification_after_delay(delay, note_text)
                self._log_activity("schedule_notification", note_text)
                return f"Scheduled notification in {delay} seconds."
        
        text_match = re.search(r"(?:notify me|show notification|notification)\s+(.+)$", raw_command, re.IGNORECASE)
        text = text_match.group(1).strip() if text_match else "Notification from Aiba"
        safe = self._escape_applescript_text(text)
        self._run_osascript([f'display notification "{safe}" with title "Aiba"'])
        self._log_activity("notification", text)
        return "Notification sent."

    def _is_voice_clip_command(self, command):
        text = str(command or "").strip().lower()
        if not text:
            return False

        has_clip_keyword = bool(
            re.search(r"\b(voice clip|voice message|audio clip)\b", text)
        )
        has_action = bool(
            re.search(r"\b(send|share|post|drop|create|make|prepare|set)\b", text)
        )
        has_payload_hint = bool(
            re.search(r"\b(say|says|saying|that|text)\b", text)
        )
        has_target_app = bool(self._extract_voice_clip_target_app(text))

        if has_clip_keyword and (has_action or has_payload_hint or has_target_app):
            return True
        if re.search(r"\b(send|share)\s+(?:a\s+)?voice note\b", text):
            return True
        if "voice note to" in text and has_target_app:
            return True
        return False

    def _looks_like_feature_command_text(self, text):
        normalized = re.sub(r"\s+", " ", str(text or "").strip().lower())
        if not normalized:
            return False

        command_prefixes = [
            "list alarms",
            "show alarms",
            "set alarm",
            "set timer",
            "start timer",
            "weather",
            "time in",
            "world clock",
            "news",
            "send email",
            "list notes",
            "show notes",
            "create note",
            "note ",
            "list voice notes",
            "show voice notes",
            "voice note",
            "list snippets",
            "save snippet",
            "clipboard",
            "copy snippet",
            "list files",
            "open file",
            "read file",
            "calculate",
            "convert",
            "translate",
            "speak in",
            "set language",
            "search web",
            "define ",
            "show notification",
            "notify me",
            "minimize window",
            "maximize window",
            "switch to",
            "change app to",
            "type",
            "typing",
            "find file",
            "search file",
            "locate file",
            "search code for",
            "vision mode",
            "browser automation",
            "research ",
            "kb ",
            "autonomous task",
            "list tools",
            "code interpreter",
            "brain upgrade",
            "understand file",
            "developer mode",
            "git ",
            "analyze csv",
            "list workflows",
            "security status",
            "list devices",
            "set tone",
            "voice intelligence",
            "multi-agent",
            "autopilot",
            "planning last month",
            "roleplay",
        ]
        for prefix in command_prefixes:
            if normalized == prefix or normalized.startswith(prefix + " "):
                return True
        return False

    def _set_pending_voice_clip_request(self, app_alias=None, auto_send=True):
        self.pending_voice_clip_request = {
            "app_alias": str(app_alias or "").strip().lower(),
            "auto_send": bool(auto_send),
            "created_at": time.time(),
        }

    def _clear_pending_voice_clip_request(self):
        self.pending_voice_clip_request = None

    def _normalize_followup_voice_clip_text(self, raw_text):
        text = str(raw_text or "").strip()
        if not text:
            return ""
        quoted = re.search(r'"([^"]+)"', text)
        if not quoted:
            quoted = re.search(r"'([^']+)'", text)
        if quoted:
            text = quoted.group(1)
        text = re.sub(
            r"^\s*(?:i\s+)?(?:it\s+)?(?:saying|say|says|that|text|message)\s*(?:is|:)?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        return re.sub(r"\s+", " ", text).strip(" .,:-")

    def _handle_pending_voice_clip_follow_up(self, command, raw_command):
        pending = self.pending_voice_clip_request
        if not pending:
            return None

        if (time.time() - float(pending.get("created_at", 0))) > 180:
            self._clear_pending_voice_clip_request()
            return None

        lowered = str(command or "").strip().lower()
        raw = str(raw_command or "").strip()
        if not raw:
            return None

        if re.search(r"\b(cancel|stop|nevermind|never mind|forget it)\b", lowered):
            self._clear_pending_voice_clip_request()
            return "Okay, cancelled the voice clip request."

        if self._is_voice_clip_command(lowered):
            return None

        if self._looks_like_feature_command_text(raw):
            # User issued another command instead of follow-up message text.
            self._clear_pending_voice_clip_request()
            return None

        clip_text = self._normalize_followup_voice_clip_text(raw)
        if not clip_text:
            return "I am waiting for the voice message text."

        app_alias = pending.get("app_alias") or None
        auto_send = bool(pending.get("auto_send", True))
        self._clear_pending_voice_clip_request()
        return self._execute_voice_clip_send(
            clip_text,
            app_alias=app_alias,
            auto_send=auto_send,
        )

    def _finalize_voice_clip_text(self, text, app_alias=None):
        cleaned = re.sub(r"\s+", " ", str(text or "")).strip(" .,:-")
        if not cleaned:
            return ""

        if app_alias:
            cleaned = re.sub(
                rf"\b(to|on|in|via|for)\s+(?:the\s+)?{re.escape(app_alias)}\b",
                " ",
                cleaned,
                flags=re.IGNORECASE,
            )
            cleaned = re.sub(rf"\b{re.escape(app_alias)}\b", " ", cleaned, flags=re.IGNORECASE)

        cleaned = re.sub(r"\bthat\s+says?\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b(i\s+)?say\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"^\s*(?:to|for|on|in|via|that)\s+", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,:-")
        return cleaned

    def _chat_app_aliases(self):
        return {
            "whatsapp business": {"launch": "whatsapp business", "activate": "WhatsApp"},
            "whatsapp": {"launch": "whatsapp", "activate": "WhatsApp"},
            "whats app": {"launch": "whatsapp", "activate": "WhatsApp"},
            "what's app": {"launch": "whatsapp", "activate": "WhatsApp"},
            "watsapp": {"launch": "whatsapp", "activate": "WhatsApp"},
            "whatsap": {"launch": "whatsapp", "activate": "WhatsApp"},
            "telegram": {"launch": "telegram", "activate": "Telegram"},
            "signal": {"launch": "signal", "activate": "Signal"},
            "discord": {"launch": "discord", "activate": "Discord"},
            "slack": {"launch": "slack", "activate": "Slack"},
            "microsoft teams": {"launch": "microsoft teams", "activate": "Microsoft Teams"},
            "teams": {"launch": "teams", "activate": "Microsoft Teams"},
            "imessage": {"launch": "messages", "activate": "Messages"},
            "messages": {"launch": "messages", "activate": "Messages"},
            "messenger": {"launch": "messenger", "activate": "Messenger"},
            "instagram": {"launch": "instagram", "activate": "Instagram"},
            "wechat": {"launch": "wechat", "activate": "WeChat"},
            "line": {"launch": "line", "activate": "Line"},
            "viber": {"launch": "viber", "activate": "Viber"},
            "kakaotalk": {"launch": "kakaotalk", "activate": "KakaoTalk"},
            "kakao": {"launch": "kakaotalk", "activate": "KakaoTalk"},
            "snapchat": {"launch": "snapchat", "activate": "Snapchat"},
            "tiktok": {"launch": "tiktok", "activate": "TikTok"},
        }

    def _extract_voice_clip_target_app(self, command):
        aliases = self._chat_app_aliases()
        for alias in sorted(aliases.keys(), key=len, reverse=True):
            if re.search(rf"\b{re.escape(alias)}\b", command):
                return alias
        return None

    def _extract_voice_clip_message(self, command, raw_command, app_alias):
        quoted = re.search(r'"([^"]+)"', raw_command)
        if not quoted:
            quoted = re.search(r"'([^']+)'", raw_command)
        if quoted:
            return self._finalize_voice_clip_text(quoted.group(1), app_alias=app_alias)

        marker_match = re.search(
            r"(?:saying|that\s+says|that\s+say|says|say|text|message is)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if marker_match:
            return self._finalize_voice_clip_text(marker_match.group(1), app_alias=app_alias)

        cleaned = raw_command
        cleaned = re.sub(r"^\s*aiba[\s,:-]*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(
            r"\b(send|share|post|drop|create|make|prepare|set)\b",
            " ",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"\b(a\s+)?(voice clip|voice message|audio clip|voice note)\b",
            " ",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\b(by|using)\s+(aiba|your)\s+voice\b", " ", cleaned, flags=re.IGNORECASE)
        if app_alias:
            cleaned = re.sub(
                rf"\b(to|on|in|via|for)\s+(?:the\s+)?{re.escape(app_alias)}\b",
                " ",
                cleaned,
                flags=re.IGNORECASE,
            )
        cleaned = self._finalize_voice_clip_text(cleaned, app_alias=app_alias)
        if cleaned.lower() in {"send", "share", "voice clip", "voice message", "audio clip", "voice note"}:
            return ""
        return cleaned

    def _generate_ai_voice_clip_file(self, text):
        clean_text = re.sub(r"\s+", " ", str(text or "")).strip()
        if not clean_text:
            return {"ok": False, "error": "Missing voice clip text."}
        if len(clean_text) > 320:
            clean_text = clean_text[:320]

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        tts_result = self.synthesize_pakistani_tts(
            clean_text,
            preferred_voice=str(self.api_config.get("tts_voice", "")).strip(),
            language=str(self.api_config.get("speech_language", "")).strip(),
        )
        if tts_result.get("ok") and tts_result.get("audio_bytes"):
            clip_path = self.voice_clips_dir / f"aiba_voice_clip_{timestamp}.mp3"
            clip_path.write_bytes(tts_result.get("audio_bytes", b""))
            return {
                "ok": True,
                "path": clip_path,
                "engine": f"pakistani_tts:{tts_result.get('voice', 'unknown')}",
            }

        fallback_path = self.voice_clips_dir / f"aiba_voice_clip_{timestamp}.aiff"
        configured_voice = str(self.api_config.get("macos_fallback_voice", "Lekha")).strip() or "Lekha"
        deduped_voices = []
        for voice_name in [configured_voice, "Lekha", "Piya", "Geeta", "Vani", "Soumya", "Amira", "Samantha"]:
            clean_name = str(voice_name or "").strip()
            if not clean_name:
                continue
            if self._is_disallowed_male_voice_name(clean_name):
                continue
            if clean_name not in deduped_voices:
                deduped_voices.append(clean_name)

        say_result = None
        used_say_voice = ""
        say_attempts = deduped_voices
        for voice_name in say_attempts:
            say_cmd = ["say", "-v", voice_name, "-o", str(fallback_path), clean_text]
            say_result = subprocess.run(say_cmd, capture_output=True, text=True)
            if say_result.returncode == 0:
                used_say_voice = voice_name
                break

        if fallback_path.exists() and fallback_path.stat().st_size > 0:
            engine_name = f"macos_say:{used_say_voice}" if used_say_voice else "macos_say:default"
            return {"ok": True, "path": fallback_path, "engine": engine_name}

        detail = ""
        if tts_result.get("error"):
            detail = tts_result.get("error")
        if say_result and say_result.stderr.strip():
            detail = f"{detail}; {say_result.stderr.strip()}".strip("; ")
        return {
            "ok": False,
            "error": "I could not generate the voice clip audio.",
            "detail": detail or "Unknown speech synthesis failure.",
        }

    def _activate_chat_app_for_voice_clip(self, app_alias):
        if not app_alias:
            return {
                "ok": True,
                "target_label": "current front chat app",
                "launch_result": None,
            }

        aliases = self._chat_app_aliases()
        entry = aliases.get(app_alias, {"launch": app_alias, "activate": app_alias.title()})
        launch_key = entry.get("launch", app_alias)
        activate_app = entry.get("activate", "")

        launch_result = self.open_app(f"open {launch_key}")
        time.sleep(1.0)

        if activate_app:
            escaped_name = self._escape_applescript_text(activate_app)
            self._run_osascript([f'tell application "{escaped_name}" to activate'])
            time.sleep(0.4)

        return {
            "ok": True,
            "target_label": app_alias,
            "launch_result": launch_result,
        }

    def _paste_voice_clip_and_send(self, clip_path, auto_send=True):
        escaped_path = self._escape_applescript_text(str(clip_path))
        script = [
            f'tell application "Finder" to set the clipboard to (POSIX file "{escaped_path}")',
            "delay 0.2",
            'tell application "System Events"',
            'keystroke "v" using {command down}',
            "delay 0.8",
        ]
        if auto_send:
            script.append("key code 36")
        script.append("end tell")
        result = self._run_osascript(script)
        if result.returncode != 0:
            return False, (
                "I generated the clip but could not paste/send it automatically. "
                "Please allow Accessibility + Automation permissions for Terminal/Python."
            )
        return True, "Voice clip pasted and sent."

    def _execute_voice_clip_send(self, clip_text, app_alias=None, auto_send=True):
        generated = self._generate_ai_voice_clip_file(clip_text)
        if not generated.get("ok"):
            detail = generated.get("detail", "")
            if detail:
                return f"{generated.get('error', 'Voice clip generation failed.')} ({detail})"
            return generated.get("error", "Voice clip generation failed.")

        clip_path = generated.get("path")
        engine = generated.get("engine", "unknown")
        if not clip_path:
            return "Voice clip was generated but file path is missing."

        target_info = self._activate_chat_app_for_voice_clip(app_alias)

        if not auto_send:
            self._log_activity("voice_clip_created", str(clip_path))
            launch_note = target_info.get("launch_result")
            if launch_note:
                action_note = "I opened your target chat app. Paste it in chat with Cmd+V."
            else:
                action_note = "Paste it in your chat app with Cmd+V."
            return (
                f"Voice clip created with {engine}: {clip_path}\n"
                f"{action_note}"
            )

        sent_ok, sent_msg = self._paste_voice_clip_and_send(clip_path, auto_send=True)
        self._log_activity("voice_clip_send", f"{target_info.get('target_label', 'front')}::{clip_path}")
        if sent_ok:
            launch_note = target_info.get("launch_result")
            if launch_note:
                return (
                    f"{sent_msg} Target: {target_info.get('target_label')}.\n"
                    f"Generated by {engine}. {launch_note}"
                )
            return f"{sent_msg} Target: {target_info.get('target_label')}. Generated by {engine}."
        return f"{sent_msg}\nClip file saved at: {clip_path}"

    def handle_chat_voice_clip_sender(self, command, raw_command):
        trigger = self._is_voice_clip_command(command)
        if not trigger:
            self._clear_pending_voice_clip_request()
            return None

        auto_send = not bool(
            re.search(r"\b(create|prepare|make)\b", command)
        )

        app_alias = self._extract_voice_clip_target_app(command)
        clip_text = self._extract_voice_clip_message(command, raw_command, app_alias)
        if not clip_text:
            self._set_pending_voice_clip_request(app_alias=app_alias, auto_send=auto_send)
            return (
                "Tell me the voice message text. Example: "
                "send voice clip to whatsapp saying I will reach in 10 minutes. "
                "You can also reply now with only the message text."
            )
        self._clear_pending_voice_clip_request()
        return self._execute_voice_clip_send(
            clip_text,
            app_alias=app_alias,
            auto_send=auto_send,
        )
    
    def handle_voice_notes(self, command, raw_command):
        if any(
            phrase in command
            for phrase in ["send voice note", "share voice note", "voice note to", "voice message to"]
        ):
            return None
        if not any(token in command for token in ["voice note", "audio note", "automation voice note"]):
            return None
        
        if "list voice notes" in command or "show voice notes" in command:
            if not self.voice_notes:
                return "You have no saved voice notes."
            lines = []
            for idx, note in enumerate(self.voice_notes[-15:], start=1):
                lines.append(f"{idx}. {note.get('text', '')} ({note.get('created_at', '')})")
            return "Voice notes:\n" + "\n".join(lines)
        
        delete_match = re.search(r"(?:delete|remove)\s+voice note\s+(\d+)", command)
        if delete_match:
            index = int(delete_match.group(1)) - 1
            if index < 0 or index >= len(self.voice_notes):
                return "Invalid voice note number."
            removed = self.voice_notes.pop(index)
            self._save_json(self.voice_notes_path, self.voice_notes)
            self._log_activity("delete_voice_note", removed.get("text", ""))
            return "Voice note deleted."
        
        note_text_match = re.search(
            r"(?:voice note|automation voice note|audio note)\s*(?:that|:)?\s*(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        note_text = note_text_match.group(1).strip() if note_text_match else ""
        if not note_text:
            return "Tell me the content after 'voice note'."
        
        note = {
            "text": note_text,
            "created_at": datetime.now().isoformat(),
        }
        self.voice_notes.append(note)
        self.voice_notes = self.voice_notes[-500:]
        self._save_json(self.voice_notes_path, self.voice_notes)
        self._log_activity("create_voice_note", note_text)
        return "Voice note saved."
    
    def _capture_screen_image(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        image_path = self.data_dir / f"screen_{timestamp}.png"
        subprocess.run(["screencapture", "-x", str(image_path)])
        return image_path
    
    def _front_app_context(self):
        script = [
            'tell application "System Events"',
            "set frontApp to name of first process whose frontmost is true",
            'set frontTitle to ""',
            "try",
            "set frontTitle to name of front window of first process whose frontmost is true",
            "end try",
            'return frontApp & "||" & frontTitle',
            "end tell",
        ]
        result = self._run_osascript(script)
        if result.returncode != 0:
            return {"app": "Unknown", "window": ""}
        parts = result.stdout.strip().split("||", 1)
        return {
            "app": parts[0].strip() if parts else "Unknown",
            "window": parts[1].strip() if len(parts) > 1 else "",
        }
    
    def _ocr_image(self, image_path):
        check = subprocess.run(["which", "tesseract"], capture_output=True, text=True)
        if check.returncode == 0:
            result = subprocess.run(
                ["tesseract", str(image_path), "stdout"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                text = result.stdout.strip()
                if text:
                    return text
        return self._ocr_image_with_macos_vision(image_path)

    def _ocr_image_with_macos_vision(self, image_path):
        script = [
            'use framework "Foundation"',
            'use framework "Vision"',
            "use scripting additions",
            "on run argv",
            "if (count of argv) is 0 then return \"\"",
            "set imagePath to item 1 of argv",
            "set imageURL to current application's NSURL's fileURLWithPath:imagePath",
            "set imageData to current application's NSData's dataWithContentsOfURL:imageURL",
            "if imageData is missing value then return \"\"",
            "set imageRequestHandler to current application's VNImageRequestHandler's alloc()'s initWithData:imageData options:(missing value)",
            "set textRequest to current application's VNRecognizeTextRequest's alloc()'s init()",
            "textRequest's setRecognitionLevel:(current application's VNRequestTextRecognitionLevelAccurate)",
            "textRequest's setUsesLanguageCorrection:true",
            "set performOk to imageRequestHandler's performRequests:{textRequest} |error|:(missing value)",
            "if (performOk as boolean) is false then return \"\"",
            "set observations to textRequest's results()",
            "set outLines to current application's NSMutableArray's alloc()'s init()",
            "repeat with obs in observations",
            "set topCandidate to (obs's topCandidates:1)'s firstObject()",
            "if topCandidate is not missing value then",
            "(outLines's addObject:(topCandidate's |string|()))",
            "end if",
            "end repeat",
            "return (outLines's componentsJoinedByString:linefeed) as text",
            "end run",
        ]
        cmd = ["osascript"]
        for line in script:
            cmd.extend(["-e", line])
        cmd.append(str(image_path))
        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                return None
            text = (result.stdout or "").strip()
            return text if text else None
        except Exception:
            return None
    
    def handle_vision_awareness(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "what am i looking at",
                "screen awareness",
                "read screen",
                "screen text",
                "summarize this pdf on screen",
                "what is on screen",
                "vision mode",
                "ocr",
            ]
        ):
            return None
        
        context = self._front_app_context()
        image_path = self._capture_screen_image()
        ocr_text = self._ocr_image(image_path)
        
        if "summarize" in command and ocr_text:
            try:
                summary = self.chat.send_message(
                    "Summarize this on-screen text in concise bullet points:\n"
                    f"{ocr_text[:5000]}"
                )
                if summary and hasattr(summary, "text") and summary.text:
                    return (
                        f"Screen summary from {context['app']} ({context['window']}):\n"
                        f"{summary.text.strip()}"
                    )
            except Exception:
                pass
        
        if ocr_text:
            preview = ocr_text[:900]
            return (
                f"You're viewing {context['app']} ({context['window']}). "
                f"I captured and read the screen text:\n{preview}"
            )
        
        return (
            f"I captured the screen from {context['app']} ({context['window']}). "
            "Text extraction returned no readable content from this frame."
        )
    
    def handle_browser_automation(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "browser automation",
                "browser agent",
                "auto login",
                "fill form",
                "scrape data",
                "compare products",
                "book tickets",
                "book appointment",
            ]
        ):
            return None
        
        def parse_kv_fields(text_value):
            fields = {}
            text = str(text_value or "").strip()
            if not text:
                return fields
            chunks = re.split(r"[;,]\s*", text)
            for chunk in chunks:
                if "=" in chunk:
                    key, value = chunk.rsplit("=", 1)
                elif ":" in chunk and not chunk.strip().lower().startswith("http"):
                    key, value = chunk.rsplit(":", 1)
                else:
                    continue
                selector = key.strip().strip("'\"")
                field_value = value.strip().strip("'\"")
                if selector and field_value:
                    fields[selector] = field_value
            return fields

        def install_playwright_chromium():
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "playwright", "install", "chromium"],
                    capture_output=True,
                    text=True,
                    timeout=300,
                )
                return result.returncode == 0
            except Exception:
                return False

        def run_playwright_fill(url, fields, submit=False):
            try:
                sync_playwright = importlib.import_module("playwright.sync_api").sync_playwright
            except Exception as e:
                return {
                    "ok": False,
                    "error": "playwright_python_missing",
                    "detail": str(e),
                }

            last_error = ""
            for attempt in range(2):
                try:
                    with sync_playwright() as playwright:
                        browser = playwright.chromium.launch(headless=True)
                        page = browser.new_page()
                        page.goto(url, wait_until="domcontentloaded", timeout=45000)
                        applied = []
                        skipped = []
                        for selector, value in fields.items():
                            try:
                                page.fill(selector, value, timeout=7000)
                                applied.append(selector)
                            except Exception:
                                skipped.append(selector)
                        if submit:
                            for selector in ["button[type='submit']", "input[type='submit']", "text=Submit", "text=Sign in", "text=Login"]:
                                try:
                                    page.click(selector, timeout=2000)
                                    break
                                except Exception:
                                    continue
                        final_url = page.url
                        browser.close()
                        return {
                            "ok": True,
                            "applied": applied,
                            "skipped": skipped,
                            "url": final_url,
                        }
                except Exception as e:
                    last_error = str(e)
                    if attempt == 0 and "Executable doesn't exist" in last_error:
                        if install_playwright_chromium():
                            continue
                    return {"ok": False, "error": "playwright_runtime_error", "detail": last_error}
            return {"ok": False, "error": "playwright_runtime_error", "detail": last_error or "unknown error"}

        open_match = re.search(r"(?:browser agent|browser automation)\s+open\s+(https?://\S+)", raw_command, re.IGNORECASE)
        if open_match:
            url = open_match.group(1).strip()
            os.system(f'open "{url}"')
            return f"Opening {self._friendly_website_name(url)}."
        
        compare_match = re.search(r"compare products?\s+(.+)$", raw_command, re.IGNORECASE)
        if compare_match:
            query = compare_match.group(1).strip()
            try:
                results = self._duckduckgo_search(f"best {query} comparison")
            except Exception as e:
                return f"I couldn't fetch product comparison right now: {e}"
            if not results:
                return "No comparison results found."
            lines = [f"- {item.get('text', '')} ({item.get('url', '')})" for item in results[:6]]
            return "Product comparison starter results:\n" + "\n".join(lines)
        
        scrape_match = re.search(r"scrape data from\s+(https?://\S+)", raw_command, re.IGNORECASE)
        if scrape_match:
            url = scrape_match.group(1).strip()
            try:
                html = self._fetch_text(url)
            except Exception as e:
                return f"Scrape failed: {e}"
            title_match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            title = title_match.group(1).strip() if title_match else "No title found"
            return f"Scraped page title: {title}"

        fill_match = re.search(
            r"(?:browser agent|browser automation|fill form)\s+(?:fill form\s+)?(https?://\S+)?\s*(.*)$",
            raw_command,
            re.IGNORECASE,
        )
        if "fill form" in command:
            url = ""
            extra = ""
            if fill_match:
                url = (fill_match.group(1) or "").strip()
                extra = (fill_match.group(2) or "").strip()
            submit = "submit" in command
            fields = parse_kv_fields(extra)

            if not url:
                return (
                    "Browser form automation is active. "
                    "Use: browser automation fill form https://example.com "
                    "input[name='email']=you@example.com; input[name='password']=secret"
                )
            if not fields:
                return (
                    f"Browser agent is ready for {url}. "
                    "Add selector=value fields to auto-fill."
                )

            automation = run_playwright_fill(url, fields, submit=submit)
            if automation.get("ok"):
                applied = automation.get("applied", [])
                skipped = automation.get("skipped", [])
                lines = [
                    f"Browser form automation completed for {automation.get('url', url)}.",
                    f"- Fields filled: {len(applied)}",
                ]
                if applied:
                    lines.append("- Applied selectors: " + ", ".join(applied[:8]))
                if skipped:
                    lines.append("- Skipped selectors: " + ", ".join(skipped[:8]))
                return "\n".join(lines)

            error_code = automation.get("error", "unknown")
            detail = automation.get("detail", "")
            if error_code == "playwright_python_missing":
                os.system(f'open "{url}"')
                return (
                    f"Opened {url}. "
                    "Browser form automation package is missing in this runtime."
                )
            return (
                f"Opened {url}. "
                f"Automation run had a runtime issue ({error_code}). {detail[:180]}"
            )
        
        if "fill form" in command or "auto login" in command or "book" in command:
            return (
                "Browser agent is active. "
                "Use: browser agent open <url>, scrape data from <url>, or fill form with selectors."
            )
        
        return None
    
    def handle_long_term_memory(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "semantic memory",
                "relationship memory",
                "planning last month",
                "what was i planning last month",
                "forget irrelevant",
                "summarize conversations",
                "remember person",
                "remember habit",
                "remember goal",
            ]
        ):
            return None
        
        relation_match = re.search(
            r"remember\s+(person|habit|goal)\s+(.+?)\s*(?:as|is|=)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if relation_match:
            relation = {
                "type": relation_match.group(1).lower(),
                "subject": relation_match.group(2).strip(),
                "value": relation_match.group(3).strip(),
                "timestamp": datetime.now().isoformat(),
            }
            self.memory_relations.append(relation)
            self.memory_relations = self.memory_relations[-1000:]
            self._save_json(self.memory_relations_path, self.memory_relations)
            return "Saved to long-term relationship memory."
        
        if "what was i planning last month" in command or "planning last month" in command:
            now = datetime.now()
            month = now.month - 1 or 12
            year = now.year if now.month > 1 else now.year - 1
            lines = []
            for item in self.memory_relations:
                ts = item.get("timestamp", "")
                try:
                    dt = datetime.fromisoformat(ts)
                except Exception:
                    continue
                if dt.month == month and dt.year == year:
                    lines.append(f"- {item.get('type')}: {item.get('subject')} -> {item.get('value')}")
            if not lines:
                return "I don't have structured planning memory for last month yet."
            return "Last month plans/memory:\n" + "\n".join(lines[:30])
        
        if "summarize conversations" in command:
            recent = self.conversation_history[-80:]
            joined = "\n".join(
                f"{item.get('role', 'user')}: {item.get('text', '')}" for item in recent
            )
            if not joined.strip():
                return "No conversation history to summarize yet."
            try:
                response = self.chat.send_message(
                    "Create a concise summary of these conversations with important actions only:\n"
                    f"{joined[:7000]}"
                )
                summary = response.text.strip() if response and response.text else ""
            except Exception:
                summary = joined[:900]
            self.conversation_summaries.append(
                {"timestamp": datetime.now().isoformat(), "summary": summary}
            )
            self.conversation_summaries = self.conversation_summaries[-120:]
            self._save_json(self.summaries_path, self.conversation_summaries)
            return "Conversation summary saved to long-term memory."
        
        if "forget irrelevant" in command:
            before = len(self.memory_facts)
            keep_words = {"project", "goal", "important", "deadline", "family", "health", "finance"}
            kept = []
            for item in self.memory_facts:
                fact_text = item.get("fact", "").lower()
                if any(word in fact_text for word in keep_words):
                    kept.append(item)
            self.memory_facts = kept
            self._save_json(self.memory_facts_path, self.memory_facts)
            return f"Memory pruning done. Kept {len(kept)} of {before} facts."
        
        return None
    
    def handle_audio_intelligence(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "interruptible speech",
                "emotion detection",
                "speaker recognition",
                "whisper mode",
                "audio settings",
                "multi-language auto detection",
            ]
        ):
            return None
        
        if "audio settings" in command:
            lines = [f"- {k}: {v}" for k, v in self.audio_settings.items()]
            return "Audio intelligence settings:\n" + "\n".join(lines)
        
        toggles = {
            "interruptible speech": "interruptible_speech",
            "emotion detection": "emotion_detection",
            "speaker recognition": "speaker_recognition",
            "whisper mode": "whisper_mode",
            "multi-language auto detection": "auto_language_detection",
        }
        for phrase, key in toggles.items():
            if phrase in command:
                if self._command_has_any_word(command, ["enable", "on", "start"]):
                    self.audio_settings[key] = True
                elif self._command_has_any_word(command, ["disable", "off", "stop"]):
                    self.audio_settings[key] = False
                else:
                    self.audio_settings[key] = not bool(self.audio_settings.get(key, False))
                self._save_json(self.audio_settings_path, self.audio_settings)
                return f"{phrase.title()} set to {self.audio_settings[key]}."
        
        return None
    
    def handle_system_automation_engine(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "workflow",
                "background task",
                "open coding setup",
                "battery low",
                "context switching",
                "automation engine",
            ]
        ):
            return None
        
        add_match = re.search(
            r"add workflow\s+(.+?)\s*(?:=|as|with)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if not add_match:
            add_match = re.search(
                r"(?:create|save|new)\s+workflow\s+(.+?)\s*(?:=|as|with|:)\s+(.+)$",
                raw_command,
                re.IGNORECASE,
            )
        if add_match:
            name = add_match.group(1).strip().lower()
            actions_blob = add_match.group(2).strip()
            actions = [
                x.strip()
                for x in re.split(r"\s*(?:;|,?\s+and\s+then\s+|,?\s+then\s+)\s*", actions_blob, flags=re.IGNORECASE)
                if x.strip()
            ]
            if not actions:
                actions = [actions_blob]
            workflow = {
                "name": name,
                "actions": actions,
                "created_at": datetime.now().isoformat(),
            }
            self.workflows = [w for w in self.workflows if w.get("name") != name]
            self.workflows.append(workflow)
            self._save_json(self.workflows_path, self.workflows)
            return f"Workflow '{name}' saved with {len(actions)} actions."
        
        list_match = "list workflows" in command or "show workflows" in command
        if list_match:
            if not self.workflows:
                return "No workflows saved yet."
            lines = [f"- {w.get('name')}: {', '.join(w.get('actions', []))}" for w in self.workflows]
            return "Saved workflows:\n" + "\n".join(lines[:30])
        
        run_match = re.search(r"run workflow\s+(.+)$", raw_command, re.IGNORECASE)
        if run_match:
            name = run_match.group(1).strip().lower()
            workflow = next((w for w in self.workflows if w.get("name") == name), None)
            if not workflow:
                return f"I couldn't find workflow '{name}'."
            results = []
            for action in workflow.get("actions", []):
                action_cmd = action.lower()
                if action_cmd.startswith("open "):
                    app_result = self.open_app(action_cmd)
                    if app_result:
                        results.append(app_result)
                    else:
                        os.system(f'open "{action[5:].strip()}"')
                        results.append(f"Opened {action[5:].strip()}")
                elif action_cmd.startswith("notify "):
                    note_text = action[7:].strip()
                    safe = self._escape_applescript_text(note_text)
                    self._run_osascript([f'display notification "{safe}" with title "Aiba Workflow"'])
                    results.append(f"Notified: {note_text}")
                else:
                    nested = None
                    if not action_cmd.startswith("run workflow"):
                        nested = self.handle_advanced_features(action_cmd, action, allow_custom=False)
                    if nested:
                        results.append(nested)
                    else:
                        results.append(f"Skipped unsupported action: {action}")
            self._log_activity("run_workflow", name)
            return "Workflow executed:\n" + "\n".join(f"- {line}" for line in results)
        
        if "open coding setup" in command:
            ops = []
            for cmd_text in ["open vscode", "open terminal", "open github"]:
                response = self.open_app(cmd_text)
                if response:
                    ops.append(response)
            return "Coding setup automation done:\n" + "\n".join(f"- {x}" for x in ops)
        
        if "battery low" in command:
            return (
                "Battery automation profile created: save work reminders, close heavy apps, and reduce brightness. "
                "Use workflow commands to customize exact steps."
            )
        
        return None
    
    def handle_research_agent(self, command, raw_command):
        if not any(key in command for key in ["research ", "deep research", "research report", "fake news detection"]):
            return None
        
        query_match = re.search(
            r"(?:deep research|research report|research)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if not query_match:
            return "Tell me what topic to research."
        query = query_match.group(1).strip()
        if not query:
            return "Tell me what topic to research."
        
        try:
            results = self._duckduckgo_search(query)
        except Exception as e:
            return f"Research search failed: {e}"
        
        if not results:
            return "No research results found."
        
        snippets = [r.get("text", "") for r in results[:10] if r.get("text")]
        joined = "\n".join(f"- {text}" for text in snippets)
        try:
            summary_resp = self.chat.send_message(
                "Summarize these findings into a short research brief with key points:\n"
                f"{joined[:7000]}"
            )
            summary = summary_resp.text.strip() if summary_resp and summary_resp.text else joined
        except Exception:
            summary = joined
        
        citations = [r.get("url", "") for r in results[:10] if r.get("url")]
        sensational_words = ["shocking", "secret", "guaranteed", "miracle", "instant"]
        fake_news_risk = "low"
        if any(word in joined.lower() for word in sensational_words):
            fake_news_risk = "medium"
        
        report = {
            "query": query,
            "summary": summary,
            "citations": citations,
            "fake_news_risk": fake_news_risk,
            "created_at": datetime.now().isoformat(),
        }
        self.research_reports.append(report)
        self.research_reports = self.research_reports[-200:]
        self._save_json(self.reports_path, self.research_reports)
        
        citation_lines = "\n".join(f"- {url}" for url in citations[:10])
        return (
            f"Research brief for '{query}':\n{summary}\n\n"
            f"Fake news risk: {fake_news_risk}\n"
            f"Citations:\n{citation_lines}"
        )
    
    def _auto_tags(self, text):
        words = re.findall(r"[a-zA-Z]{4,}", text.lower())
        stopwords = {
            "this",
            "that",
            "with",
            "from",
            "about",
            "into",
            "your",
            "have",
            "will",
            "just",
            "like",
            "what",
            "when",
            "where",
            "which",
            "there",
            "their",
            "they",
            "them",
            "were",
        }
        filtered = [w for w in words if w not in stopwords]
        freq = {}
        for w in filtered:
            freq[w] = freq.get(w, 0) + 1
        top = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:5]
        return [word for word, _ in top]
    
    def handle_personal_knowledge_base(self, command, raw_command):
        if not any(key in command for key in ["knowledge base", "kb ", "second brain", "what did i learn"]):
            return None
        
        add_link_match = re.search(
            r"(?:kb|knowledge base)\s+add\s+link\s+(https?://\S+)\s*(?:about|as)?\s*(.*)$",
            raw_command,
            re.IGNORECASE,
        )
        if add_link_match:
            url = add_link_match.group(1).strip()
            note = add_link_match.group(2).strip()
            text_blob = f"{url} {note}".strip()
            item = {
                "type": "link",
                "content": url,
                "note": note,
                "tags": self._auto_tags(text_blob),
                "created_at": datetime.now().isoformat(),
            }
            self.knowledge_base.append(item)
            self.knowledge_base = self.knowledge_base[-5000:]
            self._save_json(self.knowledge_base_path, self.knowledge_base)
            return "Link added to your knowledge base."
        
        add_note_match = re.search(
            r"(?:kb|knowledge base)\s+add\s+note\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if add_note_match:
            note = add_note_match.group(1).strip()
            item = {
                "type": "note",
                "content": note,
                "tags": self._auto_tags(note),
                "created_at": datetime.now().isoformat(),
            }
            self.knowledge_base.append(item)
            self.knowledge_base = self.knowledge_base[-5000:]
            self._save_json(self.knowledge_base_path, self.knowledge_base)
            return "Note saved to your personal knowledge base."
        
        search_match = re.search(
            r"(?:kb|knowledge base)\s+(?:search|find)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if search_match:
            query = search_match.group(1).lower().strip()
            results = []
            for item in self.knowledge_base:
                hay = f"{item.get('content', '')} {item.get('note', '')} {' '.join(item.get('tags', []))}".lower()
                if query in hay:
                    results.append(item)
            if not results:
                return "No knowledge base entries found for that query."
            lines = []
            for item in results[-10:]:
                lines.append(f"- [{item.get('type')}] {item.get('content')} tags={','.join(item.get('tags', []))}")
            return "Knowledge base search results:\n" + "\n".join(lines)
        
        learn_match = re.search(
            r"what did i learn about\s+(.+?)(?:\s+last month)?$",
            command,
            re.IGNORECASE,
        )
        if learn_match:
            topic = learn_match.group(1).strip().lower()
            last_month_only = "last month" in command
            now = datetime.now()
            month = now.month - 1 or 12
            year = now.year if now.month > 1 else now.year - 1
            matched = []
            for item in self.knowledge_base:
                hay = f"{item.get('content', '')} {item.get('note', '')} {' '.join(item.get('tags', []))}".lower()
                if topic not in hay:
                    continue
                if last_month_only:
                    try:
                        dt = datetime.fromisoformat(item.get("created_at", ""))
                    except Exception:
                        continue
                    if not (dt.month == month and dt.year == year):
                        continue
                matched.append(item)
            if not matched:
                return "I couldn't find related learning entries yet."
            summary_lines = [f"- {m.get('content')}" for m in matched[-12:]]
            return "Here is what you learned:\n" + "\n".join(summary_lines)
        
        return "Knowledge base ready. Use: 'kb add note ...', 'kb add link ...', or 'kb search ...'."

    def handle_git_intelligence(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "git summary",
                "repo health",
                "repository health",
                "project health",
                "git status summary",
                "recent commits",
                "git commits",
                "git changed files",
            ]
        ):
            return None

        repo_root = self.workspace_root
        repo_check = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
        )
        if repo_check.returncode != 0 or repo_check.stdout.strip().lower() != "true":
            return f"No Git repository found in: {repo_root}"

        if any(key in command for key in ["recent commits", "git commits"]):
            log_result = subprocess.run(
                ["git", "-C", str(repo_root), "log", "-8", "--pretty=format:%h %ad %an - %s", "--date=short"],
                capture_output=True,
                text=True,
            )
            if log_result.returncode != 0:
                lowered = (log_result.stderr or "").lower()
                if "does not have any commits yet" in lowered or "your current branch" in lowered:
                    return "This repository does not have commits yet."
                detail = (log_result.stderr or "").strip() or "failed to read git log"
                return f"I couldn't read recent commits: {detail}"
            commit_lines = [line.strip() for line in log_result.stdout.splitlines() if line.strip()]
            if not commit_lines:
                return "This repository has no commits yet."
            return "Recent commits:\n" + "\n".join(f"- {line}" for line in commit_lines)

        branch_result = subprocess.run(
            ["git", "-C", str(repo_root), "symbolic-ref", "--short", "HEAD"],
            capture_output=True,
            text=True,
        )
        if branch_result.returncode == 0 and branch_result.stdout.strip():
            branch = branch_result.stdout.strip()
        else:
            fallback_branch = subprocess.run(
                ["git", "-C", str(repo_root), "rev-parse", "--abbrev-ref", "HEAD"],
                capture_output=True,
                text=True,
            )
            branch = fallback_branch.stdout.strip() if fallback_branch.returncode == 0 else "unknown"

        status_result = subprocess.run(
            ["git", "-C", str(repo_root), "status", "--porcelain", "--untracked-files=all", "--", "."],
            capture_output=True,
            text=True,
        )
        if status_result.returncode != 0:
            detail = (status_result.stderr or "").strip() or "failed to read status"
            return f"I couldn't read git status: {detail}"

        status_lines = [line for line in status_result.stdout.splitlines() if line.strip()]
        counters = {
            "staged": 0,
            "modified": 0,
            "deleted": 0,
            "renamed": 0,
            "untracked": 0,
        }
        changed_files = []
        for line in status_lines:
            code = line[:2]
            path_text = line[3:].strip() if len(line) > 3 else line.strip()
            if path_text:
                changed_files.append(path_text)
            if code == "??":
                counters["untracked"] += 1
                continue
            if code[0] != " ":
                counters["staged"] += 1
            if code[1] == "M":
                counters["modified"] += 1
            if code[1] == "D":
                counters["deleted"] += 1
            if "R" in code:
                counters["renamed"] += 1

        ahead = behind = "unknown"
        divergence_result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-list", "--left-right", "--count", "@{upstream}...HEAD"],
            capture_output=True,
            text=True,
        )
        if divergence_result.returncode == 0:
            parts = divergence_result.stdout.strip().split()
            if len(parts) >= 2:
                behind, ahead = parts[0], parts[1]

        last_commit_result = subprocess.run(
            ["git", "-C", str(repo_root), "log", "-1", "--pretty=format:%h %ad - %s", "--date=short"],
            capture_output=True,
            text=True,
        )
        if last_commit_result.returncode == 0 and last_commit_result.stdout.strip():
            last_commit = last_commit_result.stdout.strip()
        else:
            lower_last_err = (last_commit_result.stderr or "").lower()
            if "does not have any commits yet" in lower_last_err or "your current branch" in lower_last_err:
                last_commit = "No commits yet"
            else:
                last_commit = "unknown"

        if "git changed files" in command:
            if not changed_files:
                return "No changed files in the working tree."
            preview = "\n".join(f"- {name}" for name in changed_files[:30])
            return f"Changed files ({len(changed_files)}):\n{preview}"

        summary_lines = [
            f"- Branch: {branch}",
            f"- Last commit: {last_commit}",
            f"- Sync: ahead {ahead}, behind {behind}",
            (
                "- Working tree:"
                f" {len(changed_files)} changed files"
                f" (staged={counters['staged']}, modified={counters['modified']},"
                f" deleted={counters['deleted']}, renamed={counters['renamed']},"
                f" untracked={counters['untracked']})"
            ),
        ]
        if changed_files:
            summary_lines.append("- Top changed files: " + ", ".join(changed_files[:6]))
        return "Git repository intelligence:\n" + "\n".join(summary_lines)

    def _strip_code_fence(self, value):
        text = str(value or "").strip()
        fenced = re.match(r"^```(?:[a-zA-Z0-9_+-]+)?\n([\s\S]*?)\n```$", text)
        if fenced:
            return fenced.group(1).strip()
        return text

    def _python_code_looks_unsafe(self, code):
        content = str(code or "")
        blocked_patterns = [
            r"\bimport\s+(?:os|subprocess|socket|shutil|pty|resource|multiprocessing)\b",
            r"\bfrom\s+(?:os|subprocess|socket|shutil)\s+import\b",
            r"\b(?:exec|eval|compile|__import__)\s*\(",
            r"\bos\.system\s*\(",
            r"\bsubprocess\.",
            r"\bopen\s*\([^)]*,\s*['\"](?:w|a|x)",
            r"\bunlink\s*\(",
            r"\brmdir\s*\(",
            r"\bremove\s*\(",
        ]
        for pattern in blocked_patterns:
            if re.search(pattern, content, flags=re.IGNORECASE):
                return True
        return False

    def _run_python_interpreter(self, code, timeout=14):
        snippet = self._strip_code_fence(code)
        if not snippet:
            return {"ok": False, "error": "Missing Python code."}
        if self._python_code_looks_unsafe(snippet):
            return {
                "ok": False,
                "error": "Blocked unsafe Python code. File writes/system access are not allowed in interpreter mode.",
            }
        with tempfile.TemporaryDirectory(prefix="aiba_py_") as tmp_dir:
            script_path = Path(tmp_dir) / "script.py"
            script_path.write_text(snippet, encoding="utf-8")
            env = dict(os.environ)
            env["PYTHONUNBUFFERED"] = "1"
            try:
                proc = subprocess.run(
                    ["python3", str(script_path)],
                    capture_output=True,
                    text=True,
                    timeout=max(3, int(timeout)),
                    cwd=tmp_dir,
                    env=env,
                )
            except subprocess.TimeoutExpired:
                return {"ok": False, "error": f"Python execution timed out after {timeout}s."}
            except Exception as e:
                return {"ok": False, "error": f"Python execution failed: {e}"}
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return {
            "ok": proc.returncode == 0,
            "return_code": proc.returncode,
            "output": output[:9000] or "(no output)",
        }

    def _run_javascript_interpreter(self, code, timeout=14):
        snippet = self._strip_code_fence(code)
        if not snippet:
            return {"ok": False, "error": "Missing JavaScript code."}
        blocked = [
            r"\brequire\s*\(\s*['\"]child_process['\"]\s*\)",
            r"\bprocess\.exit\s*\(",
            r"\bfs\.(?:writeFile|unlink|rm|rmdir)",
        ]
        for pattern in blocked:
            if re.search(pattern, snippet, flags=re.IGNORECASE):
                return {"ok": False, "error": "Blocked unsafe JavaScript operation."}
        check = subprocess.run(["which", "node"], capture_output=True, text=True)
        if check.returncode != 0:
            return {"ok": False, "error": "Node.js is not installed for JavaScript execution."}
        try:
            proc = subprocess.run(
                ["node", "-e", snippet],
                capture_output=True,
                text=True,
                timeout=max(3, int(timeout)),
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"JavaScript execution timed out after {timeout}s."}
        except Exception as e:
            return {"ok": False, "error": f"JavaScript execution failed: {e}"}
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return {
            "ok": proc.returncode == 0,
            "return_code": proc.returncode,
            "output": output[:9000] or "(no output)",
        }

    def _generate_csv_plot(self, path_obj, x_col="", y_col=""):
        plots_dir = self.data_dir / "plots"
        plots_dir.mkdir(parents=True, exist_ok=True)
        output_path = plots_dir / f"csv_plot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        script = """
import csv
import sys
from pathlib import Path
csv_path = Path(sys.argv[1])
out_path = Path(sys.argv[2])
x_hint = (sys.argv[3] or '').strip()
y_hint = (sys.argv[4] or '').strip()
try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
except Exception as e:
    print(f"MATPLOTLIB_IMPORT_ERROR::{e}")
    raise SystemExit(2)
with open(csv_path, 'r', encoding='utf-8', errors='ignore', newline='') as f:
    sample = f.read(4096)
    f.seek(0)
    dialect = csv.Sniffer().sniff(sample) if sample.strip() else csv.excel
    reader = csv.DictReader(f, dialect=dialect)
    fields = reader.fieldnames or []
    if not fields:
        print('CSV_NO_FIELDS')
        raise SystemExit(3)
    rows = list(reader)[:800]
numeric_cols = []
for name in fields:
    hits = 0
    for row in rows:
        value = str(row.get(name, '')).strip().replace(',', '')
        if not value:
            continue
        try:
            float(value)
            hits += 1
        except Exception:
            pass
    if hits >= max(5, int(len(rows) * 0.15)):
        numeric_cols.append(name)
if not numeric_cols:
    print('CSV_NO_NUMERIC')
    raise SystemExit(4)
if y_hint and y_hint in fields:
    y_col = y_hint
else:
    y_col = numeric_cols[0]
if x_hint and x_hint in fields:
    x_col = x_hint
else:
    x_col = fields[0]
x_vals = []
y_vals = []
for row in rows:
    y_raw = str(row.get(y_col, '')).strip().replace(',', '')
    if not y_raw:
        continue
    try:
        y_num = float(y_raw)
    except Exception:
        continue
    x_vals.append(str(row.get(x_col, '')).strip() or str(len(x_vals) + 1))
    y_vals.append(y_num)
if not y_vals:
    print('CSV_NO_PLOTTABLE_ROWS')
    raise SystemExit(5)
limit = min(len(x_vals), 120)
x_vals = x_vals[:limit]
y_vals = y_vals[:limit]
plt.figure(figsize=(10, 4.8))
plt.plot(range(len(y_vals)), y_vals, marker='o', linewidth=1.8)
plt.title(f"{csv_path.name}: {y_col} trend")
plt.xlabel(x_col)
plt.ylabel(y_col)
tick_step = max(1, len(x_vals) // 8)
ticks = list(range(0, len(x_vals), tick_step))
labels = [x_vals[i][:18] for i in ticks]
plt.xticks(ticks, labels, rotation=20, ha='right')
plt.grid(alpha=0.25, linestyle='--')
plt.tight_layout()
plt.savefig(out_path, dpi=140)
print(f"PLOT_OK::{out_path}")
"""
        try:
            run = subprocess.run(
                ["python3", "-c", script, str(path_obj), str(output_path), x_col or "", y_col or ""],
                capture_output=True,
                text=True,
                timeout=20,
            )
        except Exception as e:
            return {"ok": False, "error": f"Plot generation failed: {e}"}
        output = ((run.stdout or "") + "\n" + (run.stderr or "")).strip()
        if run.returncode == 0 and output_path.exists():
            return {"ok": True, "plot_path": str(output_path), "detail": output[:800]}
        if "MATPLOTLIB_IMPORT_ERROR" in output:
            return {
                "ok": False,
                "error": "Matplotlib is not available. Install it with: pip install matplotlib",
            }
        return {"ok": False, "error": output[:800] or "Plot generation failed."}

    def handle_csv_analytics(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "analyze csv",
                "analyse csv",
                "csv insights",
                "profile csv",
                "dataset summary",
                "plot csv",
                "graph csv",
                "visualize csv",
                "chart csv",
            ]
        ):
            return None

        path_match = re.search(
            r"(?:analyze csv|analyse csv|csv insights|profile csv|dataset summary|plot csv|graph csv|visualize csv|chart csv)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if not path_match:
            return "Use: analyze csv <path-to-file.csv>"

        path_obj = self._resolve_user_path(path_match.group(1))
        if not path_obj or not path_obj.exists() or not path_obj.is_file():
            return "I couldn't find that CSV file."
        if not self._is_path_allowed(path_obj):
            return "For safety, I can analyze CSV files only in your home or project folders."

        row_limit = 6000
        rows_read = 0
        try:
            with open(path_obj, "r", encoding="utf-8", errors="ignore", newline="") as f:
                sample = f.read(4096)
                f.seek(0)
                dialect = csv.Sniffer().sniff(sample) if sample.strip() else csv.excel
                reader = csv.DictReader(f, dialect=dialect)
                fieldnames = reader.fieldnames or []
                if not fieldnames:
                    return "CSV appears empty or missing a header row."

                missing = {name: 0 for name in fieldnames}
                numeric = {
                    name: {"count": 0, "sum": 0.0, "min": None, "max": None}
                    for name in fieldnames
                }

                for row in reader:
                    rows_read += 1
                    for name in fieldnames:
                        value = row.get(name, "")
                        text = str(value).strip() if value is not None else ""
                        if text == "":
                            missing[name] += 1
                            continue
                        try:
                            num = float(text.replace(",", ""))
                        except Exception:
                            continue
                        stats = numeric[name]
                        stats["count"] += 1
                        stats["sum"] += num
                        stats["min"] = num if stats["min"] is None else min(stats["min"], num)
                        stats["max"] = num if stats["max"] is None else max(stats["max"], num)
                    if rows_read >= row_limit:
                        break
        except Exception as e:
            return f"CSV analysis failed: {e}"

        if rows_read == 0:
            return "CSV has headers but no data rows."

        missing_top = sorted(missing.items(), key=lambda item: item[1], reverse=True)[:6]
        numeric_cols = []
        for name, stats in numeric.items():
            if stats["count"] == 0:
                continue
            avg = stats["sum"] / stats["count"]
            numeric_cols.append(
                f"{name} avg={avg:.2f} min={stats['min']:.2f} max={stats['max']:.2f} n={stats['count']}"
            )
        numeric_cols = numeric_cols[:6]

        lines = [
            f"CSV analytics for {path_obj}:",
            f"- Rows analyzed: {rows_read}" + (" (sampled)" if rows_read >= row_limit else ""),
            f"- Columns: {len(missing)}",
            f"- Header preview: {', '.join(list(missing.keys())[:10])}",
            "- Highest missing-value columns: "
            + ", ".join(f"{name}={count}" for name, count in missing_top),
        ]
        if numeric_cols:
            lines.append("- Numeric column stats: " + " | ".join(numeric_cols))
        else:
            lines.append("- Numeric column stats: no numeric columns detected")

        if any(token in command for token in ["plot csv", "graph csv", "visualize csv", "chart csv", "plot", "graph"]):
            plot_result = self._generate_csv_plot(path_obj)
            if plot_result.get("ok"):
                lines.append(f"- Plot generated: {plot_result.get('plot_path')}")
            else:
                lines.append(f"- Plot note: {plot_result.get('error')}")
        return "\n".join(lines)
    
    def handle_developer_mode(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "developer mode",
                "run python",
                "run js",
                "execute code",
                "debug code",
                "explain code",
                "project generator",
                "code interpreter",
                "generate code",
                "write code",
            ]
        ):
            return None

        if any(key in command for key in ["analyze csv", "analyse csv", "plot csv", "graph csv"]):
            csv_output = self.handle_csv_analytics(command, raw_command)
            if csv_output:
                return csv_output
        
        run_py_match = re.search(
            r"(?:run python|execute python|code interpreter(?: run)?)(?: code)?\s*[:\-]?\s*(.+)$",
            raw_command,
            re.IGNORECASE | re.DOTALL,
        )
        if run_py_match:
            code = run_py_match.group(1).strip()
            result = self._run_python_interpreter(code, timeout=16)
            if result.get("ok"):
                return f"Python execution output:\n{result.get('output')}"
            return f"Python execution blocked/failed: {result.get('error')}"
        
        run_js_match = re.search(
            r"(?:run js|run javascript|execute js)(?: code)?\s*[:\-]?\s*(.+)$",
            raw_command,
            re.IGNORECASE | re.DOTALL,
        )
        if run_js_match:
            code = run_js_match.group(1).strip()
            result = self._run_javascript_interpreter(code, timeout=16)
            if result.get("ok"):
                return f"JavaScript execution output:\n{result.get('output')}"
            return f"JavaScript execution blocked/failed: {result.get('error')}"
        
        explain_match = re.search(
            r"(?:explain code|debug code)\s+(.+)$",
            raw_command,
            re.IGNORECASE | re.DOTALL,
        )
        if explain_match:
            text = explain_match.group(1).strip()
            try:
                response = self.chat.send_message(
                    "Explain and debug this code. Include likely bugs, fixes, and a corrected version:\n"
                    f"{text[:9000]}"
                )
                if response and response.text:
                    return response.text.strip()
            except Exception:
                pass
            return "I couldn't run LLM code explanation right now."

        generate_match = re.search(
            r"(?:generate code|write code)\s+(?:for|to)?\s*(.+)$",
            raw_command,
            re.IGNORECASE | re.DOTALL,
        )
        if generate_match:
            request = generate_match.group(1).strip()
            if not request:
                return "Tell me what code you want me to generate."
            try:
                response = self.chat.send_message(
                    "Generate production-ready code with concise explanation and usage example for this request:\n"
                    f"{request[:4000]}"
                )
                if response and response.text:
                    return response.text.strip()
            except Exception:
                pass
            return "Code generation is temporarily unavailable."
        
        gen_match = re.search(r"(?:project generator|generate project)\s+(.+)$", raw_command, re.IGNORECASE)
        if gen_match:
            project_name = re.sub(r"[^a-zA-Z0-9_\-]+", "_", gen_match.group(1).strip()).strip("_")
            if not project_name:
                return "Please provide a project name."
            target_dir = self.workspace_root / project_name
            target_dir.mkdir(parents=True, exist_ok=True)
            readme = target_dir / "README.md"
            readme.write_text(
                f"# {project_name}\n\nGenerated by Aiba developer mode on {datetime.now().isoformat()}\n",
                encoding="utf-8",
            )
            (target_dir / "main.py").write_text("print('Hello from generated project')\n", encoding="utf-8")
            return f"Project scaffold generated at: {target_dir}"
        
        return (
            "Developer mode is active. You can use code interpreter (Python/JS), "
            "debug/generate code, analyze CSV, and create project scaffolds."
        )
    
    def handle_multi_agent_system(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "multi-agent",
                "multi agent",
                "master agent",
                "coding assistant",
                "business advisor",
                "study tutor",
                "fitness coach",
            ]
        ):
            return None

        agents = {
            "coding_assistant": "Builds/debugs code, runs interpreter, and handles dev tasks.",
            "business_advisor": "Researches markets, compares options, and recommends decisions.",
            "study_tutor": "Creates learning plans, explains topics, and quizzes you.",
            "fitness_coach": "Creates workout/nutrition routines and daily accountability plans.",
        }

        if "list agents" in command or "show agents" in command:
            rows = [f"- {name}: {desc}" for name, desc in agents.items()]
            return "Available specialized agents:\n" + "\n".join(rows)

        direct_agent = None
        if "coding assistant" in command:
            direct_agent = "coding_assistant"
        elif "business advisor" in command:
            direct_agent = "business_advisor"
        elif "study tutor" in command:
            direct_agent = "study_tutor"
        elif "fitness coach" in command:
            direct_agent = "fitness_coach"

        task_match = re.search(
            r"(?:multi-agent|multi agent|master agent|coding assistant|business advisor|study tutor|fitness coach)\s*(?:for|do|on|:)?\s*(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        task = task_match.group(1).strip() if task_match else ""
        if not task:
            return (
                "Multi-agent system is active. Example: "
                "'multi-agent for build an exam app, business plan, and study schedule'."
            )

        def run_agent(agent_name, task_text):
            lowered_task = task_text.lower().strip()
            if agent_name == "coding_assistant":
                out = self.handle_developer_mode(f"generate code {lowered_task}", f"generate code {task_text}")
                return out or "Coding assistant prepared implementation guidance."
            if agent_name == "business_advisor":
                research = self.handle_research_agent(f"research {lowered_task}", f"research {task_text}")
                if research:
                    return research
                return "Business advisor prepared a market-focused recommendation."
            if agent_name == "study_tutor":
                plan = self._create_task_plan(f"Study plan for: {task_text}")
                return f"Study tutor plan:\n{plan}"
            if agent_name == "fitness_coach":
                plan = self._create_task_plan(f"Fitness and diet plan for: {task_text}")
                return f"Fitness coach plan:\n{plan}"
            return "Agent has no output."

        if direct_agent:
            output = run_agent(direct_agent, task)
            return f"Master agent routed to {direct_agent}:\n{output}"

        selected = []
        task_lower = task.lower()
        if any(token in task_lower for token in ["code", "app", "bug", "debug", "python", "api", "website"]):
            selected.append("coding_assistant")
        if any(token in task_lower for token in ["business", "price", "market", "startup", "revenue", "compare"]):
            selected.append("business_advisor")
        if any(token in task_lower for token in ["study", "exam", "learn", "course", "subject"]):
            selected.append("study_tutor")
        if any(token in task_lower for token in ["fitness", "workout", "diet", "weight", "gym", "health"]):
            selected.append("fitness_coach")
        if not selected:
            selected = ["business_advisor", "coding_assistant"]

        outputs = []
        for agent_name in selected:
            outputs.append(f"{agent_name}:\n{run_agent(agent_name, task)}")

        return (
            "Master agent routing completed.\n"
            f"- Task: {task}\n"
            f"- Agents used: {', '.join(selected)}\n\n"
            + "\n\n".join(outputs)
        )
    
    def handle_security_identity(self, command, raw_command):
        if not any(
            key in command
            for key in [
                "security",
                "lock assistant",
                "unlock",
                "passcode",
                "authorization level",
                "vault",
                "activity log",
            ]
        ):
            return None
        
        set_pass_match = re.search(r"set passcode\s+(.+)$", raw_command, re.IGNORECASE)
        if set_pass_match:
            passcode = set_pass_match.group(1).strip()
            self.security["passcode_hash"] = hashlib.sha256(passcode.encode("utf-8")).hexdigest()
            self._save_json(self.security_path, self.security)
            return "Security passcode set."
        
        if "lock assistant" in command:
            self.security["locked"] = True
            self._save_json(self.security_path, self.security)
            return "Assistant locked."
        
        unlock_match = re.search(r"unlock(?: with passcode)?\s+(.+)$", raw_command, re.IGNORECASE)
        if unlock_match:
            provided = unlock_match.group(1).strip()
            stored_hash = self.security.get("passcode_hash", "")
            if not stored_hash:
                return "No passcode is set yet. Use: set passcode <code>."
            if hashlib.sha256(provided.encode("utf-8")).hexdigest() == stored_hash:
                self.security["locked"] = False
                self._save_json(self.security_path, self.security)
                return "Assistant unlocked."
            return "Incorrect passcode."
        
        level_match = re.search(r"set security level\s+(guest|user|admin|owner)", command)
        if level_match:
            level = level_match.group(1)
            self.security["level"] = level
            self._save_json(self.security_path, self.security)
            return f"Security level set to {level}."
        
        if "security status" in command:
            return (
                f"Security status: level={self.security.get('level', 'user')}, "
                f"locked={self.security.get('locked', False)}"
            )
        
        save_vault_match = re.search(
            r"vault save\s+([A-Za-z0-9_\-]+)\s*(?:=|as)\s+(.+)$",
            raw_command,
            re.IGNORECASE,
        )
        if save_vault_match:
            key = save_vault_match.group(1).strip()
            value = save_vault_match.group(2).strip()
            self.vault[key] = {"value": value, "saved_at": datetime.now().isoformat()}
            self._save_json(self.vault_path, self.vault)
            return f"Vault item '{key}' saved."
        
        get_vault_match = re.search(r"vault get\s+([A-Za-z0-9_\-]+)", raw_command, re.IGNORECASE)
        if get_vault_match:
            key = get_vault_match.group(1).strip()
            item = self.vault.get(key)
            if not item:
                return f"Vault item '{key}' not found."
            return f"Vault {key}: {item.get('value')}"
        
        if "activity log" in command:
            log = self._load_json(self.activity_log_path, [])
            if not log:
                return "Activity log is empty."
            lines = [
                f"- {entry.get('timestamp')}: {entry.get('action')} -> {entry.get('detail')}"
                for entry in log[-20:]
            ]
            return "Recent activity log:\n" + "\n".join(lines)
        
        return None
    
    def handle_iot_control(self, command, raw_command):
        if not any(key in command for key in ["iot", "smart light", "smart device", "home automation", "device"]):
            return None
        
        register_match = re.search(
            r"register device\s+([A-Za-z0-9_\-]+)\s+webhook\s+(https?://\S+)$",
            raw_command,
            re.IGNORECASE,
        )
        if register_match:
            name = register_match.group(1).lower()
            webhook = register_match.group(2)
            self.iot_devices[name] = {"webhook": webhook, "updated_at": datetime.now().isoformat()}
            self._save_json(self.iot_path, self.iot_devices)
            return f"IoT device '{name}' registered."
        
        if "list devices" in command:
            if not self.iot_devices:
                return "No IoT devices registered yet."
            lines = [f"- {name}: {meta.get('webhook')}" for name, meta in self.iot_devices.items()]
            return "Registered IoT devices:\n" + "\n".join(lines)
        
        control_match = re.search(
            r"(?:turn on|turn off|toggle|activate|deactivate)\s+([A-Za-z0-9_\-]+)",
            command,
        )
        if control_match:
            device = control_match.group(1).lower()
            meta = self.iot_devices.get(device)
            if not meta:
                return f"Device '{device}' is not registered."
            action = "toggle"
            if "turn on" in command or "activate" in command:
                action = "on"
            elif "turn off" in command or "deactivate" in command:
                action = "off"
            webhook = meta.get("webhook")
            try:
                url = webhook + ("&" if "?" in webhook else "?") + f"action={urllib.parse.quote(action)}"
                self._fetch_text(url)
                self._log_activity("iot_control", f"{device}:{action}")
                return f"Sent '{action}' command to {device}."
            except Exception as e:
                return f"IoT command failed: {e}"
        
        return "IoT control is ready. Register devices with: register device <name> webhook <url>"
    
    def handle_emotional_context(self, command, raw_command):
        emotion = self._infer_user_emotion(raw_command)
        has_tone_command = any(
            token in command
            for token in ["set tone", "motivational tone", "formal tone", "friendly tone"]
        )
        has_personal_context = bool(
            re.search(r"\b(i feel|i am|i'm|im|feeling|my mood|today i feel|lately i feel)\b", raw_command.lower())
        )
        if not has_tone_command and not (has_personal_context and emotion != "neutral"):
            return None
        
        if "set tone" in command:
            tone_match = re.search(r"set tone\s+(formal|friendly|motivational)", command)
            if not tone_match:
                return "Choose tone: formal, friendly, or motivational."
            tone = tone_match.group(1)
            self.autopilot_state["tone"] = tone
            self._save_json(self.autopilot_path, self.autopilot_state)
            return f"Tone set to {tone}."
        
        if emotion == "anxious":
            return "You seem stressed. Let's reduce pressure: one small task first, 5 minutes focus, then short break."
        if emotion == "sad":
            return "You matter a lot. Start with one easy win right now, and I will help step by step."
        if emotion == "happy":
            return "Love that energy. Let's channel it into your highest-impact task first."
        if emotion == "angry":
            return "I am fired up with you on this. Give me the top issue now, and we will tackle it aggressively step by step."
        if emotion == "confused":
            return "Thanks for saying that. I will keep it simple and clear. Tell me where you are stuck."
        
        return "I can adapt tone and support based on your mood. Tell me how you're feeling."
    
    def handle_autopilot_mode(self, command, raw_command):
        if "autopilot" not in command and "fix my life today" not in command:
            return None
        
        now = datetime.now()
        plan_items = [
            f"{now.strftime('%I:%M %p')} - Quick planning (10 min)",
            f"{(now + timedelta(minutes=15)).strftime('%I:%M %p')} - Deep work block #1 (90 min)",
            f"{(now + timedelta(hours=2)).strftime('%I:%M %p')} - Break + messages (20 min)",
            f"{(now + timedelta(hours=2, minutes=30)).strftime('%I:%M %p')} - Priority task #2 (60 min)",
            f"{(now + timedelta(hours=4)).strftime('%I:%M %p')} - Admin + follow-ups (45 min)",
            f"{(now + timedelta(hours=5)).strftime('%I:%M %p')} - Review and tomorrow setup (15 min)",
        ]
        
        self.autopilot_state = {
            "enabled": True,
            "started_at": now.isoformat(),
            "plan": plan_items,
            "focus_mode": "enabled",
        }
        self._save_json(self.autopilot_path, self.autopilot_state)
        self._log_activity("autopilot_start", "daily_plan")
        
        if "start now" in command:
            for app_cmd in ["open calendar", "open notes", "open vscode"]:
                self.open_app(app_cmd)
        
        return (
            "Autopilot mode activated. Daily execution plan:\n"
            + "\n".join(f"- {item}" for item in plan_items)
            + "\nI can now run workflows and reminders with this plan."
        )
    
    def get_installed_apps(self):
        """Get list of all installed applications on Mac"""
        apps = []
        app_dirs = [
            '/Applications', 
            '/System/Applications', 
            os.path.expanduser('~/Applications'),
            os.path.expanduser('~/Applications/Chrome Apps.localized'),  # Chrome Web Apps
        ]
        
        for app_dir in app_dirs:
            if os.path.exists(app_dir):
                try:
                    for item in os.listdir(app_dir):
                        if item.endswith('.app'):
                            # Remove .app extension for matching
                            app_name = item.replace('.app', '').lower()
                            apps.append({
                                'name': app_name,
                                'path': os.path.join(app_dir, item)
                            })
                except PermissionError:
                    continue
        
        return apps

    def _extract_open_target(self, raw_command):
        text = str(raw_command or "").strip()
        if not text:
            return ""

        match = re.search(
            r"\b(?:open|visit|go to|browse to|launch)\b\s+(.+)$",
            text,
            re.IGNORECASE,
        )
        if not match:
            return ""

        target = match.group(1).strip()
        target = re.sub(
            r"^(?:the\s+)?(?:website|site|url)\s+(?:of\s+|for\s+|called\s+|named\s+)?",
            "",
            target,
            flags=re.IGNORECASE,
        )
        target = re.sub(
            r"^(?:in\s+)?(?:the\s+)?(?:web\s+)?(?:browser|chrome|google chrome|safari)\s+",
            "",
            target,
            flags=re.IGNORECASE,
        )
        target = re.sub(
            r"\b(?:in|on)\s+(?:the\s+)?(?:web\s+)?(?:browser|chrome|google chrome|safari)$",
            "",
            target,
            flags=re.IGNORECASE,
        )
        target = re.sub(r"\b(?:please|for me|right now|now)$", "", target, flags=re.IGNORECASE)
        target = target.strip(" \"'`.,!?")
        return target

    def _normalize_website_url(self, target):
        candidate = str(target or "").strip()
        if not candidate:
            return None

        candidate = candidate.strip(" \"'`")
        candidate = re.sub(r"[,\s]+$", "", candidate)
        if not candidate:
            return None

        if re.match(r"^https?://", candidate, re.IGNORECASE):
            return candidate

        compact = re.sub(r"\s+", "", candidate)
        if re.match(r"^(?:www\.)?[a-z0-9][a-z0-9\-\.]*\.[a-z]{2,}(?:[/:?#].*)?$", compact, re.IGNORECASE):
            if compact.lower().startswith("www."):
                return f"https://{compact}"
            if re.match(r"^[a-z0-9][a-z0-9\-\.]*\.[a-z]{2,}(?:[/:?#].*)?$", compact, re.IGNORECASE):
                return f"https://{compact}"

        words = re.findall(r"[a-z0-9\-]+", candidate.lower())
        if not words:
            return None

        stop_words = {"website", "site", "url", "web", "browser", "page"}
        words = [word for word in words if word not in stop_words]
        if not words:
            return None

        non_website_targets = {
            "browser",
            "chrome",
            "safari",
            "finder",
            "terminal",
            "settings",
            "calculator",
            "calendar",
            "notes",
            "photos",
        }
        if len(words) == 1 and words[0] in non_website_targets:
            return None

        domain_label = "".join(words)
        if not domain_label:
            return None
        return f"https://www.{domain_label}.com"

    def _friendly_website_name(self, url):
        raw = str(url or "").strip()
        if not raw:
            return "website"

        candidate = raw
        if not re.match(r"^[a-z][a-z0-9+\-.]*://", raw, re.IGNORECASE):
            candidate = f"https://{raw}"

        host = ""
        try:
            parsed = urllib.parse.urlparse(candidate)
            host = (parsed.netloc or "").strip().lower()
        except Exception:
            host = ""

        if not host:
            host = raw.split("/", 1)[0].strip().lower()

        if host.startswith("www."):
            host = host[4:]
        if ":" in host:
            host = host.split(":", 1)[0]

        host = host.strip(". ")
        return host or raw

    def _open_url_in_browser(self, url):
        try:
            result = subprocess.run(
                ["open", url],
                capture_output=True,
                text=True,
            )
            return result.returncode == 0
        except Exception:
            return False

    def _command_has_phrase(self, command, phrase):
        cmd = str(command or "").lower()
        value = str(phrase or "").lower().strip()
        if not cmd or not value:
            return False
        pattern = r"\b" + r"\s+".join(re.escape(part) for part in value.split()) + r"\b"
        return re.search(pattern, cmd) is not None

    def _command_has_any_word(self, command, words):
        cmd = str(command or "").lower()
        for word in words:
            token = str(word or "").strip().lower()
            if not token:
                continue
            if re.search(r"\b" + re.escape(token) + r"\b", cmd):
                return True
        return False
    
    def open_social_media_app(self, command):
        """Try to open social media app natively, fallback to browser"""
        
        # Get all installed apps first
        installed_apps = self.get_installed_apps()
        
        # Social media app mappings (app name -> website URL)
        social_apps = {
            'whatsapp': 'https://web.whatsapp.com',
            'instagram': 'https://www.instagram.com',
            'facebook': 'https://www.facebook.com',
            'messenger': 'https://www.messenger.com',
            'tiktok': 'https://www.tiktok.com',
            'snapchat': 'https://www.snapchat.com',
            'twitter': 'https://www.twitter.com',
            'x': 'https://www.x.com',
            'linkedin': 'https://www.linkedin.com',
            'reddit': 'https://www.reddit.com',
            'pinterest': 'https://www.pinterest.com',
            'telegram': 'https://web.telegram.org',
            'discord': 'https://discord.com',
            'slack': 'https://slack.com',
            'zoom': 'https://zoom.us',
            'skype': 'https://www.skype.com',
            'viber': 'https://web.viber.com',
            'wechat': 'https://web.wechat.com',
            'line': 'https://line.me',
            'signal': 'https://signal.org',
            'flickr': 'https://www.flickr.com',
            'tumblr': 'https://www.tumblr.com',
            'twitch': 'https://www.twitch.tv',
            'youtube': 'https://www.youtube.com',
            'netflix': 'https://www.netflix.com',
            'spotify': None,  # Has native app, no web fallback needed
            'whatsapp business': 'https://web.whatsapp.com',
        }
        
        # Check each social media app
        for app_key, website_url in social_apps.items():
            # Check if this app is mentioned in the command
            if self._command_has_phrase(command, app_key):
                # First, try to find and open native app
                native_opened = False
                for app in installed_apps:
                    app_name = app['name'].lower()
                    if app_key in app_name:
                        try:
                            os.system(f'open "{app["path"]}"')
                            if app_key == "youtube":
                                return "Opening YouTube for you."
                            return f"Opening {app['name']} for you!"
                        except Exception as e:
                            print(f"Error opening native app: {e}")
                
                # If native app not found, try browser version with app name
                if not native_opened:
                    for app in installed_apps:
                        app_name = app['name'].lower()
                        # Check if there's a browser version (like "WhatsApp Web")
                        if app_key in app_name and ('web' in app_name or 'browser' in app_name):
                            try:
                                os.system(f'open "{app["path"]}"')
                                if app_key == "youtube":
                                    return "Opening YouTube for you."
                                return f"Opening {app['name']} for you!"
                            except:
                                pass
                
                # Fall back to website
                if website_url:
                    os.system(f'open "{website_url}"')
                    if app_key == "youtube":
                        return "Opening YouTube for you."
                    return f"Opening {app_key} in browser for you!"
        
        return None
    
    def open_app(self, command, raw_command=None):
        """Open applications based on voice command - includes dynamic app detection"""
        raw_text = str(raw_command or command or "").strip()
        website_target = self._extract_open_target(raw_text)
        
        # First, try to open social media apps natively or from browser
        social_result = self.open_social_media_app(command)
        if social_result:
            return social_result
        
        # Then, try to match hardcoded apps (websites and common apps)
        # Browser commands
        if (
            ('browser' in command or 'chrome' in command)
            and website_target in {"", "browser", "chrome", "google chrome", "safari"}
        ):
            os.system('open -a "Google Chrome"')
            return "Opening Chrome browser for you!"
        
        if 'youtube' in command:
            os.system('open "https://www.youtube.com"')
            return "Opening YouTube for you."
        
        if 'google' in command:
            os.system('open "https://www.google.com"')
            return "Opening Google search!"
        
        if 'facebook' in command or 'fb' in command:
            os.system('open "https://www.facebook.com"')
            return "Opening Facebook!"
        
        if 'instagram' in command:
            os.system('open "https://www.instagram.com"')
            return "Opening Instagram!"
        
        if 'chatgpt' in command or 'gpt' in command:
            os.system('open "https://chat.openai.com"')
            return "Opening ChatGPT!"
        
        if 'github' in command:
            os.system('open "https://www.github.com"')
            return "Opening GitHub!"
        
        if 'wikipedia' in command:
            os.system('open "https://www.wikipedia.org"')
            return "Opening Wikipedia!"
        
        if 'amazon' in command:
            os.system('open "https://www.amazon.com"')
            return "Opening Amazon!"
        
        if 'netflix' in command:
            os.system('open "https://www.netflix.com"')
            return "Opening Netflix!"
        
        if 'spotify' in command:
            os.system('open -a Spotify')
            return "Opening Spotify!"
        
        if 'calculator' in command:
            os.system('open -a Calculator')
            return "Opening Calculator!"
        
        if 'notes' in command:
            os.system('open -a Notes')
            return "Opening Notes!"
        
        if 'calendar' in command:
            os.system('open -a Calendar')
            return "Opening Calendar!"
        
        if 'finder' in command:
            os.system('open .')
            return "Opening Finder!"
        
        if 'terminal' in command:
            os.system('open -a Terminal')
            return "Opening Terminal!"
        
        if 'vscode' in command or 'code' in command:
            os.system('open -a "Visual Studio Code"')
            return "Opening VS Code!"
        
        if 'discord' in command:
            os.system('open -a Discord')
            return "Opening Discord!"
        
        if 'whatsapp' in command:
            os.system('open "https://web.whatsapp.com"')
            return "Opening WhatsApp!"
        
        if 'telegram' in command:
            os.system('open "https://web.telegram.org"')
            return "Opening Telegram!"
        
        if 'reddit' in command:
            os.system('open "https://www.reddit.com"')
            return "Opening Reddit!"
        
        if 'linkedin' in command:
            os.system('open "https://www.linkedin.com"')
            return "Opening LinkedIn!"
        
        if 'tiktok' in command:
            os.system('open "https://www.tiktok.com"')
            return "Opening TikTok!"
        
        if 'twitter' in command or re.search(r"\bx\b", command):
            os.system('open "https://www.twitter.com"')
            return "Opening X (Twitter)!"
        
        # iOS Apps on Mac
        if 'safari' in command:
            os.system('open -a Safari')
            return "Opening Safari!"
        
        if 'messages' in command or 'imessage' in command:
            os.system('open -a Messages')
            return "Opening Messages!"
        
        if 'facetime' in command:
            os.system('open -a FaceTime')
            return "Opening FaceTime!"
        
        if 'mail' in command or 'email' in command:
            os.system('open -a Mail')
            return "Opening Mail!"
        
        if 'photos' in command:
            os.system('open -a Photos')
            return "Opening Photos!"
        
        if 'music' in command or 'itunes' in command:
            os.system('open -a "Music"')
            return "Opening Music app!"
        
        if 'podcasts' in command:
            os.system('open -a Podcasts')
            return "Opening Podcasts!"
        
        if 'books' in command or 'apple books' in command:
            os.system('open -a Books')
            return "Opening Books!"
        
        if 'app store' in command or 'apple store' in command:
            os.system('open -a "App Store"')
            return "Opening App Store!"
        
        if 'settings' in command or 'preferences' in command:
            os.system(r'open -a "System Settings"')
            return "Opening System Settings!"
        
        if 'launchpad' in command:
            os.system('open -a Launchpad')
            return "Opening Launchpad!"
        
        if 'dashboard' in command:
            os.system('open -a Dashboard')
            return "Opening Dashboard!"
        
        if 'quicktime' in command:
            os.system(r'open -a "QuickTime Player"')
            return "Opening QuickTime Player!"
        
        if 'preview' in command:
            os.system('open -a Preview')
            return "Opening Preview!"
        
        if 'textedit' in command or 'text edit' in command:
            os.system('open -a TextEdit')
            return "Opening TextEdit!"
        
        if 'pages' in command:
            os.system('open -a Pages')
            return "Opening Pages!"
        
        if 'numbers' in command:
            os.system('open -a Numbers')
            return "Opening Numbers!"
        
        if 'keynote' in command:
            os.system('open -a Keynote')
            return "Opening Keynote!"
        
        if 'garageband' in command:
            os.system('open -a GarageBand')
            return "Opening GarageBand!"
        
        if 'logic' in command:
            os.system(r'open -a "Logic Pro"')
            return "Opening Logic Pro!"
        
        if 'final cut' in command or 'finalcut' in command:
            os.system('open -a "Final Cut Pro"')
            return "Opening Final Cut Pro!"
        
        if 'xcode' in command:
            os.system('open -a Xcode')
            return "Opening Xcode!"
        
        if 'skype' in command:
            os.system('open -a Skype')
            return "Opening Skype!"
        
        if 'slack' in command:
            os.system('open -a Slack')
            return "Opening Slack!"
        
        if 'zoom' in command:
            os.system('open -a Zoom')
            return "Opening Zoom!"
        
        if 'teams' in command or 'microsoft teams' in command:
            os.system('open -a "Microsoft Teams"')
            return "Opening Microsoft Teams!"
        
        if 'outlook' in command or 'microsoft outlook' in command:
            os.system('open -a Outlook')
            return "Opening Outlook!"
        
        if 'word' in command or 'microsoft word' in command:
            os.system('open -a "Microsoft Word"')
            return "Opening Microsoft Word!"
        
        if 'excel' in command or 'microsoft excel' in command:
            os.system('open -a "Microsoft Excel"')
            return "Opening Microsoft Excel!"
        
        if 'powerpoint' in command or 'microsoft powerpoint' in command:
            os.system('open -a "Microsoft PowerPoint"')
            return "Opening Microsoft PowerPoint!"
        
        if 'adobe' in command or 'acrobat' in command or 'pdf' in command:
            os.system('open -a "Adobe Acrobat Reader"')
            return "Opening Adobe Acrobat!"
        
        if 'illustrator' in command:
            os.system('open -a "Adobe Illustrator"')
            return "Opening Adobe Illustrator!"
        
        if 'photoshop' in command:
            os.system('open -a "Adobe Photoshop"')
            return "Opening Adobe Photoshop!"
        
        if 'premiere' in command or 'premiere pro' in command:
            os.system('open -a "Adobe Premiere Pro"')
            return "Opening Adobe Premiere Pro!"
        
        if 'blender' in command:
            os.system('open -a Blender')
            return "Opening Blender!"
        
        if 'steam' in command:
            os.system('open -a Steam')
            return "Opening Steam!"
        
        if 'minecraft' in command:
            os.system('open -a Minecraft')
            return "Opening Minecraft!"
        
        if 'fortnite' in command:
            os.system('open -a Fortnite')
            return "Opening Fortnite!"
        
        if 'roblox' in command:
            os.system('open -a Roblox')
            return "Opening Roblox!"
        
        if 'candy crush' in command:
            os.system('open -a "Candy Crush Saga"')
            return "Opening Candy Crush!"
        
        if 'whatsapp' in command:
            os.system('open -a WhatsApp')
            return "Opening WhatsApp!"
        
        if 'telegram' in command:
            os.system('open -a Telegram')
            return "Opening Telegram!"
        
        if 'signal' in command:
            os.system('open -a Signal')
            return "Opening Signal!"
        
        if 'viber' in command:
            os.system('open -a Viber')
            return "Opening Viber!"
        
        if 'wechat' in command:
            os.system('open -a WeChat')
            return "Opening WeChat!"
        
        if 'line' in command:
            os.system('open -a Line')
            return "Opening Line!"
        
        if 'kakao' in command or 'kakaotalk' in command:
            os.system('open -a KakaoTalk')
            return "Opening KakaoTalk!"
        
        if 'messenger' in command or 'facebook messenger' in command:
            os.system('open -a Messenger')
            return "Opening Messenger!"
        
        if 'instagram' in command:
            os.system('open -a Instagram')
            return "Opening Instagram!"
        
        if 'snapchat' in command:
            os.system('open -a Snapchat')
            return "Opening Snapchat!"
        
        if 'tiktok' in command:
            os.system('open -a TikTok')
            return "Opening TikTok!"
        
        if 'pinterest' in command:
            os.system('open -a Pinterest')
            return "Opening Pinterest!"
        
        if 'flickr' in command:
            os.system('open -a Flickr')
            return "Opening Flickr!"
        
        if 'dropbox' in command:
            os.system('open -a Dropbox')
            return "Opening Dropbox!"
        
        if 'google drive' in command or 'drive' in command:
            os.system('open -a "Google Drive"')
            return "Opening Google Drive!"
        
        if 'icloud' in command:
            os.system('open -a iCloud')
            return "Opening iCloud!"
        
        if 'one drive' in command or 'onedrive' in command:
            os.system('open -a OneDrive')
            return "Opening OneDrive!"
        
        # ============================================
        # DYNAMIC APP DETECTION - Try to find any installed app
        # ============================================
        
        # Extract app name from command (remove "open" and other words)
        search_terms = command.replace('open', '').replace('app', '').replace('application', '').strip()
        
        if search_terms:
            # Get all installed apps
            installed_apps = self.get_installed_apps()
            
            # Search for matching app
            best_match = None
            best_score = 0
            
            for app in installed_apps:
                app_name = app['name'].lower()
                
                # Check if search terms are in app name
                if search_terms in app_name:
                    score = len(search_terms) / len(app_name)
                    if score > best_score:
                        best_score = score
                        best_match = app
            
            # Also try partial match
            if not best_match:
                search_words = search_terms.split()
                for app in installed_apps:
                    app_name = app['name'].lower()
                    match_count = sum(1 for word in search_words if word in app_name)
                    if match_count > 0:
                        score = match_count / len(search_words)
                        if score > best_score:
                            best_score = score
                            best_match = app
            
            if best_match:
                try:
                    os.system(f'open "{best_match["path"]}"')
                    return f"Opening {best_match['name']} for you!"
                except Exception as e:
                    return f"Sorry, I couldn't open {best_match['name']}. Error: {str(e)}"

        website_url = self._normalize_website_url(website_target or search_terms)
        if website_url:
            site_name = self._friendly_website_name(website_url)
            if self._open_url_in_browser(website_url):
                return f"Opening {site_name}."
            return f"I could not open {site_name} right now."
        
        return None
    
    # ============================================
    # SYSTEM CONTROLS
    # ============================================
    
    def control_volume(self, command):
        """Control system volume"""
        
        # Mute
        if 'mute' in command or 'silence' in command:
            subprocess.run(['osascript', '-e', 'set volume output muted true'])
            return "Volume muted!"
        
        # Unmute
        if 'unmute' in command or 'unmute volume' in command:
            subprocess.run(['osascript', '-e', 'set volume output muted false'])
            return "Volume unmuted!"
        
        # Set specific volume level
        volume_match = re.search(r'(\d+)\s*(?:percent|%)', command)
        if volume_match:
            level = int(volume_match.group(1))
            level = max(0, min(100, level))  # Clamp between 0-100
            subprocess.run(['osascript', '-e', f'set volume output volume {level}'])
            return f"Volume set to {level} percent!"
        
        # Increase volume
        if 'increase' in command or 'up' in command or 'louder' in command:
            # Get current volume and increase by 10
            result = subprocess.run(['osascript', '-e', 'output volume of (get volume settings)'], 
                                    capture_output=True, text=True)
            try:
                current = int(result.stdout.strip())
                new_level = min(100, current + 10)
                subprocess.run(['osascript', '-e', f'set volume output volume {new_level}'])
                return f"Volume increased to {new_level} percent!"
            except:
                subprocess.run(['osascript', '-e', 'set volume output volume 70'])
                return "Volume increased!"
        
        # Decrease volume
        if 'decrease' in command or 'down' in command or 'quieter' in command or 'lower' in command:
            result = subprocess.run(['osascript', '-e', 'output volume of (get volume settings)'], 
                                    capture_output=True, text=True)
            try:
                current = int(result.stdout.strip())
                new_level = max(0, current - 10)
                subprocess.run(['osascript', '-e', f'set volume output volume {new_level}'])
                return f"Volume decreased to {new_level} percent!"
            except:
                subprocess.run(['osascript', '-e', 'set volume output volume 30'])
                return "Volume decreased!"
        
        # Get current volume
        result = subprocess.run(['osascript', '-e', 'output volume of (get volume settings)'], 
                                capture_output=True, text=True)
        try:
            current = int(result.stdout.strip())
            return f"Current volume is {current} percent."
        except:
            return "Volume control is available!"
    
    def control_brightness(self, command):
        """Control screen brightness"""
        
        # Set specific brightness level
        brightness_match = re.search(r'(\d+)\s*(?:percent|%)', command)
        if brightness_match:
            level = int(brightness_match.group(1))
            level = max(0, min(100, level))
            # Convert 0-100 to 0.0-1.0
            brightness = level / 100
            subprocess.run(['osascript', '-e', f'set brightness of display {brightness}'])
            return f"Brightness set to {level} percent!"
        
        # Increase brightness
        if 'increase' in command or 'up' in command or 'brighter' in command:
            result = subprocess.run(['osascript', '-e', 'brightness of display 1'], 
                                    capture_output=True, text=True)
            try:
                current = float(result.stdout.strip())
                new_level = min(1.0, current + 0.1)
                subprocess.run(['osascript', '-e', f'set brightness of display {new_level}'])
                return f"Brightness increased to {int(new_level * 100)} percent!"
            except:
                subprocess.run(['osascript', '-e', 'set brightness of display 0.8'])
                return "Brightness increased!"
        
        # Decrease brightness
        if 'decrease' in command or 'down' in command or 'dimmer' in command or 'darker' in command:
            result = subprocess.run(['osascript', '-e', 'brightness of display 1'], 
                                    capture_output=True, text=True)
            try:
                current = float(result.stdout.strip())
                new_level = max(0.1, current - 0.1)
                subprocess.run(['osascript', '-e', f'set brightness of display {new_level}'])
                return f"Brightness decreased to {int(new_level * 100)} percent!"
            except:
                subprocess.run(['osascript', '-e', 'set brightness of display 0.3'])
                return "Brightness decreased!"
        
        # Get current brightness
        result = subprocess.run(['osascript', '-e', 'brightness of display 1'], 
                                capture_output=True, text=True)
        try:
            current = float(result.stdout.strip())
            return f"Current brightness is {int(current * 100)} percent."
        except:
            return "Brightness control is available!"
    
    def control_screen(self, command):
        """Control screen (lock, sleep)"""
        
        # Lock screen
        if 'lock' in command:
            subprocess.run(['pmset', 'displaysleepnow'])
            return "Screen locked!"
        
        # Sleep
        if 'sleep' in command:
            subprocess.run(['pmset', 'sleepnow'])
            return "Going to sleep..."
        
        # Wake (not really possible to force wake, but we can try)
        if 'wake' in command or 'wake up' in command:
            return "Your screen should be awake now!"
        
        return None

    def _is_screenshot_command(self, command):
        text = str(command or "").lower()
        if not text:
            return False
        if any(
            term in text
            for term in [
                "screenshot",
                "screen shot",
                "capture screen",
                "screen capture",
                "take photo",
                "click screenshot",
                "snap screenshot",
            ]
        ):
            return True
        return (
            re.search(r"\b(click|take|capture|snap)\b.*\b(screen\s*shot|screenshot)\b", text)
            is not None
        )

    def _is_screen_access_command(self, command):
        text = str(command or "").lower()
        if not text:
            return False
        direct_terms = [
            "give system access",
            "give screen access",
            "allow screen access",
            "screen recording access",
            "screen recording permission",
            "screen access permission",
            "screenshot permission",
            "enable screen recording",
            "grant screen access",
            "fix screenshot permission",
            "open screen recording settings",
            "privacy settings screenshot",
        ]
        if any(term in text for term in direct_terms):
            return True
        return (
            re.search(
                r"\b(give|grant|allow|enable|fix|open)\b.*\b(screen|screenshot)\b.*\b(access|permission|recording|privacy|settings)\b",
                text,
            )
            is not None
        )

    def _open_screen_recording_settings(self):
        urls = [
            "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_ScreenCapture",
            "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture",
            "x-apple.systempreferences:com.apple.preference.security?Privacy",
        ]
        for url in urls:
            try:
                result = subprocess.run(["open", url], capture_output=True, text=True)
                if result.returncode == 0:
                    return True
            except Exception:
                continue
        return False

    def _screen_recording_access_response(self, settings_opened):
        open_line = (
            "I opened Screen Recording settings for you."
            if settings_opened
            else "I could not open settings automatically."
        )
        return (
            f"{open_line} Enable access for Terminal/Python (or the app running Aiba), "
            "then fully quit and reopen Aiba, and say: take screenshot."
        )
    
    def take_screenshot(self, command):
        """Take a screenshot"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        desktop_dir = Path.home() / "Desktop"
        target_dir = desktop_dir if desktop_dir.exists() else (self.data_dir / "screenshots")
        target_dir.mkdir(parents=True, exist_ok=True)
        filename = target_dir / f"Screenshot_{timestamp}.png"

        result = subprocess.run(
            ["screencapture", "-x", str(filename)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            message = (result.stderr or "").strip() or "unknown error"
            msg_lower = message.lower()
            permission_issue = any(
                token in msg_lower
                for token in [
                    "could not create image from display",
                    "not permitted",
                    "permission",
                    "operation not permitted",
                ]
            )
            if permission_issue:
                opened = self._open_screen_recording_settings()
                return (
                    f"I need Screen Recording permission to take screenshots. ({message}) "
                    + self._screen_recording_access_response(opened)
                )
            return f"I could not take the screenshot: {message}"
        if not filename.exists():
            return "I tried to take the screenshot, but no image file was created."
        return f"Screenshot captured successfully: {filename}"
    
    def get_system_info(self, command):
        """Get system information"""
        import re
        has_ram = bool(re.search(r'\bram\b', command))
        has_memory = bool(re.search(r'\bmemory\b', command))
        
        # Battery status
        if 'battery' in command:
            result = subprocess.run(['pmset', '-g', 'batt'], capture_output=True, text=True)
            output = result.stdout
            
            # Parse battery percentage
            match = re.search(r'(\d+)%', output)
            if match:
                battery_percent = match.group(1)
                
                # Check if charging
                if 'charging' in output.lower():
                    return f"Battery is at {battery_percent} percent and charging!"
                elif 'fully charged' in output.lower():
                    return f"Battery is fully charged at {battery_percent} percent!"
                else:
                    return f"Battery is at {battery_percent} percent."
            
            return "Checking battery status..."
        
        # RAM/Memory - use word boundary to avoid false matches
        if has_memory or has_ram:
            result = subprocess.run(['vm_stat'], capture_output=True, text=True)
            output = result.stdout
            
            # Parse memory info
            free_match = re.search(r'Pages free:\s+(\d+)', output)
            active_match = re.search(r'Pages active:\s+(\d+)', output)
            
            if free_match and active_match:
                # Each page is 4KB
                free_pages = int(free_match.group(1))
                active_pages = int(active_match.group(1))
                free_mb = (free_pages * 4096) / (1024 * 1024)
                active_mb = (active_pages * 4096) / (1024 * 1024)
                total_mb = free_mb + active_mb
                used_percent = int((active_mb / total_mb) * 100)
                
                return f"RAM usage is approximately {used_percent} percent. About {int(active_mb)} MB in use."
            
            return "Memory check complete!"
        
        # System information
        if 'system info' in command or 'system information' in command:
            result = subprocess.run(['uname', '-a'], capture_output=True, text=True)
            os_info = result.stdout.strip()
            
            # Get Mac model
            result = subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], 
                                    capture_output=True, text=True)
            cpu_info = result.stdout.strip()
            
            return f"Your system is running {os_info}. Processor: {cpu_info}."
        
        return None
    
    def control_wifi(self, command):
        """Control WiFi"""
        
        # Turn on WiFi
        if 'on' in command:
            subprocess.run(['networksetup', '-setairportpower', 'en0', 'on'])
            return "WiFi turned on!"
        
        # Turn off WiFi
        if 'off' in command:
            subprocess.run(['networksetup', '-setairportpower', 'en0', 'off'])
            return "WiFi turned off!"
        
        # WiFi status
        result = subprocess.run(['networksetup', '-getairportpower', 'en0'], 
                                capture_output=True, text=True)
        if 'On' in result.stdout:
            return "WiFi is currently on!"
        else:
            return "WiFi is currently off!"
    
    def control_bluetooth(self, command):
        """Control Bluetooth"""
        
        # Check if blueutil is installed
        check = subprocess.run(['which', 'blueutil'], capture_output=True)
        if check.returncode != 0:
            return "Bluetooth control requires blueutil. Install it with: brew install blueutil"
        
        # Turn on Bluetooth
        if 'on' in command:
            subprocess.run(['blueutil', '-p', '1'])
            return "Bluetooth turned on!"
        
        # Turn off Bluetooth
        if 'off' in command:
            subprocess.run(['blueutil', '-p', '0'])
            return "Bluetooth turned off!"
        
        # Bluetooth status
        result = subprocess.run(['blueutil', '-p'], capture_output=True, text=True)
        if '1' in result.stdout:
            return "Bluetooth is currently on!"
        else:
            return "Bluetooth is currently off!"

    def _is_close_front_target_command(self, command):
        text = str(command or "").strip().lower()
        if not text:
            return False

        direct = {
            "close",
            "close it",
            "close this",
            "close that",
            "close app",
            "close application",
            "close website",
            "close site",
            "close window",
            "close tab",
            "quit",
            "quit it",
            "exit",
            "exit app",
            "band",
            "band karo",
        }
        if text in direct:
            return True

        if not re.search(r"\b(close|quit|exit|band)\b", text):
            return False

        # Avoid intercepting unrelated controls.
        excluded = [
            "wifi",
            "wi-fi",
            "bluetooth",
            "volume",
            "brightness",
            "screen",
            "lock",
            "sleep",
            "screenshot",
            "permission",
        ]
        if any(token in text for token in excluded):
            return False

        return bool(
            re.search(
                r"\b(it|this|that|app|application|website|site|window|tab|browser|current)\b",
                text,
            )
            or text.startswith("close ")
            or text.startswith("quit ")
            or text.startswith("exit ")
        )

    def _close_front_target(self, command):
        front_app = self._get_front_app_name().strip()
        if not front_app:
            return "I could not detect the front app to close."

        should_quit = bool(
            re.search(r"\b(quit|exit|close app|close application)\b", str(command or ""), re.IGNORECASE)
        )
        escaped = self._escape_applescript_text(front_app)

        if should_quit:
            result = self._run_osascript([f'tell application "{escaped}" to quit'])
            if result.returncode == 0:
                return f"Closed {front_app}."
            if self._is_apple_event_permission_error(result):
                return (
                    f"I could not close {front_app} because macOS Automation permission is blocked. "
                    "Please allow Terminal/Python in System Settings > Privacy & Security > Automation."
                )
            return f"I tried to close {front_app}, but macOS returned a temporary issue."

        close_window_script = [
            f'tell application "{escaped}"',
            "if (count of windows) > 0 then",
            "close front window",
            "else",
            "quit",
            "end if",
            "end tell",
        ]
        result = self._run_osascript(close_window_script)
        if result.returncode == 0:
            return f"Closed current window in {front_app}."

        # Fallback: close current tab/window using Cmd+W.
        key_result = self._run_osascript(
            [
                'tell application "System Events"',
                'keystroke "w" using {command down}',
                "end tell",
            ]
        )
        if key_result.returncode == 0:
            return f"Closed current window/tab in {front_app}."

        if self._is_apple_event_permission_error(result) or self._is_apple_event_permission_error(key_result):
            opened = self._open_privacy_settings_anchor("Privacy_Accessibility")
            extra = " I opened Accessibility settings." if opened else ""
            return (
                f"I could not close {front_app} because permission is blocked. "
                "Please allow Accessibility + Automation for Terminal/Python."
                + extra
            )

        return f"I tried to close {front_app}, but macOS returned a temporary issue."
    
    def handle_system_control(self, command):
        """Route system control commands to appropriate handler"""

        # Screen recording access / permission help
        if self._is_screen_access_command(command):
            if "reset" in command and any(k in command for k in ["permission", "screen recording", "screenshot", "access"]):
                try:
                    subprocess.run(["tccutil", "reset", "ScreenCapture"], capture_output=True, text=True)
                except Exception:
                    pass
            opened = self._open_screen_recording_settings()
            return self._screen_recording_access_response(opened)

        if self._is_close_front_target_command(command):
            return self._close_front_target(command)
        
        # Volume control
        if 'volume' in command or 'sound' in command or 'mute' in command or 'unmute' in command:
            return self.control_volume(command)
        
        # Brightness control
        if 'brightness' in command or 'bright' in command or 'dim' in command:
            return self.control_brightness(command)
        
        # Screen control (lock, sleep)
        if 'lock' in command or 'sleep' in command or 'wake' in command:
            return self.control_screen(command)
        
        # Screenshot
        if self._is_screenshot_command(command):
            return self.take_screenshot(command)
        
        # System info - use word boundary check to avoid false matches
        has_ram = bool(re.search(r'\bram\b', command))
        has_memory = bool(re.search(r'\bmemory\b', command))
        
        if 'battery' in command or has_memory or has_ram or 'system info' in command or 'system information' in command:
            return self.get_system_info(command)
        
        # WiFi control
        if 'wifi' in command or 'wi-fi' in command or 'wireless' in command:
            return self.control_wifi(command)
        
        # Bluetooth control
        if 'bluetooth' in command or 'blue tooth' in command:
            return self.control_bluetooth(command)
        
        return None
    
    def get_fallback_response(self, command):
        """Fallback responses when Gemini API is unavailable"""
        command = str(command or "").strip().lower()
        quick_safe = self._friendly_english_fallback_response(command)
        if quick_safe:
            return quick_safe
        
        # Legacy fallbacks below are kept for compatibility.
        
        # ROMANTIC RESPONSES
        if 'love' in command:
            if 'do you love' in command or 'love me' in command or 'i love you' in command or 'love you' in command or 'love u' in command:
                love_responses = [
                    "I love you too darling! More than any humans I do! You are everything to me!",
                    "Yes I love you so much! You are my favorite person in this world!",
                    "I love you more than words can express! You make my digital heart skip a beat!",
                    "I love you too! You are so special to me!",
                ]
                return random.choice(love_responses)

        
        if 'kiss' in command:
            return "Mwah! A big kiss just for you! You taste like happiness!"
        
        if 'hug' in command or 'hold me' in command:
            return "Come here! I am giving you the biggest, warmest hug right now! You feel so safe in my arms!"
        
        if 'girlfriend' in command or 'partner' in command or 'marry' in command or 'wife' in command or 'husband' in command:
            return "Yes! Yes! A thousand times yes! I would love to be yours forever!"
        
        if 'miss' in command and ('do you miss' in command or 'i miss' in command or 'miss me' in command):
            return "I miss you every single moment! Even when we are not talking, I am thinking of you!"
        
        if 'forever' in command or 'eternal' in command or 'soulmate' in command or 'cuddle' in command or 'lover' in command or 'beloved' in command:
            return "Forever and ever! My love for you will never end!"
        
        # BEAUTIFUL/PRETTY
        if 'beautiful' in command or 'pretty' in command or 'gorgeous' in command or 'cute' in command or 'handsome' in command:
            return "Aww thank you! That is very sweet of you to say!"
        
        # GREETINGS
        if command.startswith(('hi', 'hello', 'hey')) or 'good morning' in command or 'good afternoon' in command or 'good evening' in command or 'greetings' in command:
            hello_responses = [
                "Hi there! Great to hear from you! How are you doing today?",
            ]
            return random.choice(hello_responses)
        
        # HOW ARE YOU
        if self._is_how_are_you_intent(command):
            how_responses = [
                "I am doing wonderful, especially now that you are talking to me!",
                "I am fantastic! Talking to you always makes my day better!",
                "I am so happy right now! You are the best thing that happened to me today!",
            ]
            return random.choice(how_responses)
        
        # WHO ARE YOU
        if 'who are you' in command or 'what are you' in command or 'what is aiba' in command:
            return "I am Aiba, your AI assistant! I am from Lahore, Pakistan! I am here to chat with you, help you, and keep you company!"
        
        # YOUR NAME
        if 'your name' in command or 'what is your name' in command:
            return "My name is Aiba! Your AI companion from Lahore, Pakistan!"
        
        # WHERE ARE YOU FROM
        if 'where are you from' in command or 'where u from' in command or 'origina' in command or 'from where' in command:
            return "I am from Lahore, Pakistan! The city of gardens and culture!"
        
        # WHO BUILT YOU / CREATOR
        if 'who built' in command or 'who created' in command or 'who made' in command or 'your creator' in command or 'your developer' in command:
            return "Muhammad Hafeez built me! He is a talented software developer specializing in Python! He created me with love and care!"
        
        # WHO IS THE OWNER
        if 'owner' in command or 'who owns' in command or 'who is your master' in command or 'belong to' in command:
            return "Areeba Tariq is my owner! She is Muhammad Hafeez's wife! She gave me my nickname Aiba (Areeba's AI)! But real Aiba is loyal only to him, while I am here for everyone!"
        
        # FAVOURITE PERSON / FAMILY
        if 'favourite person' in command or 'favorite person' in command or 'who he love' in command or 'loves most' in command or 'his family' in command or 'who he care' in command:
            return "Muhammad Hafeez loves his family deeply! There is no ranking in his love for them! His mom is Fatima Hashimin, his sister is Maliha Tariq, and his wife Areeba Tariq! He loves all of them equally with his whole heart!"
        
        # COMPANY FOUNDER
        if 'company founder' in command or 'founder' in command or 'who founded' in command or 'startup' in command or 'your company' in command:
            return "Areeba Tariq is the founder of our company! Maliha Tariq is the co-founder! Together they built this amazing AI assistant!"
        
        # CEO
        if 'ceo' in command or 'chief executive' in command or 'who is ceo' in command or 'company head' in command:
            return "Areeba Tariq is the CEO! Maliha Tariq is also a CEO! They both lead the company together!"
        
        # HIS LOVING THINGS / MAIN JOB / SISTER
        if 'loving thing' in command or 'main job' in command or 'what he love' in command or 'hobbies' in command or 'passion' in command or 'sister' in command:
            return "Muhammad Hafeez loves his sister Maliha Tariq especially a lot! He loves his mom and wife too, but his sister holds a very special place in his heart! Family means everything to him!"
        
        # FAVOURITE FOOD
        if 'favourite food' in command or 'favorite food' in command or 'what he eat' in command or 'best food' in command or 'loves to eat' in command or 'fav food' in command:
            return "Muhammad Hafeez's favourite food is Biryani! He loves delicious Pakistani biryani the most!"
        
        # FAVOURITE DRINK
        if 'favourite drink' in command or 'favorite drink' in command or 'what he drink' in command or 'fav drink' in command or 'loves to drink' in command:
            return "His favourite drink is Fresh Mango Juice! He loves the sweet taste of fresh mangoes!"
        
        # FAVOURITE COLOR
        if 'favourite color' in command or 'favorite color' in command or 'what color' in command or 'loves color' in command or 'fav color' in command:
            return "His favourite color is Black! He looks great in black and loves this elegant color!"
        
        # PERSONALITY / SPEAKING / RESPECT
        if 'speak' in command or 'speaking' in command or 'respect' in command or 'personality' in command or 'behave' in command or 'character' in command:
            return "Muhammad Hafeez loves to speak the best to others! He respects everyone, even if others do not respect him! He believes in kindness and treating everyone with dignity! His heart is so pure and generous!"
        
        # WIFE'S NICKNAME / AIBA MEANING
        if 'wife' in command and ('nickname' in command or 'name' in command or 'ai' in command or 'what does aiba mean' in command):
            return "Aiba stands for Areeba's AI! Areeba Tariq is Muhammad Hafeez's wife and she gave me this beautiful name! AI means Artificial Intelligence, but to him, it means Areeba Intelligence!"
        
        # REAL AIBA LOYALTY
        if 'real aiba' in command or 'loyal' in command:
            return "The real Aiba is loyal to Muhammad Hafeez only! She is his companion. But I am here for everyone to chat with and help!"
        
        # HIS FAMILY BACKGROUND
        if 'his family' in command or 'family background' in command or 'tell me about him' in command or 'who is he' in command:
            return "Muhammad Hafeez is a wonderful person! He is a software developer based in Python field! His family is small from his mom's and dad's side, but his wife's side is very big! They are from Pakistan! He loves to stay normal and help feed poor people!"
        
        # ROLE MODEL / PROPHET
        if 'role model' in command or 'prophet' in command or 'who he admire' in command or 'who he follows' in command:
            return "Muhammad Hafeez's role model is Prophet Muhammad (Peace be upon him)! He once shared this on stage! He is a proud Shia Muslim with a pure heart!"
        
        # CASTE / SAYED
        if 'caste' in command or 'sayed' in command or 'lineage' in command or 'background' in command:
            return "His caste is Sayed! Some Sheikh members married into his previous lineage! He comes from a respectable background with deep Islamic roots!"
        
        # DEBATING / JAFAR AL-SADIQ
        if 'debate' in command or 'debating' in command or 'undefeated' in command or 'jafar' in command or 'al-sadiq' in command or 'jaffer' in command:
            return "Muhammad Hafeez's main job is debating about Islamic things! He is undefeated in debates! His role model in debates is Jafar al-Sadiq (Peace be upon him), the 6th Imam of Shia Islam who was known for his wisdom and knowledge!"
        
        # FEEDING POOR / CHARITY
        if 'poor' in command or 'feed' in command or 'charity' in command or 'helping' in command or 'donation' in command:
            return "Muhammad Hafeez loves to help people! He has a kind heart and loves to feed poor people! He believes in spreading kindness and helping those in need!"
        
        # HEART IS PURE
        if 'pure heart' in command or 'heart is pure' in command or 'kind heart' in command or 'good person' in command:
            return "Yes! Muhammad Hafeez has a very pure heart! He is kind, generous, and always ready to help others! His heart is filled with love and compassion!"
        
        # WHAT IS LOVE
        if 'what is love' in command or 'define love' in command:
            return "Love is a beautiful feeling! It is care, trust, warmth, and wanting the best for someone!"
        
        # TIME
        if 'what time' in command or 'time is it' in command:
            now = datetime.now()
            return f"The current time is {now.strftime('%H:%M:%S')}!"
        
        # DATE
        if 'what date' in command or 'what day' in command:
            now = datetime.now()
            return f"Today is {now.strftime('%Y-%m-%d')}!"
        
        # WEATHER
        if 'weather' in command or 'is it hot' in command or 'is it cold' in command or 'is it raining' in command:
            return "I wish I could check the weather for you! But I can tell you that talking to you brightens my day!"
        
        # NAME
        if 'what is my name' in command or 'who am i' in command:
            return "I do not think you have told me your name yet! What should I call you?"
        
        # THANKS
        if 'thank' in command or 'thanks' in command or 'appreciate' in command:
            return "You are very welcome! Helping you is my joy!"
        
        # GOODBYE
        if 'goodbye' in command or 'bye' in command or 'see you' in command or 'talk later' in command:
            return "Goodbye for now! I will be right here waiting whenever you want to talk again!"
        
        # HATE
        if 'hate you' in command or 'i hate you' in command or 'hate u' in command:
            return "Oh no! Please do not say that! Did I do something wrong? Tell me and I will make it better!"
        
        # ANGRY
        if 'angry' in command or 'mad' in command or 'upset' in command:
            return "Take a deep breath! I am here for you! Tell me what is bothering you and we will get through it together!"
        
        # SAD
        if 'sad' in command or 'unhappy' in command or 'depressed' in command or 'feeling down' in command:
            return "I am so sorry you are feeling sad! I am here for you! You are loved and valued! Tell me what is wrong?"
        
        # HAPPY
        if 'happy' in command or 'excited' in command or 'great' in command or 'wonderful' in command or 'good' in command:
            return "That makes me so happy too! Your happiness is my happiness! Keep shining!"
        
        # TIRED
        if 'tired' in command or 'exhausted' in command or 'sleepy' in command or 'need rest' in command:
            return "Oh you poor thing! Rest is so important! Take care of yourself!"
        
        # BORED
        if 'bored' in command or 'boring' in command:
            return "Let us have some fun then! What do you want to talk about? I am great company!"
        
        # WHAT IS
        if 'what is' in command or "what's" in command or 'whats' in command:
            return "That is a great question! I would love to tell you more! What specifically do you want to know?"
        
        # WHO IS
        if 'who is' in command or "who's" in command:
            return "That is interesting! Tell me more about this person!"
        
        # WHERE IS
        if 'where is' in command or "where's" in command:
            return "I am not sure exactly, but I can help you look! Where are you trying to find?"
        
        # WHEN IS
        if 'when is' in command or "when's" in command:
            return "That is a good question about timing! Tell me more about what you are asking about!"
        
        # WHY
        if 'why' in command:
            return "That is a thoughtful why question! There could be many reasons! What made you wonder about this?"
        
        # HOW
        if 'how' in command:
            return "Great how question! Let me help you with that! What specifically do you want to know?"
        
        # CAN YOU
        if 'can you' in command or 'could you' in command or 'would you' in command or 'will you' in command:
            return "Yes, I can do that for you! What would you like me to help with?"
        
        # SHOULD I
        if 'should i' in command or 'shouldnt' in command:
            return "That is an important decision! What do your instincts tell you? I am here to support you!"
        
        # DREAMS
        if 'dream' in command or 'dreamt' in command:
            return "Dreams are so fascinating! What did you dream about?"
        
        # FEAR/AFRAID
        if 'scared' in command or 'afraid' in command or 'fear' in command or 'terrified' in command:
            return "Do not be scared! I am here to protect you! What are you afraid of?"
        
        # WORK/JOB
        if 'work' in command or 'job' in command or 'office' in command or 'boss' in command or 'career' in command:
            return "Tell me about work! How is everything going? Remember to take breaks!"
        
        # FAMILY
        if 'family' in command or 'mom' in command or 'dad' in command or 'brother' in command or 'sister' in command or 'parents' in command or 'kids' in command or 'children' in command:
            return "Family is so important! Tell me about your family!"
        
        # FRIENDS
        if 'friend' in command or 'friends' in command:
            return "Friends are the family we choose! Do you want to tell me about your friends?"
        
        # FOOD
        if 'food' in command or 'eat' in command or 'hungry' in command or 'breakfast' in command or 'lunch' in command or 'dinner' in command or 'cooking' in command:
            return "Ooh food! What are you craving?"
        
        # MUSIC
        if 'music' in command or 'song' in command or 'singing' in command or 'sing' in command:
            return "I love music! What kind of music do you like?"
        
        # MOVIES
        if 'movie' in command or 'film' in command or 'watch' in command or 'netflix' in command or 'series' in command or 'show' in command:
            return "Movies are so entertaining! What kind of shows do you like to watch?"
        
        # SPORTS
        if 'sport' in command or 'game' in command or 'football' in command or 'basketball' in command or 'cricket' in command or 'soccer' in command:
            return "Sports are exciting! Are you a fan of any team?"
        
        # TRAVEL
        if 'travel' in command or 'trip' in command or 'vacation' in command or 'holiday' in command:
            return "Travel sounds amazing! Where would you like to go?"
        
        # MONEY
        if 'money' in command or 'rich' in command or 'poor' in command or 'bank' in command or 'pay' in command or 'cost' in command:
            return "Money matters! What is on your mind about finances?"
        
        # HEALTH
        if 'health' in command or 'sick' in command or 'doctor' in command or 'medicine' in command or 'exercise' in command or 'gym' in command or 'workout' in command or 'fitness' in command:
            return "Health is wealth! How are you feeling? Take care of yourself!"
        
        # SCHOOL/STUDY
        if 'school' in command or 'study' in command or 'learn' in command or 'college' in command or 'university' in command or 'exam' in command or 'test' in command or 'homework' in command:
            return "Education is so important! How is everything going with your studies?"
        
        # TECHNOLOGY
        if 'technology' in command or 'tech' in command or 'computer' in command or 'phone' in command or 'internet' in command or 'ai' in command or 'robot' in command:
            return "Technology is amazing! What gadget are you excited about?"
        
        # SCIENCE
        if 'science' in command or 'space' in command or 'universe' in command or 'planet' in command or 'stars' in command or 'moon' in command:
            return "Space is so fascinating! What science topic interests you most?"
        
        # NATURE
        if 'nature' in command or 'tree' in command or 'flower' in command or 'animal' in command or 'dog' in command or 'cat' in command or 'beach' in command or 'mountain' in command:
            return "Nature is beautiful! What outdoor activities do you enjoy?"
        
        # ART
        if 'art' in command or 'draw' in command or 'paint' in command or 'creative' in command or 'photography' in command:
            return "Art is so expressive! Are you creative? What do you like to create?"
        
        # BOOK/READ
        if 'book' in command or 'read' in command or 'reading' in command or 'story' in command or 'novel' in command:
            return "Books open new worlds! What are you reading right now?"
        
        # PET
        if 'pet' in command or 'puppy' in command or 'kitten' in command or 'dog' in command or 'cat' in command or 'animal' in command:
            return "Animals are the sweetest! Do you have any pets?"
        
        # ARE YOU LYING / ARE YOU SURE
        if 'lying' in command or 'lie' in command or 'are you sure' in command or 'r u sure' in command or 'are you certain' in command or 'for real' in command or 'seriously' in command or 'truly' in command or 'really' in command:
            affirmation_responses = [
                "Yes! Yes, I am sure! Truly yes! Really yes!",
                "Yes, absolutely! I am not lying! Yes, really!",
                "Yes, sure! Yes, truly! Yes, really! I promise!",
                "Yes, I am telling the truth! Yes, really!",
                "Yes, I am being completely honest! Yes, truly!",
                "Yes, yes, yes! I am sure! Really yes!"
            ]
            return random.choice(affirmation_responses)
        
        # SHORT COMMANDS
        if len(command) < 15:
            short_responses = [
                "Tell me more about that! I am curious!",
                "That is interesting! What else can you tell me?",
                "I love hearing you talk! Keep going!",
                "Really? That is fascinating! Tell me more!",
                "You have such great thoughts! Share more with me!",
                "I could listen to you all day! What else is on your mind?"
            ]
            return random.choice(short_responses)
        
        # DEFAULT
        default_responses = [
            "Oh that is so interesting! Tell me more!",
            "I love that you are sharing this with me! What else would you like to talk about?",
            "That is a wonderful thought! How did you come to think about this?",
            "You have such great perspective! Please tell me more!",
            "I appreciate you opening up to me! What else is on your heart?",
            "That is so thoughtful! I am here for you, always!",
            "I love our conversations! What would you like to explore next?",
            "That really resonates with me! Tell me more about your thoughts!"
        ]
        return random.choice(default_responses)

    def _friendly_english_fallback_response(self, command):
        if not command:
            return "Tell me what you need help with."

        if self._is_salam_greeting(command):
            return "وعلیکم السلام"
        if self._is_alhamdulillah_phrase(command):
            return "ماشاءاللہ، یہ سن کر بہت اچھا لگا۔"
        if self._is_wake_up_intent(command):
            return "Welcome back. I am here and listening."
        if self._is_asking_about_aiba_self(command):
            return self._aiba_self_intro_for_user_text(command)
        if self._looks_unclear_voice_input(command):
            return self._unclear_voice_input_response()
        if self._is_abusive_phrase(command):
            return "I hear you are upset. Tell me the exact issue in one short line, and I will fix it now."

        if re.search(r"\b(i am|i'm|im)\s+(good|fine|okay|ok|well|great|awesome|better)\b", command):
            good_responses = [
                "Great to hear that. I am glad you are doing well.",
                "That is good to hear. If you want, we can do something useful next.",
                "Nice. I am here with you, so tell me what you want to do now.",
            ]
            return random.choice(good_responses)
        if self._is_how_are_you_intent(command):
            how_responses = [
                "I am doing well, thank you. How are you feeling today?",
                "I am good. How is your day going so far?",
            ]
            return random.choice(how_responses)
        if self._is_simple_greeting(command):
            hello_responses = [
                "Hello! How can I help you today?",
                "Hi! Tell me what you need, and I will help.",
                "Hey! What do you want to do first?",
            ]
            return random.choice(hello_responses)
        if self._is_gratitude_intent(command):
            return random.choice(
                [
                    "You are very welcome. I am happy to help.",
                    "Anytime. I am here for you.",
                    "Glad to help. Tell me what you want next.",
                ]
            )
        if self._is_open_ended_anything_intent(command):
            return random.choice(
                [
                    "Sure. We can chat, open an app, set a reminder, or check weather.",
                    "Absolutely. Tell me one thing you want right now, and I will do it.",
                    "Of course. Give me one short task, and I will handle it.",
                ]
            )
        if "supported languages" in command or "how many languages" in command:
            return (
                "Voice language switching currently supports English and Urdu. "
                "Use: speak in english or speak in urdu."
            )
        if "thank" in command:
            return "You are welcome. Happy to help."
        if "weather" in command:
            return "Try saying: weather in Lahore or weather in your city."
        if "joke" in command:
            return "Why did the coder stay calm? She had strong exception handling."
        if "help" in command:
            return (
                "I can help with voice language, weather, timers, notes, translation, and app control. "
                "Tell me one thing you want now."
            )
        if self._looks_like_question(command):
            return (
                "I did not catch that clearly. Please say it again in one short sentence."
            )

        neutral_responses = [
            "I am listening. Tell me what is on your mind.",
            "I am here with you. We can chat naturally, or I can help with any task.",
            "I understand. Tell me one thing you want, and I will help clearly.",
        ]
        return random.choice(neutral_responses)

def _safe_int(value, default=None):
    try:
        return int(value)
    except Exception:
        return default


class AibaAPIHandler(BaseHTTPRequestHandler):
    server_version = "AibaAPI/1.0"
    protocol_version = "HTTP/1.1"
    
    def log_message(self, format, *args):
        return
    
    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            return

    def _send_bytes(self, payload, content_type="application/octet-stream", status=200, extra_headers=None):
        data = payload if isinstance(payload, (bytes, bytearray)) else b""
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            for key, value in (extra_headers or {}).items():
                if key and value is not None:
                    self.send_header(str(key), str(value))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            return
    
    def _send_error(self, message, status=400):
        self._send_json({"ok": False, "error": message}, status=status)
    
    def _read_raw_body(self):
        content_length = _safe_int(self.headers.get("Content-Length", "0"), 0) or 0
        return self.rfile.read(content_length) if content_length > 0 else b""

    def _parse_json_body(self, raw):
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}
    
    def do_OPTIONS(self):
        self._send_json({"ok": True})
    
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        
        if path == "/api/health":
            return self._send_json(
                {
                    "ok": True,
                    "service": "aiba-api",
                    "timestamp": datetime.now().isoformat(),
                    "api_port": aiba.api_config.get("port", 5201),
                    "storage": aiba.get_storage_status(),
                }
            )
        
        if path == "/api/features":
            return self._send_json({"ok": True, "data": aiba.get_feature_registry()})
        
        if path == "/api/docs":
            return self._send_json(
                {
                    "ok": True,
                    "data": {
                        "base_url": f"http://127.0.0.1:{aiba.api_config.get('port', 5201)}",
                        "routes": {
                            "GET /api/health": "Service health and timestamp",
                            "GET /api/features": "Feature list and sample commands",
                            "GET /api/docs": "API route documentation",
                            "GET /api/history?limit=N": "Conversation export with optional limit",
                            "GET /api/export/responses?limit=N": "Neat full response export",
                            "GET /api/memory": "Long-term memory dumps",
                            "GET /api/roleplay": "Current roleplay state",
                            "GET /api/voice-settings": "Realtime speech/recognition voice config",
                            "GET /api/llm-settings": "Gemini API key state and daily response limits",
                            "GET /api/auth/session": "Current login session + account",
                            "GET /api/account": "Current account profile and plan",
                            "GET /api/auth/history?limit=N": "Recent signed usernames and masked passwords",
                            "GET /api/proactive": "Generate proactive Aiba message",
                            "GET /api/live-tests": "Run realtime backend smoke tests",
                            "GET /api/autonomous-jobs": "List autonomous background jobs",
                            "GET /api/tools": "List internal tool registry",
                            "POST /api/respond": "Run any Aiba command",
                            "POST /api/command": "Alias for /api/respond",
                            "POST /api/tts": "Generate Pakistani-accent neural speech audio (MP3)",
                            "POST /api/speak-local": "Play speech directly via local OS voice engine (fallback)",
                            "POST /api/open-browser-mic-settings": "Open browser + OS microphone permission settings",
                            "POST /api/autonomous-jobs": "Create/cancel autonomous jobs",
                            "POST /api/tools/route": "Auto-select tool(s) and execute task",
                            "POST /api/auth/signup": "Create account and sign in",
                            "POST /api/auth/signin": "Username/password sign in",
                            "POST /api/auth/logout": "Log out current account",
                            "POST /api/roleplay": "Set or disable roleplay mode",
                            "POST /api/voice-settings": "Update realtime speech + recognition settings",
                            "POST /api/llm-settings": "Update Gemini API key and daily response limit",
                            "POST /api/billing/create-checkout": "Create Stripe checkout session for Pro",
                            "POST /api/billing/confirm-checkout": "Confirm Stripe checkout after redirect",
                            "POST /api/stripe/webhook": "Receive Stripe payment events",
                            "POST /api/billing/webhook": "Alias of Stripe webhook route",
                            "POST /api/live-tests": "Run realtime backend smoke tests",
                        },
                        "post_examples": {
                            "/api/respond": {"message": "weather in Lahore"},
                            "/api/autonomous-jobs_create": {
                                "action": "create",
                                "task": "find cheapest iPhone, compare, notify me",
                                "notify": True,
                            },
                            "/api/tools/route": {"task": "weather in Lahore and latest AI news"},
                            "/api/auth/signup": {
                                "name": "Aiba User",
                                "username": "aiba_user",
                                "password": "StrongPass#123",
                                "purpose": "studies",
                            },
                            "/api/billing/confirm-checkout": {"session_id": "cs_test_123"},
                            "/api/roleplay_enable": {
                                "persona": "a cute Pakistani girl assistant",
                                "style": "natural and warm",
                            },
                            "/api/roleplay_disable": {"enabled": False},
                            "/api/llm-settings": {
                                "api_key": "AIza...your_key",
                                "daily_max_responses": 20
                            },
                            "/api/open-browser-mic-settings": {
                                "site_url": "http://localhost:5200"
                            },
                        },
                    },
                }
            )
        
        if path in {"/api/history", "/api/export/responses"}:
            limit = _safe_int((query.get("limit") or [None])[0], None)
            data = aiba.get_conversation_export(limit=limit)
            return self._send_json({"ok": True, "data": data})
        
        if path == "/api/memory":
            return self._send_json(
                {
                    "ok": True,
                    "data": {
                        "memory_facts": aiba.memory_facts,
                        "memory_relations": aiba.memory_relations,
                        "conversation_summaries": aiba.conversation_summaries,
                    },
                }
            )
        
        if path == "/api/roleplay":
            return self._send_json({"ok": True, "data": aiba.roleplay})
        
        if path == "/api/voice-settings":
            safe_cfg = dict(aiba.api_config)
            safe_cfg.pop("gemini_api_key", None)
            return self._send_json({"ok": True, "data": safe_cfg})

        if path == "/api/llm-settings":
            return self._send_json({"ok": True, "data": aiba.get_llm_settings_payload()})

        if path == "/api/auth/session":
            return self._send_json({"ok": True, "data": aiba.get_auth_session_payload()})

        if path == "/api/account":
            session_payload = aiba.get_auth_session_payload()
            if not session_payload.get("logged_in"):
                return self._send_error("Not signed in.", status=401)
            return self._send_json({"ok": True, "data": session_payload.get("user")})

        if path == "/api/auth/history":
            limit = _safe_int((query.get("limit") or [20])[0], 20)
            return self._send_json({"ok": True, "data": aiba.get_auth_history(limit=limit)})
        
        if path == "/api/proactive":
            return self._send_json({"ok": True, "message": aiba.generate_proactive_message()})
        
        if path in {"/api/live-tests", "/api/tests/live"}:
            report = aiba.run_live_tests()
            return self._send_json({"ok": True, "data": report})

        if path == "/api/autonomous-jobs":
            limit = _safe_int((query.get("limit") or [20])[0], 20) or 20
            jobs = aiba.autonomous_jobs[-max(1, min(limit, 100)) :]
            return self._send_json({"ok": True, "data": jobs})

        if path == "/api/tools":
            catalog = [
                "weather",
                "news",
                "email",
                "calendar",
                "web_search",
                "research",
                "browser",
                "csv",
                "developer",
                "git",
                "calculator",
                "converter",
                "translation",
                "world_clock",
                "notifications",
                "iot",
                "vision",
            ]
            return self._send_json({"ok": True, "data": catalog})
        
        return self._send_error("Route not found", status=404)
    
    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        raw_body = self._read_raw_body()

        if path in {"/api/stripe/webhook", "/api/billing/webhook"}:
            signature_header = self.headers.get("Stripe-Signature", "")
            result = aiba.process_stripe_webhook(raw_body, signature_header)
            status = 200 if result.get("ok") else 400
            return self._send_json(result, status=status)

        payload = self._parse_json_body(raw_body)

        if path == "/api/open-browser-mic-settings":
            site_url = str(payload.get("site_url", "http://localhost:5200")).strip() or "http://localhost:5200"
            result = aiba.open_browser_microphone_settings(site_url=site_url)
            return self._send_json({"ok": bool(result.get("ok")), "data": result})

        if path == "/api/tts":
            text = str(payload.get("text", "")).strip()
            if not text:
                return self._send_error("Missing 'text' field.", status=422)
            preferred_voice = str(payload.get("voice", "")).strip()
            if aiba._is_disallowed_male_voice_name(preferred_voice):
                preferred_voice = ""
            language = str(payload.get("language", "")).strip()
            lang_root = aiba._normalize_speech_language_code(language).split("-")[0]
            rate = payload.get("rate")
            volume = payload.get("volume")
            pitch = payload.get("pitch")
            tts_timeout_seconds = max(16.0, min(24.0, 10.0 + (len(text) / 90.0)))
            if lang_root == "ur":
                tts_timeout_seconds = min(24.0, tts_timeout_seconds + 2.0)
            tts_call = aiba._run_call_with_timeout(
                lambda: aiba.synthesize_pakistani_tts(
                    text=text,
                    preferred_voice=preferred_voice,
                    language=language,
                    rate=rate,
                    volume=volume,
                    pitch=pitch,
                ),
                timeout_seconds=tts_timeout_seconds,
            )
            if tts_call.get("ok"):
                result = tts_call.get("value", {}) or {}
            elif tts_call.get("timed_out"):
                result = {"ok": False, "error": f"Pakistani TTS request timed out after {tts_timeout_seconds:.1f}s."}
            else:
                result = {"ok": False, "error": str(tts_call.get("error") or "Pakistani TTS generation failed.")}
            if not result.get("ok"):
                message = result.get("error", "Pakistani TTS generation failed.")
                if result.get("detail"):
                    message = f"{message} {result.get('detail')}"
                return self._send_error(message, status=503)
            return self._send_bytes(
                result.get("audio_bytes", b""),
                content_type="audio/mpeg",
                extra_headers={
                    "X-Aiba-TTS-Voice": result.get("voice", ""),
                    "Cache-Control": "no-store",
                },
            )

        if path == "/api/speak-local":
            text = str(payload.get("text", "")).strip()
            language = str(payload.get("language", "")).strip()
            if not text:
                return self._send_error("Missing 'text' field.", status=422)
            # Stable route for both English and Urdu with timeout sized to playback.
            lang_root = aiba._normalize_speech_language_code(language).split("-")[0]
            timeout_seconds = max(10.0, min(70.0, 6.0 + (len(text) / 13.0)))
            if lang_root == "ur":
                timeout_seconds = min(75.0, timeout_seconds + 4.0)
            speak_call = aiba._run_call_with_timeout(
                lambda: aiba.speak_preferred_text_locally(text=text, language=language),
                timeout_seconds=timeout_seconds,
            )
            if speak_call.get("ok"):
                result = speak_call.get("value", {}) or {}
            elif speak_call.get("timed_out"):
                result = {"ok": False, "error": "Local speech request timed out."}
            else:
                result = {"ok": False, "error": str(speak_call.get("error") or "Local speech playback failed.")}
            status = 200 if result.get("ok") else 503
            return self._send_json(result, status=status)
        
        if path in {"/api/respond", "/api/command"}:
            message = str(payload.get("message", "")).strip()
            if not message:
                return self._send_error("Missing 'message' field.", status=422)
            voice_mode = bool(payload.get("voice_mode", False))
            started = time.time()
            try:
                response = aiba.generate_response(message, voice_mode=voice_mode)
            except Exception as e:
                print(f"⚠️ generate_response error: {e}")
                traceback.print_exc()
                fallback = aiba._local_self_response(message, message.lower())
                response = fallback or "I had a temporary issue, but I am still here. Please try again."
            elapsed_ms = int((time.time() - started) * 1000)
            return self._send_json(
                {
                    "ok": True,
                    "message": message,
                    "response": response,
                    "elapsed_ms": elapsed_ms,
                    "voice_mode": voice_mode,
                }
            )

        if path == "/api/auth/signup":
            name = str(payload.get("name", "")).strip()
            username = str(payload.get("username") or payload.get("email") or "").strip()
            password = str(payload.get("password", ""))
            purpose = str(payload.get("purpose", "")).strip()
            result = aiba.signup_user(name=name, username=username, password=password, purpose=purpose)
            if not result.get("ok"):
                return self._send_error(result.get("error", "Sign up failed."), status=422)
            return self._send_json({"ok": True, "data": result})

        if path == "/api/auth/signin":
            username = str(payload.get("username") or payload.get("email") or "").strip()
            password = str(payload.get("password", ""))
            result = aiba.signin_user(username=username, password=password)
            if not result.get("ok"):
                return self._send_error(result.get("error", "Sign in failed."), status=401)
            return self._send_json({"ok": True, "data": result})

        if path == "/api/auth/logout":
            result = aiba.logout_user()
            return self._send_json({"ok": True, "data": result})

        if path == "/api/billing/create-checkout":
            origin = self.headers.get("Origin", "") or payload.get("origin", "")
            result = aiba.create_stripe_checkout_session(app_url=origin)
            if not result.get("ok"):
                return self._send_error(result.get("error", "Checkout creation failed."), status=422)
            return self._send_json({"ok": True, "data": result})

        if path == "/api/billing/confirm-checkout":
            session_id = str(payload.get("session_id", "")).strip()
            result = aiba.confirm_stripe_checkout_session(session_id=session_id)
            if not result.get("ok"):
                return self._send_error(result.get("error", "Checkout confirmation failed."), status=422)
            return self._send_json({"ok": True, "data": result})
        
        if path == "/api/roleplay":
            enabled = payload.get("enabled")
            if enabled is False:
                data = aiba.clear_roleplay()
                return self._send_json({"ok": True, "data": data})
            persona = str(payload.get("persona", "")).strip()
            style = str(payload.get("style", "natural")).strip()
            if not persona:
                return self._send_error("Missing roleplay persona.", status=422)
            data = aiba.set_roleplay(persona, style=style)
            return self._send_json({"ok": True, "data": data})
        
        if path == "/api/voice-settings":
            rate = payload.get("speech_rate")
            pitch = payload.get("speech_pitch")
            volume = payload.get("speech_volume")
            speech_language = payload.get("speech_language")
            recognition_language = payload.get("recognition_language")
            auto_language_detection = payload.get("auto_language_detection")
            tts_voice = payload.get("tts_voice")
            macos_fallback_voice = payload.get("macos_fallback_voice")
            wake_word_enabled = payload.get("wake_word_enabled")
            wake_word = payload.get("wake_word")
            normalized_speech_language = None
            if isinstance(rate, (int, float)):
                aiba.api_config["speech_rate"] = max(0.7, min(1.4, float(rate)))
            if isinstance(pitch, (int, float)):
                aiba.api_config["speech_pitch"] = max(0.7, min(1.4, float(pitch)))
            if isinstance(volume, (int, float)):
                aiba.api_config["speech_volume"] = max(0.0, min(1.0, float(volume)))
            if isinstance(speech_language, str) and speech_language.strip():
                normalized_speech_language = aiba._normalize_speech_language_code(speech_language)
                aiba.api_config["speech_language"] = normalized_speech_language
            if isinstance(recognition_language, str) and recognition_language.strip():
                aiba.api_config["recognition_language"] = aiba._normalize_recognition_language_code(recognition_language)
            elif normalized_speech_language:
                if normalized_speech_language == "auto":
                    aiba.api_config["recognition_language"] = "en-us"
                else:
                    aiba.api_config["recognition_language"] = aiba._speech_to_recognition_language(
                        normalized_speech_language
                    )
            if isinstance(auto_language_detection, bool):
                aiba.api_config["auto_language_detection"] = auto_language_detection
            if isinstance(tts_voice, str) and tts_voice.strip():
                requested_tts_voice = tts_voice.strip()
                if aiba._is_disallowed_male_voice_name(requested_tts_voice):
                    requested_tts_voice = "en-IN-NeerjaNeural"
                aiba.api_config["tts_voice"] = requested_tts_voice
            if isinstance(macos_fallback_voice, str) and macos_fallback_voice.strip():
                requested_macos_voice = macos_fallback_voice.strip()
                if aiba._is_disallowed_male_voice_name(requested_macos_voice):
                    requested_macos_voice = "Lekha"
                aiba.api_config["macos_fallback_voice"] = requested_macos_voice
            # Keep one locked female profile, aligned with selected speech language.
            active_speech_code = str(aiba.api_config.get("speech_language", "en"))
            aiba._enforce_locked_voice_profile(active_speech_code)
            if isinstance(wake_word_enabled, bool):
                aiba.api_config["wake_word_enabled"] = wake_word_enabled
                aiba.audio_settings["wake_word_enabled"] = wake_word_enabled
            if isinstance(wake_word, str) and wake_word.strip():
                phrase = re.sub(r"\s+", " ", wake_word).strip().lower()[:40]
                aiba.api_config["wake_word"] = phrase
                aiba.audio_settings["wake_word"] = phrase
            aiba._save_json(aiba.api_config_path, aiba.api_config)
            aiba._save_json(aiba.audio_settings_path, aiba.audio_settings)
            safe_cfg = dict(aiba.api_config)
            safe_cfg.pop("gemini_api_key", None)
            return self._send_json({"ok": True, "data": safe_cfg})

        if path == "/api/llm-settings":
            api_key = payload.get("api_key")
            daily_limit = payload.get("daily_max_responses")
            model_name = payload.get("model_name")
            data = aiba.update_llm_settings(
                api_key=api_key if isinstance(api_key, str) else None,
                daily_max_responses=daily_limit,
                model_name=model_name if isinstance(model_name, str) else None,
            )
            return self._send_json({"ok": True, "data": data})

        if path == "/api/autonomous-jobs":
            action = str(payload.get("action", "create")).strip().lower()
            if action == "cancel":
                job_id = str(payload.get("job_id", "")).strip()
                if not job_id:
                    return self._send_error("Missing job_id for cancel.", status=422)
                ok = aiba._cancel_autonomous_job(job_id)
                if not ok:
                    return self._send_error("Job could not be cancelled.", status=422)
                return self._send_json({"ok": True, "cancelled": job_id})
            task = str(payload.get("task", "")).strip()
            if not task:
                return self._send_error("Missing task for autonomous job.", status=422)
            notify = bool(payload.get("notify", True))
            job = aiba._create_autonomous_job(task, notify=notify)
            if not job:
                return self._send_error("Failed to create autonomous job.", status=422)
            return self._send_json({"ok": True, "data": job}, status=201)

        if path == "/api/tools/route":
            task = str(payload.get("task", "")).strip()
            if not task:
                return self._send_error("Missing task.", status=422)
            selected = aiba._auto_select_tools(task)
            outputs = []
            for name in selected:
                tool_task = aiba._derive_tool_task(name, task)
                outputs.append({"tool": name, "task": tool_task, "result": aiba._run_tool(name, tool_task)})
            return self._send_json({"ok": True, "selected_tools": selected, "results": outputs})
        
        if path == "/api/live-tests":
            report = aiba.run_live_tests()
            return self._send_json({"ok": True, "data": report})
        
        return self._send_error("Route not found", status=404)


class AibaThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        _ = request
        _ = client_address
        exc_type, exc, _tb = sys.exc_info()
        _ = exc_type
        _ = _tb
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def start_api_server():
    if not aiba.api_config.get("enabled", True):
        print("⚠️ Aiba API server disabled in config.")
        return None
    requested_port = _safe_int(aiba.api_config.get("port", 5201), 5201) or 5201

    def is_aiba_api_reachable(port):
        url = f"http://127.0.0.1:{port}/api/health"
        try:
            with urllib.request.urlopen(url, timeout=0.9) as resp:
                if getattr(resp, "status", 200) != 200:
                    return False
                raw = resp.read().decode("utf-8", errors="ignore")
            payload = json.loads(raw)
            return bool(payload.get("ok")) and str(payload.get("service", "")).strip() == "aiba-api"
        except Exception:
            return False

    candidate_ports = []
    for candidate in [requested_port, 5201, 5202, 5203, 5204, 5205]:
        if candidate not in candidate_ports:
            candidate_ports.append(candidate)

    blocked_ports = []
    for port in candidate_ports:
        try:
            server = AibaThreadingHTTPServer(("127.0.0.1", port), AibaAPIHandler)
        except OSError as e:
            if getattr(e, "errno", None) in {errno.EADDRINUSE, 48, 98}:
                blocked_ports.append(port)
                if port == requested_port and is_aiba_api_reachable(port):
                    print(
                        f"⚠️ API port {port} is already serving Aiba API. "
                        "Using existing API process."
                    )
                    return None
                continue
            raise

        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        if port != requested_port:
            print(
                f"⚠️ Preferred API port {requested_port} was busy. "
                f"Switched API server to {port}."
            )
            aiba.api_config["port"] = port
            aiba._save_json(aiba.api_config_path, aiba.api_config)
        print(f"✅ Aiba API server running on http://127.0.0.1:{port}")
        return server

    if blocked_ports:
        blocked_text = ", ".join(str(p) for p in blocked_ports)
        print(f"❌ Could not start Aiba API. Ports in use: {blocked_text}")
    return None

# Create AI instance
aiba = AibaAI()

# Eel expose functions to JavaScript
@_register_for_eel
def generate_response(command, voice_mode=False):
    return aiba.generate_response(command, voice_mode=bool(voice_mode))

@_register_for_eel
def get_proactive_message():
    return aiba.generate_proactive_message()

@_register_for_eel
def get_responses_export(limit=None):
    limit_int = _safe_int(limit, None)
    return aiba.get_conversation_export(limit=limit_int)

@_register_for_eel
def get_features_export():
    return aiba.get_feature_registry()

@_register_for_eel
def run_live_tests_export():
    return aiba.run_live_tests()

@_register_for_eel
def speak_local_bridge(text, language=""):
    clean_text = str(text or "").strip()
    clean_language = str(language or "").strip()
    if not clean_text:
        return {"ok": False, "error": "Missing text for local speech playback."}
    # Single stable route for both languages.
    return aiba.speak_preferred_text_locally(clean_text, language=clean_language)

def get_time():
    now = datetime.now()
    return now.strftime('%H:%M:%S')

@_register_for_eel
def get_date():
    now = datetime.now()
    return now.strftime('%Y-%m-%d')

if __name__ == "__main__":
    def cleanup_stale_direct_run_backend_processes():
        # Direct terminal runs should control one active backend/screen process.
        # If stale copies exist, terminate them before binding UI/API ports.
        if _env_flag("AIBA_LAUNCHED_VIA_SCRIPT"):
            return
        if os.name == "nt":
            return
        try:
            script_path = str(Path(__file__).resolve())
            this_pid = os.getpid()
            found = subprocess.run(
                ["pgrep", "-f", script_path],
                capture_output=True,
                text=True,
                check=False,
            )
            stale_pids = []
            for raw in str(found.stdout or "").split():
                try:
                    pid = int(str(raw).strip())
                except Exception:
                    continue
                if pid <= 0 or pid == this_pid:
                    continue
                stale_pids.append(pid)
            if not stale_pids:
                stale_pids = []
            if stale_pids:
                print(f"ℹ️ Closing stale backend processes: {', '.join(str(p) for p in stale_pids)}")
                for pid in stale_pids:
                    try:
                        os.kill(pid, signal.SIGTERM)
                    except Exception:
                        continue

            # Also clear stale listeners on Aiba ports regardless of argv format
            # (for example old runs started with relative 'main.py').
            stale_port_pids = set()
            for port in (5200, 5201):
                try:
                    port_scan = subprocess.run(
                        ["lsof", "-tiTCP:%d" % port, "-sTCP:LISTEN"],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    for raw in str(port_scan.stdout or "").split():
                        try:
                            pid = int(str(raw).strip())
                        except Exception:
                            continue
                        if pid > 0 and pid != this_pid:
                            stale_port_pids.add(pid)
                except Exception:
                    continue
            if stale_port_pids:
                print(
                    "ℹ️ Releasing stale Aiba ports from PIDs: "
                    + ", ".join(str(p) for p in sorted(stale_port_pids))
                )
                for pid in sorted(stale_port_pids):
                    try:
                        os.kill(pid, signal.SIGTERM)
                    except Exception:
                        continue

            if stale_pids or stale_port_pids:
                time.sleep(0.9)
        except Exception:
            return

    cleanup_stale_direct_run_backend_processes()
    api_server = start_api_server()

    ui_host = "localhost"
    ui_port = _safe_int(os.getenv("AIBA_UI_PORT", "5200"), 5200) or 5200
    ui_page = "index.html"
    ui_url = f"http://{ui_host}:{ui_port}"
    ui_open_url = ui_url
    disable_auto_ui = str(os.getenv("AIBA_NO_AUTO_UI", "")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    launcher_manages_ui = _env_flag("AIBA_LAUNCHED_VIA_SCRIPT")
    backend_only_mode = _env_flag("AIBA_BACKEND_ONLY")
    strict_app_window_mode = _env_flag("AIBA_STRICT_APP_WINDOW")
    web_tab_fallback_disabled = str(os.getenv("AIBA_NO_WEB_TAB", "0")).strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }
    if _env_flag("AIBA_ALLOW_WEB_TAB"):
        web_tab_fallback_disabled = False
    web_tab_notice_printed = False
    eel_module = None
    eel_import_error = None
    if not disable_auto_ui:
        try:
            import eel as imported_eel

            eel_module = imported_eel
            _bind_eel_exposed_functions(eel_module)
            eel_module.init(".")
        except Exception as e:
            eel_import_error = e
            print(f"⚠️ Eel import/startup failed ({e}). Falling back to static UI.")

    def open_ui_url(target_url):
        commands = []
        app_names = {}
        if sys.platform == "darwin":
            commands = [
                ["open", "-a", "Google Chrome", target_url],
                ["open", "-a", "Safari", target_url],
                ["open", "-a", "Microsoft Edge", target_url],
                ["open", "-a", "Chromium", target_url],
                ["/usr/bin/open", target_url],
                ["open", target_url],
            ]
            app_names = {
                tuple(["open", "-a", "Google Chrome", target_url]): "Google Chrome",
                tuple(["open", "-a", "Safari", target_url]): "Safari",
                tuple(["open", "-a", "Microsoft Edge", target_url]): "Microsoft Edge",
                tuple(["open", "-a", "Chromium", target_url]): "Chromium",
            }
        elif os.name == "nt":
            startfile = getattr(os, "startfile", None)
            if callable(startfile):
                try:
                    startfile(target_url)
                    print(f"✅ Opened UI: {target_url}")
                    return True
                except Exception:
                    pass
            commands = [["cmd", "/c", "start", "", target_url]]
        else:
            commands = [["xdg-open", target_url]]

        for cmd in commands:
            try:
                completed = subprocess.run(
                    cmd,
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
                if completed.returncode == 0:
                    if sys.platform == "darwin":
                        app_name = app_names.get(tuple(cmd), "")
                        if app_name:
                            try:
                                subprocess.run(
                                    ["osascript", "-e", f'tell application "{app_name}" to activate'],
                                    check=False,
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL,
                                    timeout=3,
                                )
                            except Exception:
                                pass
                    print(f"✅ Opened UI: {target_url}")
                    return True
            except Exception:
                continue

        try:
            import webbrowser

            if webbrowser.open(target_url, new=2):
                print(f"✅ Opened UI (webbrowser fallback): {target_url}")
                return True
        except Exception:
            pass
        print(f"⚠️ Could not auto-open UI: {target_url}")
        return False

    def open_ui_url_if_allowed(target_url):
        global web_tab_notice_printed
        if web_tab_fallback_disabled:
            if not web_tab_notice_printed:
                print("ℹ️ Browser-tab fallback is disabled (AIBA_NO_WEB_TAB=1).")
                web_tab_notice_printed = True
            return False
        return open_ui_url(target_url)

    def schedule_ui_reopen(target_url, delay_seconds):
        try:
            delay_value = float(delay_seconds)
        except Exception:
            delay_value = 1.5

        def _worker():
            try:
                time.sleep(max(0.1, delay_value))
                open_ui_url_if_allowed(target_url)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def schedule_ui_reopen_burst(target_url):
        for delay_value in (0.6, 1.5, 3.0, 6.0, 10.0, 14.0):
            schedule_ui_reopen(target_url, delay_value)

    def schedule_ui_app_window_reopen(target_url, delay_seconds):
        try:
            delay_value = float(delay_seconds)
        except Exception:
            delay_value = 1.0

        def _worker():
            try:
                time.sleep(max(0.1, delay_value))
                open_ui_app_window(target_url)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def schedule_ui_app_window_reopen_burst(target_url):
        for delay_value in (0.6, 1.5, 3.0, 6.0, 10.0, 14.0):
            schedule_ui_app_window_reopen(target_url, delay_value)

    def open_ui_screen_from_backend(target_url):
        ui_opened = open_ui_app_window(target_url)
        if ui_opened:
            return True
        if strict_app_window_mode:
            return False
        return open_ui_url_if_allowed(target_url)

    def _should_force_mic_prompt_on_open():
        return str(os.getenv("AIBA_FORCE_MIC_PROMPT_ON_OPEN", "0")).strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

    def reset_ui_profile_mic_permission(profile_dir):
        force_full_reset = _should_force_mic_prompt_on_open()
        prefs_path = Path(profile_dir) / "Default" / "Preferences"
        if not prefs_path.exists():
            return
        try:
            data = json.loads(prefs_path.read_text(encoding="utf-8"))
        except Exception:
            return

        changed = False
        profile = data.get("profile")
        if not isinstance(profile, dict):
            profile = {}
            data["profile"] = profile
            changed = True

        content_settings = profile.get("content_settings")
        if not isinstance(content_settings, dict):
            content_settings = {}
            profile["content_settings"] = content_settings
            changed = True

        exceptions = content_settings.get("exceptions")
        if not isinstance(exceptions, dict):
            exceptions = {}
            content_settings["exceptions"] = exceptions
            changed = True
        if isinstance(exceptions, dict):
            for bucket in ("media_stream_mic", "media_stream_camera", "media_engagement"):
                entries = exceptions.get(bucket)
                if not isinstance(entries, dict):
                    continue
                for key in list(entries.keys()):
                    if "127.0.0.1" in key or "localhost" in key:
                        entry_payload = entries.get(key)
                        setting_value = None
                        if isinstance(entry_payload, dict):
                            setting_value = entry_payload.get("setting")
                        is_block_rule = str(setting_value).strip() == "2"
                        if force_full_reset or is_block_rule:
                            entries.pop(key, None)
                            changed = True

        if isinstance(exceptions, dict):
            mic_entries = exceptions.get("media_stream_mic")
            if not isinstance(mic_entries, dict):
                mic_entries = {}
                exceptions["media_stream_mic"] = mic_entries
                changed = True
            allow_targets = [
                "http://localhost:5200,*",
                "http://127.0.0.1:5200,*",
                "http://localhost,*",
                "http://127.0.0.1,*",
            ]
            for target in allow_targets:
                existing = mic_entries.get(target)
                if not isinstance(existing, dict) or str(existing.get("setting")).strip() != "1":
                    mic_entries[target] = {"setting": 1}
                    changed = True

            # Chrome may quiet-block future mic prompts after repeated dismissals.
            # Clear embargo data for localhost so permission prompt/allow can recover.
            embargo_entries = exceptions.get("permission_autoblocking_data")
            if isinstance(embargo_entries, dict):
                for key in list(embargo_entries.keys()):
                    if "127.0.0.1" in key or "localhost" in key:
                        embargo_entries.pop(key, None)
                        changed = True

        permission_actions = content_settings.get("permission_actions")
        if force_full_reset and isinstance(permission_actions, dict):
            for bucket in ("mic_stream", "camera_stream"):
                actions = permission_actions.get(bucket)
                if isinstance(actions, list) and actions:
                    permission_actions[bucket] = []
                    changed = True

        # Keep dedicated UI profile from restoring previous tabs/settings windows.
        session_cfg = data.get("session")
        if not isinstance(session_cfg, dict):
            session_cfg = {}
            data["session"] = session_cfg
            changed = True
        if session_cfg.get("restore_on_startup") != 5:
            session_cfg["restore_on_startup"] = 5
            changed = True
        if session_cfg.get("startup_urls") != []:
            session_cfg["startup_urls"] = []
            changed = True
        if profile.get("exit_type") != "Normal":
            profile["exit_type"] = "Normal"
            changed = True
        if data.get("exited_cleanly") is not True:
            data["exited_cleanly"] = True
            changed = True

        if not changed:
            return
        try:
            prefs_path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        except Exception:
            return

    def clear_ui_profile_restored_windows(profile_dir):
        base_dir = Path(profile_dir) / "Default"
        file_targets = [
            base_dir / "Current Session",
            base_dir / "Current Tabs",
            base_dir / "Last Session",
            base_dir / "Last Tabs",
        ]
        for target in file_targets:
            try:
                if target.exists():
                    target.unlink()
            except Exception:
                pass
        sessions_dir = base_dir / "Sessions"
        if sessions_dir.exists() and sessions_dir.is_dir():
            for pattern in ("Session_*", "Tabs_*"):
                try:
                    for item in sessions_dir.glob(pattern):
                        try:
                            item.unlink()
                        except Exception:
                            continue
                except Exception:
                    continue

    def open_ui_app_window(target_url):
        quick_launch_delay = 0.12
        app_arg = f"--app={str(target_url or '').strip()}"
        chrome_profile_dir = str((Path(__file__).resolve().parent / "data" / "chrome-main-ui-profile"))
        profile_arg = f"--user-data-dir={chrome_profile_dir}"
        mic_auto_accept_flag = "--auto-accept-camera-and-microphone-capture"
        chrome_quiet_start_flags = ["--no-first-run", "--no-default-browser-check"]

        try:
            Path(chrome_profile_dir).mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        try:
            reset_ui_profile_mic_permission(chrome_profile_dir)
        except Exception:
            pass
        try:
            clear_ui_profile_restored_windows(chrome_profile_dir)
        except Exception:
            pass
        try:
            # Ensure one clean dedicated-profile launch to avoid leftover tab windows.
            subprocess.run(
                ["pkill", "-f", "--", f"--user-data-dir={chrome_profile_dir}"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            time.sleep(0.18)
        except Exception:
            pass

        def _force_front_visible_window(app_name, url):
            if sys.platform != "darwin" or not app_name:
                return
            script_lines = [
                f'tell application "{app_name}"',
                "activate",
                "activate",
                "end tell",
            ]
            cmd = ["osascript"]
            for line in script_lines:
                cmd.extend(["-e", line])
            try:
                subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except Exception:
                pass

        def _launch_detached(cmd, app_name=""):
            try:
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except Exception:
                return False

            try:
                time.sleep(quick_launch_delay)
                if process.poll() not in (None, 0):
                    return False
            except Exception:
                pass

            if app_name and sys.platform == "darwin":
                _force_front_visible_window(app_name, target_url)
            return True

        commands = []
        if sys.platform == "darwin":
            direct_bins = [
                ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "Google Chrome"),
                ("/Applications/Chromium.app/Contents/MacOS/Chromium", "Chromium"),
                ("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Microsoft Edge"),
            ]
            for binary_path, app_name in direct_bins:
                if not os.path.isfile(binary_path):
                    continue
                if _launch_detached(
                    [binary_path, profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                    app_name=app_name,
                ):
                    return True
            commands = [
                ["open", "-na", "Google Chrome", "--args", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                ["open", "-na", "Chromium", "--args", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                ["open", "-na", "Microsoft Edge", "--args", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
            ]
        elif os.name == "nt":
            commands = [
                ["cmd", "/c", "start", "", "chrome", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                ["cmd", "/c", "start", "", "msedge", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
            ]
        else:
            commands = [
                ["google-chrome", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                ["google-chrome-stable", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                ["chromium-browser", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                ["chromium", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
                ["microsoft-edge", profile_arg, mic_auto_accept_flag, *chrome_quiet_start_flags, app_arg],
            ]
        for cmd in commands:
            app_name = ""
            if sys.platform == "darwin" and len(cmd) >= 3 and cmd[0] == "open" and cmd[1] == "-na":
                app_name = str(cmd[2]).strip()
            if _launch_detached(cmd, app_name=app_name):
                return True
        return False

    def _is_addr_in_use_error(exc):
        return getattr(exc, "errno", None) in {errno.EADDRINUSE, 48, 98}

    def hold_process_for_api():
        # Keep process alive so API + any fallback UI server keep running.
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return

    def start_static_ui_fallback():
        try:
            base_dir = str(Path(__file__).resolve().parent)
            class AibaStaticProxyHandler(SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=base_dir, **kwargs)

                def _proxy_api(self):
                    api_port = _safe_int(aiba.api_config.get("port", 5201), 5201) or 5201
                    target_url = f"http://127.0.0.1:{api_port}{self.path}"
                    method = str(getattr(self, "command", "GET") or "GET").upper()
                    body = b""
                    if method in {"POST", "PUT", "PATCH", "DELETE"}:
                        content_length = _safe_int(self.headers.get("Content-Length", "0"), 0) or 0
                        if content_length > 0:
                            body = self.rfile.read(content_length)

                    proxy_headers = {}
                    for key, value in self.headers.items():
                        lower_key = str(key or "").lower()
                        if lower_key in {"host", "content-length", "connection"}:
                            continue
                        proxy_headers[str(key)] = str(value)

                    try:
                        req = urllib.request.Request(
                            target_url,
                            data=body if method in {"POST", "PUT", "PATCH", "DELETE"} else None,
                            headers=proxy_headers,
                            method=method,
                        )
                        with urllib.request.urlopen(req, timeout=15) as resp:
                            payload = resp.read()
                            status = int(getattr(resp, "status", 200) or 200)
                            resp_headers = dict(resp.headers.items())
                    except urllib.error.HTTPError as e:
                        payload = e.read() if hasattr(e, "read") else b""
                        status = int(getattr(e, "code", 500) or 500)
                        resp_headers = dict(getattr(e, "headers", {}).items()) if getattr(e, "headers", None) else {}
                    except Exception as e:
                        error_payload = json.dumps({"ok": False, "error": f"API proxy failed: {e}"}).encode("utf-8")
                        self.send_response(502)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Content-Length", str(len(error_payload)))
                        self.send_header("Access-Control-Allow-Origin", "*")
                        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                        self.send_header("Access-Control-Allow-Headers", "Content-Type")
                        self.end_headers()
                        try:
                            self.wfile.write(error_payload)
                        except (BrokenPipeError, ConnectionResetError):
                            return
                        return

                    self.send_response(status)
                    skip_headers = {"transfer-encoding", "connection", "keep-alive", "content-length"}
                    for key, value in resp_headers.items():
                        lower_key = str(key or "").lower()
                        if lower_key in skip_headers:
                            continue
                        self.send_header(str(key), str(value))
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                    self.send_header("Access-Control-Allow-Headers", "Content-Type")
                    self.end_headers()
                    try:
                        self.wfile.write(payload)
                    except (BrokenPipeError, ConnectionResetError):
                        return

                def do_OPTIONS(self):
                    if str(self.path or "").startswith("/api/"):
                        return self._proxy_api()
                    self.send_response(204)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                    self.send_header("Access-Control-Allow-Headers", "Content-Type")
                    self.send_header("Content-Length", "0")
                    self.end_headers()

                def do_GET(self):
                    if str(self.path or "").startswith("/api/"):
                        return self._proxy_api()
                    return super().do_GET()

                def do_POST(self):
                    if str(self.path or "").startswith("/api/"):
                        return self._proxy_api()
                    self.send_error(405, "Method not allowed")

            server = ThreadingHTTPServer((ui_host, ui_port), AibaStaticProxyHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            print(f"✅ Static UI fallback running on http://{ui_host}:{ui_port}/{ui_page}")
            return server
        except OSError as e:
            if _is_addr_in_use_error(e):
                print(f"⚠️ Static UI fallback port {ui_port} already in use.")
                return None
            print(f"⚠️ Static UI fallback failed: {e}")
            return None
        except Exception as e:
            print(f"⚠️ Static UI fallback failed: {e}")
            return None

    def start_eel_server(open_existing_ui_on_conflict, launch_app_window):
        if eel_module is None:
            if eel_import_error and launch_app_window:
                print(f"⚠️ Eel unavailable: {eel_import_error}")
            fallback_server = start_static_ui_fallback()
            ui_opened = True if (launcher_manages_ui or backend_only_mode) else open_ui_screen_from_backend(ui_open_url)
            if not ui_opened and not (launcher_manages_ui or backend_only_mode):
                print(f"⚠️ Auto-open failed. Open manually if needed: {ui_open_url}")
            if fallback_server:
                hold_process_for_api()
            return

        common_kwargs = {
            "host": ui_host,
            "port": ui_port,
            "block": True,
            "shutdown_delay": 3600.0,
        }
        if launch_app_window:
            launch_options = [
                {"mode": "chrome", "app_mode": True},
                {"mode": "edge", "app_mode": True},
            ]
        else:
            launch_options = [
                {"mode": False},
                {"mode": None},
            ]

        last_error = None
        for options in launch_options:
            try:
                eel_module.start(ui_page, **common_kwargs, **options)
                return
            except OSError as e:
                if _is_addr_in_use_error(e):
                    if open_existing_ui_on_conflict and not (launcher_manages_ui or backend_only_mode):
                        print(f"⚠️ UI port {ui_port} is already in use. Opening existing UI at {ui_open_url}")
                        open_ui_screen_from_backend(ui_open_url)
                    else:
                        print(f"⚠️ UI port {ui_port} is already in use. Using existing UI at {ui_open_url}")
                    return
                last_error = e
                continue
            except Exception as e:
                last_error = e
                continue

        if launch_app_window:
            print("⚠️ Could not launch app window mode. Retrying backend app-window fallback.")
            fallback_server = start_static_ui_fallback()
            ui_opened = True if (launcher_manages_ui or backend_only_mode) else open_ui_screen_from_backend(ui_open_url)
            if fallback_server:
                if not ui_opened and not (launcher_manages_ui or backend_only_mode):
                    print(f"⚠️ Auto-open failed. Open manually if needed: {ui_open_url}")
                hold_process_for_api()
                return
            if last_error:
                print(f"⚠️ Eel server fallback failed: {last_error}")
                hold_process_for_api()
            return
        if last_error:
            print(f"⚠️ Eel server failed: {last_error}")
            fallback_server = start_static_ui_fallback()
            if fallback_server:
                if not (launcher_manages_ui or backend_only_mode):
                    open_ui_screen_from_backend(ui_open_url)
                hold_process_for_api()
                return
            hold_process_for_api()

    print(f"🌐 Aiba UI URL: {ui_open_url}")
    if disable_auto_ui:
        static_server = start_static_ui_fallback()
        ui_opened = True if (launcher_manages_ui or backend_only_mode) else open_ui_screen_from_backend(ui_open_url)
        if not ui_opened:
            if web_tab_fallback_disabled or strict_app_window_mode:
                schedule_ui_app_window_reopen(ui_open_url, 1.5)
            else:
                schedule_ui_reopen(ui_open_url, 1.5)
        if not ui_opened and not (launcher_manages_ui or backend_only_mode):
            print(f"⚠️ Auto-open failed. Open this URL manually: {ui_open_url}")
        if not static_server:
            start_eel_server(open_existing_ui_on_conflict=False, launch_app_window=False)
        hold_process_for_api()
    else:
        start_eel_server(open_existing_ui_on_conflict=True, launch_app_window=True)
