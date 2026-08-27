import streamlit as st
import pandas as pd
import cv2
import face_recognition
import numpy as np
from datetime import datetime
import os
from sklearn.neighbors import BallTree
import time
import sqlite3

# ─────────────── 1. Enhanced Blue Theme Styling ───────────────
def local_css():
    st.markdown("""
    <style>
        :root {
            --primary: #1e3a8a;
            --secondary: #3b82f6;
            --accent: #60a5fa;
            --background: #f8fafc;
            --text: #1e293b;
            --success: #10b981;
            --warning: #f59e0b;
            --error: #ef4444;
        }
        
        .stApp {
            background-color: var(--background);
            color: var(--text);
        }
        
        .stButton>button {
            background-color: var(--primary);
            color: white;
            border-radius: 8px;
            font-weight: 500;
            padding: 0.5rem 1rem;
            border: none;
            transition: all 0.3s ease;
        }
        
        .stButton>button:hover {
            background-color: #1e40af;
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(30, 58, 138, 0.2);
        }
        
        .stImage>img {
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
            border: 2px solid var(--accent);
        }
        
        .sidebar .sidebar-content {
            background-color: var(--primary);
            color: white;
        }
        
        .st-bb {
            background-color: var(--background);
        }
        
        .st-at {
            background-color: var(--accent);
        }
        
        .st-af {
            background-color: var(--background);
        }
        
        h1, h2, h3, h4, h5, h6 {
            color: var(--primary);
        }
        
        .stAlert {
            border-radius: 8px;
        }
        
        .stSuccess {
            background-color: rgba(16, 185, 129, 0.1);
            border-left: 4px solid var(--success);
        }
        
        .stWarning {
            background-color: rgba(245, 158, 11, 0.1);
            border-left: 4px solid var(--warning);
        }
        
        .stError {
            background-color: rgba(239, 68, 68, 0.1);
            border-left: 4px solid var(--error);
        }
        
        .css-1aumxhk {
            background-color: var(--primary);
            color: white;
        }
        
        .css-1v3fvcr {
            background-color: var(--background);
        }
        
        .css-1q8dd3e {
            border: 1px solid var(--accent);
        }
    </style>
    """, unsafe_allow_html=True)

