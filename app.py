"""Charan Pricing Calculator - private FastAPI web application.

The pricing engine modules under core/ are copied unchanged from the supplied
core.zip. Runtime-writable data is stored under APP_DATA_DIR (Railway volume:
mount at /data and set APP_DATA_DIR=/data).
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from dotenv import load_dotenv

from core.pricing_service import PricingService

from dotenv import load_dotenv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=True)


# ROOT = Path(__file__).resolve().parent
# load_dotenv(ROOT / ".env")
SEED_CONFIG = ROOT / "config" / "pricing_config.json"
DATA_DIR = Path(os.getenv("APP_DATA_DIR", str(ROOT / "data"))).expanduser().resolve()
LOG_DIR = DATA_DIR / "logs"
CONFIG_PATH = DATA_DIR / "pricing_config.json"
DB_PATH = DATA_DIR / "pricing_history.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
if not CONFIG_PATH.exists():
    shutil.copy2(SEED_CONFIG, CONFIG_PATH)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.FileHandler(LOG_DIR / "application.log", encoding="utf-8"), logging.StreamHandler()],
)
logger = logging.getLogger("charan_pricing_calculator")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "charan").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
SECRET_KEY = os.getenv("SECRET_KEY", "")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() in {"1", "true", "yes"}
SESSION_MAX_AGE = 60 * 60 * 24 * 14
COOKIE_NAME = "charan_pricing_session"

if not ADMIN_USERNAME or not ADMIN_PASSWORD or not SECRET_KEY:
    raise RuntimeError("Set ADMIN_USERNAME, ADMIN_PASSWORD, and SECRET_KEY before starting the application. Copy .env.example to .env for local development.")
if os.getenv("ENVIRONMENT", "").lower() == "production":
    if ADMIN_PASSWORD == "change-this-before-deploy" or SECRET_KEY == "local-development-secret-change-before-deploy":
        raise RuntimeError("Set a strong ADMIN_PASSWORD and SECRET_KEY before production deployment.")

serializer = URLSafeTimedSerializer(SECRET_KEY, salt="charan-pricing-session-v1")
service = PricingService(str(CONFIG_PATH))
app = FastAPI(title="Charan Pricing Calculator", version="1.0.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    with db() as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS calculations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                input_text TEXT NOT NULL,
                processed_text TEXT,
                quantity REAL,
                material TEXT,
                pricing_mode TEXT,
                total REAL NOT NULL,
                result_json TEXT NOT NULL
            )"""
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_calculations_created ON calculations(created_at)")


init_db()


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=500)


class CalculateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class MaterialPayload(BaseModel):
    keyword: str = Field(min_length=1, max_length=100)
    single_price: float = Field(ge=0)
    fb_price: float = Field(ge=0)
    enabled: bool = True
    aliases: list[str] = Field(default_factory=list)


class OperationPayload(BaseModel):
    keyword: str = Field(min_length=1, max_length=100)
    below_threshold_price: float = Field(ge=0)
    normal_price: float = Field(ge=0)
    threshold_quantity: float = Field(gt=0, default=1)
    count_enabled: bool = True
    enabled: bool = True
    aliases: list[str] = Field(default_factory=list)


def authenticated_user(request: Request) -> str:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please log in.")
    try:
        payload = serializer.loads(token, max_age=SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Your session expired. Please log in again.")
    username = payload.get("username") if isinstance(payload, dict) else None
    if not username or not hmac.compare_digest(str(username), ADMIN_USERNAME):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please log in.")
    return str(username)


def serialize_settings() -> dict:
    return {
        "materials": {
            key: {"keyword": key, "single_price": value.single_price, "fb_price": value.fb_price,
                  "enabled": value.enabled, "aliases": value.aliases}
            for key, value in service.materials.items()
        },
        "operations": {
            key: {"keyword": key, "below_threshold_price": value.below_threshold_price,
                  "normal_price": value.normal_price, "threshold_quantity": value.threshold_quantity,
                  "count_enabled": value.count_enabled, "enabled": value.enabled, "aliases": value.aliases}
            for key, value in service.operations.items()
        },
    }


@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "application": "Charan Pricing Calculator"}


@app.post("/api/auth/login")
def login(payload: LoginPayload, response: Response):
    username_ok = hmac.compare_digest(payload.username.strip(), ADMIN_USERNAME)
    password_ok = hmac.compare_digest(payload.password, ADMIN_PASSWORD)
    if not (username_ok and password_ok):
        logger.warning("Rejected login attempt")
        raise HTTPException(status_code=401, detail="Incorrect username or password.")
    token = serializer.dumps({"username": ADMIN_USERNAME})
    response.set_cookie(
        COOKIE_NAME, token, max_age=SESSION_MAX_AGE, httponly=True,
        secure=COOKIE_SECURE, samesite="strict", path="/",
    )
    logger.info("Successful login")
    return {"ok": True, "username": ADMIN_USERNAME}


