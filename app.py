import streamlit as st
import pandas as pd
import sqlite3
import hashlib
import socket
import urllib.parse
from datetime import date, datetime, time, timedelta
from sklearn.linear_model import LinearRegression

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="Smart Food Waste Management | AI Suite",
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
    .alert-box {
        background-color: #fff3cd;
        border-left: 5px solid #ffc107;
        padding: 0.8rem 1rem;
        border-radius: 6px;
        color: #664d03;
    }
    .token-card {
        background: #f0fdf4;
        border: 2px dashed #2d6a4f;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin-top: 0.8rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------- CONFIG ----------------
DB_FILE = "food_waste.db"
ADMIN_SECRET_CODE = "ADMIN2026"

MENU_PROFILES = {
    "Standard Veg (Rice, Dal, Curry)": {
        "per_student_kg": 0.21,
        "split": {"Rice": 0.50, "Dal / Sambar": 0.25, "Curry": 0.25},
        "popularity": 4.2,
    },
    "Special Meal / Biryani": {
        "per_student_kg": 0.25,
        "split": {"Biryani / Flavored Rice": 0.70, "Raita / Salan": 0.30},
        "popularity": 4.8,
    },
    "North Indian (Chapati, Curry, Rice)": {
        "per_student_kg": 0.20,
        "split": {"Chapati Dough": 0.40, "Curry": 0.35, "Rice": 0.25},
        "popularity": 4.0,
    },
    "Light Meal / Tiffin": {
        "per_student_kg": 0.16,
        "split": {"Main Tiffin": 0.65, "Chutney / Sambar": 0.35},
        "popularity": 3.8,
    },
}

RAW_RATIOS = {
    "Standard Veg (Rice, Dal, Curry)": {
        "Raw Rice": 0.19,
        "Toor Dal": 0.06,
        "Vegetables": 0.18,
        "Cooking Oil": 0.02,
    },
    "Special Meal / Biryani": {
        "Basmati Rice": 0.24,
        "Vegetables / Protein": 0.22,
        "Ghee / Oil": 0.04,
        "Curd / Spices": 0.08,
    },
    "North Indian (Chapati, Curry, Rice)": {
        "Wheat Flour (Atta)": 0.18,
        "Raw Rice": 0.10,
        "Vegetables": 0.16,
        "Cooking Oil": 0.03,
    },
    "Light Meal / Tiffin": {
        "Tiffin Batter / Flour": 0.30,
        "Chutney / Dal Base": 0.12,
        "Oil": 0.02,
    },
}

MEAL_MULTIPLIER = {
    "Breakfast": 0.80,
    "Lunch": 1.00,
    "Dinner": 0.90,
}

CUTOFF_TIMES = {
    "Breakfast": time(21, 0),
    "Lunch": time(9, 30),
    "Dinner": time(16, 30),
}

WASTE_REASONS = [
    "Accurate Estimation (Minimal Leftover)",
    "Sudden Student Absence / Exam Prep",
    "Over-Prepared Buffer",
    "Taste / Portion Feedback",
    "Weather / Rainy Day Drop",
]

# ---------------- NETWORK HELPER ----------------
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
    port = st.get_option("server.port") or 8501
    host_ip = get_local_ip()
    return f"http://{host_ip}:{port}"

# ---------------- DATABASE & AUTH ----------------
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def seed_demo_data(c):
    plan_count = c.execute("SELECT COUNT(*) FROM meal_plans").fetchone()[0]
    if plan_count == 0:
        today = date.today()
        demo_plans = [
            (-6, "Lunch", "Standard Veg (Rice, Dal, Curry)", 240, 52.0, 55.0, 11.5, 45.2, 9.8, "Over-Prepared Buffer", "Baseline week start"),
            (-5, "Dinner", "North Indian (Chapati, Curry, Rice)", 210, 39.0, 42.0, 9.8, 34.4, 7.6, "Sudden Student Absence / Exam Prep", "Midterm prep"),
            (-4, "Breakfast", "Light Meal / Tiffin", 190, 25.0, 26.5, 7.6, 22.1, 4.4, "Accurate Estimation (Minimal Leftover)", "Smooth service"),
            (-3, "Lunch", "Special Meal / Biryani", 260, 64.0, 65.0, 6.2, 61.5, 3.5, "Accurate Estimation (Minimal Leftover)", "High demand"),
            (-2, "Dinner", "Standard Veg (Rice, Dal, Curry)", 220, 42.0, 43.0, 4.4, 39.8, 3.2, "Accurate Estimation (Minimal Leftover)", "RSVP aligned"),
            (-1, "Breakfast", "Light Meal / Tiffin", 175, 22.5, 23.0, 3.5, 20.4, 2.6, "Weather / Rainy Day Drop", "Light rain"),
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
            ("student", str(today - timedelta(days=3)), "Special Meal / Biryani", 5, "Great portion and taste!"),
            ("student", str(today - timedelta(days=2)), "Standard Veg (Rice, Dal, Curry)", 4, "Dal was good, slightly less salt needed."),
            ("student", str(today - timedelta(days=1)), "Light Meal / Tiffin", 4, "Hot chutney made a big difference."),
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
            role TEXT
        )
        """
    )
    default_users = [
        ("admin", hash_password("admin123"), "Canteen Admin", "admin"),
        ("student", hash_password("student123"), "Demo Student", "student"),
    ]
    for u in default_users:
        c.execute(
            "INSERT OR IGNORE INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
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
    existing_cols = [row[1] for row in c.execute("PRAGMA table_info(meal_plans)").fetchall()]
    for col, col_type in [
        ("actual_consumed_kg", "REAL"),
        ("actual_wastage_kg", "REAL"),
        ("waste_reason", "TEXT"),
        ("staff_notes", "TEXT"),
    ]:
        if col not in existing_cols:
            c.execute(f"ALTER TABLE meal_plans ADD COLUMN {col} {col_type}")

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
            UNIQUE(username, meal_date, meal_type)
        )
        """
    )
    rsvp_cols = [row[1] for row in c.execute("PRAGMA table_info(student_rsvps)").fetchall()]
    if "served" not in rsvp_cols:
        c.execute("ALTER TABLE student_rsvps ADD COLUMN served INTEGER DEFAULT 0")
    if "served_at" not in rsvp_cols:
        c.execute("ALTER TABLE student_rsvps ADD COLUMN served_at TEXT")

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

