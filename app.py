import streamlit as st
import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime

APP_DIR = Path(__file__).parent
UPLOAD_DIR = APP_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
DB_PATH = APP_DIR / "campusconnect.db"

st.set_page_config(page_title="CampusConnect", page_icon="🎓", layout="wide")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            name TEXT NOT NULL,
            roll_no TEXT,
            branch TEXT,
            year TEXT,
            section TEXT,
            email TEXT,
            phone TEXT,
            photo_path TEXT,
            created_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS notices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
        admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()
        if not admin:
            conn.execute(
                "INSERT INTO users (username,password_hash,role,name,created_at) VALUES (?,?,?,?,?)",
                ("admin", hash_password("admin123"), "admin", "CampusConnect Admin", datetime.now().isoformat(timespec="minutes"))
            )

def save_photo(uploaded_file, prefix):
    if uploaded_file is None:
        return None
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix not in [".jpg", ".jpeg", ".png"]:
        st.error("कृपया JPG, JPEG या PNG फोटो अपलोड करें।")
        return None
    safe_name = f"{prefix}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}{suffix}"
    destination = UPLOAD_DIR / safe_name
    destination.write_bytes(uploaded_file.getbuffer())
    return str(destination)

def login_user(username, password):
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE username=?", (username.strip(),)).fetchone()
    if row and row["password_hash"] == hash_password(password):
        return dict(row)
    return None

def get_students():
    with db() as conn:
        return conn.execute("SELECT * FROM users WHERE role='student' ORDER BY name").fetchall()

def get_notices():
    with db() as conn:
        return conn.execute("SELECT * FROM notices ORDER BY id DESC").fetchall()

init_db()

if "user" not in st.session_state:
    st.session_state.user = None

def logout():
    st.session_state.user = None
    st.rerun()

st.title("🎓 CampusConnect")
st.caption("Smart College Management Portal | Student • Teacher • Admin")

if st.session_state.user is None:
    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("एक ही जगह पर कॉलेज की जरूरी सुविधाएँ")
        st.write("Student profiles, notices, photo uploads और academic information के लिए एक सरल पोर्टल।")
        st.markdown("""
        - 👨‍🎓 Student profile और personal details
        - 🖼️ Student और event photo upload
        - 📢 College notices
        - 🛡️ Admin dashboard और student management
        """)
    with right:
        st.subheader("Login")
        role_hint = st.selectbox("आप कौन हैं?", ["Student", "Admin"])
        username = st.text_input("Username / Roll Number")
        password = st.text_input("Password", type="password")
        if st.button("Login", type="primary", use_container_width=True):
            user = login_user(username, password)
            expected = "admin" if role_hint == "Admin" else "student"
            if user and user["role"] == expected:
                st.session_state.user = user
                st.rerun()
            else:
                st.error("Login details गलत हैं या इस account का role मेल नहीं खाता।")
        st.info("Demo Admin Login: username `admin` | password `admin123`. पहली बार लॉगिन के बाद इसे बदलने की सुविधा अगले संस्करण में जोड़ी जा सकती है।")
    st.stop()

user = st.session_state.user
with st.sidebar:
    st.success(f"Logged in: {user['name']}")
    st.caption(f"Role: {user['role'].title()}")
    if st.button("Logout", use_container_width=True):
        logout()

