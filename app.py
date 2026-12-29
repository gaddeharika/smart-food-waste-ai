import streamlit as st
import pandas as pd
import sqlite3
import hashlib
import socket
import urllib.parse
import io
from datetime import date, datetime, time, timedelta
from sklearn.linear_model import LinearRegression

try:
    import qrcode
    HAS_QRCODE = True
except ImportError:
    HAS_QRCODE = False

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="CanteenIQ | Smart Campus Dining",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------- CUSTOM CSS ----------------
st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(90deg, #1b4332 0%, #2d6a4f 60%, #40916c 100%);
        padding: 1.4rem 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.2rem;
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.9rem;
        font-weight: 700;
    }
    .main-header p {
        margin: 0.3rem 0 0 0;
        font-size: 0.98rem;
        opacity: 0.92;
    }
    div[data-testid="stMetric"] {
        background-color: #f8f9fa;
        border: 1px solid #e9ecef;
        padding: 1rem;
        border-radius: 10px;
        border-left: 5px solid #2d6a4f;
    }
    .explorer-card {
        background-color: #f8faf9;
        border: 1px solid #d8e5dd;
        border-radius: 12px;
        padding: 1.2rem 1.4rem;
        margin-bottom: 0.9rem;
    }
    .alert-box {
        background-color: #fff3cd;
        border-left: 5px solid #ffc107;
        padding: 0.8rem 1rem;
        border-radius: 6px;
        color: #664d03;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------- CONFIG ----------------
APP_NAME = "CanteenIQ"
APP_TAGLINE = "Smart Campus Dining, Spot Registration & Food Waste Control"
DB_FILE = "food_waste.db"
ADMIN_SECRET_CODE = "ADMIN2026"
PUBLIC_APP_URL = "https://smart-food-waste-ai-9nv7xxfrheo9jq9w4ukahr.streamlit.app"

DEPARTMENTS = [
    "CSE",
    "CSE (AI & ML)",
    "CSM / Data Science",
    "ECE",
    "EEE",
    "Mechanical",
    "Civil",
    "IT",
    "Other",
]

# ---------------- 100 MENU ITEMS CATALOG ----------------
RAW_MENU_ITEMS = [
    # Breakfast / Tiffins (20)
    ("Idli (3 pcs) with Sambar & Chutney", "Breakfast", 0.16),
    ("Masala Dosa", "Breakfast", 0.20),
    ("Plain Dosa", "Breakfast", 0.16),
    ("Ghee Karam Dosa", "Breakfast", 0.21),
    ("Rava Dosa", "Breakfast", 0.19),
    ("Set Dosa (3 pcs)", "Breakfast", 0.20),
    ("Onion Uttapam", "Breakfast", 0.21),
    ("Medu Vada (2 pcs)", "Breakfast", 0.15),
    ("Sambar Vada", "Breakfast", 0.18),
    ("Pongal (Ven Pongal)", "Breakfast", 0.20),
    ("Upma", "Breakfast", 0.17),
    ("Poha / Avalakki", "Breakfast", 0.16),
    ("Poori Bhaji (3 pcs)", "Breakfast", 0.22),
    ("Chole Bhature", "Breakfast", 0.26),
    ("Aloo Paratha with Curd", "Breakfast", 0.24),
    ("Paneer Paratha", "Breakfast", 0.25),
    ("Bread Omelette", "Breakfast", 0.18),
    ("Egg Bhurji with Pav", "Breakfast", 0.22),
    ("Pesarettu Upma", "Breakfast", 0.21),
    ("Dibba Roti", "Breakfast", 0.19),
    # Lunch Meals & Rice Bowls (25)
    ("Standard Veg (Rice, Dal, Curry)", "Lunch", 0.24),
    ("Andhra Meals (Full Thali)", "Lunch", 0.32),
    ("North Indian (Chapati, Curry, Rice)", "Lunch", 0.25),
    ("Special Meal / Biryani", "Lunch", 0.28),
    ("Veg Dum Biryani", "Lunch", 0.28),
    ("Chicken Dum Biryani", "Lunch", 0.32),
    ("Egg Biryani", "Lunch", 0.29),
    ("Paneer Biryani", "Lunch", 0.29),
    ("Mushroom Biryani", "Lunch", 0.28),
    ("Curd Rice with Pickle", "Lunch", 0.22),
    ("Lemon Rice", "Lunch", 0.21),
    ("Tomato Rice", "Lunch", 0.21),
    ("Tamarind Rice (Pulihora)", "Lunch", 0.21),
    ("Jeera Rice & Dal Tadka", "Lunch", 0.24),
    ("Rajma Chawal", "Lunch", 0.26),
    ("Chole Chawal", "Lunch", 0.26),
    ("Dal Khichdi", "Lunch", 0.22),
    ("Sambar Rice", "Lunch", 0.24),
    ("Gongura Rice", "Lunch", 0.23),
    ("Veg Fried Rice", "Lunch", 0.24),
    ("Egg Fried Rice", "Lunch", 0.25),
    ("Chicken Fried Rice", "Lunch", 0.27),
    ("Schezwan Veg Noodles", "Lunch", 0.24),
    ("Hakka Noodles", "Lunch", 0.23),
    ("Mini Meals Combo", "Lunch", 0.23),
    # Dinner & Rotis (15)
    ("Phulka (4 pcs) & Dal Fry", "Dinner", 0.22),
    ("Butter Roti & Paneer Butter Masala", "Dinner", 0.26),
    ("Chapati & Mix Veg Curry", "Dinner", 0.22),
    ("Soft Idli & Chutney Dinner", "Dinner", 0.17),
    ("Dosa & Sambar Dinner", "Dinner", 0.19),
    ("Ghee Rice & Dal", "Dinner", 0.24),
    ("Veg Pulao & Raita", "Dinner", 0.25),
    ("Chicken Curry & Rice", "Dinner", 0.28),
    ("Egg Curry & Chapati", "Dinner", 0.25),
    ("Kadai Paneer & Naan", "Dinner", 0.27),
    ("Palak Paneer & Roti", "Dinner", 0.25),
    ("Aloo Gobi & Chapati", "Dinner", 0.22),
    ("Veg Kurma & Parotta", "Dinner", 0.25),
    ("Malabar Parotta & Salna", "Dinner", 0.24),
    ("Light Soup & Toast Combo", "Dinner", 0.16),
    # Snacks & Street Food (20)
    ("Samosa (2 pcs)", "Snacks", 0.14),
    ("Mirchi Bajji (3 pcs)", "Snacks", 0.15),
    ("Punugulu", "Snacks", 0.14),
    ("Veg Puff", "Snacks", 0.13),
    ("Egg Puff", "Snacks", 0.15),
    ("Chicken Puff", "Snacks", 0.16),
    ("Aloo Bonda (2 pcs)", "Snacks", 0.15),
    ("Onion Pakoda", "Snacks", 0.14),
    ("Paneer Pakoda", "Snacks", 0.16),
    ("Veg Cutlet (2 pcs)", "Snacks", 0.14),
    ("French Fries", "Snacks", 0.13),
    ("Cheese Sandwich", "Snacks", 0.15),
    ("Veg Grilled Sandwich", "Snacks", 0.16),
    ("Corn Chaat", "Snacks", 0.12),
    ("Masala Peanuts", "Snacks", 0.10),
    ("Kachori (2 pcs)", "Snacks", 0.14),
    ("Dhokla Plate", "Snacks", 0.14),
    ("Spring Roll (2 pcs)", "Snacks", 0.15),
    ("Peri Peri Fries", "Snacks", 0.14),
    ("Bhel Puri", "Snacks", 0.13),
    # Beverages & Desserts (20)
    ("Filter Coffee", "Beverages", 0.12),
    ("Masala Chai", "Beverages", 0.12),
    ("Ginger Tea", "Beverages", 0.12),
    ("Black Coffee", "Beverages", 0.11),
    ("Cold Coffee", "Beverages", 0.20),
    ("Badam Milk", "Beverages", 0.19),
    ("Rose Milk", "Beverages", 0.19),
    ("Sweet Lassi", "Beverages", 0.20),
    ("Buttermilk (Majjiga)", "Beverages", 0.18),
    ("Fresh Lime Soda", "Beverages", 0.18),
    ("Mango Milkshake", "Beverages", 0.22),
    ("Chocolate Milkshake", "Beverages", 0.22),
    ("Banana Smoothie", "Beverages", 0.21),
    ("Watermelon Juice", "Beverages", 0.20),
    ("Orange Juice", "Beverages", 0.20),
    ("Gulab Jamun (2 pcs)", "Desserts", 0.12),
    ("Double Ka Meetha", "Desserts", 0.14),
    ("Semolina Kesari", "Desserts", 0.13),
    ("Fruit Custard", "Desserts", 0.14),
    ("Ice Cream Cup", "Desserts", 0.11),
]

MENU_PROFILES = {
    name: {
        "category": cat,
        "per_student_kg": kg,
        "split": {"Main Portion": 0.70, "Accompaniment": 0.30},
        "popularity": 4.2,
    }
    for name, cat, kg in RAW_MENU_ITEMS
}

MEAL_MULTIPLIER = {
    "Breakfast": 0.80,
    "Lunch": 1.00,
    "Dinner": 0.90,
    "Snacks": 0.65,
    "Beverages": 0.55,
    "Desserts": 0.50,
}

CUTOFF_TIMES = {
    "Breakfast": time(21, 0),
    "Lunch": time(9, 30),
    "Dinner": time(16, 30),
    "Snacks": time(15, 30),
    "Beverages": time(17, 0),
    "Desserts": time(19, 30),
}

WASTE_REASONS = [
    "Accurate Estimation (Minimal Leftover)",
    "Sudden Student Absence / Emergency",
    "High Spot Walk-Ins Adjusted",
    "Over-Prepared Buffer",
    "Taste / Portion Feedback",
    "Weather / Rainy Day Drop",
]

# ---------------- NETWORK & QR HELPERS ----------------
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "localhost"

def get_app_base_url():
    if PUBLIC_APP_URL:
        return PUBLIC_APP_URL.rstrip("/")
    port = st.get_option("server.port") or 8501
    host_ip = get_local_ip()
    return f"http://{host_ip}:{port}"

def build_qr_url(token: str) -> str:
    encoded = urllib.parse.quote(str(token).strip(), safe="")
    base_url = get_app_base_url()
    return f"{base_url}/?pass={encoded}"

def get_qr_image_url(data: str) -> str:
    encoded = urllib.parse.quote(str(data).strip(), safe="")
    return f"https://api.qrserver.com/v1/create-qr-code/?size=240x240&data={encoded}"

def make_qr_png_bytes(data: str):
    if not HAS_QRCODE:
        return None
    try:
        qr = qrcode.QRCode(version=1, box_size=8, border=2)
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#1b4332", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None

def render_qr_pass_card(user, r_date, r_meal, menu_name, scan_url, booking_type="Pre-Booked"):
    qr_bytes = make_qr_png_bytes(scan_url)
    qr_img = get_qr_image_url(scan_url)
    badge = "⚡ Spot Registration" if booking_type == "Spot Registration" else "📅 Pre-Booking"

    with st.container(border=True):
        st.markdown("### 🎟️ DIGITAL MEAL PASS")
        st.info(f"**Pass Type:** {badge}")
        st.write(f"**Student:** {user['full_name']} ({user.get('dept', 'N/A')})")
        st.write(f"**Phone:** {user.get('phone', user['username'])}")
        st.write(f"**Meal:** {r_meal} • **Date:** {r_date}")
        st.caption(f"Menu: {menu_name}")

        if qr_bytes:
            st.image(qr_bytes, width=220)
        else:
            st.image(qr_img, width=220)

        st.code(scan_url, language=None)
        st.link_button("Open / Verify Pass", scan_url, use_container_width=True)

# ---------------- DATABASE & AUTH ----------------
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def seed_demo_data(c):
    plan_count = c.execute("SELECT COUNT(*) FROM meal_plans").fetchone()[0]
    if plan_count == 0:
        today = date.today()
        demo_plans = [
            (-6, "Lunch", "Standard Veg (Rice, Dal, Curry)", 240, 52.0, 55.0, 11.5, 45.2, 9.8, "Over-Prepared Buffer", "Baseline week start"),
            (-5, "Dinner", "North Indian (Chapati, Curry, Rice)", 210, 39.0, 42.0, 9.8, 34.4, 7.6, "Sudden Student Absence / Emergency", "Midterm prep"),
            (-4, "Breakfast", "Idli (3 pcs) with Sambar & Chutney", 190, 25.0, 26.5, 7.6, 22.1, 4.4, "Accurate Estimation (Minimal Leftover)", "Smooth service"),
            (-3, "Lunch", "Special Meal / Biryani", 260, 64.0, 65.0, 6.2, 61.5, 3.5, "Accurate Estimation (Minimal Leftover)", "High demand"),
            (-2, "Dinner", "Standard Veg (Rice, Dal, Curry)", 220, 42.0, 43.0, 4.4, 39.8, 3.2, "Accurate Estimation (Minimal Leftover)", "RSVP aligned"),
            (-1, "Breakfast", "Masala Dosa", 175, 22.5, 23.0, 3.5, 20.4, 2.6, "Weather / Rainy Day Drop", "Light rain"),
        ]
        for offset, m_type, menu, students, ai_kg, final_kg, prev_w, cons_kg, act_w, reason, notes in demo_plans:
            d_str = str(today + timedelta(days=offset))
            c.execute(
                """
                INSERT INTO meal_plans
                (meal_date, meal_type, menu_name, expected_students, ai_predicted_kg, final_prepared_kg,
                 prev_wastage_kg, actual_consumed_kg, actual_wastage_kg, waste_reason, staff_notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d_str, m_type, menu, students, ai_kg, final_kg,
                    prev_w, cons_kg, act_w, reason, notes,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )

    fb_count = c.execute("SELECT COUNT(*) FROM student_feedback").fetchone()[0]
    if fb_count == 0:
        today = date.today()
        demo_fb = [
            ("9876543210", str(today - timedelta(days=3)), "Special Meal / Biryani", 5, "Great portion and taste!"),
            ("9876543210", str(today - timedelta(days=2)), "Standard Veg (Rice, Dal, Curry)", 4, "Dal was good, slightly less salt needed."),
            ("9876543210", str(today - timedelta(days=1)), "Masala Dosa", 4, "Crispy dosa and good chutney."),
        ]
        for u, d_str, menu, rating, comment in demo_fb:
            c.execute(
                """
                INSERT INTO student_feedback (username, meal_date, menu_name, rating, comment, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (u, d_str, menu, rating, comment, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password_hash TEXT,
            full_name TEXT,
            role TEXT,
            phone TEXT DEFAULT '',
            dept TEXT DEFAULT ''
        )
        """
    )
    user_cols = [row[1] for row in c.execute("PRAGMA table_info(users)").fetchall()]
    for col, col_type in [("phone", "TEXT DEFAULT ''"), ("dept", "TEXT DEFAULT ''")]:
        if col not in user_cols:
            c.execute(f"ALTER TABLE users ADD COLUMN {col} {col_type}")

    default_users = [
        ("admin", hash_password("admin123"), "Canteen Admin", "admin", "9000000000", "Administration"),
        ("9876543210", hash_password("student123"), "Demo Student", "student", "9876543210", "CSE (AI & ML)"),
    ]
    for u in default_users:
        c.execute(
            """
            INSERT OR IGNORE INTO users (username, password_hash, full_name, role, phone, dept)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            u,
        )

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS meal_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            meal_date TEXT,
            meal_type TEXT,
            menu_name TEXT,
            expected_students INTEGER,
            ai_predicted_kg REAL,
            final_prepared_kg REAL,
            prev_wastage_kg REAL,
            actual_consumed_kg REAL,
            actual_wastage_kg REAL,
            waste_reason TEXT,
            staff_notes TEXT,
            created_at TEXT
        )
        """
    )

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS student_rsvps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            meal_date TEXT,
            meal_type TEXT,
            attending TEXT,
            served INTEGER DEFAULT 0,
            served_at TEXT,
            booking_type TEXT DEFAULT 'Pre-Booked',
            attendance_note TEXT DEFAULT '',
            menu_name TEXT DEFAULT 'Standard Veg (Rice, Dal, Curry)',
            UNIQUE(username, meal_date, meal_type)
        )
        """
    )
    rsvp_cols = [row[1] for row in c.execute("PRAGMA table_info(student_rsvps)").fetchall()]
    for col, col_type in [
        ("served", "INTEGER DEFAULT 0"),
        ("served_at", "TEXT"),
        ("booking_type", "TEXT DEFAULT 'Pre-Booked'"),
        ("attendance_note", "TEXT DEFAULT ''"),
        ("menu_name", "TEXT DEFAULT 'Standard Veg (Rice, Dal, Curry)'"),
    ]:
        if col not in rsvp_cols:
            c.execute(f"ALTER TABLE student_rsvps ADD COLUMN {col} {col_type}")

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS student_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            meal_date TEXT,
            menu_name TEXT,
            rating INTEGER,
            comment TEXT,
            created_at TEXT
        )
        """
    )

    seed_demo_data(c)
    conn.commit()
    conn.close()

def authenticate(identifier, password, role):
    clean_id = identifier.strip()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        """
        SELECT username, full_name, role, COALESCE(phone, ''), COALESCE(dept, '')
        FROM users
        WHERE (username=? OR phone=?) AND password_hash=? AND role=?
        """,
        (clean_id, clean_id, hash_password(password), role),
    )
    user = c.fetchone()
    conn.close()
    return user

def register_user(password, full_name, phone, dept, role="student", admin_username=None):
    clean_phone = phone.strip()
    user_id = admin_username.strip() if (role == "admin" and admin_username) else clean_phone
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute(
            """
            INSERT INTO users (username, password_hash, full_name, role, phone, dept)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, hash_password(password), full_name.strip(), role, clean_phone, dept.strip()),
        )
        conn.commit()
        if role == "student":
            return True, f"Student account created! Login using your Phone Number ({clean_phone}) and password."
        return True, "Admin account created! You can now log in."
    except sqlite3.IntegrityError:
        return False, "An account with this Phone Number / ID already exists."
    finally:
        conn.close()

