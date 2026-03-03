import os
import base64
import numpy as np
import cv2
import face_recognition

from flask import Flask, render_template, request, redirect, url_for
import bcrypt
from database import get_connection

app = Flask(__name__)

# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template("index.html")


# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            cursor.close()
            conn.close()
            return redirect(url_for("login"))

        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
            (name, email, hashed_password)
        )
        conn.commit()

        user_id = cursor.lastrowid

        cursor.close()
        conn.close()

        return redirect(url_for("capture_face", user_id=user_id))

    return render_template("register.html")


# ---------------- CAPTURE PAGE ----------------
@app.route("/capture/<int:user_id>")
def capture_face(user_id):
    return render_template("capture_face.html", user_id=user_id)


# ---------------- SAVE FACE ----------------
@app.route("/save_face/<int:user_id>", methods=["POST"])
def save_face(user_id):
    data = request.get_json()

    if not data or "image" not in data:
        return "No image received"

    image_data = data["image"].split(",")[1]

    img_bytes = base64.b64decode(image_data)
    np_arr = np.frombuffer(img_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    rgb_frame = frame[:, :, ::-1]
    encodings = face_recognition.face_encodings(rgb_frame)

    if len(encodings) > 0:
        encoding_str = ",".join(map(str, encodings[0]))

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET face_encoding=%s WHERE id=%s",
            (encoding_str, user_id)
        )
        conn.commit()
        cursor.close()
        conn.close()

        return "Face Registered Successfully!"

    return "No Face Detected!"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

    from datetime import datetime

@app.route("/process_attendance", methods=["POST"])
def process_attendance():
    data = request.get_json()
    image_data = data["image"].split(",")[1]

    img_bytes = base64.b64decode(image_data)
    np_arr = np.frombuffer(img_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    rgb_frame = frame[:, :, ::-1]
    unknown_encodings = face_recognition.face_encodings(rgb_frame)

    if len(unknown_encodings) == 0:
        return "No Face Detected"

    unknown_encoding = unknown_encodings[0]

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE face_encoding IS NOT NULL")
    users = cursor.fetchall()

    for user in users:
        stored_encoding = np.array(list(map(float, user["face_encoding"].split(","))))
        matches = face_recognition.compare_faces([stored_encoding], unknown_encoding)

        if matches[0]:
            today = datetime.now().date()
            now_time = datetime.now().time()

            cursor.execute(
                "INSERT INTO attendance (user_id, date, time, status) VALUES (%s, %s, %s, %s)",
                (user["id"], today, now_time, "Present")
            )
            conn.commit()
            cursor.close()
            conn.close()

            return f"Attendance Marked for {user['name']}"

    cursor.close()
    conn.close()
    return "Face Not Recognized"
from flask import session

app.secret_key = "supersecretkey"  # add below app = Flask(__name__)


# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and bcrypt.checkpw(password.encode('utf-8'), user["password"].encode('utf-8')):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect(url_for("dashboard"))
        else:
            return "Invalid Email or Password"

    return render_template("login.html")