
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app)


# 取得するWebサイトを固定
TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search?q=%E5%88%9D%E9%9F%B3%E3%83%9F%E3%82%AF&targets=title&fields=contentId,title,viewCounter&filters[viewCounter][gte]=10000&_sort=-viewCounter&_offset=0&_limit=3&_context=apiguide"


# トップページ
@app.route("/")
def home():
    return "Python Server is Running!"


# Pythonとの接続確認
@app.route("/api/hello")
def hello():
    return jsonify({
        "message": "Pythonとの接続に成功しました！",
        "status": "success"
    })


# 計算機
@app.route("/api/calculate", methods=["POST"])
def calculate():
    try:
        data = request.get_json()

        a = float(data.get("a", 0))
        b = float(data.get("b", 0))

        return jsonify({
            "answer": a + b,
            "status": "success"
        })

    except (ValueError, TypeError, AttributeError):
        return jsonify({
            "error": "数字を正しく入力してください",
            "status": "error"
        }), 400


# Webスクレイピング
@app.route("/api/scrape")
def scrape():

    try:
        response = requests.get(
            TARGET_URL,
            headers={
                "User-Agent": "Mozilla/5.0"
            },
            timeout=20
        )

        response.raise_for_status()

        return jsonify({
            "html": response.text,
            "url": TARGET_URL,
            "status": "success"
        })

    except requests.RequestException as e:
        return jsonify({
            "error": str(e),
            "status": "error"
        }), 500


# サーバー起動
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
