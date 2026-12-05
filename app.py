
from flask import Flask, jsonify
from flask_cors import CORS

app = Flask(__name__)

# GitHub Pagesからのアクセスを許可
CORS(app)

@app.route("/")
def home():
    return "Python Server is Running!"

@app.route("/api/hello")
def hello():
    return jsonify({
        "message": "こんにちは！Pythonとの接続に成功しました！",
        "language": "Python",
        "status": "success"
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
