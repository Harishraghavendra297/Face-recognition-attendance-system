import streamlit as st
import os
import pandas as pd
import sqlite3
from datetime import datetime, timedelta
import time

st.set_page_config("Admin Panel - Face System", layout="wide", page_icon="🔧")

# ────── ADMIN LOGIN ──────
USER_CREDENTIALS = {
    "harish": "admin",  # Add more if needed
}

def add_custom_blue_theme():
    st.markdown("""
        <style>
        /* App background */
        .stApp {
            background-color: #f0f6ff;
            font-family: 'Segoe UI', sans-serif;
        }

        /* Main title and headers */
        h1, h2, h3, h4 {
            color: #0d47a1;
        }

        /* Text inputs and form fields */
        input[type="text"], input[type="password"], textarea {
            background-color: #e3f2fd;
            border: 1px solid #90caf9;
            border-radius: 8px;
            padding: 0.5rem;
        }

        /* Buttons */
        button {
            background-color: #1976d2;
            color: white;
            border-radius: 10px;
            padding: 0.4rem 1.5rem;
            border: none;
            font-weight: bold;
            transition: background-color 0.3s ease;
        }
        button:hover {
            background-color: #1565c0;
            color: white;
        }

        /* Selectbox dropdowns */
        .stSelectbox > div {
            background-color: #e3f2fd !important;
        }

        /* Metric cards */
        .stMetric {
            background-color: #e3f2fd;
            border: 1px solid #64b5f6;
            padding: 10px;
            border-radius: 12px;
        }

        /* Dataframe & charts */
        .element-container:has(.stDataFrame),
        .element-container:has(.stPlotlyChart),
        .element-container:has(.stBarChart) {
            background-color: #e8f0fe;
            padding: 1rem;
            border-radius: 12px;
            margin-bottom: 1rem;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
        }
        </style>
    """, unsafe_allow_html=True)

# Call the theme early in the script
add_custom_blue_theme()

def login():
    st.markdown(
        """
        <div style="text-align:center; margin-bottom: 20px;">
            <h1 style="color:#2563eb; font-size:2.5rem">Face Recognition Attendance System</h1>
            <p style="font-size:1.2rem; color:#4b5563">Secure and automated attendance tracking</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div style="
            background-color: #ffffff;
            padding: 30px;
            border-radius: 16px;
            margin: 40px auto;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
            max-width: 1250px;
            min-height: 125px;
            text-align: center;
        ">
            <h2 style="color: #4b5563; font-size: 2.5rem; margin-bottom: 10px;">🔐 Admin Portal</h2>
            <p style="color: #4b5563; font-size: 1rem;">
                Login to manage users, view records, and monitor attendance activity.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="Enter your username")
            password = st.text_input("Password", type="password", placeholder="Enter your password")
            submitted = st.form_submit_button("Login", use_container_width=True)

            if submitted:
                if username in USER_CREDENTIALS and USER_CREDENTIALS[username] == password:
                    st.success(f"✅ Welcome, {username}!")
                    st.session_state['logged_in'] = True
                    st.session_state['username'] = username
                    st.rerun()
                else:
                    st.error("❌ Invalid credentials. Please try again.")

# ────── DB Connection ──────
def create_connection():
    conn = sqlite3.connect("attendance.db", check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

# ────── Attendance Summary ──────
def fetch_attendance_summary(date):
    try:
        conn = create_connection()
        cursor = conn.cursor()

        # Total users
        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]

        # Present users today
        cursor.execute("SELECT COUNT(DISTINCT user_id) FROM attendance WHERE date = ?", (date,))
        present_count = cursor.fetchone()[0]

        absent_count = total_users - present_count

        # Get all worked hours for that date
        cursor.execute("SELECT hours_worked FROM attendance WHERE date = ?", (date,))
        rows = cursor.fetchall()

        total_seconds = 0

        for row in rows:
            if row[0]:  # If hours_worked is not NULL
                try:
                    h, m, s = map(int, row[0].split(":"))
                    total_seconds += h * 3600 + m * 60 + s
                except:
                    continue

        total_hours = round(total_seconds / 3600, 2)

        return present_count, absent_count, total_hours

    except Exception as e:
        st.error(f"Error fetching attendance summary: {e}")
        return 0, 0, 0.0

    finally:
        conn.close()


def float_to_time_string(hours_float):
    if hours_float is None:
        return "-"
    total_seconds = int(hours_float * 3600)
    return str(timedelta(seconds=total_seconds))

def update_hours_worked():
    try:
        conn = create_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, login, logout 
            FROM attendance
            WHERE login IS NOT NULL AND logout IS NOT NULL
        """)

        rows = cursor.fetchall()

        for row in rows:
            record_id = row[0]
            login_val = row[1]
            logout_val = row[2]

            try:
                login_time = pd.to_datetime(str(login_val))
                logout_time = pd.to_datetime(str(logout_val))

                delta = logout_time - login_time
                hours = str(delta).split('.')[0]  # HH:MM:SS format

                cursor.execute(
                    "UPDATE attendance SET hours_worked = ? WHERE id = ?",
                    (hours, record_id)
                )

            except Exception as e:
                print(f"Error calculating hours for ID {record_id}: {e}")

        conn.commit()

    except Exception as e:
        st.error(f"Error updating hours_worked: {e}")

    finally:
        conn.close()

