
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app)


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

        result = a + b

        return jsonify({
            "answer": result,
            "status": "success"
        })

    except (ValueError, TypeError, AttributeError):
        return jsonify({
            "error": "数字を正しく入力してください",
            "status": "error"
        }), 400


# Webスクレイピング
# 指定したサイトのHTMLを取得する
@app.route("/api/scrape")
def scrape():

    # 取得したいWebサイト
    url = request.args.get("url", "https://www.google.com/")

    try:
        # Webサイトにアクセス
        response = requests.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0"
            },
            timeout=15
        )

        response.raise_for_status()

        # HTMLコードを取得
        html = response.text

        # HTMLコードをJSONで返す
        return jsonify({
            "html": html,
            "url": url,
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
