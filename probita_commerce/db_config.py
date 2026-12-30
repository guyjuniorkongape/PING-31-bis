"""Connexion PostgreSQL du backend Commerce."""
import os
import re
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", encoding="utf-8-sig", interpolate=False)


def db_mode():
    mode = os.getenv("DB_MODE", "local").strip().lower()
    if mode not in ("local", "cloud"):
        raise ValueError("DB_MODE doit être local ou cloud")
    return mode


def required(key):
    value = os.getenv(key)
    if not value or not value.strip():
        raise ValueError(f"{key} manquant dans .env")
    return value


def local_host():
    host = os.getenv("POSTGRES_HOST", "localhost").strip()
    if db_mode() != "local" or host not in ("localhost", "127.0.0.1", "::1", "postgres"):
        raise ValueError("Recette locale uniquement. Vérifier DB_MODE et POSTGRES_HOST.")
    return host


def api_params():
    if db_mode() == "cloud":
        host = required("NEON_HOST").strip()
        if not re.fullmatch(r"[a-z0-9-]+(?:[.][a-z0-9-]+)*[.]neon[.]tech", host):
            raise ValueError("NEON_HOST doit contenir uniquement le nom DNS Neon")
        return dict(host=host, port=5432, dbname="probita", user="probita_api",
                    password=required("NEON_API_PASSWORD"), sslmode="require",
                    channel_binding="require", connect_timeout=15)
    return dict(host=local_host(), port=int(os.getenv("POSTGRES_PORT", "5432")),
                dbname=os.getenv("POSTGRES_DB", "probita"), user="probita_api",
                password=required("PROBITA_API_PASSWORD"), connect_timeout=5)