# ─────────────── 2. DB Connection ───────────────
def create_connection():
    conn = sqlite3.connect("attendance.db", check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


import sqlite3
def init_db():
    conn = create_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        department TEXT,
        dob TEXT,
        phone TEXT,
        email TEXT,
        gender TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        date TEXT,
        login TEXT,
        logout TEXT,
        hours_worked TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    conn.commit()
    conn.close()



def add_hours_worked_column_if_missing():
    try:
        conn = create_connection()
        cursor = conn.cursor()

        # Check existing columns in attendance table
        cursor.execute("PRAGMA table_info(attendance)")
        columns = [column[1] for column in cursor.fetchall()]

        # If hours_worked column does not exist, add it
        if "hours_worked" not in columns:
            cursor.execute("ALTER TABLE attendance ADD COLUMN hours_worked TEXT")
            conn.commit()

    except Exception as e:
        st.error(f"Column Check Error: {e}")

    finally:
        conn.close()

# ─────────────── 3. User + Image Management ───────────────
def get_or_create_user(user_id: int, name: str, department: str):
    try:
        conn = create_connection()
        cursor = conn.cursor()

        # Check if user already exists
        cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not cursor.fetchone():
            cursor.execute(
                "INSERT INTO users (id, name, department) VALUES (?, ?, ?)",
                (user_id, name, department)
            )
            conn.commit()

    except Exception as e:
        st.error(f"User Creation Error: {e}")

    finally:
        conn.close()

@st.cache_resource(show_spinner=False)
def load_images_and_encodings():
    images, names, ids = [], [], []
    os.makedirs("Training_images", exist_ok=True)

    for filename in os.listdir('Training_images'):
        path = os.path.join('Training_images', filename)
        img = cv2.imread(path)
        if img is not None:
            base = os.path.splitext(filename)[0]
            parts = base.split('_')
            if len(parts) == 3:
                try:
                    uid = int(parts[0])
                    uname, dept = parts[1], parts[2]
                    get_or_create_user(uid, uname, dept)
                    ids.append(uid)
                    names.append(uname)
                    images.append(img)
                except ValueError:
                    continue

    encodeListKnown = findEncodings(images)

    # ✅ Use BallTree for faster nearest-neighbor face matching
    tree = BallTree(encodeListKnown, metric='euclidean') if encodeListKnown else None

    return images, names, ids, encodeListKnown, tree

def findEncodings(images):
    encodeList = []
    for img in images:
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        encodings = face_recognition.face_encodings(rgb_img)
        if encodings:
            encodeList.append(encodings[0])
    return encodeList

from sklearn.neighbors import BallTree

# ─────────────── 4. Mark Attendance ───────────────
def mark_attendance_db(user_id: int, name: str):
    try:
        now = datetime.now()
        date_str = now.strftime('%Y-%m-%d')
        time_str = now.strftime('%H:%M:%S')

        conn = create_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, login, logout FROM attendance 
            WHERE user_id = ? AND date = ?
        """, (user_id, date_str))

        sessions = cursor.fetchall()

        completed_sessions = [s for s in sessions if s[2] is not None]
        ongoing_session = next((s for s in sessions if s[2] is None), None)

        if ongoing_session:
            login_time = datetime.strptime(
                f"{date_str} {ongoing_session[1]}",
                "%Y-%m-%d %H:%M:%S"
            )
            diff = (now - login_time).total_seconds()

            if diff >= 60:
                hours_worked = str(now - login_time).split('.')[0]

                cursor.execute("""
                    UPDATE attendance 
                    SET logout = ?, hours_worked = ?
                    WHERE id = ?
                """, (time_str, hours_worked, ongoing_session[0]))

                conn.commit()
                return f"🔁 {name} logged out at {time_str} (worked {hours_worked})", "green"
            else:
                return f"⏱️ {name} just logged in {int(diff)}s ago", "yellow"

        else:
            if len(completed_sessions) >= 2:
                return f"❌ {name} already completed 2 sessions today", "red"

            if len(completed_sessions) == 1:
                last_logout = datetime.strptime(
                    f"{date_str} {completed_sessions[0][2]}",
                    "%Y-%m-%d %H:%M:%S"
                )
                since_logout = (now - last_logout).total_seconds()

                if since_logout < 60:
                    return f"🕒 Wait {int(60 - since_logout)}s before next login", "orange"

            cursor.execute("""
                INSERT INTO attendance (user_id, date, login) 
                VALUES (?, ?, ?)
            """, (user_id, date_str, time_str))

            conn.commit()
            return f"✅ {name} logged in at {time_str}", "green"

    except Exception as e:
        return f"❌ Error: {e}", "red"

    finally:
        conn.close()

# ─────────────── 5. Attendance Tab ───────────────
def attendance_tab(images, classNames, userIDs, encodeListKnown, tree):
    import cv2
    import numpy as np
    import face_recognition
    import time

    st.header("📸 Face Recognition Attendance", divider='blue')
    
    with st.expander("ℹ️ Instructions"):
        st.markdown("""
        - Click **Start Webcam** to begin face detection
        - Look directly at the camera and blink to verify liveness
        - The system will automatically mark your attendance
        - Click **Stop Webcam** when finished
        """)

    if 'start_camera' not in st.session_state:
        st.session_state.start_camera = False

    # Load eye detector
    eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')

    col1, col2 = st.columns(2)
    with col1:
        if st.button("📷 Start Webcam", type="primary"):
            st.session_state.start_camera = True
    with col2:
        if st.button("🛑 Stop Webcam", type="secondary"):
            st.session_state.start_camera = False

    status = st.empty()
    stframe = st.empty()

    blink_detected = False
    eye_frame_counter = 0

    if st.session_state.start_camera:
        cap = cv2.VideoCapture(0)
        try:
            while st.session_state.start_camera:
                ret, frame = cap.read()
                if not ret:
                    st.error("❌ Camera not available.")
                    break

                small = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
                rgb_small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_recognition.face_locations(rgb_small)
                encodings = face_recognition.face_encodings(rgb_small, faces)

                eyes = eye_cascade.detectMultiScale(gray, 1.1, 5)

                if len(eyes) > 0:
                    eye_frame_counter += 1
                else:
                    if eye_frame_counter > 2:
                        blink_detected = True
                    eye_frame_counter = 0

                for encodeFace, faceLoc in zip(encodings, faces):
                    if not blink_detected:
                        status.warning("⚠️ Please blink to verify liveness.")
                        continue

                    dist, ind = tree.query([encodeFace], k=1)
                    if dist[0][0] < 0.5:
                        matchIndex = ind[0][0]
                        name = classNames[matchIndex].upper()
                        user_id = userIDs[matchIndex]
                        msg, color = mark_attendance_db(user_id, name)
                        if color == "green":
                            status.success(msg)
                        elif color == "yellow":
                            status.warning(msg)
                        else:
                            status.error(msg)

                        y1, x2, y2, x1 = [v * 4 for v in faceLoc]
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                        cv2.putText(frame, f"{user_id} - {name}", (x1, y1 - 10),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

                cv2.putText(frame, "👁️ Blink to verify", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

                stframe.image(frame, channels="BGR", use_container_width=True)
                time.sleep(0.05)
        finally:
            cap.release()
            cv2.destroyAllWindows()

# ─────────────── 6. Main ───────────────
# ─────────────── 6. Main ───────────────
def main():
    st.set_page_config(
        "Face Recognition Attendance System", 
        layout="wide", 
        page_icon="👥",
        initial_sidebar_state="expanded"
    )
    local_css()
    init_db()
    add_hours_worked_column_if_missing()

    # ⚠️ Must now unpack BallTree from the loader
    images, names, ids, encodings, tree = load_images_and_encodings()

    # Updated Navigation Section with light blue background
    st.sidebar.markdown("""
    <style>
        [data-testid=stSidebar] {
            background-color: #e6f2ff !important;
        }
        .sidebar .sidebar-content {
            background-color: #e6f2ff;
        }
    </style>
    """, unsafe_allow_html=True)

    st.sidebar.title("🔍 Navigation")
    st.sidebar.markdown("---")
    
    # Create navigation options with proper styling
    nav_options = {
        "Attendance": "📋",
    }
    
    # Display as clean text options with light blue theme
    selected = st.sidebar.radio(
        "Menu",
        options=list(nav_options.keys()),
        format_func=lambda x: f"{nav_options[x]} {x}",
        label_visibility="collapsed"
    )
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("""
    <style>
        .st-eb {
            padding: 0.5rem;
        }
        .stRadio [role=radiogroup] {
            gap: 0.5rem;
        }
        .stRadio [class*="st-"] {
            color: #1a3a8a;
            padding: 0.5rem 1rem;
            border-radius: 0.5rem;
            transition: all 0.2s;
            background-color: rgba(255,255,255,0.7);
        }
        .stRadio [class*="st-"]:hover {
            background-color: rgba(255,255,255,0.9);
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
        }
        .stRadio [aria-checked="true"] {
            background-color: #3b82f6 !important;
            color: white !important;
            font-weight: 500;
            box-shadow: 0 2px 8px rgba(59,130,246,0.3);
        }
        .stSidebar .stMarkdown h1 {
            color: #1a3a8a;
        }
        .stSidebar hr {
            border-color: #c4d8ff;
            margin: 1rem 0;
        }
    </style>
    """, unsafe_allow_html=True)

    if selected == "Attendance":
        attendance_tab(images, names, ids, encodings, tree)


if __name__ == "__main__":
    main()