def save_plan(meal_date, meal_type, menu_name, students, ai_kg, final_kg, prev_waste, notes):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO meal_plans
        (meal_date, meal_type, menu_name, expected_students, ai_predicted_kg, final_prepared_kg, prev_wastage_kg, staff_notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(meal_date),
            meal_type,
            menu_name,
            students,
            ai_kg,
            final_kg,
            prev_waste,
            notes,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    conn.close()

def update_actuals(plan_id, actual_consumed, actual_wastage, waste_reason):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "UPDATE meal_plans SET actual_consumed_kg=?, actual_wastage_kg=?, waste_reason=? WHERE id=?",
        (actual_consumed, actual_wastage, waste_reason, plan_id),
    )
    conn.commit()
    conn.close()

def load_plans():
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT * FROM meal_plans ORDER BY id DESC", conn)
    conn.close()
    return df

def compute_total_food_saved(df_hist: pd.DataFrame) -> float:
    if df_hist.empty:
        return 0.0
    baseline_waste = df_hist["prev_wastage_kg"].fillna(df_hist["final_prepared_kg"].fillna(0) * 0.15)
    actual_waste = df_hist["actual_wastage_kg"].fillna(baseline_waste)
    saved = (baseline_waste - actual_waste).clip(lower=0).sum()
    return round(float(saved), 1)

