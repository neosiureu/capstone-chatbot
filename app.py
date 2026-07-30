from flask import Flask, request, jsonify, render_template
import requests
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # React와 CORS 문제 방지

# ✅ 로컬에서 실행 중인 Rasa 서버 주소
RASA_URL = "http://localhost:5005/webhooks/rest/webhook"

@app.route("/")
def index():
    return "✅ Flask 중계 서버 실행 중입니다."  # React가 이 경로를 쓰지 않으면 render_template 필요 없음

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_message = data.get("message", "")
    sender_id = data.get("sender", "user")

    try:
        response = requests.post(
            RASA_URL,
            json={"sender": sender_id, "message": user_message},
            timeout=10
        )
        response.raise_for_status()
        return jsonify(response.json())

    except requests.exceptions.RequestException as e:
        print(f"[ERROR] Rasa 연결 실패: {e}")  # ✅ 에러 메시지 콘솔 출력
        return jsonify([{"text": "❌ Rasa 서버와 연결할 수 없습니다."}])

if __name__ == "__main__":
    # ✅ React (localhost:3000)에서 접근 가능하도록 설정
    app.run(host="0.0.0.0", port=8000)
