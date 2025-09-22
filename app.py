import streamlit as st
import sqlite3
import folium
from streamlit_folium import st_folium
from folium.plugins import LocateControl, Geocoder
import matplotlib.pyplot as plt
import speech_recognition as sr
from deep_translator import GoogleTranslator
import geocoder

# -------------------- DATABASE --------------------
def init_db():
    conn = sqlite3.connect("complaints.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS complaints
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT,
                  email TEXT,
                  category TEXT,
                  description TEXT,
                  lat REAL,
                  lng REAL,
                  officer TEXT,
                  status TEXT)''')
    conn.commit()
    conn.close()

def add_complaint(data):
    conn = sqlite3.connect("complaints.db")
    c = conn.cursor()
    c.execute("INSERT INTO complaints (name,email,category,description,lat,lng,officer,status) VALUES (?,?,?,?,?,?,?,?)",
              (data["name"], data["email"], data["category"], data["description"],
               data["lat"], data["lng"], data["officer"], data["status"]))
    conn.commit()
    conn.close()

def get_complaints():
    conn = sqlite3.connect("complaints.db")
    c = conn.cursor()
    c.execute("SELECT * FROM complaints")
    rows = c.fetchall()
    conn.close()
    return rows

def update_status(cid, status):
    conn = sqlite3.connect("complaints.db")
    c = conn.cursor()
    c.execute("UPDATE complaints SET status=? WHERE id=?", (status, cid))
    conn.commit()
    conn.close()

# -------------------- TRANSLATION --------------------
LANGUAGES = {"English": "en", "Hindi": "hi", "Marathi": "mr"}

def translate_text(text, target_lang="en"):
    try:
        if target_lang == "en":
            return text
        return GoogleTranslator(source="auto", target=target_lang).translate(text)
    except:
        return text

# -------------------- VOICE --------------------
def voice_input():
    r = sr.Recognizer()
    with sr.Microphone() as source:
        st.info("🎤 Speak now...")
        audio = r.listen(source)
    try:
        text = r.recognize_google(audio)
        return text
    except:
        return ""

# -------------------- PAGES --------------------
CATEGORY_OFFICER = {
    "Water Supply": "Officer A",
    "Electricity": "Officer B",
    "Roads": "Officer C",
    "Waste Management": "Officer D",
    "Other": "Officer E"
}

def submit_page():
    st.subheader("📝 Submit Complaint")

    lang = st.selectbox("🌐 Choose Language", list(LANGUAGES.keys()))
    lang_code = LANGUAGES[lang]

    with st.form("complaint_form"):
        name = st.text_input(translate_text("Your Name", lang_code))
        email = st.text_input(translate_text("Your Email", lang_code), value=st.session_state.user_email)
        category = st.selectbox(translate_text("Category", lang_code), list(CATEGORY_OFFICER.keys()))

        description = st.text_area(translate_text("Describe Issue", lang_code), height=120)
        if st.form_submit_button("🎤 Use Voice Input"):
            description += " " + voice_input()

        st.write(translate_text("📍 Select location (search or use my location)", lang_code))

        default_lat, default_lng = 20.5937, 78.9629
        g = geocoder.ip("me")
        if g.ok and g.latlng:
            default_lat, default_lng = g.latlng

        m = folium.Map(location=[default_lat, default_lng], zoom_start=6)
        LocateControl(auto_start=False).add_to(m)
        Geocoder(collapsed=False, add_marker=True).add_to(m)
        m.add_child(folium.LatLngPopup())
        map_data = st_folium(m, width=700, height=500)

        lat, lng = None, None
        if map_data and map_data["last_clicked"]:
            lat, lng = map_data["last_clicked"]["lat"], map_data["last_clicked"]["lng"]

        submitted = st.form_submit_button(translate_text("Submit Complaint", lang_code))
        if submitted:
            if name and description and lat and lng:
                translated_desc = translate_text(description, "en")
                add_complaint({
                    "name": name,
                    "email": email,
                    "category": category,
                    "description": translated_desc,
                    "lat": lat,
                    "lng": lng,
                    "officer": CATEGORY_OFFICER[category],
                    "status": "Pending"
                })
                st.success(translate_text("✅ Complaint submitted successfully", lang_code))
            else:
                st.error(translate_text("⚠️ Please fill all fields and select location", lang_code))


def status_page():
    st.subheader("📊 Complaint Status & Analysis")
    rows = get_complaints()

    if not rows:
        st.info("No complaints yet")
        return

    for r in rows:
        cid = r[0]
        name = r[1]
        email = r[2]
        cat = r[3]
        desc = r[4]
        lat = r[5]
        lng = r[6]
        officer = r[7]
        status = r[8] if r[8] else "Pending"   # ✅ default if None

        with st.expander(f"📌 {cat} - {status}"):
            st.write(f"👤 {name} ({email})")
            st.write(f"📄 {desc}")
            st.write(f"📍 {lat}, {lng}")
            st.write(f"👮 Officer: {officer}")

            options = ["Pending", "In Progress", "Rejected", "Completed"]
            index_value = options.index(status) if status in options else 0

            new_status = st.selectbox(
                "Update Status",
                options,
                index=index_value,
                key=f"status_{cid}"
            )

            if st.button("Update", key=f"update_{cid}"):
                update_status(cid, new_status)
                st.success("✅ Status updated")

    # -------------------------
    # Complaint Analysis Chart
    # -------------------------
    st.subheader("📈 Complaint Analysis")
    statuses = [r[8] if r[8] else "Pending" for r in rows]
    unique_statuses = ["Pending", "In Progress", "Rejected", "Completed"]
    counts = [statuses.count(s) for s in unique_statuses]

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(unique_statuses, counts, width=0.5, color="skyblue", edgecolor="black")
    ax.set_ylabel("Count")
    ax.set_title("Complaint Status Distribution")
    for i, v in enumerate(counts):
        ax.text(i, v + 0.1, str(v), ha="center", fontsize=9)  # labels on top
    st.pyplot(fig)

    # -------------------------
    # Logout Button
    # -------------------------
    if st.button("🚪 Logout"):
        st.session_state["logged_in"] = False
        st.session_state["role"] = None
        st.rerun()


# -------------------- AUTH --------------------
def login_page():
    st.title("🔐 CityServe Login")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        if email == "cityserve@gmail.com" and password == "PARTH":
            st.session_state.authenticated = True
            st.session_state.user_email = email
            st.success("✅ Login Successful")
            st.rerun()

        else:
            st.error("❌ Invalid credentials")

def main():
    init_db()
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not st.session_state.authenticated:
        login_page()
    else:
        st.sidebar.title("📌 Menu")
        choice = st.sidebar.radio("Navigate", ["Submit Complaint", "Status & Analysis", "Logout"])

        if choice == "Submit Complaint":
            submit_page()
        elif choice == "Status & Analysis":
            status_page()
        elif choice == "Logout":
            st.session_state.authenticated = False
            st.rerun()


if __name__ == "__main__":
    main()