def save_rsvp(username, meal_date, meal_type, attending, booking_type="Pre-Booked", attendance_note="", menu_name="Standard Veg (Rice, Dal, Curry)"):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO student_rsvps (username, meal_date, meal_type, attending, served, served_at, booking_type, attendance_note, menu_name)
        VALUES (?, ?, ?, ?, 0, NULL, ?, ?, ?)
        ON CONFLICT(username, meal_date, meal_type)
        DO UPDATE SET attending=excluded.attending, booking_type=excluded.booking_type, attendance_note=excluded.attendance_note, menu_name=excluded.menu_name
        """,
        (username, str(meal_date), meal_type, attending, booking_type, attendance_note, menu_name),
    )
    conn.commit()
    conn.close()

def add_spot_registration(student_name, phone, dept, meal_date, meal_type, note="Walk-in Spot Entry", menu_name="Standard Veg (Rice, Dal, Curry)"):
    clean_phone = phone.strip()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        """
        INSERT OR IGNORE INTO users (username, password_hash, full_name, role, phone, dept)
        VALUES (?, ?, ?, 'student', ?, ?)
        """,
        (clean_phone, hash_password("spot123"), student_name.strip(), clean_phone, dept.strip()),
    )
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        """
        INSERT INTO student_rsvps (username, meal_date, meal_type, attending, served, served_at, booking_type, attendance_note, menu_name)
        VALUES (?, ?, ?, 'Yes', 0, NULL, 'Spot Registration', ?, ?)
        ON CONFLICT(username, meal_date, meal_type)
        DO UPDATE SET attending='Yes', booking_type='Spot Registration', attendance_note=?, menu_name=?
        """,
        (clean_phone, str(meal_date), meal_type, note, menu_name, note, menu_name),
    )
    conn.commit()
    conn.close()

def update_rsvp_status_admin(username, meal_date, meal_type, new_status, note=""):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    if new_status == "Served":
        c.execute(
            "UPDATE student_rsvps SET attending='Yes', served=1, served_at=?, attendance_note=? WHERE username=? AND meal_date=? AND meal_type=?",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), note, username, str(meal_date), meal_type),
        )
    elif new_status == "No-Show (Emergency)":
        c.execute(
            "UPDATE student_rsvps SET attending='No-Show', served=0, attendance_note=? WHERE username=? AND meal_date=? AND meal_type=?",
            (note or "Emergency absence", username, str(meal_date), meal_type),
        )
    else:
        c.execute(
            "UPDATE student_rsvps SET attending='Yes', served=0, attendance_note=? WHERE username=? AND meal_date=? AND meal_type=?",
            (note, username, str(meal_date), meal_type),
        )
    conn.commit()
    conn.close()

def get_user_rsvp(username, meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "SELECT attending, served, served_at, COALESCE(booking_type, 'Pre-Booked'), COALESCE(menu_name, 'Standard Veg (Rice, Dal, Curry)') FROM student_rsvps WHERE username=? AND meal_date=? AND meal_type=?",
        (username, str(meal_date), meal_type),
    )
    row = c.fetchone()
    conn.close()
    return row

def get_user_rsvp_flexible(identifier, meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    row = c.execute(
        """
        SELECT attending, served, served_at, COALESCE(booking_type, 'Pre-Booked'), COALESCE(menu_name, 'Standard Veg (Rice, Dal, Curry)')
        FROM student_rsvps
        WHERE username=? AND meal_date=? AND meal_type=?
        """,
        (identifier, str(meal_date), meal_type),
    ).fetchone()
    if row:
        conn.close()
        return row

    mapped = c.execute(
        "SELECT username FROM users WHERE phone=? OR username=? LIMIT 1",
        (identifier, identifier),
    ).fetchone()
    if mapped:
        row = c.execute(
            """
            SELECT attending, served, served_at, COALESCE(booking_type, 'Pre-Booked'), COALESCE(menu_name, 'Standard Veg (Rice, Dal, Curry)')
            FROM student_rsvps
            WHERE username=? AND meal_date=? AND meal_type=?
            """,
            (mapped[0], str(meal_date), meal_type),
        ).fetchone()
    conn.close()
    return row

def mark_rsvp_served(username, meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "UPDATE student_rsvps SET served=1, served_at=? WHERE username=? AND meal_date=? AND meal_type=?",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), username, str(meal_date), meal_type),
    )
    conn.commit()
    conn.close()

def get_planned_menu(meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "SELECT menu_name, final_prepared_kg FROM meal_plans WHERE meal_date=? AND meal_type=? ORDER BY id DESC LIMIT 1",
        (str(meal_date), meal_type),
    )
    row = c.fetchone()
    conn.close()
    return row

def get_student_details(username):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "SELECT full_name, COALESCE(phone, username), COALESCE(dept, 'N/A') FROM users WHERE username=?",
        (username,),
    )
    row = c.fetchone()
    conn.close()
    return row if row else (username, username, "N/A")

def get_rsvp_count(meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "SELECT COUNT(*) FROM student_rsvps WHERE meal_date=? AND meal_type=? AND attending='Yes'",
        (str(meal_date), meal_type),
    )
    count = c.fetchone()[0]
    conn.close()
    return count

def get_session_attendance_stats(meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    pre_booked = c.execute(
        "SELECT COUNT(*) FROM student_rsvps WHERE meal_date=? AND meal_type=? AND booking_type='Pre-Booked' AND attending IN ('Yes', 'No-Show')",
        (str(meal_date), meal_type),
    ).fetchone()[0]
    spot_count = c.execute(
        "SELECT COUNT(*) FROM student_rsvps WHERE meal_date=? AND meal_type=? AND booking_type='Spot Registration'",
        (str(meal_date), meal_type),
    ).fetchone()[0]
    served_count = c.execute(
        "SELECT COUNT(*) FROM student_rsvps WHERE meal_date=? AND meal_type=? AND served=1",
        (str(meal_date), meal_type),
    ).fetchone()[0]
    no_show_count = c.execute(
        "SELECT COUNT(*) FROM student_rsvps WHERE meal_date=? AND meal_type=? AND attending='No-Show'",
        (str(meal_date), meal_type),
    ).fetchone()[0]
    conn.close()
    return pre_booked, spot_count, served_count, no_show_count

def load_rsvp_list(meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    query = """
        SELECT COALESCE(u.full_name, r.username) AS Student_Name,
               COALESCE(NULLIF(u.phone, ''), r.username) AS Phone,
               COALESCE(NULLIF(u.dept, ''), 'N/A') AS Dept,
               r.username AS User_ID,
               COALESCE(r.booking_type, 'Pre-Booked') AS Type,
               COALESCE(r.menu_name, 'Standard Veg (Rice, Dal, Curry)') AS Menu,
               r.attending AS RSVP_Status,
               CASE
                   WHEN r.attending='No-Show' THEN 'No-Show (Emergency)'
                   WHEN r.served=1 THEN 'Served'
                   ELSE 'Pending'
               END AS Meal_Status,
               COALESCE(r.attendance_note, '') AS Notes
        FROM student_rsvps r
        LEFT JOIN users u ON r.username = u.username
        WHERE r.meal_date = ? AND r.meal_type = ?
        ORDER BY r.booking_type DESC, r.attending DESC, Student_Name ASC
    """
    df = pd.read_sql_query(query, conn, params=(str(meal_date), meal_type))
    conn.close()
    return df

def save_feedback(username, meal_date, menu_name, rating, comment):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO student_feedback (username, meal_date, menu_name, rating, comment, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (username, str(meal_date), menu_name, rating, comment, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()

def load_feedback():
    conn = sqlite3.connect(DB_FILE)
    query = """
        SELECT COALESCE(u.full_name, f.username) AS Student_Name,
               COALESCE(NULLIF(u.dept, ''), 'N/A') AS Dept,
               COALESCE(NULLIF(u.phone, ''), f.username) AS Phone,
               f.meal_date AS Date,
               f.menu_name AS Menu,
               f.rating AS Rating,
               f.comment AS Comment
        FROM student_feedback f
        LEFT JOIN users u ON f.username = u.username
        ORDER BY f.id DESC
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df

