"""
سامانه بازخورد کارمندان دانشگاه آزاد اسلامی واحد گرگان

استقرار:
  pip install -r requirements.txt
  FEEDBACK_BASE_URL=https://your-domain.example
  FEEDBACK_DB_PATH=/مسیر/پایدار/university_feedback.db
  streamlit run qr-final.py

متغیرهای Secrets (Streamlit Cloud):
  OPENROUTER_API_KEY = "sk-or-..."      # برای دستیار هوشمند
  super_admin_password = "..."           # اختیاری
  base_url = "https://your-app.streamlit.app"  # اختیاری
"""
import streamlit as st
import sqlite3
import pandas as pd
import qrcode
import hashlib
from io import BytesIO
from datetime import datetime
import zipfile
import os
import base64
import re
import secrets
import hmac
from pathlib import Path
from html import escape
import openai

try:
    from streamlit_qrcode_scanner import qrcode_scanner
    SCANNER_LIVE = True
except ImportError:
    SCANNER_LIVE = False

# ---------- تنظیمات استقرار ----------
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("FEEDBACK_DATA_DIR", str(APP_DIR / "data"))).expanduser()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path(os.getenv("FEEDBACK_DB_PATH", str(DATA_DIR / "university_feedback.db"))).expanduser()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
DEFAULT_PASSWORD = os.getenv("DEPARTMENT_DEFAULT_PASSWORD", "admin123")
DEFAULT_SUPER_ADMIN_PASSWORD = os.getenv("SUPER_ADMIN_PASSWORD", "super@2024")
PUBLIC_BASE_URL = os.getenv("FEEDBACK_BASE_URL", "").strip().rstrip("/")
DEPARTMENT_ORDER = ["معاونت توسعه و منابع", "ریاست", "حراست", "معاونت پژوهشی", "معاونت آموزشی", "معاونت هماهنگی"]

# ---------- لوگو به صورت SVG (data URI) ----------
_SVG_LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">
  <defs>
    <linearGradient id="lg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d9488"/>
      <stop offset="100%" stop-color="#0891b2"/>
    </linearGradient>
  </defs>
  <circle cx="60" cy="60" r="56" fill="url(#lg)"/>
  <circle cx="60" cy="60" r="49" fill="none" stroke="#ffffff" stroke-width="1.2" opacity="0.35"/>
  <path d="M 60 28 L 22 44 L 60 60 L 98 44 Z" fill="#ffffff"/>
  <path d="M 38 52 L 38 68 Q 38 76 60 76 Q 82 76 82 68 L 82 52" fill="#ffffff" opacity="0.92"/>
  <line x1="94" y1="44" x2="94" y2="64" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round"/>
  <circle cx="94" cy="68" r="3" fill="#ffffff"/>
  <text x="60" y="104" font-family="Vazirmatn, Arial, sans-serif" font-size="11" font-weight="800"
        fill="#ffffff" text-anchor="middle" letter-spacing="2.5">IAU</text>