def authenticate(username, password, role):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "SELECT username, full_name, role FROM users WHERE username=? AND password_hash=? AND role=?",
        (username.strip(), hash_password(password), role),
    )
    user = c.fetchone()
    conn.close()
    return user

def register_user(username, password, full_name, role="student"):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
            (username.strip(), hash_password(password), full_name.strip(), role),
        )
        conn.commit()
        return True, f"{role.capitalize()} account created! You can now log in."
    except sqlite3.IntegrityError:
        return False, "That username already exists. Try another one."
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

def save_rsvp(username, meal_date, meal_type, attending):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO student_rsvps (username, meal_date, meal_type, attending, served, served_at)
        VALUES (?, ?, ?, ?, 0, NULL)
        ON CONFLICT(username, meal_date, meal_type)
        DO UPDATE SET attending=excluded.attending
        """,
        (username, str(meal_date), meal_type, attending),
    )
    conn.commit()
    conn.close()

def get_user_rsvp(username, meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(
        "SELECT attending, served, served_at FROM student_rsvps WHERE username=? AND meal_date=? AND meal_type=?",
        (username, str(meal_date), meal_type),
    )
    row = c.fetchone()
    conn.close()
    return row  # (attending, served, served_at) or None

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
    return row  # (menu_name, final_prepared_kg) or None

def get_student_name(username):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT full_name FROM users WHERE username=?", (username,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else username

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

def load_rsvp_list(meal_date, meal_type):
    conn = sqlite3.connect(DB_FILE)
    query = """
        SELECT u.full_name AS Student_Name, r.username AS Username, r.attending AS Status,
               CASE WHEN r.served=1 THEN 'Served' ELSE 'Pending' END AS Meal_Status
        FROM student_rsvps r
        LEFT JOIN users u ON r.username = u.username
        WHERE r.meal_date = ? AND r.meal_type = ?
        ORDER BY r.attending DESC, u.full_name ASC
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
    df = pd.read_sql_query("SELECT * FROM student_feedback ORDER BY id DESC", conn)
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

    expected_students = live_rsvp

    return (
        expected_students,
        live_rsvp,
        round(prev_consumption, 1),
        round(prev_wastage, 1),
        day_label,
        day_factor,
    )