def auto_fetch_ai_inputs(selected_date, meal_type, menu_name):
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT * FROM meal_plans ORDER BY id DESC", conn)
    conn.close()

    is_weekend = selected_date.weekday() >= 5
    day_label = "Weekend (Auto-detected)" if is_weekend else "Weekday (Auto-detected)"
    day_factor = 0.85 if is_weekend else 1.00

    live_rsvp = get_rsvp_count(selected_date, meal_type)

    similar_df = df[df["meal_type"] == meal_type]
    if not similar_df.empty:
        prev_consumption = float(
            similar_df["actual_consumed_kg"].dropna().head(5).mean()
            if similar_df["actual_consumed_kg"].notna().any()
            else similar_df["final_prepared_kg"].head(5).mean()
        )
        prev_wastage = float(
            similar_df["actual_wastage_kg"].dropna().head(5).mean()
            if similar_df["actual_wastage_kg"].notna().any()
            else similar_df["prev_wastage_kg"].head(5).mean()
        )
    else:
        prev_consumption = 0.0
        prev_wastage = 0.0

    return (
        live_rsvp,
        live_rsvp,
        round(prev_consumption, 1),
        round(prev_wastage, 1),
        day_label,
        day_factor,
    )

def predict_food_ml(expected_students, meal_type, day_factor, menu_factor, previous_consumption):
    df = load_plans()
    mult = MEAL_MULTIPLIER.get(meal_type, 1.0)
    baseline_est = expected_students * menu_factor * day_factor * mult
    train_df = df.dropna(subset=["actual_consumed_kg"])
    if expected_students == 0:
        return 0.0, "Waiting for Student RSVPs"
    if len(train_df) >= 5:
        X = train_df[["expected_students", "ai_predicted_kg"]].values
        y = train_df["actual_consumed_kg"].values
        model = LinearRegression()
        model.fit(X, y)
        pred = model.predict([[expected_students, baseline_est]])[0]
        return round(max(float(pred), 0.0), 1), "ML Model (Linear Regression trained on Live DB)"
    return round(baseline_est, 1), "Strict Live RSVP AI Engine"