</svg>"""
LOGO_DATA_URI = "data:image/svg+xml;base64," + base64.b64encode(_SVG_LOGO.encode("utf-8")).decode("ascii")
LOGO_IMG = f'<img src="{LOGO_DATA_URI}" alt="لوگوی دانشگاه" class="brand-logo">'

# ================== CSS ==================
def inject_css():
    css = """
    <style>
    @import url('https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/Vazirmatn-font-face.css');

    .stMarkdown, .stText, p, h1, h2, h3, h4, h5, h6, label,
    input, textarea, select, .stButton button, .stRadio label, .stAlert {
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
        direction: rtl !important;
        text-align: right !important;
    }
    .url-box, code, .stCodeBlock {
        direction: ltr !important;
        text-align: left !important;
        font-family: 'Courier New', monospace !important;
    }

    /* ---------- ساختار LTR (سایدبار چپ) ---------- */
    html, body, .stApp, [data-testid="stAppViewContainer"] {
        direction: ltr !important;
    }
    [data-testid="stMain"], [data-testid="stMainBlockContainer"],
    [data-testid="stVerticalBlock"], [data-testid="stHorizontalBlock"],
    [data-testid="stForm"], [data-testid="stWidgetLabel"],
    [data-testid="stMarkdownContainer"], [data-testid="stSidebar"] {
        direction: rtl !important;
        text-align: right !important;
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }

    .stApp {
        background: linear-gradient(135deg, #f8fafc 0%, #f0fdfa 100%) !important;
        overflow-x: hidden !important;
        max-width: 100vw !important;
    }
    #MainMenu, footer { visibility: hidden; }
    h1, h2, h3, h4, h5, h6 { color: #042f2e !important; font-weight: 800 !important; }

    [data-testid="InputInstructions"],
    [data-testid="stTooltipContent"],
    [data-testid="stTooltipHoverTarget"],
    small[class*="hint"], small[class*="Hint"] {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
        height: 0 !important;
        width: 0 !important;
    }

    div[data-baseweb="input"] { direction: ltr !important; }
    div[data-baseweb="input"] input {
        direction: rtl !important;
        padding-left: 40px !important;
        padding-right: 12px !important;
    }
    div[data-baseweb="input"] button {
        position: absolute !important;
        left: 8px !important;
        right: auto !important;
        background: transparent !important;
        border: none !important;
    }
    div[data-baseweb="input"] button svg {
        fill: #0d9488 !important;
        width: 20px !important;
        height: 20px !important;
    }

    [data-testid="stSidebar"] {
        background-color: #042f2e !important;
        border-right: 1px solid #ccfbf1 !important;
        border-left: none !important;
    }
    [data-testid="stSidebar"] * { color: #f0fdfa !important; }

    [data-testid="stSidebar"] .stButton > button {
        width: 100% !important;
        justify-content: flex-start !important;
        text-align: right !important;
        padding: 10px 14px !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        font-size: clamp(0.75rem, 2vw, 0.9rem) !important;
        background: rgba(255,255,255,0.05) !important;
        color: #f0fdfa !important;
        border: 1px solid transparent !important;
        transition: all 0.2s ease !important;
        box-shadow: none !important;
        margin-bottom: 4px !important;
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background: rgba(255,255,255,0.15) !important;
    }
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #14b8a6 0%, #0891b2 100%) !important;
        font-weight: 700 !important;
    }

    .stButton button, .stFormSubmitButton button, .stDownloadButton button, .stLinkButton a {
        background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        padding: 8px 16px !important;
        font-weight: 700 !important;
        transition: all 0.25s ease !important;
        box-shadow: 0 4px 14px rgba(13,148,136,0.3) !important;
    }
    .stButton button:hover, .stFormSubmitButton button:hover,
    .stDownloadButton button:hover, .stLinkButton a:hover {
        transform: translateY(-2px) !important;
    }

    [data-testid="stMetric"] {
        background: white !important;
        border-radius: 16px !important;
        padding: 12px 16px !important;
        box-shadow: 0 4px 14px rgba(0,0,0,0.06) !important;
        border-right: 4px solid #0d9488 !important;
    }
    [data-testid="stMetricValue"] { font-size: clamp(1.1rem, 3vw, 1.7rem) !important; }

    .stTabs [data-baseweb="tab-list"] {
        direction: rtl !important;
        justify-content: flex-start !important;
    }
    .stTabs [data-baseweb="tab"] {
        font-weight: 700 !important;
        border-radius: 10px 10px 0 0;
        direction: rtl !important;
        font-size: clamp(0.8rem, 2vw, 1rem) !important;
    }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #0d9488, #0891b2) !important;
        color: white !important;
    }

    div[data-baseweb="popover"] { z-index: 9999999 !important; }
    ul[data-testid="stSelectboxVirtualDropdown"] {
        background-color: #ffffff !important;
        direction: rtl !important;
    }
    ul[data-testid="stSelectboxVirtualDropdown"] li {
        color: #042f2e !important;
        direction: rtl !important;
        text-align: right !important;
    }

    .stRadio > div {
        flex-direction: row !important;
        gap: 8px !important;
        flex-wrap: wrap !important;
    }
    .stRadio [role="radiogroup"] label {
        background-color: white !important;
        padding: 6px 10px !important;
        border-radius: 10px !important;
        border: 1px solid #ccfbf1 !important;
        font-size: clamp(0.8rem, 2vw, 1rem) !important;
    }

    details summary {
        text-align: right !important; font-weight: 700 !important;
        color: #042f2e !important; padding: 12px 16px !important;
    }

    .stDataFrame { direction: rtl !important; }

    .hero-banner {
        background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%);
        border-radius: 20px; padding: 20px 24px; margin-bottom: 20px;
        box-shadow: 0 12px 40px rgba(13,148,136,0.35);
        display: flex; align-items: center; gap: 16px; direction: rtl;
    }
    .logo-container {
        background: white;
        padding: 6px;
        border-radius: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
        min-width: 90px;
    }
    .hero-banner h1 {
        color: white !important;
        margin: 0 0 4px 0 !important;
        font-size: clamp(1rem, 3vw, 1.5rem) !important;
        white-space: nowrap !important;
    }

    .main-title {
        text-align: center;
        color: #042f2e;
        font-weight: 900;
        margin: 15px 0 20px 0;
        white-space: nowrap !important;
        font-size: clamp(0.85rem, 3.5vw, 1.5rem) !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
    }

    @media (max-width: 768px) {
        .block-container { padding: 1rem 0.5rem !important; }
        .hero-banner { padding: 15px 10px; gap: 10px; }
        .logo-container svg { width: 50px !important; height: 50px !important; }
        .url-box { font-size: 0.75rem !important; }
        .stDataFrame { width: 100% !important; overflow-x: auto !important; }
    }

    .brand-logo { display:block; width:80px; height:80px; object-fit:contain; }
    .logo-container { background:#fff; padding:6px; border-radius:12px; flex:0 0 auto; }
    .hero-banner h1 { white-space:normal !important; overflow-wrap:anywhere; }
    .hero-banner p { color:#ffbd69 !important; font-weight:700 !important; margin:7px 0 0 !important; }
    .section-header { display:flex !important; flex-direction:row !important; align-items:center !important;
                      justify-content:flex-start !important; gap:10px !important; direction:rtl !important; }
    .section-header .icon { display:inline-flex !important; align-items:center; flex:0 0 auto; }
    .section-header h3 { margin:0 !important; display:inline-block !important; }
    [data-testid="stSidebar"] .stButton > button, [data-testid="stSidebar"] p {
        white-space:nowrap !important; word-break:keep-all !important; overflow-wrap:normal !important;
    }
    div[data-baseweb="select"] > div, div[data-baseweb="popover"] [role="option"],
    div[data-baseweb="popover"] li, div[data-baseweb="popover"] ul {
        direction:rtl !important; text-align:right !important;
    }
    div[data-baseweb="select"] input { direction:rtl !important; text-align:right !important; }
    .url-box { direction:ltr !important; text-align:left !important; overflow-wrap:anywhere;
               word-break:break-all; background:#f8fafc; border:1px solid #dbeafe;
               border-radius:9px; padding:10px; }

    @media (max-width:768px) {
        .block-container { padding:1rem .7rem !important; }
        .hero-banner { padding:13px 12px !important; gap:10px !important; }
        .brand-logo { width:52px !important; height:52px !important; }
        [data-testid="stImage"] img { max-width:100% !important; height:auto !important; }
        .logo-container { min-width:0 !important; padding:4px !important; }
        .hero-banner h1 { font-size:clamp(.95rem,4vw,1.2rem) !important; }
        .hero-banner p { font-size:.78rem !important; }
        .main-title { white-space:normal !important; overflow:visible !important; }
        [data-testid="stSidebar"] { min-width:min(85vw,310px) !important; }
        [data-testid="stSidebar"] .stButton > button { font-size:.76rem !important; padding:9px 7px !important; }
        [data-testid="stMetric"] { padding:10px !important; }
    }

    /* ============================================================
       کارت حرفه‌ای QR کارمندان
       ============================================================ */
    .qr-visual-card {
        width: min(100%, 270px);
        margin: 4px auto 12px;
        padding: 18px 16px 14px;
        border-radius: 22px;
        background: linear-gradient(155deg, #ffffff 0%, #f0fdfa 100%);
        border: 1px solid #cceee8;
        box-shadow: 0 12px 30px rgba(4, 47, 46, .10), inset 0 1px 0 #fff;
        text-align: center !important;
        direction: rtl !important;
        font-family: 'Vazirmatn', Tahoma, sans-serif !important;
    }
    .qr-visual-card .qr-kicker {
        display: inline-block;
        padding: 5px 13px;
        margin-bottom: 12px;
        border-radius: 999px;
        color: #087f75;
        background: #d9f7ef;
        font-size: 12px;
        font-weight: 800;
    }
    .qr-visual-card .qr-frame {
        width: 204px;
        max-width: 100%;
        margin: 0 auto 12px;
        padding: 10px;
        background: #fff;
        border: 1px solid #e2e8f0;
        border-radius: 17px;
        box-shadow: 0 5px 16px rgba(15, 23, 42, .08);
    }
    .qr-visual-card .qr-frame img {
        display: block;
        width: 100%;
        height: auto;
        image-rendering: pixelated;
    }
    .qr-visual-card .qr-caption {
        color: #0f766e;
        font-size: 13px;
        font-weight: 800;
        margin: 2px 0 3px;
    }
    .qr-visual-card .qr-hint {
        color: #64748b;
        font-size: 11px;
        line-height: 1.8;
    }
    .employee-card-title {
        color: #073b39;
        font-weight: 900;
        font-size: 1.08rem;
        margin: 0 0 8px;
        text-align: right !important;
        direction: rtl !important;
    }
    .employee-meta {
        direction: rtl !important;
        text-align: right !important;
        color: #475569;
        line-height: 2;
        font-size: .91rem;
    }
    @media (max-width: 768px) {
        .qr-visual-card { width: min(100%, 235px); padding: 13px 10px; }
        .qr-visual-card .qr-frame { width: 184px; }
        .employee-card-title { font-size: 1rem; }
        [data-testid="stHorizontalBlock"] { gap: .65rem !important; }
        [data-testid="stMainBlockContainer"] { padding-left: .75rem !important; padding-right: .75rem !important; }
    }

    /* ============================================================
       جدول زیبای لیست کارمندان
       ============================================================ */
    .emp-table-wrap {
        overflow-x: auto;
        border-radius: 18px;
        border: 1px solid #d5f0ea;
        box-shadow: 0 6px 24px rgba(13,148,136,0.07), 0 1px 3px rgba(4,47,46,0.04);
        background: #ffffff;
        direction: rtl;
        margin-top: 8px;
    }
    .emp-table {
        width: 100%;
        border-collapse: collapse;
        direction: rtl;
        font-family: 'Vazirmatn', Tahoma, sans-serif;
        font-size: 0.9rem;
    }
    .emp-table thead th {
        background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%);
        color: #ffffff;
        padding: 15px 16px;
        font-weight: 800;
        font-size: 0.86rem;
        text-align: right;
        white-space: nowrap;
        letter-spacing: 0.2px;
        border-bottom: 2px solid #0d9488;
    }
    .emp-table thead th:first-child { border-top-right-radius: 17px; }
    .emp-table thead th:last-child  { border-top-left-radius: 17px; }
    .emp-table tbody td {
        padding: 13px 16px;
        border-bottom: 1px solid #eefcf8;
        text-align: right;
        color: #334155;
        vertical-align: middle;
    }
    .emp-table tbody tr:last-child td { border-bottom: none; }
    .emp-table tbody tr:nth-child(even) td { background: #f9fefd; }
    .emp-table tbody tr:hover td {
        background: #ecfdf5;
        transition: background 0.18s ease;
    }
    .emp-table-badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        background: #ccfbf1;
        color: #0f766e;
        font-weight: 700;
        font-size: 0.78rem;
        white-space: nowrap;
        border: 1px solid #99f6e4;
    }
    .emp-table-name {
        font-weight: 700;
        color: #042f2e;
    }
    .emp-table-code {
        background: #f1f5f9;
        padding: 3px 9px;
        border-radius: 7px;
        font-family: 'Courier New', monospace;
        font-size: 0.8rem;
        color: #0f766e;
        direction: ltr;
        display: inline-block;
        border: 1px solid #e2e8f0;
    }
    .emp-table-email {
        direction: ltr;
        text-align: left;
        color: #64748b;
        font-size: 0.82rem;
    }
    @media (max-width: 768px) {
        .emp-table { font-size: 0.8rem; }
        .emp-table thead th { padding: 11px 10px; font-size: 0.78rem; }
        .emp-table tbody td { padding: 10px 10px; }
        .emp-table-badge { font-size: 0.7rem; padding: 3px 9px; }
    }
    </style>
    """
    if hasattr(st, "html"):
        st.html(css)
    else:
        st.markdown(css, unsafe_allow_html=True)


# ================== کمکی‌ها ==================
def hero_header(title, subtitle=""):
    title_html = escape(str(title))
    subtitle_html = f"<p>{escape(str(subtitle))}</p>" if subtitle else ""
    st.markdown(
        '<div class="hero-banner">'
        f'<div class="logo-container">{LOGO_IMG}</div>'
        f'<div style="flex:1;min-width:0;"><h1>{title_html}</h1>{subtitle_html}</div>'
        '</div>', unsafe_allow_html=True
    )


def section_header(icon, title):
    st.markdown(
        '<div class="section-header">'
        f'<span class="icon" aria-hidden="true">{escape(str(icon))}</span>'
        f'<h3>{escape(str(title))}</h3></div>', unsafe_allow_html=True
    )


def app_footer():
    st.markdown(
        '<div style="margin-top: 30px; padding: 15px; text-align: center; color: #94a3b8; font-size: 0.85rem; border-top: 1px solid #ccfbf1; direction: rtl;">طراحی شده توسط دانشگاه آزاد اسلامی واحد گرگان</div>',
        unsafe_allow_html=True,
    )


def url_box(url: str):
    st.markdown(f'<div class="url-box">{url}</div>', unsafe_allow_html=True)


def emoji_rating(label, key):
    choices = ["😡 خیلی ضعیف", "🙁 ضعیف", "😐 متوسط", "🙂 خوب", "😍 عالی"]
    selected = st.radio(label, choices, index=2, horizontal=True, key=key)
    return choices.index(selected) + 1


# ================== توابع هوش مصنوعی ==================
AI_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"


def get_ai_client():
    """کلاینت OpenRouter را برمی‌گرداند یا None اگر کلید تنظیم نشده باشد."""
    api_key = None
    try:
        api_key = st.secrets.get("OPENROUTER_API_KEY")
    except Exception:
        pass
    if not api_key:
        return None
    return openai.OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )


def call_llm(messages, temperature=0.3, max_tokens=1500):
    """فراخوانی مدل از طریق OpenRouter. در صورت خطا، پیام خطا را برمی‌گرداند."""
    client = get_ai_client()
    if not client:
        return None, "کلید OPENROUTER_API_KEY در Secrets تنظیم نشده است."
    try:
        resp = client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content, None
    except Exception as e:
        return None, str(e)


def build_feedback_context(df: pd.DataFrame, max_rows=80) -> str:
    """تبدیل بازخوردها به یک متن ساختاریافته برای ارسال به LLM."""
    if df.empty:
        return "هیچ بازخوردی موجود نیست."
    recent = df.head(max_rows)
    lines = []
    for _, r in recent.iterrows():
        dept = r.get("department", "")
        emp = r.get("employee_name", "نامشخص")
        q6 = r.get("q6_overall", "?")
        pos = r.get("positive_comment", "") or "—"
        imp = r.get("improvement_comment", "") or "—"
        lines.append(f"- بخش: {dept} | کارمند: {emp} | رضایت کلی: {q6}/5 | قوت: {pos} | بهبود: {imp}")
    return "\n".join(lines)


# ================== اتصال دیتابیس ==================
def get_db_connection():
    conn = sqlite3.connect(str(DB_PATH), timeout=30, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


# ================== امنیت ==================
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"


def password_matches(stored_hash: str, password: str) -> bool:
    if stored_hash.startswith("pbkdf2_sha256$"):
        try:
            _, rounds, salt_hex, digest_hex = stored_hash.split("$", 3)
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)
            ).hex()
            return hmac.compare_digest(actual, digest_hex)
        except (ValueError, TypeError):
            return False
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(stored_hash, legacy)


def verify_password(department: str, password: str) -> bool:
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT password_hash FROM managers WHERE department = ?", (department,))
    row = c.fetchone()
    conn.close()
    if not row or not password_matches(row[0], password):
        return False
    if not row[0].startswith("pbkdf2_sha256$"):
        update_password(department, password)
    return True


def update_password(department: str, new_password: str):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE managers SET password_hash = ? WHERE department = ?",
              (hash_password(new_password), department))
    conn.commit()
    conn.close()


def get_super_admin_password() -> str:
    try:
        if "super_admin_password" in st.secrets:
            return str(st.secrets["super_admin_password"])
    except Exception:
        pass
    return DEFAULT_SUPER_ADMIN_PASSWORD


def verify_super_admin(password: str) -> bool:
    return password == get_super_admin_password()


def list_departments():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT department FROM managers")
    db_depts = [row[0] for row in c.fetchall()]
    conn.close()
    all_depts = list(set(DEPARTMENT_ORDER + db_depts))
    ordered = [d for d in DEPARTMENT_ORDER if d in all_depts]
    rest = sorted([d for d in all_depts if d not in DEPARTMENT_ORDER])
    return ordered + rest


# ================== تشخیص Base URL ==================
def get_base_url() -> str:
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL
    try:
        if "base_url" in st.secrets:
            configured = str(st.secrets["base_url"]).strip().rstrip("/")
            if configured:
                return configured
    except Exception:
        pass
    try:
        headers = st.context.headers
        host = headers.get("X-Forwarded-Host") or headers.get("Host", "")
        proto = headers.get("X-Forwarded-Proto", "")
        if host:
            host = host.split(",")[0].strip()
            proto = proto.split(",")[0].strip() if proto else ""
            if not proto:
                proto = "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
            return f"{proto}://{host}".rstrip("/")
    except Exception:
        pass
    return "http://localhost:8501"


# ================== دیتابیس ==================
def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("PRAGMA journal_mode = WAL")
    c.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            employee_id TEXT PRIMARY KEY, name TEXT NOT NULL,
            department TEXT NOT NULL, position TEXT, email TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT NOT NULL, department TEXT NOT NULL, timestamp TEXT NOT NULL,
            q1_speed INTEGER, q2_clarity INTEGER, q3_respect INTEGER,
            q4_problem_solving INTEGER, q5_accessibility INTEGER, q6_overall INTEGER,
            positive_comment TEXT, improvement_comment TEXT, submitter_name TEXT,
            FOREIGN KEY (employee_id) REFERENCES employees(employee_id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS managers (
            department TEXT PRIMARY KEY, password_hash TEXT NOT NULL
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_feedback_department_time ON feedback(department, timestamp)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_feedback_employee ON feedback(employee_id)")
    conn.commit()
    conn.close()


def seed_data():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM employees")
    if c.fetchone()[0] == 0:
        employees = [
            ("EMP-MTM-001", "امین بزازی",       "معاونت توسعه و منابع", "معاون",                       "bazzazi@iau.ac.ir"),
            ("EMP-MTM-002", "علی طراقی فر",     "معاونت توسعه و منابع", "مسئول دفتر معاون",            "taraghifar@iau.ac.ir"),
            ("EMP-MTM-003", "علی جمال",         "معاونت توسعه و منابع", "مدیر اداری",                  "jamal@iau.ac.ir"),
            ("EMP-MTM-004", "دکتر سیدعلی طاهری",  "ریاست", "رییس",                                  "president@iau.ac.ir"),
            ("EMP-MTM-005", "احمد یزدان پناه", "ریاست", "مسئول دفتر",                            "office@iau.ac.ir"),
            ("EMP-MTM-006", "پرویز کمالی",  "ریاست", "کارشناس روابط عمومی",                   "pr@iau.ac.ir"),
            ("EMP-MTM-007", "نوید صفی آبادی",  "ریاست", "کارشناس فناوری اطلاعات",                "it@iau.ac.ir"),
            ("EMP-MTM-008", "دکتر صفا صالحیان", "ریاست", "کارشناس دفتر جذب اعضای هیات علمی",       "faculty@iau.ac.ir"),
            ("EMP-MTM-009", "سیدحسن موسوی",  "حراست", "رییس حراست",                            "security@iau.ac.ir"),
            ("EMP-MTM-010", "حسین فداکار",   "حراست", "کارشناس حراست",                          "security2@iau.ac.ir"),
            ("EMP-MTM-011", "دکتر علی نودهی",  "معاونت پژوهشی", "معاون پژوهشی",                   "vp.research@iau.ac.ir"),
            ("EMP-MTM-012", "دکتر الهه کیایی",  "معاونت پژوهشی", "مدیر پژوهش",                     "research@iau.ac.ir"),
            ("EMP-MTM-013", "لیلا میرکریمی", "معاونت پژوهشی", "کارشناس دفتر علم سنجی",          "scientometrics@iau.ac.ir"),
            ("EMP-MTM-014", "حمیده عرب احمدی",  "معاونت پژوهشی", "مدیر دفتر ارتباط با صنعت",       "industry@iau.ac.ir"),
            ("EMP-MTM-015", "دکتر حسن زاده", "معاونت آموزشی", "مدیر آموزش",                     "education@iau.ac.ir"),
            ("EMP-MTM-016", "جلوه جلینی",  "معاونت آموزشی", "کارشناس آموزش",                  "edu.expert@iau.ac.ir"),
            ("EMP-MTM-017", "دکتر مهدی غریب",  "معاونت هماهنگی", "معاون هماهنگی",                 "vp.coord@iau.ac.ir"),
            ("EMP-MTM-018", "خانم عمویی",    "معاونت هماهنگی", "مسئول دفتر",                    "coord.office@iau.ac.ir"),
        ]
        c.executemany("INSERT INTO employees VALUES (?,?,?,?,?)", employees)
        conn.commit()
    conn.close()


def seed_managers():
    conn = get_db_connection()
    c = conn.cursor()
    default_hash = hash_password(DEFAULT_PASSWORD)
    for dept in DEPARTMENT_ORDER:
        c.execute("INSERT OR IGNORE INTO managers VALUES (?, ?)", (dept, default_hash))
    conn.commit()
    conn.close()


# ================== QR ==================
def make_qr(data: str) -> BytesIO:
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#042f2e", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def employee_url(emp_id: str) -> str:
    from urllib.parse import urlencode
    return f"{get_base_url().rstrip('/')}/?{urlencode({'employee_id': emp_id})}"


def qr_visual_html(data: str) -> str:
    image_bytes = make_qr(data).getvalue()
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return (
        '<div class="qr-visual-card" dir="rtl">'
        '<div class="qr-kicker">کد اختصاصی بازخورد</div>'
        f'<div class="qr-frame"><img src="data:image/png;base64,{encoded}" alt="کد QR اختصاصی" /></div>'
        '<div class="qr-caption">اسکن کنید و فرم بازخورد را باز کنید</div>'
        '<div class="qr-hint">این کد برای همین کارمند ساخته شده است</div>'
        '</div>'
    )


# ================== صفحهٔ بازخورد عمومی ==================
def show_employee_profile(emp_id: str):
    conn = get_db_connection()
    emp = pd.read_sql_query("SELECT * FROM employees WHERE employee_id = ?", conn, params=(emp_id,))
    conn.close()

    if emp.empty:
        st.error(f"❌ کارمندی با این شناسه ({emp_id}) یافت نشد.")
        return

    emp = emp.iloc[0]

    hero_header("سامانه ثبت بازخورد", "دانشگاه آزاد اسلامی واحد گرگان")
    st.markdown(
        f'<div class="feedback-card">'
        f'<div class="name">👤 {escape(str(emp["name"]))}</div>'
        f'<div class="position-badge">{escape(str(emp["position"] or ""))}</div>'
        f'<div class="meta" style="margin-top:14px;">'
        f'<b>بخش:</b> {escape(str(emp["department"]))} &nbsp;|&nbsp; <b>کد کارمند:</b> {escape(str(emp["employee_id"]))}'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    section_header("📝", "فرم بازخورد")

    with st.form("feedback_form", clear_on_submit=True):
        st.caption("لطفاً با انتخاب ایموجی مناسب، به هر گزینه امتیاز دهید.")

        q1 = emoji_rating("۱. سرعت پاسخگویی و انجام کار", "q1")
        q2 = emoji_rating("۲. وضوح و کیفیت توضیحات", "q2")
        q3 = emoji_rating("۳. برخورد محترمانه و حرفه‌ای", "q3")
        q4 = emoji_rating("۴. توانایی حل مشکل و رفع نیاز", "q4")
        q5 = emoji_rating("۵. دسترسی‌پذیری و پاسخگویی در زمان مناسب", "q5")
        q6 = emoji_rating("۶. رضایت کلی از خدمت ارائه‌شده", "q6")

        positive = st.text_area("✅ نقاط قوت (چه چیزی خوب بود؟)",
                                placeholder="مثلاً: برخورد بسیار خوب، توضیحات کامل...")
        improvement = st.text_area("🔧 زمینه‌های بهبود (چه چیزی می‌تواند بهتر باشد؟)",
                                   placeholder="مثلاً: زمان انتظار کمتر، اطلاع‌رسانی بهتر...")
        submitter = st.text_input("نام شما (اختیاری — برای بازخورد ناشناس خالی بگذارید)")

        if st.form_submit_button("📨 ثبت بازخورد", use_container_width=True):
            conn = get_db_connection()
            c = conn.cursor()
            c.execute("""
                INSERT INTO feedback (employee_id, department, timestamp,
                    q1_speed, q2_clarity, q3_respect, q4_problem_solving, q5_accessibility, q6_overall,
                    positive_comment, improvement_comment, submitter_name)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (emp_id, emp["department"], datetime.now().isoformat(),
                  q1, q2, q3, q4, q5, q6,
                  positive, improvement, submitter or "ناشناس"))
            conn.commit()
            conn.close()
            st.success("✅ بازخورد شما با موفقیت ثبت شد. از وقتی که گذاشتید سپاسگزاریم!")
            st.balloons()

    app_footer()


# ================== صفحه ورود ==================
def show_login():
    st.markdown(
        f'<div style="text-align:center;padding:10px 0;display:flex;justify-content:center;">{LOGO_IMG}</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<h1 class="main-title">سیستم بازخورد کارمندان دانشگاه آزاد اسلامی واحد گرگان</h1>',
        unsafe_allow_html=True,
    )

    departments = list_departments()

    col_l, col_c, col_r = st.columns([1, 1.35, 1])
    with col_c:
        tab1, tab2 = st.tabs(["🏢 مدیر بخش", "👑 ادمین اصلی"])

        with tab1:
            if not departments:
                st.error("⚠️ هیچ بخشی یافت نشد. لطفاً روی دکمهٔ زیر کلیک کنید تا لیست بخش‌ها بازسازی شود.")
                if st.button("🔧 بازسازی لیست بخش‌ها", use_container_width=True):
                    seed_managers()
                    st.rerun()
            else:
                dept = st.selectbox(
                    "بخش خود را برای ورود انتخاب کنید",
                    departments,
                    key="dept_select_login",
                )
                password = st.text_input("رمز عبور", type="password", key="pwd_login")

                if st.button("🔓 ورود به پنل", use_container_width=True, key="btn_dept_login"):
                    if verify_password(dept, password):
                        st.session_state["logged_in_dept"] = dept
                        st.session_state["current_page"] = "feedback"
                        st.rerun()
                    else:
                        st.error("❌ رمز عبور اشتباه است.")

        with tab2:
            st.markdown(
                '<div class="login-title">ورود ادمین اصلی</div>'
                '<div class="login-subtitle">مدیریت تمام بخش‌ها و ایجاد مدیران جدید</div>',
                unsafe_allow_html=True,
            )
            super_pass = st.text_input("رمز ادمین اصلی", type="password", key="super_pwd")
            if st.button("👑 ورود", use_container_width=True, key="btn_super_login"):
                if verify_super_admin(super_pass):
                    st.session_state["is_super_admin"] = True
                    st.session_state["current_page"] = "super_managers"
                    st.rerun()
                else:
                    st.error("❌ رمز ادمین اصلی اشتباه است.")

    app_footer()


# ================== منوها ==================
DEPT_MENU = [
    ("📊", "بازخوردها",          "feedback"),
    ("👥", "لیست کارمندان",      "employees"),
    ("➕", "افزودن کارمند جدید", "add"),
    ("🤖", "دستیار هوشمند",     "ai_assistant"),
    ("⚙️", "تنظیمات",            "settings"),
]

SUPER_MENU = [
    ("📊", "همه بازخوردها",     "super_feedback"),
    ("👥", "لیست کل کارمندان",  "super_employees"),
    ("🤖", "دستیار هوشمند",     "super_ai"),
    ("🔑", "مدیریت دسترسی‌ها", "super_managers"),
    ("⚙️", "تنظیمات",           "super_settings"),
]


def render_sidebar_menu(menu_items):
    current = st.session_state.get("current_page", menu_items[0][2])
    st.markdown(
        '<p style="color:#a7f3d0;font-size:0.75rem;font-weight:700;'
        'margin:6px 6px 10px 6px;letter-spacing:1px;direction:rtl;text-align:right;">منوی اصلی</p>',
        unsafe_allow_html=True,
    )
    for icon, label, key in menu_items:
        is_active = current == key
        if st.button(
            f"{icon}   {label}",
            key=f"nav_{key}",
            use_container_width=True,
            type="primary" if is_active else "secondary",
        ):
            st.session_state["current_page"] = key
            st.rerun()


# ================== صفحات مدیر بخش ==================
def page_feedback(dept: str):
    hero_header(f"بازخوردهای بخش {dept}", "نظرات ثبت‌شده توسط ارباب‌رجوع")

    conn = get_db_connection()
    df = pd.read_sql_query("""
        SELECT f.*, e.name AS employee_name FROM feedback f
        JOIN employees e ON f.employee_id = e.employee_id
        WHERE f.department = ? ORDER BY f.timestamp DESC
    """, conn, params=(dept,))
    conn.close()

    if df.empty:
        st.info("ℹ️ هنوز بازخوردی برای این بخش ثبت نشده است.")
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("📨 تعداد بازخوردها", len(df))
    col2.metric("⭐ میانگین رضایت", f"{df['q6_overall'].mean():.2f} / 5")
    col3.metric("👥 کارمندان", df["employee_id"].nunique())

    st.divider()
    section_header("📈", "میانگین امتیازات بخش")
    score_cols = ["q1_speed", "q2_clarity", "q3_respect",
                  "q4_problem_solving", "q5_accessibility", "q6_overall"]
    labels = ["سرعت پاسخگویی", "وضوح توضیحات", "برخورد محترمانه",
              "حل مشکل", "دسترسی‌پذیری", "رضایت کلی"]
    averages = df[score_cols].mean()
    cols = st.columns(3)
    for i, (lab, val) in enumerate(zip(labels, averages)):
        cols[i % 3].metric(lab, f"{val:.1f} / 5")

    st.divider()
    section_header("🗂️", "جدول بازخوردها")

    display_df = df[["submitter_name", "improvement_comment", "positive_comment", "q6_overall", "employee_name", "timestamp"]].copy()
    display_df.columns = ["ثبت‌کننده", "زمینه بهبود", "نقاط قوت", "رضایت کلی", "کارمند", "تاریخ"]
    display_df["تاریخ"] = pd.to_datetime(display_df["تاریخ"]).dt.strftime("%Y-%m-%d %H:%M")

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.divider()
    section_header("📊", "توزیع رضایت کلی")
    st.bar_chart(df["q6_overall"].value_counts().sort_index())


def page_employees(dept: str):
    hero_header(f"لیست کارمندان — {dept}", "مدیریت کارمندان و دریافت کدهای QR")

    conn = get_db_connection()
    emps = pd.read_sql_query(
        "SELECT * FROM employees WHERE department = ? ORDER BY name",
        conn, params=(dept,)
    )
    conn.close()

    if emps.empty:
        st.info("هنوز کارمندی در این بخش ثبت نشده است. از منوی «افزودن کارمند جدید» اضافه کنید.")
        return

    section_header("📦", "دانلود یکجای QR تمام کارمندان")
    st.markdown(
        '<div class="employee-meta">با دریافت فایل فشرده، کد QR تمام کارمندان این بخش را یکجا در اختیار خواهید داشت.</div>',
        unsafe_allow_html=True,
    )
    if st.button("🛠️ آماده‌سازی فایل ZIP", use_container_width=True):
        with st.spinner("در حال ساخت فایل ZIP..."):
            zip_buf = BytesIO()
            with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for _, row in emps.iterrows():
                    qr_buf = make_qr(employee_url(row["employee_id"]))
                    safe_name = re.sub(r"[^\w\-آ-ی]", "_", str(row["name"]), flags=re.UNICODE)
                    zf.writestr(f"{row['employee_id']}_{safe_name}.png", qr_buf.getvalue())
            zip_buf.seek(0)
            st.session_state["zip_bytes"] = zip_buf.getvalue()

    if "zip_bytes" in st.session_state:
        st.download_button(
            "💾 دریافت فایل ZIP",
            data=st.session_state["zip_bytes"],
            file_name=f"qrcodes_{dept.replace(' ', '_')}.zip",
            mime="application/zip",
            use_container_width=True,
        )

    st.divider()
    section_header("👥", f"کارمندان بخش ({len(emps)} نفر)")

    for index in range(0, len(emps), 2):
        card_cols = st.columns(2, gap="large")
        for offset, col in enumerate(card_cols):
            row_index = index + offset
            if row_index >= len(emps):
                continue
            row = emps.iloc[row_index]
            emp_id = str(row["employee_id"])
            url = employee_url(emp_id)

            with col:
                with st.container(border=True):
                    st.markdown(qr_visual_html(url), unsafe_allow_html=True)
                    st.markdown(
                        f'<div class="employee-card-title">👤 {escape(str(row["name"]))}</div>'
                        f'<div class="employee-meta"><b>سمت:</b> {escape(str(row["position"] or "—"))}'
                        f'<br><b>کد کارمند:</b> <span dir="ltr">{escape(emp_id)}</span>'
                        f'<br><b>بخش:</b> {escape(str(row["department"]))}'
                        f'{"<br><b>ایمیل:</b> " + escape(str(row["email"])) if pd.notna(row["email"]) and str(row["email"]).strip() else ""}'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                    st.markdown("**🔗 لینک اختصاصی صفحه بازخورد:**")
                    url_box(url)

                    c1, c2 = st.columns(2, gap="small")
                    with c1:
                        st.download_button(
                            "💾 دانلود QR",
                            data=make_qr(url),
                            file_name=f"{emp_id}_qr.png",
                            mime="image/png",
                            key=f"dl_{emp_id}",
                            use_container_width=True,
                        )
                    with c2:
                        st.link_button("🌐 مشاهده صفحه", url, use_container_width=True)

                    with st.expander("🗑️ حذف", expanded=False):
                        st.warning("با حذف این کارمند، تمام بازخوردهای ثبت‌شده برای او نیز حذف خواهد شد.")
                        confirm_label = f"حذف کارمند {row['name']} را تأیید می‌کنم"
                        confirmed = st.checkbox(confirm_label, key=f"confirm_del_{emp_id}")
                        if st.button(
                            "تأیید حذف",
                            key=f"del_{emp_id}",
                            type="primary",
                            disabled=not confirmed,
                            use_container_width=True,
                        ):
                            conn = get_db_connection()
                            try:
                                c = conn.cursor()
                                c.execute("DELETE FROM feedback WHERE employee_id = ?", (emp_id,))
                                c.execute("DELETE FROM employees WHERE employee_id = ?", (emp_id,))
                                conn.commit()
                            finally:
                                conn.close()
                            st.session_state.pop(f"confirm_del_{emp_id}", None)
                            st.success("کارمند و بازخوردهای مرتبط با او حذف شدند.")
                            st.rerun()


def page_add_employee(dept: str):
    hero_header(f"افزودن کارمند جدید — {dept}")

    with st.container(border=True):
        with st.form("add_employee"):
            emp_id = st.text_input("شناسهٔ کارمند", placeholder="مثلاً EMP-MTM-019")
            name = st.text_input("نام و نام خانوادگی")
            position = st.text_input("سمت")
            email = st.text_input("ایمیل (اختیاری)")

            if st.form_submit_button("➕ ثبت کارمند", use_container_width=True):
                if not emp_id or not name:
                    st.error("شناسه و نام الزامی هستند.")
                else:
                    try:
                        conn = get_db_connection()
                        c = conn.cursor()
                        c.execute(
                            "INSERT INTO employees VALUES (?,?,?,?,?)",
                            (emp_id.strip().upper(), name.strip(), dept, position.strip(), email.strip()),
                        )
                        conn.commit()
                        conn.close()
                        st.success(f"✅ کارمند «{name}» ثبت شد. اکنون QR او در بخش «لیست کارمندان» قابل مشاهده است.")
                        st.session_state["current_page"] = "employees"
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("❌ این شناسهٔ کارمند قبلاً ثبت شده است.")


def page_settings(dept: str):
    hero_header("تنظیمات", "تنظیمات رمز عبور، نمایش بازخوردها و حذف بازخوردها")

    section_header("🔑", "تغییر رمز عبور")
    with st.container(border=True):
        with st.form("change_pass"):
            old = st.text_input("رمز فعلی", type="password")
            new1 = st.text_input("رمز جدید", type="password")
            new2 = st.text_input("تکرار رمز جدید", type="password")
            if st.form_submit_button("💾 تغییر رمز عبور", use_container_width=True):
                if not verify_password(dept, old):
                    st.error("رمز فعلی اشتباه است.")
                elif new1 != new2:
                    st.error("رمزهای جدید یکسان نیستند.")
                elif len(new1) < 4:
                    st.error("رمز باید حداقل ۴ کاراکتر باشد.")
                else:
                    update_password(dept, new1)
                    st.success("✅ رمز عبور با موفقیت تغییر کرد.")

    st.divider()

    section_header("📥", "نمایش بازخوردها و دریافت خروجی")
    with st.container(border=True):
        conn = get_db_connection()
        df = pd.read_sql_query(
            "SELECT f.*, e.name AS employee_name FROM feedback f "
            "JOIN employees e ON f.employee_id = e.employee_id "
            "WHERE f.department = ? ORDER BY f.timestamp DESC",
            conn, params=(dept,)
        )
        conn.close()

        if df.empty:
            st.info("هنوز بازخوردی برای دانلود وجود ندارد.")
        else:
            st.markdown(f"**{len(df)} بازخورد آماده دانلود است.**")
            csv = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                "💾 دانلود فایل CSV",
                data=csv,
                file_name=f"feedback_{dept.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True,
            )

    st.divider()

    section_header("⚠️", "حذف بازخوردها")
    with st.container(border=True):
        st.warning("⚠️ این عمل غیرقابل بازگشت است. تمام بازخوردهای بخش شما حذف خواهد شد.")
        confirm = st.checkbox("متوجهٔ پیامدها هستم", key="confirm_clear")
        if confirm:
            if st.button("🗑️ حذف تمام بازخوردها", type="primary"):
                conn = get_db_connection()
                c = conn.cursor()
                c.execute("DELETE FROM feedback WHERE department = ?", (dept,))
                conn.commit()
                conn.close()
                st.success("✅ تمام بازخوردهای بخش پاک شد.")
                st.rerun()


# ================== صفحهٔ دستیار هوشمند ==================
def page_ai_assistant(dept: str = None):
    scope = f"بخش {dept}" if dept else "همهٔ بخش‌ها"
    hero_header(f"🤖 دستیار هوشمند — {scope}", "تحلیل و پرسش از بازخوردها با هوش مصنوعی")

    if get_ai_client() is None:
        st.error(
            "🔑 کلید `OPENROUTER_API_KEY` در Secrets تنظیم نشده است.\n\n"
            "برای استفاده از این قابلیت، یک کلید رایگان از [openrouter.ai/keys](https://openrouter.ai/keys) بگیرید "
            "و آن را در Settings → Secrets با نام `OPENROUTER_API_KEY` ذخیره کنید."
        )
        return

    # --- بارگذاری داده‌ها ---
    conn = get_db_connection()
    if dept:
        df = pd.read_sql_query(
            "SELECT f.*, e.name AS employee_name FROM feedback f "
            "JOIN employees e ON f.employee_id = e.employee_id "
            "WHERE f.department = ? ORDER BY f.timestamp DESC",
            conn, params=(dept,)
        )
    else:
        df = pd.read_sql_query(
            "SELECT f.*, e.name AS employee_name FROM feedback f "
            "JOIN employees e ON f.employee_id = e.employee_id "
            "ORDER BY f.timestamp DESC",
            conn
        )
    conn.close()

    if df.empty:
        st.info("هنوز بازخوردی برای تحلیل وجود ندارد.")
        return

    st.caption(f"📊 {len(df)} بازخورد در دسترس است. (برای کنترل مصرف، حداکثر ۸۰ مورد اخیر به مدل ارسال می‌شود.)")

    tab_summary, tab_chat = st.tabs(["📋 گزارش تحلیلی خودکار", "💬 پرسش و پاسخ از بازخوردها"])

    # ---------- تب ۱: خلاصه‌سازی خودکار ----------
    with tab_summary:
        st.markdown(
            "با کلیک روی دکمهٔ زیر، یک گزارش ساختاریافته از نقاط قوت، مشکلات تکرارشونده "
            "و پیشنهادهای عملی برای بهبود تولید می‌شود."
        )
        if st.button("🔄 تولید گزارش تحلیلی", use_container_width=True, key=f"gen_sum_{dept or 'all'}"):
            context = build_feedback_context(df)
            prompt = f"""تو یک تحلیلگر بازخورد سازمانی هستی. بر اساس بازخوردهای زیر برای «{scope}»، یک گزارش مختصر و ساختاریافته به فارسی ارائه بده.

بازخوردها:
{context}

گزارش را دقیقاً در سه بخش زیر بنویس و از عناوین مشخص استفاده کن:
1. **نقاط قوت اصلی** (حداکثر ۳ مورد)
2. **مشکلات تکرارشونده** (حداکثر ۳ مورد)
3. **پیشنهادهای عملی برای بهبود** (حداکثر ۳ مورد)

لحن گزارش حرفه‌ای و سازنده باشد. از اغراق بپرهیز و فقط بر اساس داده‌های ارائه‌شده تحلیل کن.
"""
            with st.spinner("در حال تحلیل بازخوردها..."):
                content, err = call_llm([{"role": "user", "content": prompt}], temperature=0.3)
            if err:
                st.error(f"خطا در ارتباط با هوش مصنوعی: {err}")
            else:
                st.markdown(content)

    # ---------- تب ۲: پرسش و پاسخ ----------
    with tab_chat:
        st.markdown("سوال خود را درباره بازخوردها بپرسید. پاسخ‌ها فقط بر اساس داده‌های موجود تولید می‌شوند.")

        ctx_key = f"ai_context_{dept or 'all'}"
        msg_key = f"ai_messages_{dept or 'all'}"
        if ctx_key not in st.session_state:
            st.session_state[ctx_key] = build_feedback_context(df)
            st.session_state[msg_key] = []

        # دکمهٔ پاک کردن تاریخچه
        if st.session_state.get(msg_key):
            if st.button("🗑️ پاک کردن گفتگو", key=f"clear_chat_{dept or 'all'}"):
                st.session_state[msg_key] = []
                st.rerun()

        # نمایش تاریخچه
        for msg in st.session_state[msg_key]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # ورودی چت
        if prompt := st.chat_input("مثلاً: بیشترین شکایت درباره چه موضوعی است؟", key=f"chat_in_{dept or 'all'}"):
            st.session_state[msg_key].append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            system_prompt = f"""تو دستیار تحلیل بازخورد هستی. فقط بر اساس داده‌های زیر پاسخ بده.
اگر پاسخ در داده‌ها نبود، صادقانه بگو «اطلاعاتی در این مورد در بازخوردها موجود نیست».
از حدس زدن یا اضافه کردن اطلاعات خارج از داده‌ها خودداری کن. پاسخ‌ها را به فارسی و مختصر بنویس.

داده‌های بازخورد «{scope}»:
{st.session_state[ctx_key]}
"""
            api_messages = [{"role": "system", "content": system_prompt}] + st.session_state[msg_key]

            with st.chat_message("assistant"):
                with st.spinner("در حال فکر کردن..."):
                    content, err = call_llm(api_messages, temperature=0.2)
                if err:
                    st.error(f"خطا: {err}")
                else:
                    st.markdown(content)
                    st.session_state[msg_key].append({"role": "assistant", "content": content})


def show_dept_panel():
    dept = st.session_state.get("logged_in_dept")
    if not dept:
        show_login()
        return

    current = st.session_state.get("current_page", "feedback")

    with st.sidebar:
        st.markdown(
            '<div style="text-align:center;padding:20px 0 16px 0;direction:rtl;">'
            '<h3 style="color:white;margin:0;font-size:0.95rem;font-weight:700;line-height:1.5;white-space:nowrap;">بازخورد از عملکرد کارمندان</h3>'
            f'<p style="color:#a7f3d0;font-size:clamp(0.62rem,2.1vw,0.85rem);margin:10px 0 0 0;font-weight:600;white-space:nowrap;">ادمین بخش {escape(str(dept))}</p>'
            '</div>',
            unsafe_allow_html=True,
        )
        render_sidebar_menu(DEPT_MENU)
        st.markdown(
            '<div style="height:1px;background:rgba(255,255,255,0.15);margin:14px 0;"></div>',
            unsafe_allow_html=True,
        )
        if st.button("🚪 خروج از حساب", use_container_width=True):
            for k in ["logged_in_dept", "current_page", "zip_bytes"]:
                st.session_state.pop(k, None)
            st.rerun()

    if current == "feedback":
        page_feedback(dept)
    elif current == "employees":
        page_employees(dept)
    elif current == "add":
        page_add_employee(dept)
    elif current == "ai_assistant":
        page_ai_assistant(dept)
    elif current == "settings":
        page_settings(dept)

    app_footer()


# ================== جدول زیبای لیست کارمندان (ادمین اصلی) ==================
def _render_employees_html_table(df: pd.DataFrame):
    rows_html_parts = []
    for _, row in df.iterrows():
        dept = escape(str(row["department"]))
        name = escape(str(row["name"]))
        position_raw = str(row["position"]) if pd.notna(row["position"]) and str(row["position"]).strip() else "—"
        position = escape(position_raw)
        emp_id = escape(str(row["employee_id"]))
        email_raw = str(row["email"]) if pd.notna(row["email"]) and str(row["email"]).strip() else ""
        email = escape(email_raw) if email_raw else "—"

        rows_html_parts.append(
            "<tr>"
            f'<td><span class="emp-table-badge">{dept}</span></td>'
            f'<td class="emp-table-name">{name}</td>'
            f'<td>{position}</td>'
            f'<td><code class="emp-table-code">{emp_id}</code></td>'
            f'<td class="emp-table-email" dir="ltr">{email}</td>'
            "</tr>"
        )

    html = (
        '<div class="emp-table-wrap">'
        '<table class="emp-table">'
        "<thead><tr>"
        "<th>بخش</th>"
        "<th>نام و نام خانوادگی</th>"
        "<th>سمت</th>"
        "<th>کد کارمند</th>"
        "<th>ایمیل</th>"
        "</tr></thead>"
        f'<tbody>{"".join(rows_html_parts)}</tbody>'
        "</table>"
        "</div>"
    )
    st.markdown(html, unsafe_allow_html=True)


# ================== پنل ادمین اصلی ==================
def page_super_feedback():
    hero_header("همهٔ بازخوردها", "مشاهدهٔ بازخوردهای تمام بخش‌ها")

    departments = list_departments()
    if not departments:
        st.info("هنوز بخشی ثبت نشده است.")
        return

    col1, col2 = st.columns(2)
    with col1:
        dept_filter = st.selectbox("فیلتر بخش", ["— همه بخش‌ها —"] + departments)
    with col2:
        limit = st.number_input("حداکثر تعداد نمایش", min_value=10, max_value=500, value=100, step=10)

    conn = get_db_connection()
    if dept_filter == "— همه بخش‌ها —":
        df = pd.read_sql_query(
            f"SELECT f.*, e.name AS employee_name FROM feedback f "
            f"JOIN employees e ON f.employee_id = e.employee_id "
            f"ORDER BY f.timestamp DESC LIMIT {int(limit)}", conn
        )
        all_count = pd.read_sql_query("SELECT COUNT(*) AS n FROM feedback", conn).iloc[0]["n"]
    else:
        df = pd.read_sql_query(
            f"SELECT f.*, e.name AS employee_name FROM feedback f "
            f"JOIN employees e ON f.employee_id = e.employee_id "
            f"WHERE f.department = ? ORDER BY f.timestamp DESC LIMIT {int(limit)}",
            conn, params=(dept_filter,)
        )
        all_count = pd.read_sql_query(
            "SELECT COUNT(*) AS n FROM feedback WHERE department = ?",
            conn, params=(dept_filter,)
        ).iloc[0]["n"]
    conn.close()

    if df.empty:
        st.info("بازخوردی برای نمایش وجود ندارد.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("📨 تعداد بازخوردها", all_count)
    c2.metric("⭐ میانگین رضایت", f"{df['q6_overall'].mean():.2f} / 5")
    c3.metric("🏢 بخش‌های فعال", len(set(df["department"])))

    st.divider()
    section_header("🗂️", "جدول بازخوردها")

    display_df = df[["submitter_name", "improvement_comment", "positive_comment", "q6_overall", "employee_name", "department", "timestamp"]].copy()
    display_df.columns = ["ثبت‌کننده", "زمینه بهبود", "نقاط قوت", "رضایت کلی", "کارمند", "بخش", "تاریخ"]
    display_df["تاریخ"] = pd.to_datetime(display_df["تاریخ"]).dt.strftime("%Y-%m-%d %H:%M")

    st.dataframe(display_df, use_container_width=True, hide_index=True)


def page_super_employees():
    hero_header("لیست کل کارمندان", "مشاهدهٔ کارمندان تمام بخش‌ها")

    conn = get_db_connection()
    emps = pd.read_sql_query("SELECT * FROM employees ORDER BY department, name", conn)
    conn.close()

    if emps.empty:
        st.info("هنوز کارمندی ثبت نشده است.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("👥 کل کارمندان", len(emps))
    c2.metric("🏢 تعداد بخش‌ها", emps["department"].nunique())
    conn = get_db_connection()
    fb_count = pd.read_sql_query("SELECT COUNT(DISTINCT employee_id) AS n FROM feedback", conn).iloc[0]["n"]
    conn.close()
    c3.metric("📨 دارای بازخورد", int(fb_count))

    st.divider()
    section_header("🗂️", "لیست کارمندان")

    departments = ["— همه بخش‌ها —"] + list_departments()
    dept_filter = st.selectbox("فیلتر بخش", departments)
    filtered = emps if dept_filter == "— همه بخش‌ها —" else emps[emps["department"] == dept_filter]

    if filtered.empty:
        st.info("کارمندی با این فیلتر یافت نشد.")
        return

    _render_employees_html_table(filtered)


def page_super_managers():
    hero_header("مدیریت دسترسی‌ها", "افزودن، ویرایش و حذف مدیران بخش‌های مختلف")

    conn = get_db_connection()
    managers_df = pd.read_sql_query("SELECT department FROM managers", conn)
    conn.close()

    section_header("👥", f"مدیران فعلی ({len(managers_df)} نفر)")

    if managers_df.empty:
        st.info("هنوز هیچ مدیری ثبت نشده است. از فرم پایین اولین مدیر را اضافه کنید.")
    else:
        valid_depts = list_departments()
        managers_df["sort_key"] = managers_df["department"].apply(lambda x: valid_depts.index(x) if x in valid_depts else 999)
        managers_df = managers_df.sort_values("sort_key")

        for _, row in managers_df.iterrows():
            dept_name = row["department"]
            with st.container(border=True):
                col_info, col_actions = st.columns([2.5, 1])
                with col_info:
                    st.markdown(f"#### 🏢 {dept_name}")
                    conn = get_db_connection()
                    emp_n = pd.read_sql_query(
                        "SELECT COUNT(*) AS n FROM employees WHERE department = ?",
                        conn, params=(dept_name,)
                    ).iloc[0]["n"]
                    fb_n = pd.read_sql_query(
                        "SELECT COUNT(*) AS n FROM feedback WHERE department = ?",
                        conn, params=(dept_name,)
                    ).iloc[0]["n"]
                    conn.close()
                    st.caption(f"👥 {emp_n} کارمند  •  📨 {fb_n} بازخورد")
                with col_actions:
                    with st.expander("✏️ تغییر رمز"):
                        with st.form(f"change_pw_{dept_name}"):
                            new_pw = st.text_input("رمز جدید", type="password", key=f"np_{dept_name}")
                            if st.form_submit_button("💾 ذخیره", use_container_width=True):
                                if len(new_pw) < 4:
                                    st.error("رمز باید حداقل ۴ کاراکتر باشد.")
                                else:
                                    update_password(dept_name, new_pw)
                                    st.success("✅ رمز تغییر کرد.")
                    with st.expander("🗑️ حذف مدیر"):
                        st.warning("⚠️ دسترسی این بخش قطع می‌شود. کارمندان و بازخوردها باقی می‌مانند.")
                        if st.button("تایید حذف", key=f"del_mgr_{dept_name}"):
                            conn = get_db_connection()
                            c = conn.cursor()
                            c.execute("DELETE FROM managers WHERE department = ?", (dept_name,))
                            conn.commit()
                            conn.close()
                            st.success(f"✅ مدیر بخش «{dept_name}» حذف شد.")
                            st.rerun()

    st.divider()
    section_header("➕", "افزودن مدیر بخش جدید")

    with st.container(border=True):
        with st.form("add_manager"):
            new_dept = st.text_input(
                "نام بخش جدید",
                placeholder="مثلاً معاونت دانشجویی یا دفتر ارتباطات"
            )
            new_pass = st.text_input(
                "رمز عبور اولیه",
                type="password",
                help="این رمز را به مدیر بخش اطلاع دهید تا با آن وارد شود."
            )
            new_pass2 = st.text_input("تکرار رمز عبور", type="password")

            if st.form_submit_button("➕ افزودن مدیر بخش", use_container_width=True):
                if not new_dept.strip():
                    st.error("نام بخش الزامی است.")
                elif len(new_pass) < 4:
                    st.error("رمز عبور باید حداقل ۴ کاراکتر باشد.")
                elif new_pass != new_pass2:
                    st.error("رمزهای عبور یکسان نیستند.")
                else:
                    try:
                        conn = get_db_connection()
                        c = conn.cursor()
                        c.execute(
                            "INSERT INTO managers VALUES (?, ?)",
                            (new_dept.strip(), hash_password(new_pass))
                        )
                        conn.commit()
                        conn.close()
                        st.success(f"✅ مدیر بخش «{new_dept}» با موفقیت اضافه شد.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("❌ این بخش قبلاً ثبت شده است.")


def page_super_settings():
    hero_header("تنظیمات سیستم", "خروجی داده‌ها")

    section_header("📊", "آمار کلی سامانه")
    with st.container(border=True):
        conn = get_db_connection()
        n_managers = pd.read_sql_query("SELECT COUNT(*) AS n FROM managers", conn).iloc[0]["n"]
        n_employees = pd.read_sql_query("SELECT COUNT(*) AS n FROM employees", conn).iloc[0]["n"]
        n_feedback = pd.read_sql_query("SELECT COUNT(*) AS n FROM feedback", conn).iloc[0]["n"]
        conn.close()
        c1, c2, c3 = st.columns(3)
        c1.metric("🏢 بخش‌ها", int(n_managers))
        c2.metric("👥 کارمندان", int(n_employees))
        c3.metric("📨 بازخوردها", int(n_feedback))

    st.divider()

    section_header("📥", "خروجی کامل داده‌ها")
    with st.container(border=True):
        st.markdown("تمام بازخوردهای تمام بخش‌ها به صورت یکجا دانلود کنید.")
        conn = get_db_connection()
        df = pd.read_sql_query(
            "SELECT f.*, e.name AS employee_name FROM feedback f "
            "JOIN employees e ON f.employee_id = e.employee_id "
            "ORDER BY f.timestamp DESC", conn
        )
        conn.close()
        if df.empty:
            st.info("هنوز بازخوردی ثبت نشده است.")
        else:
            csv = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                "💾 دانلود همه بازخوردها (CSV)",
                data=csv,
                file_name=f"all_feedback_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True,
            )


def show_super_admin_panel():
    if not st.session_state.get("is_super_admin"):
        show_login()
        return

    current = st.session_state.get("current_page", "super_managers")

    with st.sidebar:
        st.markdown(
            '<div style="text-align:center;padding:20px 0 16px 0;direction:rtl;">'
            '<h3 style="color:white;margin:0;font-size:0.95rem;font-weight:700;line-height:1.5;white-space:nowrap;">بازخورد از عملکرد کارمندان</h3>'
            '<p style="color:#fde68a;font-size:0.85rem;margin:10px 0 0 0;font-weight:600;">ادمین اصلی</p>'
            '</div>',
            unsafe_allow_html=True,
        )
        render_sidebar_menu(SUPER_MENU)
        st.markdown(
            '<div style="height:1px;background:rgba(255,255,255,0.15);margin:14px 0;"></div>',
            unsafe_allow_html=True,
        )
        if st.button("🚪 خروج از حساب", use_container_width=True):
            for k in ["is_super_admin", "current_page"]:
                st.session_state.pop(k, None)
            st.rerun()

    if current == "super_feedback":
        page_super_feedback()
    elif current == "super_employees":
        page_super_employees()
    elif current == "super_ai":
        page_ai_assistant(dept=None)
    elif current == "super_managers":
        page_super_managers()
    elif current == "super_settings":
        page_super_settings()

    app_footer()


# ================== main ==================
def main():
    st.set_page_config(
        page_title="سیستم بازخورد کارمندان دانشگاه",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_css()
    init_db()
    seed_data()
    seed_managers()

    emp_id_param = st.query_params.get("employee_id")
    if emp_id_param:
        show_employee_profile(emp_id_param)
        return

    if st.session_state.get("is_super_admin"):
        show_super_admin_panel()
        return

    if st.session_state.get("logged_in_dept"):
        show_dept_panel()
        return

    show_login()


if __name__ == "__main__":
    main()