def format_time(value):
    if pd.isna(value):
        return "--"
    try:
        if isinstance(value, (datetime, time)):
            return value.strftime("%H:%M:%S")
        elif isinstance(value, timedelta):
            total_seconds = int(value.total_seconds())
            return str(timedelta(seconds=total_seconds))
        return str(value)[-8:]
    except Exception:
        return "--"

def calculate_hours(login, logout):
    if isinstance(login, datetime) and isinstance(logout, datetime):
        delta = logout - login
        return str(delta).split('.')[0]  # Format as HH:MM:SS
    return "--"

def records_tab():
    st.header("📊 Attendance Records")
    
    # DATE SELECTOR
    date_to_view = st.date_input(
        "Select Date",
        value=datetime.today(),
        min_value=datetime(1950, 1, 1)
    )
    today = date_to_view.strftime('%Y-%m-%d')

    # SUMMARY COUNTS
    present_count, absent_count, total_hours = fetch_attendance_summary(today)

    st.markdown(f"""
    <div style="padding: 1rem; margin-top: 1rem; background-color: #eff6ff; border-radius: 10px; border-left: 6px solid #3b82f6;">
        <h4 style='color:#1e40af;'>🗓️ Summary for <b>{today}</b></h4>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    col1.metric("✅ Present Today", present_count)
    col2.metric("❌ Absent Today", absent_count)
    col3.metric("⏳ Total Hours Worked", f"{total_hours} hrs")

    st.markdown("---")

    # PIE CHART
    st.subheader("🟠 Attendance Summary (Pie Chart)")
    pie_data = pd.DataFrame({
        'Status': ['Present', 'Absent'],
        'Count': [present_count, absent_count]
    })

    st.plotly_chart({
        "data": [{
            "values": pie_data['Count'],
            "labels": pie_data['Status'],
            "type": "pie",
            "marker": {"colors": ['#3b82f6', '#ef4444']},
            "textinfo": "label+percent"
        }],
        "layout": {
            "title": {"text": "Attendance Status", "x": 0.5},
            "showlegend": True
        }
    }, use_container_width=True)

    st.markdown("---")

    # 🔵 BAR CHART: HOURS WORKED (SQLite Version)
    st.subheader("🔵 Work Hours Per User")

    try:
        conn = create_connection()

        query = """
            SELECT u.id AS "User ID",
                   u.name AS Name,
                   a.hours_worked AS Hours
            FROM attendance a
            JOIN users u ON u.id = a.user_id
            WHERE a.date = ?
        """

        df_hours = pd.read_sql_query(query, conn, params=(today,))

        if not df_hours.empty:

            def convert_to_hours(x):
                if pd.isna(x):
                    return 0
                try:
                    h, m, s = map(int, x.split(":"))
                    return h + m/60 + s/3600
                except:
                    return 0

            df_hours["Hours"] = df_hours["Hours"].apply(convert_to_hours)

            df_hours = (
                df_hours
                .groupby(["User ID", "Name"])["Hours"]
                .sum()
                .reset_index()
            )

            df_hours["Hours"] = df_hours["Hours"].round(2)

            st.bar_chart(df_hours.set_index("User ID")[["Hours"]])
        else:
            st.info("No attendance records available for this date.")

    except Exception as e:
        st.error(f"Error fetching hours data: {e}")

    finally:
        conn.close()

    st.markdown("---")

    # 📂 FULL RECORDS TABLE
    st.subheader("📂 All Attendance Records")

    update_hours_worked()

    try:
        conn = create_connection()

        df_all = pd.read_sql_query("""
            SELECT 
                u.id as "User ID",
                u.name as "Name",
                u.department as "Department",
                a.date as "Date",
                a.login as "Login Time",
                a.logout as "Logout Time",
                a.hours_worked as "Hours Worked"
            FROM attendance a
            JOIN users u ON a.user_id = u.id
            WHERE a.date = ?
            ORDER BY a.id DESC
        """, conn, params=(today,))

        if not df_all.empty:

            def clean_time(x):
                if pd.isna(x):
                    return "--"
                return str(x).split('.')[0]

            df_all["Login Time"] = df_all["Login Time"].apply(clean_time)
            df_all["Logout Time"] = df_all["Logout Time"].apply(clean_time)
            df_all["Hours Worked"] = df_all["Hours Worked"].apply(clean_time)

            st.dataframe(df_all, use_container_width=True)
        else:
            st.warning(f"No attendance records found for {today}")

    except Exception as e:
        st.error(f"Database error: {e}")

    finally:
        conn.close()

    st.markdown("---")

    # ✅ PRESENT USERS
    st.subheader("✅ Present Users")

    try:
        conn = create_connection()

        df_present = pd.read_sql_query("""
            SELECT u.id AS "User ID",
                   u.name AS "Name",
                   u.department AS "Department"
            FROM attendance a
            JOIN users u ON a.user_id = u.id
            WHERE a.date = ?
        """, conn, params=(today,))

        if not df_present.empty:
            st.dataframe(df_present, use_container_width=True)
        else:
            st.info("No users marked present on this date.")

    except Exception as e:
        st.error(f"Error fetching present users: {e}")

    finally:
        conn.close()

    st.markdown("---")

    # ❌ ABSENT USERS
    st.subheader("❌ Absent Users")

    try:
        conn = create_connection()

        df_absent = pd.read_sql_query("""
            SELECT id AS "User ID",
                   name AS "Name",
                   department AS "Department"
            FROM users
            WHERE id NOT IN (
                SELECT DISTINCT user_id
                FROM attendance
                WHERE date = ?
            )
        """, conn, params=(today,))

        if not df_absent.empty:
            st.dataframe(df_absent, use_container_width=True)
        else:
            st.info("No absentees on this date.")

    except Exception as e:
        st.error(f"Error fetching absent users: {e}")

    finally:
        conn.close()


# Add this helper function if not already present
def test_db_connection():
    try:
        conn = create_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM attendance LIMIT 1")
        record = cursor.fetchone()
        if record:
            st.success("✅ Database connection successful")
            st.write("Sample record:", record)
        else:
            st.warning("⚠️ Connection worked but no records found")
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        st.error(f"❌ Database connection failed: {e}")
        return False
# ────── USER REGISTRATION ──────
def user_registration_tab():
    st.header("🧍 Register New User")

    with st.form("registration_form"):
        name = st.text_input("Name")
        department = st.text_input("Department")
        dob = st.date_input("Date of Birth", min_value=datetime(1950, 1, 1))
        phone = st.text_input("Phone Number")
        email = st.text_input("Email")
        gender = st.selectbox("Gender", ["Male", "Female", "Other"])
        uploaded_file = st.file_uploader(
            "Upload Face Image",
            type=['jpg', 'jpeg', 'png']
        )

        submitted = st.form_submit_button("Register")

        if submitted:
            if name and department and uploaded_file:
                try:
                    conn = create_connection()
                    cursor = conn.cursor()

                    # ✅ SQLite uses ? not %s
                    cursor.execute("""
                        INSERT INTO users 
                        (name, department, dob, phone, email, gender) 
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        name,
                        department,
                        dob.strftime('%Y-%m-%d'),
                        phone,
                        email,
                        gender
                    ))

                    conn.commit()
                    user_id = cursor.lastrowid

                    # Save image
                    os.makedirs("Training_images", exist_ok=True)

                    ext = uploaded_file.name.split('.')[-1]
                    img_path = f"Training_images/{user_id}_{name}_{department}.{ext}"

                    with open(img_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())

                    st.success(f"User {name} registered successfully with ID: {user_id}")

                except Exception as e:
                    st.error(f"Error registering user: {e}")

                finally:
                    conn.close()
            else:
                st.error("Please fill all required fields and upload an image.")


