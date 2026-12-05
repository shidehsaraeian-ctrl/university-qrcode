import streamlit as st
import sqlite3
import pandas as pd
import qrcode
import hashlib
from io import BytesIO
from datetime import datetime
from urllib.parse import urlparse, parse_qs
import cv2
import numpy as np
import zipfile

try:
    from streamlit_qrcode_scanner import qrcode_scanner
    SCANNER_LIVE = True
except ImportError:
    SCANNER_LIVE = False

# ---------- تنظیمات ----------
DB_PATH = "university_feedback.db"
DEFAULT_PASSWORD = "admin123"
DEFAULT_SUPER_ADMIN_PASSWORD = "super@2024"

DEPARTMENT_ORDER = [
    "معاونت توسعه و منابع",
    "ریاست",
    "حراست",
    "معاونت پژوهشی",
    "معاونت آموزشی",
    "معاونت هماهنگی",
]

# ---------- لوگو سفید (برای بنرهای رنگی) ----------
RAW_LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="90" height="90">
  <defs>
    <linearGradient id="capGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#ccfbf1"/>
    </linearGradient>
  </defs>
  <polygon points="60,22 20,45 60,68 100,45" fill="url(#capGrad)"/>
  <path d="M 32 57 Q 32 78 60 78 Q 88 78 88 57 L 88 63 Q 88 88 60 88 Q 32 88 32 63 Z" fill="url(#capGrad)" opacity="0.9"/>
  <line x1="100" y1="45" x2="100" y2="62" stroke="white" stroke-width="2.5"/>
  <circle cx="100" cy="64" r="3.5" fill="white"/>
  <path d="M 42 85 Q 36 85 36 91 L 36 100 Q 36 106 42 106 L 48 106 L 46 114 L 58 106 L 78 106 Q 84 106 84 100 L 84 91 Q 84 85 78 85 Z" fill="white"/>
  <rect x="44" y="91" width="28" height="2.5" rx="1.25" fill="#0d9488"/>
  <rect x="44" y="97" width="18" height="2.5" rx="1.25" fill="#0d9488"/>
</svg>
"""
LOGO_SVG = " ".join(line.strip() for line in RAW_LOGO_SVG.splitlines())

# ---------- لوگو تیره (برای صفحه ورود در پس‌زمینه روشن) ----------
RAW_LOGO_DARK_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="90" height="90">
  <defs>
    <linearGradient id="capGradDark" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f766e"/>
      <stop offset="100%" stop-color="#042f2e"/>
    </linearGradient>
  </defs>
  <polygon points="60,22 20,45 60,68 100,45" fill="url(#capGradDark)"/>
  <path d="M 32 57 Q 32 78 60 78 Q 88 78 88 57 L 88 63 Q 88 88 60 88 Q 32 88 32 63 Z" fill="url(#capGradDark)" opacity="0.95"/>
  <line x1="100" y1="45" x2="100" y2="62" stroke="#042f2e" stroke-width="2.5"/>
  <circle cx="100" cy="64" r="3.5" fill="#042f2e"/>
  <path d="M 42 85 Q 36 85 36 91 L 36 100 Q 36 106 42 106 L 48 106 L 46 114 L 58 106 L 78 106 Q 84 106 84 100 L 84 91 Q 84 85 78 85 Z" fill="#0f766e"/>
  <rect x="44" y="91" width="28" height="2.5" rx="1.25" fill="white"/>
  <rect x="44" y="97" width="18" height="2.5" rx="1.25" fill="white"/>
</svg>
"""
LOGO_DARK_SVG = " ".join(line.strip() for line in RAW_LOGO_DARK_SVG.splitlines())