if user["role"] == "admin":
    st.header("🛡️ Admin Dashboard")
    students = get_students()
    notices = get_notices()
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Students", len(students))
    c2.metric("Total Notices", len(notices))
    c3.metric("Portal Role", "Administrator")

    tab1, tab2, tab3 = st.tabs(["➕ Add Student", "👥 Manage Students", "📢 Notices"])
    with tab1:
        st.subheader("Create Student Account")
        with st.form("add_student_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("Student Full Name *")
                roll = st.text_input("Roll Number / Username *")
                branch = st.selectbox("Branch", ["CSE", "AIML", "IT", "ECE", "Electrical", "Mechanical", "Civil", "Other"])
                year = st.selectbox("Year", ["First Year", "Second Year", "Third Year", "Final Year"])
            with col2:
                section = st.text_input("Section", placeholder="A")
                email = st.text_input("Email")
                phone = st.text_input("Phone")
                student_password = st.text_input("Temporary Password *", type="password")
            photo = st.file_uploader("Upload Student Photo (JPG/PNG)", type=["jpg", "jpeg", "png"], key="student_photo")
            submitted = st.form_submit_button("Create Student", type="primary")
            if submitted:
                if not name.strip() or not roll.strip() or not student_password:
                    st.error("Name, Roll Number और Password जरूरी हैं।")
                else:
                    photo_path = save_photo(photo, "student")
                    try:
                        with db() as conn:
                            conn.execute("""INSERT INTO users
                                (username,password_hash,role,name,roll_no,branch,year,section,email,phone,photo_path,created_at)
                                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                                (roll.strip(), hash_password(student_password), "student", name.strip(), roll.strip(),
                                 branch, year, section.strip(), email.strip(), phone.strip(), photo_path,
                                 datetime.now().isoformat(timespec="minutes")))
                        st.success(f"{name} का Student Account बन गया। Login username: {roll}")
                    except sqlite3.IntegrityError:
                        st.error("यह Roll Number / Username पहले से मौजूद है।")
    with tab2:
        st.subheader("Student Directory")
        if students:
            search = st.text_input("Search by name or roll number")
            filtered = [s for s in students if search.lower() in (s["name"] + " " + (s["roll_no"] or "")).lower()]
            st.write(f"Showing {len(filtered)} student(s)")
            for s in filtered:
                with st.expander(f"{s['name']} — {s['roll_no']}"):
                    a, b = st.columns([1, 3])
                    with a:
                        if s["photo_path"] and Path(s["photo_path"]).exists():
                            st.image(s["photo_path"], width=130)
                        else:
                            st.caption("No photo uploaded")
                    with b:
                        st.write(f"**Branch:** {s['branch'] or '-'}")
                        st.write(f"**Year:** {s['year'] or '-'} | **Section:** {s['section'] or '-'}")
                        st.write(f"**Email:** {s['email'] or '-'}")
                        st.write(f"**Phone:** {s['phone'] or '-'}")
                        if st.button("Delete Student", key=f"del_{s['id']}"):
                            with db() as conn:
                                conn.execute("DELETE FROM users WHERE id=? AND role='student'", (s["id"],))
                            st.warning("Student account deleted.")
                            st.rerun()
        else:
            st.info("अभी कोई Student account नहीं है। Add Student टैब से पहला student बनाइए।")
    with tab3:
        st.subheader("Publish College Notice")
        with st.form("notice_form", clear_on_submit=True):
            title = st.text_input("Notice Title")
            message = st.text_area("Notice Details", height=120)
            publish = st.form_submit_button("Publish Notice", type="primary")
            if publish:
                if title.strip() and message.strip():
                    with db() as conn:
                        conn.execute("INSERT INTO notices (title,message,created_at) VALUES (?,?,?)",
                                     (title.strip(), message.strip(), datetime.now().isoformat(timespec="minutes")))
                    st.success("Notice published.")
                    st.rerun()
                else:
                    st.error("Title और details दोनों भरें।")
        st.markdown("#### Published Notices")
        for n in get_notices():
            with st.expander(n["title"]):
                st.write(n["message"])
                st.caption(n["created_at"])
                if st.button("Delete Notice", key=f"notice_{n['id']}"):
                    with db() as conn:
                        conn.execute("DELETE FROM notices WHERE id=?", (n["id"],))
                    st.rerun()

elif user["role"] == "student":
    st.header("👨‍🎓 Student Dashboard")
    col1, col2 = st.columns([1, 2])
    with col1:
        if user["photo_path"] and Path(user["photo_path"]).exists():
            st.image(user["photo_path"], width=190)
        else:
            st.info("आपकी profile photo अभी उपलब्ध नहीं है। Admin से upload करवाएँ।")
    with col2:
        st.subheader(user["name"])
        st.write(f"**Roll Number:** {user['roll_no'] or user['username']}")
        st.write(f"**Branch:** {user['branch'] or '-'}")
        st.write(f"**Year:** {user['year'] or '-'}")
        st.write(f"**Section:** {user['section'] or '-'}")
        st.write(f"**Email:** {user['email'] or '-'}")
        st.write(f"**Phone:** {user['phone'] or '-'}")
    st.divider()
    st.subheader("📢 College Notice Board")
    notices = get_notices()
    if notices:
        for n in notices:
            with st.expander(f"{n['title']}  ·  {n['created_at']}"):
                st.write(n["message"])
    else:
        st.info("अभी कोई notice प्रकाशित नहीं हुआ है।")
    st.subheader("📚 Student Services")
    st.write("इस शुरुआती संस्करण में Student अपनी profile और notices देख सकता है। अगले चरण में Notes, Assignments, Attendance, Timetable और Quiz modules जोड़े जा सकते हैं।")

st.divider()
st.caption("CampusConnect is a student project prototype. Use sample data for demonstrations; do not upload sensitive personal information.")