# ────── USER MANAGEMENT ──────
def user_management_tab():
    st.header("📝 Update or Delete Existing User")

    try:
        conn = create_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, department FROM users ORDER BY id")
        users = cursor.fetchall()
    except Exception as e:
        st.error(f"Error fetching users: {e}")
        return
    finally:
        conn.close()

    if not users:
        st.info("No users found. Please register users first.")
        return

    user_dict = {f"{u[0]} - {u[1]} ({u[2]})": u[0] for u in users}
    selected_user = st.selectbox(
        "Select User to Update or Delete",
        options=list(user_dict.keys())
    )

    if selected_user:
        user_id = user_dict[selected_user]

        try:
            conn = create_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT name, department, dob, phone, email, gender 
                FROM users 
                WHERE id = ?
            """, (user_id,))

            user_data = cursor.fetchone()

            if user_data:
                current_name, current_department, dob, phone, email, gender = user_data

                # Convert DOB properly
                if isinstance(dob, str):
                    dob = datetime.strptime(dob, "%Y-%m-%d").date()
                elif isinstance(dob, datetime):
                    dob = dob.date()

                with st.form("update_form"):

                    new_name = st.text_input("Name", value=current_name)
                    new_department = st.text_input("Department", value=current_department)
                    new_dob = st.date_input(
                        "Date of Birth",
                        value=dob,
                        min_value=datetime(1950, 1, 1)
                    )
                    new_phone = st.text_input("Phone Number", value=phone or "")
                    new_email = st.text_input("Email", value=email or "")
                    new_gender = st.selectbox(
                        "Gender",
                        ["Male", "Female", "Other"],
                        index=["Male", "Female", "Other"].index(gender)
                        if gender in ["Male", "Female", "Other"] else 0
                    )

                    uploaded_file = st.file_uploader(
                        "Upload New Face Image (optional)",
                        type=['jpg', 'jpeg', 'png']
                    )

                    col1, col2 = st.columns(2)
                    with col1:
                        update_btn = st.form_submit_button("Update User")
                    with col2:
                        delete_btn = st.form_submit_button("Delete User")

                    # ───────── UPDATE USER ─────────
                    if update_btn:
                        if new_name and new_department:
                            try:
                                cursor.execute("""
                                    UPDATE users 
                                    SET name = ?, 
                                        department = ?, 
                                        dob = ?, 
                                        phone = ?, 
                                        email = ?, 
                                        gender = ?
                                    WHERE id = ?
                                """, (
                                    new_name,
                                    new_department,
                                    new_dob.strftime("%Y-%m-%d"),
                                    new_phone,
                                    new_email,
                                    new_gender,
                                    user_id
                                ))

                                conn.commit()

                                # Rename image if exists
                                old_img_path = None
                                for ext in ['.jpg', '.jpeg', '.png']:
                                    candidate = f"Training_images/{user_id}_{current_name}_{current_department}{ext}"
                                    if os.path.exists(candidate):
                                        old_img_path = candidate
                                        break

                                ext = uploaded_file.name.split('.')[-1] if uploaded_file else 'jpg'
                                new_img_path = f"Training_images/{user_id}_{new_name}_{new_department}.{ext}"

                                if old_img_path and old_img_path != new_img_path:
                                    os.rename(old_img_path, new_img_path)

                                if uploaded_file:
                                    with open(new_img_path, "wb") as f:
                                        f.write(uploaded_file.getbuffer())

                                st.success(f"User {new_name} (ID: {user_id}) updated successfully!")

                            except Exception as e:
                                st.error(f"Error updating user: {e}")

                    # ───────── DELETE USER ─────────
                    if delete_btn:
                        try:
                            cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
                            cursor.execute("DELETE FROM attendance WHERE user_id = ?", (user_id,))
                            conn.commit()

                            # Delete image if exists
                            for ext in ['.jpg', '.jpeg', '.png']:
                                img_path = f"Training_images/{user_id}_{current_name}_{current_department}{ext}"
                                if os.path.exists(img_path):
                                    os.remove(img_path)

                            st.success(
                                f"User {current_name} (ID: {user_id}) "
                                f"and their attendance records deleted successfully!"
                            )

                            st.rerun()

                        except Exception as e:
                            st.error(f"Error deleting user: {e}")

        except Exception as e:
            st.error(f"Error in user management: {e}")

        finally:
            conn.close()

# ────── MAIN ──────
def main():
    if 'logged_in' not in st.session_state or not st.session_state['logged_in']:
        login()
        return

    st.title("🔧 Admin Panel - Face Recognition Attendance System")
    tab = st.sidebar.radio("Choose Task", ["Attendance Records", "User Management", "New User Registration"])

    if tab == "Attendance Records":
        records_tab()
    elif tab == "User Management":
        user_management_tab()
    elif tab == "New User Registration":
        user_registration_tab()
    if st.sidebar.button("🚪 Logout"):
        st.session_state.clear()
        st.rerun()

if __name__ == "__main__":
    main()