init_db()

# ---------------- QR SCAN VIEW ----------------
def show_qr_pass_view(pass_token: str):
    decoded_token = urllib.parse.unquote(str(pass_token)).strip()
    parts = decoded_token.split("|")
    if len(parts) != 4 or parts[0] != "PASS":
        st.error("Invalid QR Meal Pass.")
        if st.button("Go to App"):
            st.query_params.clear()
            st.rerun()
        return

    _, username, meal_date_str, meal_type = parts
    student_name, student_phone, student_dept = get_student_details(username)
    rsvp = get_user_rsvp_flexible(username, meal_date_str, meal_type)
    planned = get_planned_menu(meal_date_str, meal_type)

    st.markdown(
        f"""
        <div class="main-header">
            <h1>🎟️ {APP_NAME} — Digital QR Meal Pass</h1>
            <p>Scanned QR Meal Verification</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not rsvp or rsvp[0] != "Yes":
        st.error(f"No confirmed booking found for **{student_name}** ({student_dept} | {student_phone}) — {meal_type} on {meal_date_str}.")
    else:
        attending, served, served_at, booking_type, rsvp_menu = rsvp
        menu_name = rsvp_menu or (planned[0] if planned else "Standard Veg (Rice, Dal, Curry)")
        pass_label = "Spot Registration" if booking_type == "Spot Registration" else "Pre-Booking"
        st.success(f"Confirmed **{pass_label}** — **{student_name}** ({student_dept} | {student_phone})")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Pass Type", pass_label)
        c2.metric("Meal Session", meal_type)
        c3.metric("Date", meal_date_str)
        c4.metric("Status", "Served" if served else "Valid Pass")

        st.info(f"**Selected Menu:** {menu_name}")
        if served:
            st.warning(f"Already marked as served at {served_at}.")
        else:
            if st.button("✅ Mark Meal as Served", type="primary"):
                mark_rsvp_served(username, meal_date_str, meal_type)
                st.rerun()

        st.subheader("Menu Breakdown")
        profile = MENU_PROFILES.get(menu_name, MENU_PROFILES["Standard Veg (Rice, Dal, Curry)"])
        items_df = pd.DataFrame(
            [{"Item": k, "Portion Share": f"{int(v*100)}%"} for k, v in profile["split"].items()]
        )
        st.dataframe(items_df, use_container_width=True, hide_index=True)

    if st.button("Open Full Portal"):
        st.query_params.clear()
        st.rerun()

# ---------------- SESSION STATE ----------------
if "user" not in st.session_state:
    st.session_state.user = None

# ---------------- LOGIN & EXPLORER PAGE ----------------
def show_login_page():
    st.markdown(
        f"""
        <div class="main-header">
            <h1>🍽️ {APP_NAME}</h1>
            <p>{APP_TAGLINE} • {len(MENU_PROFILES)} Menu Items</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.title(f"🧭 {APP_NAME} Explorer")
    st.sidebar.markdown(
        f"""
        **What you can do here:**
        * **Students:** Sign up with Phone & Dept, pick from **{len(MENU_PROFILES)} menu items**, book meals, do **Spot Registration**, and get a **QR Digital Meal Pass**.
        * **Kitchen Staff / Admin:** View **AI Food Quantity Predictions**, manage **Spot Registrations**, mark **No-Shows**, and track **Food Saved & CO₂ Impact**.
        * **Live Analytics:** Compare planned vs actual consumption and export daily CSV reports.
        """
    )

    col_info, col_auth = st.columns([1.25, 1])

    with col_info:
        st.markdown(
            f"""
            <div class="explorer-card">
                <h3>✨ Explore Key Features</h3>
                <ul>
                    <li><b>100-Item Canteen Menu:</b> Breakfast, Lunch, Dinner, Snacks, Beverages & Desserts.</li>
                    <li><b>One-Tap Meal Booking & Cancellation:</b> Students book meals with one click, cancel anytime, and update kitchen staff.</li>
                    <li><b>Spot Registration (Walk-Ins):</b> Students can register walk-in meals directly in their portal, and admins can also log counter walk-ins.</li>
                    <li><b>Digital QR Meal Pass:</b> Every confirmed booking generates a scannable QR pass showing <b>Pre-Booking</b> or <b>Spot Registration</b>.</li>
                    <li><b>AI Prediction Engine:</b> Estimates prepared food weight (kg) using live RSVPs and history.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_auth:
        auth_tab1, auth_tab2 = st.tabs(["🔐 Login", "🆕 Sign Up"])

        with auth_tab1:
            role_choice = st.radio(
                "Select Portal",
                ["Student", "Admin / Kitchen Staff"],
                horizontal=True,
                key="login_role",
            )
            role_key = "student" if role_choice == "Student" else "admin"

            login_label = "Phone Number" if role_key == "student" else "Admin Username / Phone"
            login_id = st.text_input(login_label, key="login_user")
            password = st.text_input("Password", type="password", key="login_pass")

            if st.button("Login", type="primary", use_container_width=True):
                user = authenticate(login_id, password, role_key)
                if user:
                    st.session_state.user = {
                        "username": user[0],
                        "full_name": user[1],
                        "role": user[2],
                        "phone": user[3],
                        "dept": user[4],
                    }
                    st.rerun()
                else:
                    st.error("Invalid credentials or portal role.")

            st.caption("Demo Student: `9876543210` / `student123` | Demo Admin: `admin` / `admin123`")

        with auth_tab2:
            new_role_label = st.selectbox("Account Type", ["Student", "Admin / Kitchen Staff"], key="reg_role")
            new_name = st.text_input("Full Name", key="reg_name")
            new_phone = st.text_input("Phone Number (10 digits)", key="reg_phone")
            new_dept = st.selectbox("Department", DEPARTMENTS, key="reg_dept")
            new_pass = st.text_input("Choose Password", type="password", key="reg_pass")

            admin_code = ""
            if new_role_label == "Admin / Kitchen Staff":
                admin_code = st.text_input("Admin Secret Code", type="password", key="reg_admin_code")

            if st.button("Create Account", use_container_width=True):
                if not new_name.strip() or not new_phone.strip() or not new_pass.strip():
                    st.warning("Please fill in Full Name, Phone Number, and Password.")
                elif not new_phone.strip().isdigit() or len(new_phone.strip()) < 10:
                    st.warning("Please enter a valid 10-digit Phone Number.")
                elif new_role_label == "Admin / Kitchen Staff" and admin_code != ADMIN_SECRET_CODE:
                    st.error("Invalid Admin Secret Code.")
                else:
                    role_key = "admin" if new_role_label == "Admin / Kitchen Staff" else "student"
                    ok, msg = register_user(new_pass, new_name, new_phone, new_dept, role_key)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

# ---------------- STUDENT PORTAL ----------------
def show_student_portal(user):
    st.sidebar.success(f"Logged in as {user['full_name']} (Student)")
    st.sidebar.caption(f"📱 {user.get('phone', user['username'])} | 🏛️ {user.get('dept', 'N/A')}")
    if st.sidebar.button("Logout", use_container_width=True):
        st.session_state.user = None
        st.rerun()

    st.markdown(
        f"""
        <div class="main-header">
            <h1>🎓 {APP_NAME} — Student Meal Pass Portal</h1>
            <p>Welcome, {user['full_name']} ({user.get('dept', 'N/A')} | {user.get('phone', user['username'])})</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns([1.2, 1])

    with col1:
        st.subheader("📅 Meal Booking & Cancellation")
        r_date = st.date_input("Select Date", value=date.today(), key="rsvp_date")
        r_meal = st.selectbox("Select Meal Session", ["Breakfast", "Lunch", "Dinner", "Snacks", "Beverages", "Desserts"], key="rsvp_meal")

        matching_menus = [k for k, v in MENU_PROFILES.items() if v["category"] == r_meal]
        menu_choices = matching_menus if matching_menus else list(MENU_PROFILES.keys())
        planned = get_planned_menu(r_date, r_meal)
        default_menu = planned[0] if (planned and planned[0] in menu_choices) else menu_choices[0]
        menu_name = st.selectbox("Select Menu Item", menu_choices, index=menu_choices.index(default_menu), key="student_menu_select")

        cutoff = CUTOFF_TIMES.get(r_meal, time(21, 0))
        now_t = datetime.now().time()
        past_cutoff = (r_date == date.today()) and (now_t > cutoff)
        if past_cutoff:
            st.markdown(
                f'<div class="alert-box">Cutoff ({cutoff.strftime("%I:%M %p")}) has passed for today. You can use <b>Spot Registration</b> below or add a cancellation/emergency note.</div>',
                unsafe_allow_html=True,
            )

        existing = get_user_rsvp(user["username"], r_date, r_meal)
        is_served = bool(existing and existing[1] == 1)

        cancel_note = st.text_input(
            "Cancellation / Emergency Note (optional)",
            placeholder="e.g., Booked by mistake, emergency leave",
            disabled=is_served,
        )

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Book Meal", type="primary", use_container_width=True, disabled=is_served):
                save_rsvp(user["username"], r_date, r_meal, "Yes", booking_type="Pre-Booked", attendance_note="", menu_name=menu_name)
                st.success(f"Meal booked for {r_meal} ({menu_name}) on {r_date}.")
                st.rerun()

        with b2:
            can_cancel = bool(existing) and (not is_served) and (existing[0] != "No")
            if st.button("Cancel Booking", use_container_width=True, disabled=not can_cancel):
                reason = cancel_note.strip() or "Cancelled by student"
                save_rsvp(user["username"], r_date, r_meal, "No", booking_type="Pre-Booked", attendance_note=reason, menu_name=menu_name)
                st.info(f"Booking cancelled for {r_meal} on {r_date}.")
                st.rerun()

        st.divider()
        st.markdown("#### ⚡ Spot Registration (Walk-In)")
        spot_reason = st.text_input(
            "Spot Reason (optional)",
            placeholder="e.g., Walk-in / Missed cutoff",
            key="student_spot_reason",
            disabled=is_served,
        )
        if st.button("Register Spot Meal", use_container_width=True, disabled=is_served):
            note = spot_reason.strip() or "Self Spot Registration"
            save_rsvp(
                user["username"],
                r_date,
                r_meal,
                "Yes",
                booking_type="Spot Registration",
                attendance_note=note,
                menu_name=menu_name,
            )
            st.success(f"Spot meal registered for {r_meal} ({menu_name}) on {r_date}. QR pass ready!")
            st.rerun()

        if existing:
            status_txt, served, served_at, b_type, r_menu = existing
            if status_txt == "No-Show":
                st.warning("Marked as **No-Show (Emergency)** by kitchen staff.")
            elif status_txt == "No":
                st.info("Booking is **Cancelled**. You can click **Book Meal** or **Register Spot Meal** anytime.")
            elif served:
                st.success(f"Meal served at {served_at} (cannot cancel).")
            else:
                st.caption(f"Current status: **Booked ({b_type})** — {r_menu}")

    with col2:
        st.subheader("🎟️ Digital QR Meal Pass")
        existing_now = get_user_rsvp(user["username"], r_date, r_meal)
        if existing_now and existing_now[0] == "Yes":
            raw_token = f"PASS|{user['username']}|{r_date}|{r_meal}"
            scan_url = build_qr_url(raw_token)
            pass_menu = existing_now[4] or menu_name
            render_qr_pass_card(user, r_date, r_meal, pass_menu, scan_url, booking_type=existing_now[3])
        else:
            st.info("Click **Book Meal** or **Register Spot Meal** on the left to generate your QR Meal Pass.")

    st.divider()
    st.subheader("📖 Browse Full 100-Item Menu")
    menu_df = pd.DataFrame(
        [
            {"Item": k, "Category": v["category"], "Est. Portion (kg/student)": v["per_student_kg"]}
            for k, v in MENU_PROFILES.items()
        ]
    )
    st.dataframe(menu_df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("⭐ Rate Today's Meal")
    fb_rating = st.slider("Rating (1 = Poor, 5 = Excellent)", 1, 5, 4)
    fb_comment = st.text_input("Feedback / Suggestion", placeholder="Taste, portion size, temperature...")
    if st.button("Submit Feedback"):
        save_feedback(user["username"], r_date, menu_name, fb_rating, fb_comment.strip())
        st.success("Thank you for your feedback!")

# ---------------- ADMIN PORTAL ----------------
def show_admin_portal(user):
    st.sidebar.success(f"Logged in as {user['full_name']} (Admin)")
    if st.sidebar.button("Logout", use_container_width=True):
        st.session_state.user = None
        st.rerun()

    st.sidebar.header("AI Meal Selection")
    selected_date = st.sidebar.date_input("Meal Date", value=date.today())
    meal_type = st.sidebar.selectbox("Meal Session", ["Breakfast", "Lunch", "Dinner", "Snacks", "Beverages", "Desserts"])
    cat_menus = [k for k, v in MENU_PROFILES.items() if v["category"] == meal_type]
    menu_choices = cat_menus if cat_menus else list(MENU_PROFILES.keys())
    menu_name = st.sidebar.selectbox("Planned Menu", menu_choices)

    (
        live_rsvp,
        expected_students,
        prev_consumption,
        prev_wastage,
        day_label,
        day_factor,
    ) = auto_fetch_ai_inputs(selected_date, meal_type, menu_name)

    st.sidebar.markdown("**AI Auto-Fetched Inputs:**")
    st.sidebar.write(f"• Live RSVPs: **{live_rsvp}**")
    st.sidebar.write(f"• Day Type: **{day_label}**")
    st.sidebar.write(f"• Prev Avg Consumption: **{prev_consumption} kg**")
    st.sidebar.write(f"• Prev Avg Wastage: **{prev_wastage} kg**")

    st.markdown(
        f"""
        <div class="main-header">
            <h1>🍽️ {APP_NAME} — Admin Suite</h1>
            <p>Welcome, {user['full_name']} | {len(MENU_PROFILES)} Menu Items • AI Prediction, Spot Registrations & Waste Impact</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(
        [
            "🤖 Live AI Prediction",
            "👥 Bookings, Spot Reg & No-Shows",
            "📝 Log Actual Usage",
            "📊 Waste & Impact Analytics",
            "💬 Student Feedback",
            "📁 Saved Records & Export",
            "🍽️ 100-Item Menu",
        ]
    )

    # ---- TAB 1: LIVE AI PREDICTION ----
    with tab1:
        menu_factor = MENU_PROFILES[menu_name]["per_student_kg"]
        ai_kg, model_label = predict_food_ml(
            expected_students, meal_type, day_factor, menu_factor, prev_consumption
        )

        pre_b, spot_b, served_b, noshow_b = get_session_attendance_stats(selected_date, meal_type)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Pre-Booked (Yes)", pre_b)
        c2.metric("Spot Walk-Ins", spot_b)
        c3.metric("Emergency No-Shows", noshow_b)
        c4.metric("AI Predicted Qty", f"{ai_kg} kg", delta=model_label)

        final_kg = st.number_input(
            "Final Prepared Quantity (kg)",
            min_value=0.0,
            value=float(ai_kg),
            step=0.5,
        )
        notes = st.text_input("Kitchen Notes", placeholder="e.g., Extra buffer for exam week")

        if st.button("Save Meal Plan", type="primary"):
            save_plan(
                selected_date,
                meal_type,
                menu_name,
                expected_students,
                ai_kg,
                final_kg,
                prev_wastage,
                notes.strip(),
            )
            st.success(f"Saved meal plan for **{meal_type}** on **{selected_date}** ({final_kg} kg).")

        st.subheader("Estimated Portion Breakdown")
        split_data = [
            {"Component": k, "Estimated Qty (kg)": round(final_kg * v, 2)}
            for k, v in MENU_PROFILES[menu_name]["split"].items()
        ]
        st.dataframe(pd.DataFrame(split_data), use_container_width=True, hide_index=True)

    # ---- TAB 2: BOOKINGS, SPOT REG & NO-SHOWS ----
    with tab2:
        st.subheader(f"Bookings & Attendance — {meal_type} ({selected_date})")
        rsvp_df = load_rsvp_list(selected_date, meal_type)
        if rsvp_df.empty:
            st.info("No RSVPs or spot registrations recorded for this date and meal yet.")
        else:
            display_df = rsvp_df.drop(columns=["User_ID"])
            st.dataframe(display_df, use_container_width=True, hide_index=True)

        col_spot, col_noshow = st.columns(2)

        with col_spot:
            st.markdown("### ➕ Counter Spot Registration (Walk-In Student)")
            with st.form("spot_reg_form"):
                spot_name = st.text_input("Student Full Name", placeholder="e.g., Karthik Reddy")
                spot_phone = st.text_input("Phone Number", placeholder="e.g., 9876500001")
                spot_dept = st.selectbox("Department", DEPARTMENTS, key="spot_dept")
                spot_menu = st.selectbox("Menu Item", list(MENU_PROFILES.keys()), index=list(MENU_PROFILES.keys()).index(menu_name), key="spot_menu")
                spot_note = st.text_input("Note", value="Walk-in Spot Entry")
                submitted_spot = st.form_submit_button("Add Spot Meal", type="primary")
                if submitted_spot:
                    if spot_name.strip() and spot_phone.strip():
                        add_spot_registration(spot_name, spot_phone, spot_dept, selected_date, meal_type, spot_note.strip(), menu_name=spot_menu)
                        st.success(f"Spot meal registered for **{spot_name}** ({spot_dept}).")
                        st.rerun()
                    else:
                        st.warning("Enter both Student Full Name and Phone Number.")

        with col_noshow:
            st.markdown("### 🚨 Update Attendance / Emergency No-Show")
            if rsvp_df.empty:
                st.caption("No students in list to update.")
            else:
                label_map = {
                    f"{row['Student_Name']} ({row['Dept']} | {row['Phone']})": row["User_ID"]
                    for _, row in rsvp_df.iterrows()
                }
                target_label = st.selectbox("Select Student", list(label_map.keys()))
                target_user = label_map[target_label]
                new_status = st.selectbox("New Status", ["Served", "No-Show (Emergency)", "Pending"])
                status_note = st.text_input("Reason / Remark", placeholder="e.g., Medical emergency")
                if st.button("Update Student Status"):
                    update_rsvp_status_admin(target_user, selected_date, meal_type, new_status, status_note.strip())
                    st.success(f"Updated **{target_label}** to **{new_status}**.")
                    st.rerun()

    # ---- TAB 3: LOG ACTUAL USAGE ----
    with tab3:
        st.subheader("Log Actual Consumption & Leftover Wastage")
        df_plans = load_plans()
        if df_plans.empty:
            st.info("No saved meal plans available.")
        else:
            options = {
                f"#{row['id']} | {row['meal_date']} | {row['meal_type']} | {row['menu_name']}": int(row["id"])
                for _, row in df_plans.iterrows()
            }
            selected_label = st.selectbox("Select Saved Meal Plan", list(options.keys()))
            plan_id = options[selected_label]
            plan_row = df_plans[df_plans["id"] == plan_id].iloc[0]

            prepared_kg = float(plan_row["final_prepared_kg"] or 0.0)
            prev_waste_kg = float(plan_row["prev_wastage_kg"] or 0.0)

            st.caption(f"Prepared Quantity: **{prepared_kg} kg** | Previous Avg Wastage: **{prev_waste_kg} kg**")

            actual_consumed = st.number_input(
                "Actual Consumed (kg)",
                min_value=0.0,
                max_value=max(prepared_kg, 100.0),
                value=float(plan_row["actual_consumed_kg"] or prepared_kg),
                step=0.5,
            )

            auto_waste = round(max(prepared_kg - actual_consumed, 0.0), 2)
            actual_wastage = st.number_input(
                "Actual Wastage (kg)",
                min_value=0.0,
                value=float(plan_row["actual_wastage_kg"] if pd.notna(plan_row["actual_wastage_kg"]) else auto_waste),
                step=0.5,
            )

            reason_default_idx = (
                WASTE_REASONS.index(plan_row["waste_reason"])
                if plan_row["waste_reason"] in WASTE_REASONS
                else 0
            )
            waste_reason = st.selectbox("Primary Reason", WASTE_REASONS, index=reason_default_idx)

            waste_pct = round((actual_wastage / prepared_kg) * 100, 1) if prepared_kg > 0 else 0.0
            saved_vs_prev = round(prev_waste_kg - actual_wastage, 2)

            m1, m2, m3 = st.columns(3)
            m1.metric("Actual Waste", f"{actual_wastage} kg", delta=f"{waste_pct}% of prepared", delta_color="inverse")
            m2.metric("Saved vs Prev Avg", f"{max(saved_vs_prev, 0.0)} kg", delta=f"{saved_vs_prev:+.1f} kg")
            m3.metric("Est. Cost Impact", f"₹ {int(max(saved_vs_prev, 0.0) * 120):,} saved")

            if st.button("Update Actuals", type="primary"):
                update_actuals(plan_id, actual_consumed, actual_wastage, waste_reason)
                st.session_state["last_waste_summary"] = {
                    "label": selected_label,
                    "prepared": prepared_kg,
                    "consumed": actual_consumed,
                    "waste": actual_wastage,
                    "waste_pct": waste_pct,
                    "saved": saved_vs_prev,
                }
                st.rerun()

            if "last_waste_summary" in st.session_state:
                s = st.session_state["last_waste_summary"]
                if s["saved"] >= 0:
                    st.success(
                        f"**Updated:** {s['label']} — Waste: **{s['waste']} kg ({s['waste_pct']}%)** | "
                        f"Saved vs Previous: **{s['saved']} kg** (≈ ₹ {int(s['saved'] * 120):,})"
                    )
                else:
                    st.warning(
                        f"**Updated:** {s['label']} — Waste: **{s['waste']} kg ({s['waste_pct']}%)** | "
                        f"Excess Waste vs Previous: **{abs(s['saved'])} kg**"
                    )

    # ---- TAB 4: WASTE & IMPACT ANALYTICS ----
    with tab4:
        df_hist = load_plans()
        if df_hist.empty:
            st.info("No analytics data yet.")
        else:
            df_chart = df_hist.sort_values("meal_date").copy()
            total_prepared = df_chart["final_prepared_kg"].fillna(0).sum()
            total_waste = df_chart["actual_wastage_kg"].fillna(0).sum()
            total_saved = compute_total_food_saved(df_chart)

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Total Prepared", f"{round(total_prepared, 1)} kg")
            k2.metric("Total Recorded Waste", f"{round(total_waste, 1)} kg")
            k3.metric("Total Food Saved", f"{total_saved} kg")
            k4.metric("CO₂ Prevented", f"{round(total_saved * 2.5, 1)} kg CO₂e")

            st.subheader("Prepared vs Actual Wastage Trend")
            chart_df = df_chart.set_index("meal_date")[["final_prepared_kg", "actual_wastage_kg"]]
            st.line_chart(chart_df)

    # ---- TAB 5: STUDENT FEEDBACK ----
    with tab5:
        fb_df = load_feedback()
        if fb_df.empty:
            st.info("No student feedback yet.")
        else:
            st.metric("Average Rating", f"{fb_df['Rating'].mean():.1f} / 5.0")
            st.dataframe(fb_df, use_container_width=True, hide_index=True)

    # ---- TAB 6: SAVED RECORDS & EXPORT ----
    with tab6:
        df_hist = load_plans()
        st.dataframe(df_hist, use_container_width=True, hide_index=True)
        if not df_hist.empty:
            csv = df_hist.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Download Meal Plans CSV",
                data=csv,
                file_name=f"canteeniq_meal_plans_{date.today()}.csv",
                mime="text/csv",
            )

    # ---- TAB 7: 100-ITEM MENU ----
    with tab7:
        st.subheader(f"Canteen Menu Catalog ({len(MENU_PROFILES)} Items)")
        cat_filter = st.selectbox("Filter by Category", ["All", "Breakfast", "Lunch", "Dinner", "Snacks", "Beverages", "Desserts"])
        rows = [
            {"#": i + 1, "Item": k, "Category": v["category"], "Est. Portion (kg/student)": v["per_student_kg"]}
            for i, (k, v) in enumerate(MENU_PROFILES.items())
            if cat_filter == "All" or v["category"] == cat_filter
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ---------------- ROUTER ----------------
query_pass = st.query_params.get("pass")
if query_pass:
    show_qr_pass_view(query_pass)
elif st.session_state.user is None:
    show_login_page()
elif st.session_state.user["role"] == "student":
    show_student_portal(st.session_state.user)
else:
    show_admin_portal(st.session_state.user)
