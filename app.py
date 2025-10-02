# app.py
import os
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, session, Response, stream_with_context, send_from_directory
from flask_cors import CORS
from config import Config
from encryption import encrypt_obj, decrypt_obj
from database import get_db_connection
from llama_cpp import Llama
from datetime import datetime, timedelta, timezone


app = Flask(__name__, static_folder="build")
app.config.from_object(Config)

CORS(app, supports_credentials=True)
MODEL_PATH = os.path.join("models", "tinyllama.gguf")
llm = Llama(
    model_path=MODEL_PATH,
    n_gpu_layers=4,
    n_threads=2,
    low_vram=True,
    backend="cuda"
)


@app.route("/auth/register", methods=["POST"])
def register():
    data = request.json
    email = data.get("email")
    password = data.get("password")  # ⚠️ TODO: hash in production

    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email=%s", (email,))
    if cur.fetchone():
        cur.close()
        conn.close()
        return jsonify({"error": "User already exists"}), 400

    cur.execute(
        "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id",
        (email, password)
    )
    user_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()

    # Set session
    session['user_id'] = str(user_id)
    session.permanent = True
    return jsonify({"message": "Registration successful", "user_id": user_id})


@app.route("/auth/login", methods=["POST"])
def login():
    data = request.json
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, password_hash FROM users WHERE email=%s", (email,))
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return jsonify({"error": "User not found"}), 404

    user_id, stored_password = row
    if password != stored_password:
        cur.close()
        conn.close()
        return jsonify({"error": "Incorrect password"}), 401

    cur.close()
    conn.close()

    # Set session
    session['user_id'] = str(user_id)
    session.permanent = True
    return jsonify({"message": "Login successful", "user_id": user_id})


@app.route("/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"})


@app.route("/chat/start", methods=["POST"])
def start_session():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db_connection()
    cur = conn.cursor()
    started_at = datetime.utcnow()
    expires_at = started_at + timedelta(minutes=60)

    cur.execute(
        "INSERT INTO chat_sessions (user_id, started_at, expires_at) VALUES (%s, %s, %s) RETURNING id",
        (session['user_id'], started_at, expires_at)
    )
    session_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()

    session['chat_session_id'] = session_id
    return jsonify({"session_id": session_id, "expires_at": expires_at.isoformat()})


# ---------------------------
# Chat Streaming Endpoint
# ---------------------------
@app.route("/chat", methods=["POST"])
def chat():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.json
    user_message = data.get("message", "").strip()
    if not user_message:
        return jsonify({"error": "Message is required"}), 400

    conn = get_db_connection()
    cur = conn.cursor()

    # Check if session is still valid
    cur.execute("SELECT created_at FROM users WHERE id = %s", (session['user_id'],))
    row = cur.fetchone()
    conn.close()

    if not row:
        return jsonify({"error": "User not found"}), 401

    now = datetime.now(timezone.utc)
    session_start = row[0]
    if now - session_start > timedelta(minutes=60):
        session.clear()
        return jsonify({"error": "Session expired"}), 401

    try:
        # Call model for a single reliable response
        result = llm.create_completion(
            prompt=user_message,
            max_tokens=300,
            temperature=0.7,
            top_p=0.9
        )
        bot_reply = result["choices"][0]["text"].strip()
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({"reply": bot_reply})


# ---------------------------
# Retrieve Chat History
# ---------------------------
@app.route("/chat/history", methods=["GET"])
def history():
    if "user_id" not in session or "chat_session_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    session_id = session['chat_session_id']
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT content FROM conversations WHERE session_id=%s ORDER BY id ASC",
        (session_id,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    messages = [decrypt_obj(row[0])['text'] for row in rows]
    return jsonify({"history": messages})


# ---------------------------
# Serve React Frontend
# ---------------------------
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path != "" and os.path.exists(os.path.join("build", path)):
        return send_from_directory("build", path)
    return send_from_directory("build", "index.html")


# ---------------------------
# Run Flask App
# ---------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
