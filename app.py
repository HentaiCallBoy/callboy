
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app)
# 取得するWebサイトを固定
TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"
# ニコニコ動画APIに送信するパラメータ
params = {
            "q": text,
            "targets": "tags",
            "fields": "contentId,title,viewCounter,commentCounter",
            "filters[viewCounter][gte]": 0,
            "_sort": "-viewCounter",
            "_offset": 0,
            "_limit": 100,
            "_context": "apiguide"
        }
#取得する関数設定
def getdata(apisetting):
    intourl="https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"
    response = requests.get(
            TARGET_URL,
            params=apisetting,
            headers={
                "User-Agent": "Mozilla/5.0"
            },
            timeout=20
        )
    response.raise_for_status()
        json_data = response.json()
        listdata = json_data["data"]
    return listdata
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


# Webスクレイピング
@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:
        # HTMLから送信されたテキストを受信
        data = request.get_json()

        text = data.get("text", "")

        print("HTMLから受信:", text)
params = {
            "q": text,
            "targets": "tags",
            "fields": "contentId,title,viewCounter,commentCounter",
            "filters[viewCounter][gte]": 0,
            "_sort": "-viewCounter",
            "_offset": 0,
            "_limit": 100,
            "_context": "apiguide"
        }
        # HTMLにデータを送信
        return jsonify({
            "received_text": text,
            "status": "success",
            "listdata": getdata(params)
        })

    except requests.RequestException as e:

        print("通信エラー:", str(e))

        return jsonify({
            "error": str(e),
            "status": "error"
        }), 500

    except (ValueError, TypeError, AttributeError, KeyError) as e:

        print("データ処理エラー:", str(e))

        return jsonify({
            "error": str(e),
            "status": "error"
        }), 400


# サーバー起動
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