def predict_food_ml(expected_students, meal_type, day_factor, menu_factor, previous_consumption):
    df = load_plans()
    baseline_est = expected_students * menu_factor * day_factor * MEAL_MULTIPLIER[meal_type]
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
    parts = pass_token.split("|")
    if len(parts) != 4 or parts[0] != "PASS":
        st.error("Invalid QR Meal Pass.")
        if st.button("Go to App"):
            st.query_params.clear()
            st.rerun()
        return

    _, username, meal_date_str, meal_type = parts
    student_name = get_student_name(username)
    rsvp = get_user_rsvp(username, meal_date_str, meal_type)
    planned = get_planned_menu(meal_date_str, meal_type)
    menu_name = planned[0] if planned else "Standard Veg (Rice, Dal, Curry)"

    st.markdown(
        """
        <div class="main-header">
            <h1>🎟️ Canteen Meal Pass Verification</h1>
            <p>Scanned QR Meal Details</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not rsvp or rsvp[0] != "Yes":
        st.error(f"No confirmed booking found for **{student_name}** ({meal_type} on {meal_date_str}).")
    else:
        attending, served, served_at = rsvp
        st.success(f"Confirmed Booking — **{student_name}**")
        c1, c2, c3 = st.columns(3)
        c1.metric("Meal Session", meal_type)
        c2.metric("Date", meal_date_str)
        c3.metric("Status", "Served" if served else "Valid Pass")

        st.info(f"**Planned Menu:** {menu_name}")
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

# ---------------- LOGIN & SIGN UP PAGE ----------------
def show_login_page():
    st.markdown(
        """
        <div class="main-header">
            <h1>Smart Food Waste Management System</h1>
            <p>Login or Sign Up as a Student or Admin / Kitchen Staff to continue</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_mid, col_right = st.columns([1, 1.4, 1])
    with col_mid:
        auth_tab1, auth_tab2 = st.tabs(["🔐 Login", "🆕 Sign Up"])

        with auth_tab1:
            role_choice = st.radio(
                "Select Portal",
                ["Student", "Admin / Kitchen Staff"],
                horizontal=True,
                key="login_role",
            )
            role_key = "student" if role_choice == "Student" else "admin"

            username = st.text_input("Username", key="login_user")
            password = st.text_input("Password", type="password", key="login_pass")

            if st.button("Login", type="primary", use_container_width=True):
                user = authenticate(username, password, role_key)
                if user:
                    st.session_state.user = {
                        "username": user[0],
                        "full_name": user[1],
                        "role": user[2],
                    }
                    st.rerun()
                else:
                    st.error("Invalid username, password, or selected portal.")

            if role_choice == "Student":
                st.caption("New student? Switch to the **Sign Up** tab to create your account.")

        with auth_tab2:
            st.subheader("Create New Account")
            reg_role = st.radio(
                "Account Type",
                ["Student", "Admin / Kitchen Staff"],
                horizontal=True,
                key="reg_role",
            )
            new_name = st.text_input("Full Name", key="reg_name")
            new_user = st.text_input("Choose Username", key="reg_user")
            new_pass = st.text_input("Choose Password", type="password", key="reg_pass")

            admin_code = ""
            if reg_role == "Admin / Kitchen Staff":
                admin_code = st.text_input(
                    "Admin Secret Code",
                    type="password",
                    help="Required to verify authorized kitchen/admin staff.",
                    key="reg_admin_code",
                )

            if st.button("Register Account", use_container_width=True):
                if not (new_name and new_user and len(new_pass) >= 4):
                    st.warning("Fill all fields (password must be at least 4 characters).")
                elif reg_role == "Admin / Kitchen Staff" and admin_code != ADMIN_SECRET_CODE:
                    st.error("Invalid Admin Secret Code! Contact the canteen head.")
                else:
                    role_key = "admin" if reg_role == "Admin / Kitchen Staff" else "student"
                    ok, msg = register_user(new_user, new_pass, new_name, role_key)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

# ---------------- STUDENT PORTAL ----------------
def show_student_portal():
    user = st.session_state.user
    st.markdown(
        f"""
        <div class="main-header">
            <h1>Student Meal Portal</h1>
            <p>Welcome, {user['full_name']}! Confirm your meal attendance & help reduce food waste.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.success(f"Logged in as **{user['full_name']}** (Student)")
    if st.sidebar.button("🚪 Logout", use_container_width=True):
        st.session_state.user = None
        st.rerun()

    tab_rsvp, tab_fb, tab_impact = st.tabs(
        ["✅ Confirm Meal Attendance", "⭐ Rate Menu & Feedback", "🌱 Campus Impact"]
    )

    with tab_rsvp:
        st.subheader("Will you eat at the canteen/hostel?")
        r_date = st.date_input("Select Date", date.today(), key="rsvp_date")
        r_meal = st.selectbox("Select Meal", ["Breakfast", "Lunch", "Dinner"], key="rsvp_meal")

        now_time = datetime.now().time()
        cutoff_passed = (r_date == date.today() and now_time > CUTOFF_TIMES[r_meal])
        if cutoff_passed:
            st.warning(
                f"⏰ RSVP cutoff passed for today's **{r_meal}** ({CUTOFF_TIMES[r_meal].strftime('%I:%M %p')}). "
                "Please select tomorrow or another meal."
            )

        existing_rsvp = get_user_rsvp(user["username"], r_date, r_meal)
        existing_status = existing_rsvp[0] if existing_rsvp else None
        default_idx = 1 if existing_status == "No" else 0
        attending = st.radio("Your Attendance:", ["Yes", "No"], index=default_idx, horizontal=True)

        if st.button("Submit Attendance RSVP", type="primary", disabled=cutoff_passed):
            save_rsvp(user["username"], r_date, r_meal, attending)
            if attending == "Yes":
                st.success(f"Confirmed! We've counted you for **{r_meal}** on **{r_date}**.")
            else:
                st.info(
                    f"Thanks for letting us know you'll skip **{r_meal}** on **{r_date}**—this helps prevent food waste!"
                )
            st.rerun()

        current_rsvp = get_user_rsvp(user["username"], r_date, r_meal)
        if current_rsvp and current_rsvp[0] == "Yes":
            token_payload = f"PASS|{user['username']}|{r_date}|{r_meal}"
            scan_url = f"{get_app_base_url()}/?pass=" + urllib.parse.quote(token_payload)
            qr_url = "https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=" + urllib.parse.quote(scan_url)
            planned = get_planned_menu(r_date, r_meal)
            menu_label = planned[0] if planned else "Standard Veg (Rice, Dal, Curry)"

            st.markdown(
                f"""
                <div class="token-card">
                    <strong>🎟️ Digital Meal Pass (Verified)</strong><br>
                    Student: <b>{user['full_name']}</b> | Meal: <b>{r_meal}</b> | Date: <b>{r_date}</b><br>
                    Planned Menu: <b>{menu_label}</b><br>
                    Scan URL: <code>{scan_url}</code>
                </div>
                """,
                unsafe_allow_html=True,
            )
            try:
                st.image(qr_url, caption="Scan QR with phone camera (same Wi-Fi as PC) to view meal details")
            except Exception:
                st.caption("QR image unavailable offline — open the Scan URL above.")

        live_count = get_rsvp_count(r_date, r_meal)
        st.metric(f"Students Confirmed for {r_meal} ({r_date})", f"{live_count} student(s)")

    with tab_fb:
        st.subheader("Share Your Food Feedback")
        fb_date = st.date_input("Meal Date", date.today(), key="fb_date")
        fb_menu = st.selectbox("Menu Item", list(MENU_PROFILES.keys()), key="fb_menu")
        fb_rating = st.slider("Rate Taste & Quality", 1, 5, 4)
        fb_comment = st.text_area("Suggestions (e.g., less salt, more curry, liked biryani)")

        if st.button("Submit Feedback", type="primary"):
            save_feedback(user["username"], fb_date, fb_menu, fb_rating, fb_comment)
            st.success("Thank you! Your feedback has been sent to the canteen admin.")

    with tab_impact:
        st.subheader("Our Hostel Sustainability Impact")
        df_hist = load_plans()
        if df_hist.empty:
            st.info("Impact numbers will appear once kitchen plans are logged.")
        else:
            total_saved = round(
                (df_hist["prev_wastage_kg"].fillna(0) - df_hist["actual_wastage_kg"].fillna(df_hist["final_prepared_kg"] * 0.05)).clip(lower=0).sum(),
                1,
            )
            c1, c2, c3 = st.columns(3)
            c1.metric("Food Saved", f"{total_saved} kg")
            c2.metric("CO₂ Prevented", f"{round(total_saved * 2.5, 1)} kg CO₂e")
            c3.metric("Meals Saved", f"~{int(total_saved / 0.35)} meals")

# ---------------- ADMIN PORTAL ----------------
def show_admin_portal():
    user = st.session_state.user
    st.markdown(
        f"""
        <div class="main-header">
            <h1>Smart Food Waste Management — Admin Suite</h1>
            <p>Welcome, {user['full_name']} | Automated AI Prediction, Live Student Bookings & Analytics</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.success(f"Logged in as **{user['full_name']}** (Admin)")
    if st.sidebar.button("🚪 Logout", use_container_width=True):
        st.session_state.user = None
        st.rerun()

    st.sidebar.markdown("---")
    st.sidebar.header("AI Meal Selection")
    selected_date = st.sidebar.date_input("Meal Date", date.today())
    meal_type = st.sidebar.selectbox("Meal Session", ["Lunch", "Dinner", "Breakfast"])
    menu_type = st.sidebar.selectbox("Planned Menu", list(MENU_PROFILES.keys()))

    (
        expected_students,
        live_rsvp,
        previous_consumption,
        previous_wastage,
        weather_event,
        day_factor,
    ) = auto_fetch_ai_inputs(selected_date, meal_type, menu_type)

    st.sidebar.info(
        f"**AI Auto-Fetched Inputs:**\n"
        f"- Live RSVPs: **{live_rsvp}**\n"
        f"- Day Type: **{weather_event}**\n"
        f"- Past Avg Consumption: **{previous_consumption} kg**\n"
        f"- Past Avg Wastage: **{previous_wastage} kg**"
    )

    profile = MENU_PROFILES[menu_type]
    predicted_food_kg, model_status = predict_food_ml(
        expected_students, meal_type, day_factor, profile["per_student_kg"], previous_consumption
    )
    target_wastage_kg = round(predicted_food_kg * 0.05, 2)
    estimated_savings_kg = round(max(previous_wastage - target_wastage_kg, 0.0), 1)
    estimated_cost_saved = int(estimated_savings_kg * 120)
    co2_prevented_kg = round(estimated_savings_kg * 2.5, 1)
    meals_saved = int(estimated_savings_kg / 0.35) if estimated_savings_kg > 0 else 0

    tab1, tab_bookings, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "📊 Live AI Prediction",
            "🧑‍🎓 Student Bookings",
            "📝 Log Actual Usage",
            "📈 Waste & Impact Analytics",
            "💬 Student Feedback",
            "🗂️ Saved Records & Export",
        ]
    )

    with tab1:
        st.caption(f"Prediction Engine: **{model_status}**")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("AI Expected Students", f"{expected_students}", delta=f"{live_rsvp} RSVP'd")
        c2.metric("AI Predicted Food", f"{predicted_food_kg} kg")
        c3.metric("Target Wastage Limit", f"< {target_wastage_kg} kg", delta=f"-{estimated_savings_kg} kg vs prev")
        c4.metric("Est. Daily Savings", f"₹ {estimated_cost_saved:,}")

        s1, s2, s3 = st.columns(3)
        s1.metric("CO₂ Emissions Prevented", f"{co2_prevented_kg} kg CO₂e")
        s2.metric("Equivalent Meals Saved", f"~{meals_saved} meals")
        s3.metric("Menu Popularity Score", f"{profile['popularity']} / 5.0 ⭐")

        st.markdown("---")
        left_col, right_col = st.columns([1.25, 1])

        with left_col:
            st.subheader("Recommended Preparation Breakdown")
            breakdown_rows = [
                {
                    "Food Item": item,
                    "Share (%)": f"{int(ratio * 100)}%",
                    "Recommended Qty (kg)": round(predicted_food_kg * ratio, 2),
                }
                for item, ratio in profile["split"].items()
            ]
            st.dataframe(pd.DataFrame(breakdown_rows), use_container_width=True, hide_index=True)

            st.subheader("Raw Grocery / Ingredient Estimate")
            raw_rows = [
                {"Ingredient": item, "Est. Raw Qty (kg/L)": round(predicted_food_kg * ratio, 2)}
                for item, ratio in RAW_RATIOS[menu_type].items()
            ]
            st.dataframe(pd.DataFrame(raw_rows), use_container_width=True, hide_index=True)

            st.subheader("Kitchen Staff Review & Final Approval")
            if predicted_food_kg > 0:
                adjusted_food = st.slider(
                    "Adjust final quantity to prepare (kg):",
                    min_value=max(0.1, round(predicted_food_kg * 0.5, 1)),
                    max_value=max(1.0, round(predicted_food_kg * 1.5, 1)),
                    value=float(predicted_food_kg),
                    step=0.1,
                )
            else:
                adjusted_food = 0.0
                st.info("No students have booked for this meal yet.")

            staff_notes = st.text_input("Optional Kitchen Notes:")

            if st.button("✅ Confirm & Save Meal Plan to Database", type="primary", use_container_width=True, disabled=(predicted_food_kg == 0)):
                save_plan(
                    selected_date,
                    meal_type,
                    menu_type,
                    expected_students,
                    predicted_food_kg,
                    adjusted_food,
                    previous_wastage,
                    staff_notes,
                )
                st.success(f"Saved! Prepare **{adjusted_food} kg** for **{expected_students} student(s)** ({meal_type}, {selected_date}).")

            sheet_text = (
                f"SMART FOOD MANAGER - KITCHEN PREPARATION SHEET\n"
                f"Date: {selected_date} | Session: {meal_type}\n"
                f"Menu: {menu_type} | Day Type: {weather_event}\n"
                f"AI Expected Students: {expected_students} (Live RSVPs: {live_rsvp})\n"
                f"AI Predicted: {predicted_food_kg} kg | Final Approved: {adjusted_food} kg\n"
                f"Target Wastage Limit: Below {target_wastage_kg} kg\n"
                f"Notes: {staff_notes or 'None'}\n"
            )
            st.download_button(
                "🖨️ Download Kitchen Sheet (.txt)",
                data=sheet_text,
                file_name=f"kitchen_plan_{selected_date}_{meal_type}.txt",
                mime="text/plain",
            )

        with right_col:
            st.subheader("Wastage Comparison")
            comp_df = pd.DataFrame(
                {
                    "Category": ["Past Avg Wastage", "Today's Target Limit"],
                    "Quantity (kg)": [previous_wastage, target_wastage_kg],
                }
            )
            st.bar_chart(comp_df, x="Category", y="Quantity (kg)", color="#2d6a4f")
            if previous_wastage >= 8.0:
                st.markdown(
                    f"""
                    <div class="alert-box">
                        <strong>♻️ Surplus Redistribution Alert:</strong> Past average wastage was <b>{previous_wastage} kg</b>.
                        If leftover food exceeds <b>5 kg</b> today, notify local NGO/food-bank partners.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with tab_bookings:
        st.subheader(f"Student Meal Bookings — {meal_type} ({selected_date})")
        df_rsvp = load_rsvp_list(selected_date, meal_type)

        if df_rsvp.empty:
            st.info("No students have booked/responded for this meal yet.")
        else:
            yes_count = (df_rsvp["Status"] == "Yes").sum()
            no_count = (df_rsvp["Status"] == "No").sum()

            b1, b2, b3 = st.columns(3)
            b1.metric("Confirmed (Yes)", f"{yes_count}")
            b2.metric("Skipped (No)", f"{no_count}")
            b3.metric("Total Responses", f"{len(df_rsvp)}")

            st.dataframe(df_rsvp, use_container_width=True, hide_index=True)

    with tab2:
        st.subheader("Post-Meal Feedback Loop (Log Actual Consumption)")
        df_plans = load_plans()
        if df_plans.empty:
            st.warning("No saved meal plans yet. Confirm a plan in the **Live AI Prediction** tab first.")
        else:
            options = {
                f"ID #{row['id']} | {row['meal_date']} ({row['meal_type']}) - {row['menu_name']} [{row['final_prepared_kg']} kg]": row["id"]
                for _, row in df_plans.iterrows()
            }
            chosen_label = st.selectbox("Select Meal Plan to Update", list(options.keys()))
            chosen_id = options[chosen_label]
            selected_row = df_plans[df_plans["id"] == chosen_id].iloc[0]

            col_a, col_b = st.columns(2)
            with col_a:
                actual_consumed = st.number_input(
                    "Actual Food Consumed (kg)",
                    min_value=0.0,
                    max_value=float(selected_row["final_prepared_kg"]) + 50.0,
                    value=float(selected_row["final_prepared_kg"] * 0.92),
                    step=0.1,
                )
            with col_b:
                actual_wastage = round(max(float(selected_row["final_prepared_kg"]) - actual_consumed, 0.0), 2)
                st.metric("Calculated Leftover / Wastage", f"{actual_wastage} kg")

            default_reason_idx = (
                WASTE_REASONS.index(selected_row["waste_reason"])
                if pd.notna(selected_row["waste_reason"]) and selected_row["waste_reason"] in WASTE_REASONS
                else 0
            )
            waste_reason = st.selectbox("Primary Reason for Waste (Design Thinking Root Cause)", WASTE_REASONS, index=default_reason_idx)

            if st.button("💾 Save Actual Usage Data", type="primary"):
                update_actuals(int(chosen_id), actual_consumed, actual_wastage, waste_reason)
                st.success(f"Updated Plan #{chosen_id}: Consumed **{actual_consumed} kg**, Wastage **{actual_wastage} kg** ({waste_reason}).")

    with tab3:
        st.subheader("Waste Reduction & Sustainability Analytics")
        df_hist = load_plans()
        if df_hist.empty:
            st.info("No records available yet.")
        else:
            total_saved_est = round(
                (df_hist["prev_wastage_kg"].fillna(0) - df_hist["actual_wastage_kg"].fillna(df_hist["final_prepared_kg"] * 0.05)).clip(lower=0).sum(),
                1,
            )
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Plans Logged", len(df_hist))
            m2.metric("Est. Cumulative Food Saved", f"{total_saved_est} kg")
            m3.metric("Est. Total Cost Saved", f"₹ {int(total_saved_est * 120):,}")

            st.markdown("#### Prepared vs. AI Predicted (kg)")
            st.bar_chart(df_hist.head(12), x="meal_date", y=["ai_predicted_kg", "final_prepared_kg"])

            waste_by_menu = (
                df_hist.dropna(subset=["actual_wastage_kg"])
                .groupby("menu_name", as_index=False)["actual_wastage_kg"]
                .mean()
            )
            if not waste_by_menu.empty:
                st.markdown("#### Average Actual Wastage by Menu (kg)")
                st.bar_chart(waste_by_menu, x="menu_name", y="actual_wastage_kg")

            reason_counts = (
                df_hist.dropna(subset=["waste_reason"])
                .groupby("waste_reason", as_index=False)["id"]
                .count()
                .rename(columns={"id": "Occurrences"})
            )
            if not reason_counts.empty:
                st.markdown("#### Root Causes of Food Waste")
                st.dataframe(reason_counts, use_container_width=True, hide_index=True)

    with tab4:
        st.subheader("Student Menu Ratings & Comments")
        df_fb = load_feedback()
        if df_fb.empty:
            st.info("No student feedback submitted yet.")
        else:
            st.metric("Average Student Rating", f"{round(df_fb['rating'].mean(), 2)} / 5.0 ⭐")
            st.dataframe(df_fb, use_container_width=True, hide_index=True)

    with tab5:
        st.subheader("Saved Meal Plans (SQLite Database)")
        df_all = load_plans()
        if df_all.empty:
            st.info("No saved plans yet.")
        else:
            filter_meal = st.multiselect(
                "Filter by Meal Session:",
                options=["Breakfast", "Lunch", "Dinner"],
                default=["Breakfast", "Lunch", "Dinner"],
            )
            filtered_df = df_all[df_all["meal_type"].isin(filter_meal)]
            st.dataframe(filtered_df, use_container_width=True, hide_index=True)
            csv = filtered_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Download Filtered Report as CSV",
                data=csv,
                file_name="food_waste_report.csv",
                mime="text/csv",
            )

# ---------------- ROUTER ----------------
qr_pass = st.query_params.get("pass")
if qr_pass:
    show_qr_pass_view(qr_pass)
elif st.session_state.user is None:
    show_login_page()
elif st.session_state.user["role"] == "student":
    show_student_portal()
else:
    show_admin_portal()