# ================== CSS ==================
def inject_css():
    css = """
    <style>
    @font-face {
        font-family: 'Vazirmatn';
        src: url('https://cdn.jsdelivr.net/npm/vazirmatn@33.0.3/fonts/webfonts/Vazirmatn-Regular.woff2') format('woff2');
        font-weight: 400; font-display: swap;
    }
    @font-face {
        font-family: 'Vazirmatn';
        src: url('https://cdn.jsdelivr.net/npm/vazirmatn@33.0.3/fonts/webfonts/Vazirmatn-Medium.woff2') format('woff2');
        font-weight: 500; font-display: swap;
    }
    @font-face {
        font-family: 'Vazirmatn';
        src: url('https://cdn.jsdelivr.net/npm/vazirmatn@33.0.3/fonts/webfonts/Vazirmatn-Bold.woff2') format('woff2');
        font-weight: 700; font-display: swap;
    }
    @font-face {
        font-family: 'Vazirmatn';
        src: url('https://cdn.jsdelivr.net/npm/vazirmatn@33.0.3/fonts/webfonts/Vazirmatn-Black.woff2') format('woff2');
        font-weight: 900; font-display: swap;
    }

    html, body, .stApp, .stApp *, button, input, textarea, select, label,
    h1, h2, h3, h4, h5, h6, p, span, div {
        font-family: 'Vazirmatn', 'IRANSans', 'Segoe UI', Tahoma, sans-serif !important;
        letter-spacing: 0 !important;
    }

    /* ---------- رفع مشکل آیکون‌ها (مخفی کردن فلش‌ها ولی نگه داشتن چشم رمز) ---------- */
    [data-testid="stIconMaterial"] {
        /* این بخش حذف شد تا آیکون چشم رمز عبور از بین نرود */
    }
    /* مخفی کردن آیکون‌های اضافی (مثل فلش سلکت باکس و اکپندر) */
    .stSelectbox [data-baseweb="select"] [data-testid="stIconMaterial"],
    [data-testid="stExpanderToggleIcon"],
    details [data-testid="stIconMaterial"] {
        display: none !important;
        visibility: hidden !important;
    }

    /* استایل دهی به آیکون چشم رمز عبور */
    [data-testid="stTextInput"] button [data-testid="stIconMaterial"] {
        display: flex !important;
        visibility: visible !important;
        color: #64748b !important;
        font-size: 1.2rem !important;
        width: auto !important;
        height: auto !important;
    }

    [data-testid="InputInstructions"],
    [data-testid="stTooltipContent"],
    [data-testid="stTooltipHoverTarget"],
    [role="tooltip"],
    [title*="keyboard"], [title*="double_click"], [title*="Double-click"],
    small[class*="hint"], small[class*="Hint"] {
        display: none !important; visibility: hidden !important;
        opacity: 0 !important; height: 0 !important; width: 0 !important;
        overflow: hidden !important;
    }

    .stApp { direction: rtl; background: linear-gradient(135deg, #f8fafc 0%, #f0fdfa 100%) !important; overflow-x: hidden !important; }
    :root { --primary-color: #0d9488 !important; }
    #MainMenu, footer, [data-testid="stToolbar"] { visibility: hidden; }

    .stMarkdown, .stText, p, h1, h2, h3, h4, h5, h6, label, li {
        direction: rtl !important; text-align: right !important;
    }
    h1, h2, h3, h4, h5, h6 { color: #042f2e !important; font-weight: 800 !important; }

    /* ---------- رفع کامل مشکل سایدبار و خطوط آن ---------- */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #042f2e 0%, #0f766e 100%) !important;
        border-left: none !important;
        box-shadow: -4px 0 15px rgba(0,0,0,0.1) !important;
    }
    [data-testid="stSidebar"] * { color: #f0fdfa !important; }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color: white !important; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {
        background: transparent !important; border: none !important; box-shadow: none !important;
    }

    /* استایل دکمه بستن/باز کردن سایدبار (شکیل و مدرن) */
    [data-testid="stSidebarCollapseButton"] {
        background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%) !important;
        border-radius: 50% !important;
        border: 2px solid #ffffff !important;
        width: 42px !important;
        height: 42px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        box-shadow: 0 4px 14px rgba(13,148,136,0.5) !important;
        transition: all 0.3s ease !important;
        padding: 0 !important;
        min-height: 0 !important;
        position: fixed !important;
        top: 15px !important;
        right: 15px !important;
        z-index: 99999 !important;
    }
    [data-testid="stSidebarCollapseButton"]:hover {
        transform: scale(1.1) rotate(90deg) !important;
        box-shadow: 0 6px 20px rgba(13,148,136,0.7) !important;
    }
    [data-testid="stSidebarCollapseButton"] svg { display: none !important; }
    [data-testid="stSidebarCollapseButton"]::after {
        content: "☰" !important; color: #ffffff !important;
        font-family: 'Vazirmatn', sans-serif !important;
        font-size: 20px !important; font-weight: 900 !important; line-height: 1 !important;
    }

    /* ---------- منوی سایدبار ---------- */
    [data-testid="stSidebar"] .stButton > button {
        width: 100% !important; justify-content: flex-start !important;
        text-align: right !important; padding: 10px 14px !important;
        border-radius: 10px !important; font-weight: 600 !important;
        font-size: 0.88rem !important;
        background: rgba(255,255,255,0.04) !important;
        color: #f0fdfa !important;
        border: 1px solid transparent !important;
        transition: all 0.2s ease !important;
        box-shadow: none !important; margin-bottom: 4px !important;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background: rgba(255,255,255,0.12) !important;
        border-color: rgba(255,255,255,0.1) !important;
        transform: translateX(-4px) !important;
    }
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #14b8a6 0%, #0891b2 100%) !important;
        border-color: transparent !important;
        color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(13,148,136,0.3) !important;
        font-weight: 700 !important;
    }
    [data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {
        transform: translateX(0) !important;
    }

    /* ---------- دکمه‌های عمومی ---------- */
    .stButton button, .stFormSubmitButton button, .stDownloadButton button, .stLinkButton a {
        background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%) !important;
        color: white !important; border: none !important;
        border-radius: 12px !important; padding: 10px 20px !important;
        font-weight: 700 !important; transition: all 0.25s ease !important;
        box-shadow: 0 4px 14px rgba(13,148,136,0.3) !important;
    }
    .stButton button:hover, .stFormSubmitButton button:hover,
    .stDownloadButton button:hover, .stLinkButton a:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 22px rgba(13,148,136,0.45) !important;
    }

    [data-testid="stMetric"] {
        background: white !important; border-radius: 16px !important;
        padding: 18px 20px !important;
        box-shadow: 0 4px 14px rgba(0,0,0,0.06) !important;
        border-right: 4px solid #0d9488 !important;
    }
    [data-testid="stMetricLabel"] { color: #475569 !important; font-weight: 600 !important; }
    [data-testid="stMetricValue"] { color: #0f766e !important; font-weight: 800 !important; font-size: 1.7rem !important; }

    .stTextInput input, .stTextArea textarea, .stNumberInput input {
        direction: rtl !important; text-align: right !important;
        border-radius: 10px !important;
        font-family: 'Vazirmatn', sans-serif !important;
        font-size: 0.95rem !important;
    }
    .stSlider label, .stTextInput label, .stTextArea label,
    .stSelectbox label, .stNumberInput label, .stRadio label {
        font-weight: 700 !important; color: #042f2e !important; font-size: 1rem !important;
    }

    /* ---------- رفع مشکل لیست بازشونده ---------- */
    div[data-baseweb="popover"] { z-index: 9999999 !important; }
    ul[data-testid="stSelectboxVirtualDropdown"] {
        background-color: #ffffff !important;
        border: 1px solid #ccfbf1 !important;
        border-radius: 8px !important;
        box-shadow: 0 4px 14px rgba(0,0,0,0.1) !important;
        padding: 4px !important;
        max-height: 250px !important;
        overflow-y: auto !important;
    }
    ul[data-testid="stSelectboxVirtualDropdown"] li {
        color: #042f2e !important;
        background-color: #ffffff !important;
        padding: 10px 12px !important;
        border-radius: 6px !important;
        cursor: pointer !important;
        font-weight: 500 !important;
    }
    ul[data-testid="stSelectboxVirtualDropdown"] li:hover {
        background-color: #f0fdfa !important;
        color: #0d9488 !important;
    }

    /* ---------- ایموجی امتیاز دهی ---------- */
    .stRadio > div {
        flex-direction: row !important;
        gap: 10px !important;
        flex-wrap: wrap !important;
    }
    .stRadio [role="radiogroup"] label {
        background-color: white !important;
        padding: 8px 12px !important;
        border-radius: 10px !important;
        border: 1px solid #ccfbf1 !important;
        cursor: pointer !important;
        transition: all 0.2s !important;
    }
    .stRadio [role="radiogroup"] label:hover {
        background-color: #f0fdfa !important;
        border-color: #0d9488 !important;
    }

    .stTabs [data-baseweb="tab"] { font-weight: 700 !important; border-radius: 10px 10px 0 0; }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #0d9488, #0891b2) !important;
        color: white !important;
    }

    details {
        direction: rtl !important; border-radius: 14px !important;
        background: white !important; margin-bottom: 12px !important;
        border: 1px solid #ccfbf1 !important;
    }
    details summary {
        text-align: right !important; font-weight: 700 !important;
        color: #042f2e !important; padding: 12px 16px !important;
        cursor: pointer !important; list-style: none !important;
        display: flex !important; align-items: center !important;
    }
    details summary::-webkit-details-marker { display: none !important; }
    details summary::before {
        content: "▸"; color: #0d9488 !important;
        font-size: 14px !important; font-weight: 900 !important;
        margin-left: 8px !important; display: inline-block !important;
    }
    details[open] summary::before { content: "▾"; }

    .stDataFrame { direction: rtl !important; }
    .stDataFrame [role="columnheader"] {
        text-align: right !important; background: #f0fdfa !important;
        font-weight: 700 !important; color: #0f766e !important;
    }
    .stDataFrame [role="gridcell"] { text-align: right !important; }
    .stAlert { border-radius: 12px !important; direction: rtl !important; }

    .hero-banner {
        background: linear-gradient(135deg, #0d9488 0%, #0891b2 100%);
        border-radius: 24px; padding: 28px 34px; margin-bottom: 24px;
        box-shadow: 0 12px 40px rgba(13,148,136,0.35);
        display: flex; align-items: center; gap: 22px; direction: rtl;
    }
    .hero-banner h1 { color: white !important; margin: 0 0 6px 0 !important; font-size: 1.7rem !important; }
    .hero-banner p { color: white !important; margin: 0 !important; opacity: 0.92; font-size: 0.98rem !important; }

    .feedback-card {
        background: white; border-radius: 18px; padding: 24px 28px;
        box-shadow: 0 6px 20px rgba(0,0,0,0.07); border-top: 5px solid #0d9488;
        margin-bottom: 22px; direction: rtl; text-align: right;
    }
    .feedback-card .name { font-size: 1.5rem; font-weight: 800; color: #042f2e; }
    .feedback-card .meta { color: #475569; font-size: 0.95rem; margin-top: 6px; font-weight: 600; }
    .feedback-card .position-badge {
        display: inline-block;
        background: linear-gradient(135deg, #14b8a6, #0891b2);
        color: white; padding: 5px 16px; border-radius: 999px;
        font-size: 0.85rem; font-weight: 700; margin-top: 8px;
    }

    .section-header {
        display: flex; align-items: center; gap: 12px;
        margin: 24px 0 14px 0; padding-bottom: 10px;
        border-bottom: 2px solid #ccfbf1;
    }
    .section-header .icon {
        width: 38px; height: 38px; border-radius: 11px;
        background: linear-gradient(135deg, #0d9488, #0891b2);
        display: flex; align-items: center; justify-content: center;
        color: white; font-size: 1.15rem;
    }
    .section-header h3 { margin: 0 !important; color: #042f2e !important; font-weight: 800 !important; }

    .app-footer {
        margin-top: 40px; padding: 20px; text-align: center;
        color: #94a3b8; font-size: 0.88rem; font-weight: 500;
        border-top: 1px solid #ccfbf1; direction: rtl;
    }

    .url-box {
        background: #f8fafc; padding: 10px 14px; border-radius: 10px;
        font-family: 'Courier New', monospace; direction: ltr; text-align: left;
        font-size: 0.8rem; color: #0f766e;
        border: 1px solid #ccfbf1; word-break: break-all;
        margin: 6px 0;
    }

    .login-title {
        font-size: 1.35rem; font-weight: 800; color: #042f2e;
        text-align: center; margin-bottom: 4px;
    }
    .login-subtitle {
        color: #64748b; font-size: 0.88rem; text-align: center;
        margin-bottom: 20px;
    }

    /* =========================================
       تنظیمات مخصوص موبایل (Responsive)
       ========================================= */
    @media (max-width: 768px) {
        .hero-banner {
            flex-direction: column;
            text-align: center;
            padding: 20px 15px;
            gap: 12px;
        }
        .hero-banner div[style*="flex-shrink"] svg {
            width: 60px; height: 60px;
        }
        .hero-banner h1 { font-size: 1.3rem !important; line-height: 1.4 !important; }
        .hero-banner p { font-size: 0.85rem !important; }
        
        [data-testid="stMetric"] { padding: 12px !important; }
        [data-testid="stMetricValue"] { font-size: 1.3rem !important; }
        [data-testid="stMetricLabel"] { font-size: 0.8rem !important; }
        
        .section-header h3 { font-size: 1.1rem !important; }
        .section-header .icon { width: 32px; height: 32px; font-size: 1rem; }
        
        .url-box { font-size: 0.7rem !important; padding: 8px 10px !important; }
        
        .block-container { padding: 1rem 0.5rem !important; }
        
        .feedback-card { padding: 16px 18px !important; }
        .feedback-card .name { font-size: 1.2rem !important; }
        
        .stRadio > div { gap: 5px !important; }
        .stRadio [role="radiogroup"] label { padding: 6px 10px !important; font-size: 0.85rem !important; }
        
        .stTabs [data-baseweb="tab"] { font-size: 0.85rem !important; padding: 8px 12px !important; }
        
        [data-testid="stSidebarCollapseButton"] {
            top: 10px !important; right: 10px !important;
            width: 36px !important; height: 36px !important;
        }
    }
    </style>
    """
    if hasattr(st, "html"):
        st.html(css)
    else:
        st.markdown(css, unsafe_allow_html=True)


