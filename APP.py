from flask import Flask, request, jsonify, send_file, session
from flask_cors import CORS
import requests
import json
import os
import time

app = Flask(__name__)
CORS(app)
app.secret_key = "secret123"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

OPENROUTER_API_KEY = "YOUR_HF_API_KEY"


users = {
    "admin": "1234"
}

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    if users.get(data.get("username")) == data.get("password"):
        session["user"] = data.get("username")
        return jsonify({"status": "success"})
    return jsonify({"status": "fail"})

@app.route("/logout")
def logout():
    session.clear()
    return jsonify({"status": "logout"})

def save_chat(q, a):
    file = os.path.join(BASE_DIR, "history.json")
    try:
        data = json.load(open(file)) if os.path.exists(file) else []
    except:
        data = []

    data.append({"q": q, "a": a})

    with open(file, "w") as f:
        json.dump(data, f, indent=2)

@app.route("/history")
def history():
    file = os.path.join(BASE_DIR, "history.json")
    if not os.path.exists(file):
        return jsonify([])
    return jsonify(json.load(open(file))[::-1])

@app.route("/")
def home():
    return send_file("index.html")

@app.route("/ask", methods=["POST"])
def ask():

    if "user" not in session:
        return jsonify({"answer": "❌ Please login first"})

    code = request.json.get("question", "").strip()

    if not code:
        return jsonify({"answer": "Paste your code first."})

    prompt = f"""
You are a strict senior programmer.

IMPORTANT:
- NEVER return empty sections
- ALWAYS fill all parts

FORMAT:

🔍 Errors:
(write all errors)

🛠 Fixed Code:
(write full corrected code)

💡 Explanation:
(write explanation clearly)

Code:
{code}
"""

    online_answer = ""
    ollama_answer = ""

    # 🔵 OPENROUTER
    try:
        res = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "meta-llama/llama-3-8b-instruct",
                "messages": [{"role": "user", "content": prompt}]
            },
            timeout=10
        )

        if res.status_code == 200:
            online_answer = res.json()["choices"][0]["message"]["content"]

    except Exception as e:
        print("OpenRouter Error:", e)

    # 🟢 OLLAMA (FINAL FIXED VERSION)
    if not online_answer:
        for attempt in range(3):
            try:
                res = requests.post(
                    "http://localhost:11434/api/chat",
                    json={
                        "model": "phi3",
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "stream": False
                    },
                    timeout=120
                )

                if res.status_code == 200:
                    data = res.json()
                    print("🔥 OLLAMA RAW:", data)

                    # 🔥 UNIVERSAL PARSER
                    ollama_answer = ""

                    if isinstance(data.get("message"), dict):
                        ollama_answer = data["message"].get("content", "")

                    elif isinstance(data.get("message"), str):
                        ollama_answer = data["message"]

                    # fallback if still empty
                    if not ollama_answer:
                        ollama_answer = str(data)

                    ollama_answer = ollama_answer.strip()

                    if len(ollama_answer) > 20:
                        break

                time.sleep(2)

            except Exception as e:
                print("Ollama Error:", e)
                time.sleep(2)

    # 🎯 FINAL OUTPUT
    if online_answer:
        final = "🧠 Online (OpenRouter)\n\n" + online_answer.strip()

    elif ollama_answer:
        final = "⚡ Offline (Ollama - phi3)\n\n" + ollama_answer

    else:
        final = """⚠️ Ollama failed.

Fix:
1. Run: ollama run phi3
2. Try again after 5 sec
"""

    if "⚠️" not in final:
        save_chat(code, final)

    return jsonify({"answer": final})


if __name__ == "__main__":
    app.run(debug=True, port=5001)