@app.post("/api/auth/logout")
def logout(response: Response, _user: str = Depends(authenticated_user)):
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=COOKIE_SECURE, samesite="strict")
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: str = Depends(authenticated_user)):
    return {"authenticated": True, "username": user}


@app.post("/api/calculate")
def calculate(payload: CalculateRequest, _user: str = Depends(authenticated_user)):
    text = payload.text.strip()
    if not text:
        raise HTTPException(400, "Enter an item description.")
    try:
        result = service.calculate(text).as_dict()
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        with db() as connection:
            cursor = connection.execute(
                "INSERT INTO calculations(created_at,input_text,processed_text,quantity,material,pricing_mode,total,result_json) VALUES(?,?,?,?,?,?,?,?)",
                (stamp, text, result.get("processed_text"), result.get("quantity"), result.get("material"),
                 result.get("pricing_mode"), result["total"], json.dumps(result, ensure_ascii=False)),
            )
            result["history_id"] = cursor.lastrowid
        logger.info("CALCULATION id=%s total=%s", result["history_id"], result["total"])
        return result
    except HTTPException:
        raise
    except Exception:
        logger.exception("Calculation failed")
        raise HTTPException(500, "The pricing engine could not complete this calculation. Check the application log.")


@app.get("/api/settings")
def get_settings(_user: str = Depends(authenticated_user)):
    service.reload()
    return serialize_settings()


@app.post("/api/settings/materials")
def add_material(payload: MaterialPayload, _user: str = Depends(authenticated_user)):
    key = payload.keyword.strip().upper()
    if key in service.materials:
        raise HTTPException(409, f"Material {key} already exists.")
    try:
        service.add_material(key, payload.single_price, payload.fb_price, payload.enabled, payload.aliases)
        logger.info("MATERIAL_ADDED %s", key)
        return {"ok": True, "settings": serialize_settings()}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.put("/api/settings/materials/{old_key}")
def update_material(old_key: str, payload: MaterialPayload, _user: str = Depends(authenticated_user)):
    try:
        service.update_material(old_key, payload.keyword, payload.single_price, payload.fb_price, payload.enabled, payload.aliases)
        logger.info("MATERIAL_UPDATED %s", old_key)
        return {"ok": True, "settings": serialize_settings()}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.delete("/api/settings/materials/{key}")
def delete_material(key: str, _user: str = Depends(authenticated_user)):
    if key.upper() not in service.materials:
        raise HTTPException(404, "Material not found.")
    service.delete_material(key)
    logger.info("MATERIAL_DELETED %s", key.upper())
    return {"ok": True}


@app.post("/api/settings/operations")
def add_operation(payload: OperationPayload, _user: str = Depends(authenticated_user)):
    key = payload.keyword.strip().upper()
    if key in service.operations:
        raise HTTPException(409, f"Operation {key} already exists.")
    try:
        service.add_operation(key, payload.below_threshold_price, payload.normal_price,
                              payload.threshold_quantity, payload.count_enabled, payload.enabled, payload.aliases)
        logger.info("OPERATION_ADDED %s", key)
        return {"ok": True, "settings": serialize_settings()}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.put("/api/settings/operations/{old_key}")
def update_operation(old_key: str, payload: OperationPayload, _user: str = Depends(authenticated_user)):
    try:
        service.update_operation(old_key, payload.keyword, payload.below_threshold_price, payload.normal_price,
                                 payload.threshold_quantity, payload.count_enabled, payload.enabled, payload.aliases)
        logger.info("OPERATION_UPDATED %s", old_key)
        return {"ok": True, "settings": serialize_settings()}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.delete("/api/settings/operations/{key}")
def delete_operation(key: str, _user: str = Depends(authenticated_user)):
    if key.upper() not in service.operations:
        raise HTTPException(404, "Operation not found.")
    service.delete_operation(key)
    logger.info("OPERATION_DELETED %s", key.upper())
    return {"ok": True}


@app.get("/api/history")
def history(limit: int = 100, _user: str = Depends(authenticated_user)):
    limit = max(1, min(limit, 500))
    with db() as connection:
        rows = connection.execute(
            "SELECT id,created_at,input_text,quantity,material,pricing_mode,total FROM calculations ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/history/{history_id}")
def history_detail(history_id: int, _user: str = Depends(authenticated_user)):
    with db() as connection:
        row = connection.execute("SELECT * FROM calculations WHERE id=?", (history_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Calculation not found.")
    data = dict(row)
    data["result"] = json.loads(data.pop("result_json"))
    return data