# ================== کمکی‌ها ==================
def hero_header(title, subtitle=""):
    subtitle_html = f"<p>{subtitle}</p>" if subtitle else ""
    html = (
        f'<div class="hero-banner">'
        f'<div style="flex-shrink: 0;">{LOGO_SVG}</div>'
        f'<div style="flex: 1;"><h1>{title}</h1>{subtitle_html}</div>'
        f'</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def section_header(icon, title):
    html = f'<div class="section-header"><div class="icon">{icon}</div><h3>{title}</h3></div>'
    st.markdown(html, unsafe_allow_html=True)


def app_footer():
    st.markdown(
        '<div class="app-footer">طراحی شده توسط دانشگاه آزاد اسلامی واحد گرگان در جهت بهبود خدمات‌دهی</div>',
        unsafe_allow_html=True,
    )


def url_box(url: str):
    st.markdown(f'<div class="url-box">{url}</div>', unsafe_allow_html=True)


def emoji_rating(label, key):
    choices = ["😡 خیلی ضعیف", "🙁 ضعیف", "😐 متوسط", "🙂 خوب", "😍 عالی"]
    selected = st.radio(label, choices, index=2, horizontal=True, key=key)
    return choices.index(selected) + 1


# ================== امنیت ==================
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(department: str, password: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT password_hash FROM managers WHERE department = ?", (department,))
    row = c.fetchone()
    conn.close()
    return bool(row) and row[0] == hash_password(password)


def update_password(department: str, new_password: str):
    conn = sqlite3.connect(DB_PATH)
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
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT department FROM managers")
    db_depts = [row[0] for row in c.fetchall()]
    conn.close()
    
    all_depts = list(set(DEPARTMENT_ORDER + db_depts))
    ordered = [d for d in DEPARTMENT_ORDER if d in all_depts]
    rest = sorted([d for d in all_depts if d not in DEPARTMENT_ORDER])
    return ordered + rest


def count_employees(dept: str) -> int:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM employees WHERE department = ?", (dept,))
    n = c.fetchone()[0]
    conn.close()
    return n


# ================== تشخیص خودکار Base URL ==================
def get_base_url() -> str:
    try:
        headers = st.context.headers
        host = headers.get("Host", "")
        if host:
            if host.startswith("localhost") or host.startswith("127.0.0.1"):
                proto = "http"
            else:
                proto = headers.get("X-Forwarded-Proto") or "https"
            return f"{proto}://{host}".rstrip("/")
    except Exception:
        pass
    try:
        if "base_url" in st.secrets:
            return str(st.secrets["base_url"]).rstrip("/")
    except Exception:
        pass
    return "http://localhost:8501"


# ================== دیتابیس ==================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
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
    conn.commit()
    conn.close()


def seed_data():
    conn = sqlite3.connect(DB_PATH)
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
    conn = sqlite3.connect(DB_PATH)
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
    return f"{get_base_url()}/?employee_id={emp_id}"


def extract_employee_id(qr_text: str):
    if not qr_text:
        return None
    qr_text = qr_text.strip()
    parsed = urlparse(qr_text)
    params = parse_qs(parsed.query)
    if "employee_id" in params:
        return params["employee_id"][0].strip().strip("/")
    if qr_text.upper().startswith("EMP"):
        return qr_text.upper().strip().strip("/")
    return None


# ================== صفحهٔ بازخورد عمومی ==================
def show_employee_profile(emp_id: str):
    conn = sqlite3.connect(DB_PATH)
    emp = pd.read_sql_query("SELECT * FROM employees WHERE employee_id = ?", conn, params=(emp_id,))
    conn.close()

    if emp.empty:
        st.error(f"❌ کارمندی با این شناسه ({emp_id}) یافت نشد.")
        return

    emp = emp.iloc[0]

    st.markdown(
        f'<div class="feedback-card">'
        f'<div class="name">👤 {emp["name"]}</div>'
        f'<div class="position-badge">{emp["position"]}</div>'
        f'<div class="meta" style="margin-top:14px;">'
        f'<b>بخش:</b> {emp["department"]} &nbsp;|&nbsp; <b>کد کارمند:</b> {emp["employee_id"]}'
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
            conn = sqlite3.connect(DB_PATH)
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
        f'<div style="text-align:center;padding:20px 0 0 0;">{LOGO_DARK_SVG}</div>',
        unsafe_allow_html=True,
    )
    
    st.markdown(
        '<h1 style="text-align:center;color:#042f2e;font-weight:900;margin:8px 0 24px 0;font-size:1.6rem;">'
        'سیستم بازخورد کارمندان دانشگاه آزاد اسلامی واحد گرگان</h1>',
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
    ("⚙️", "تنظیمات",            "settings"),
]

SUPER_MENU = [
    ("📊", "همه بازخوردها",     "super_feedback"),
    ("👥", "لیست کل کارمندان",  "super_employees"),
    ("🔑", "مدیریت دسترسی ادمین‌های اصلی", "super_managers"),
    ("⚙️", "تنظیمات",           "super_settings"),
]


def render_sidebar_menu(menu_items):
    current = st.session_state.get("current_page", menu_items[0][2])
    st.markdown(
        '<p style="color:#a7f3d0;font-size:0.75rem;font-weight:700;'
        'margin:6px 6px 10px 6px;letter-spacing:1px;">منوی اصلی</p>',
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
    hero_header(f"بازخوردهای بخش — {dept}", "نظرات ثبت‌شده توسط ارباب‌رجوع")

    conn = sqlite3.connect(DB_PATH)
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
    col2.metric("⭐ میانگین رضایت کلی", f"{df['q6_overall'].mean():.2f} / 5")
    col3.metric("👥 کارمندان دریافت‌کننده", df["employee_id"].nunique())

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
    display_df = df[["timestamp", "employee_name", "q6_overall",
                     "positive_comment", "improvement_comment", "submitter_name"]].copy()
    display_df.columns = ["تاریخ", "کارمند", "رضایت کلی", "نقاط قوت", "زمینه بهبود", "ثبت‌کننده"]
    display_df["تاریخ"] = pd.to_datetime(display_df["تاریخ"]).dt.strftime("%Y-%m-%d %H:%M")
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.divider()
    section_header("📊", "توزیع رضایت کلی")
    st.bar_chart(df["q6_overall"].value_counts().sort_index())


def page_employees(dept: str):
    hero_header(f"لیست کارمندان — {dept}", "مدیریت کارمندان و دریافت کدهای QR")

    conn = sqlite3.connect(DB_PATH)
    emps = pd.read_sql_query("SELECT * FROM employees WHERE department = ?", conn, params=(dept,))
    conn.close()

    if emps.empty:
        st.info("هنوز کارمندی در این بخش ثبت نشده است. از منوی «افزودن کارمند جدید» اضافه کنید.")
        return

    section_header("📦", "دانلود یکجای QR تمام کارمندان")
    if st.button("🛠️ آماده‌سازی فایل ZIP"):
        with st.spinner("در حال ساخت فایل ZIP..."):
            zip_buf = BytesIO()
            with zipfile.ZipFile(zip_buf, "w") as zf:
                for _, row in emps.iterrows():
                    qr_buf = make_qr(employee_url(row["employee_id"]))
                    safe_name = row["name"].replace(" ", "_").replace("/", "_")
                    zf.writestr(f"{row['employee_id']}_{safe_name}.png", qr_buf.getvalue())
            zip_buf.seek(0)
            st.session_state["zip_bytes"] = zip_buf.getvalue()

    if "zip_bytes" in st.session_state:
        st.download_button(
            "💾 دریافت فایل ZIP",
            data=st.session_state["zip_bytes"],
            file_name=f"qrcodes_{dept.replace(' ', '_')}.zip",
            mime="application/zip",
        )

    st.divider()
    section_header("👥", f"کارمندان بخش ({len(emps)} نفر)")

    for _, row in emps.iterrows():
        url = employee_url(row["employee_id"])
        with st.container(border=True):
            col_qr, col_info = st.columns([1, 3])
            with col_qr:
                st.image(make_qr(url), width=180)
            with col_info:
                st.markdown(f"#### 👤 {row['name']}")
                st.markdown(
                    f"**سمت:** {row['position']}  &nbsp;|&nbsp;  **کد:** `{row['employee_id']}`"
                )
                if row["email"]:
                    st.caption(f"📧 {row['email']}")
                st.markdown("**🔗 لینک اختصاصی صفحه بازخورد:**")
                url_box(url)
                c1, c2 = st.columns(2)
                with c1:
                    st.download_button(
                        "💾 دانلود QR",
                        data=make_qr(url),
                        file_name=f"{row['employee_id']}_qr.png",
                        mime="image/png",
                        key=f"dl_{row['employee_id']}",
                        use_container_width=True,
                    )
                with c2:
                    try:
                        st.link_button("🌐 مشاهده صفحه", url, use_container_width=True)
                    except Exception:
                        pass
            with st.expander("🗑️ حذف این کارمند"):
                st.warning("⚠️ با حذف کارمند، تمام بازخوردهای او نیز حذف می‌شود.")
                if st.button("تایید حذف", key=f"del_{row['employee_id']}"):
                    conn = sqlite3.connect(DB_PATH)
                    c = conn.cursor()
                    c.execute("DELETE FROM feedback WHERE employee_id = ?", (row["employee_id"],))
                    c.execute("DELETE FROM employees WHERE employee_id = ?", (row["employee_id"],))
                    conn.commit()
                    conn.close()
                    st.success("✅ کارمند حذف شد.")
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
                        conn = sqlite3.connect(DB_PATH)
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
    hero_header("تنظیمات", "مدیریت رمز عبور، خروجی داده‌ها و پاک‌سازی")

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

    section_header("📥", "خروجی گرفتن از بازخوردها")
    with st.container(border=True):
        conn = sqlite3.connect(DB_PATH)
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

    section_header("⚠️", "پاک کردن بازخوردها")
    with st.container(border=True):
        st.warning("⚠️ این عمل غیرقابل بازگشت است. تمام بازخوردهای بخش شما حذف خواهد شد.")
        confirm = st.checkbox("متوجهٔ پیامدها هستم", key="confirm_clear")
        if confirm:
            if st.button("🗑️ پاک کردن تمام بازخوردها", type="primary"):
                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("DELETE FROM feedback WHERE department = ?", (dept,))
                conn.commit()
                conn.close()
                st.success("✅ تمام بازخوردهای بخش پاک شد.")
                st.rerun()


def show_dept_panel():
    dept = st.session_state.get("logged_in_dept")
    if not dept:
        show_login()
        return

    current = st.session_state.get("current_page", "feedback")

    with st.sidebar:
        st.markdown(
            '<div style="text-align:center;padding:20px 0 16px 0;">'
            '<h3 style="color:white;margin:0;font-size:0.95rem;font-weight:700;line-height:1.5;">بازخورد از عملکرد کارمندان</h3>'
            f'<p style="color:#a7f3d0;font-size:0.85rem;margin:10px 0 0 0;font-weight:600;">ادمین بخش {dept}</p>'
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
    elif current == "settings":
        page_settings(dept)

    app_footer()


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

    conn = sqlite3.connect(DB_PATH)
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
    display_df = df[["timestamp", "department", "employee_name", "q6_overall",
                     "positive_comment", "improvement_comment", "submitter_name"]].copy()
    display_df.columns = ["تاریخ", "بخش", "کارمند", "رضایت کلی", "نقاط قوت", "زمینه بهبود", "ثبت‌کننده"]
    display_df["تاریخ"] = pd.to_datetime(display_df["تاریخ"]).dt.strftime("%Y-%m-%d %H:%M")
    st.dataframe(display_df, use_container_width=True, hide_index=True)


def page_super_employees():
    hero_header("لیست کل کارمندان", "مشاهدهٔ کارمندان تمام بخش‌ها")

    conn = sqlite3.connect(DB_PATH)
    emps = pd.read_sql_query("SELECT * FROM employees ORDER BY department, name", conn)
    conn.close()

    if emps.empty:
        st.info("هنوز کارمندی ثبت نشده است.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("👥 کل کارمندان", len(emps))
    c2.metric("🏢 تعداد بخش‌ها", emps["department"].nunique())
    conn = sqlite3.connect(DB_PATH)
    fb_count = pd.read_sql_query("SELECT COUNT(DISTINCT employee_id) AS n FROM feedback", conn).iloc[0]["n"]
    conn.close()
    c3.metric("📨 کارمندان دارای بازخورد", int(fb_count))

    st.divider()
    section_header("🗂️", "لیست کارمندان")

    departments = ["— همه بخش‌ها —"] + list_departments()
    dept_filter = st.selectbox("فیلتر بخش", departments)
    filtered = emps if dept_filter == "— همه بخش‌ها —" else emps[emps["department"] == dept_filter]

    display_df = filtered[["department", "employee_id", "name", "position", "email"]].copy()
    display_df.columns = ["بخش", "کد کارمند", "نام", "سمت", "ایمیل"]
    st.dataframe(display_df, use_container_width=True, hide_index=True)


def page_super_managers():
    hero_header("مدیریت دسترسی ادمین‌های اصلی", "افزودن، ویرایش و حذف مدیران بخش‌های مختلف")

    conn = sqlite3.connect(DB_PATH)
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
                    conn = sqlite3.connect(DB_PATH)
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
                            conn = sqlite3.connect(DB_PATH)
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
                        conn = sqlite3.connect(DB_PATH)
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
    hero_header("تنظیمات سیستم", "خروجی داده‌ها و بازسازی بخش‌های پیش‌فرض")

    section_header("📊", "آمار کلی سامانه")
    with st.container(border=True):
        conn = sqlite3.connect(DB_PATH)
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
        conn = sqlite3.connect(DB_PATH)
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

    st.divider()

    section_header("🔧", "بازسازی لیست بخش‌ها")
    with st.container(border=True):
        st.markdown(
            "اگر به هر دلیلی لیست بخش‌های پیش‌فرض ناقص شد، با کلیک روی دکمهٔ زیر "
            "لیست بخش‌های پیش‌فرض بازسازی می‌شود (مدیران سفارشی حذف نمی‌شوند)."
        )
        if st.button("🔧 بازسازی لیست بخش‌های پیش‌فرض", use_container_width=True):
            seed_managers()
            st.success("✅ لیست بخش‌های پیش‌فرض بازسازی شد.")
            st.rerun()


def show_super_admin_panel():
    if not st.session_state.get("is_super_admin"):
        show_login()
        return

    current = st.session_state.get("current_page", "super_managers")

    with st.sidebar:
        st.markdown(
            '<div style="text-align:center;padding:20px 0 16px 0;">'
            '<h3 style="color:white;margin:0;font-size:0.95rem;font-weight:700;line-height:1.5;">بازخورد از عملکرد کارمندان</h3>'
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