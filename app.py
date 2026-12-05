
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


def getdata(apisetting):
    response = requests.get(
        TARGET_URL,
        params=apisetting,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=20
    )
    response.raise_for_status()
    json_data = response.json()
    return json_data["data"]


def getparams(text):
    return {
        "q": text,
        "targets": "tags",
        "fields": "title,viewCounter,commentCounter",
        "filters[viewCounter][gte]": 100000,
        "_sort": "-viewCounter",
        "_offset": 0,
        "_limit": 100,
        "_context": "apiguide"
    }


# トップページ
@app.route("/")
def home():
    return "Python Server is Running!"


# 検索件数を取得
@app.route("/api/count", methods=["POST"])
def count():
    try:
        data = request.get_json()
        text = data.get("text", "")

        params = getparams(text)
        params["_limit"] = 1

        response = requests.get(
            TARGET_URL,
            params=params,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20
        )
        response.raise_for_status()

        json_data = response.json()
        totalcount = json_data["meta"]["totalCount"]

        return jsonify({
            "status": "success",
            "totalcount": totalcount
        })

    except requests.RequestException as e:
        return jsonify({"status": "error", "error": str(e)}), 500


# 動画データを取得
@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:
        data = request.get_json()

        text = data.get("text", "")
        offset = int(data.get("offset", 0))

        # HTMLに送信する件数
        send_limit = 1000

        # データ保存用リスト
        totallistdata = []

        # 100件ずつAPIから取得
        for i in range(0, send_limit, 100):

            params = {
                "q": text,
                "targets": "tags",
                "fields": "contentId,title,viewCounter,commentCounter",
                "filters[viewCounter][gte]": 0,
                "_sort": "-viewCounter",
                "_offset": offset + i,
                "_limit": 100,
                "_context": "apiguide"
            }

            listdata = getdata(params)

            totallistdata.extend(listdata)

            # 1000件に達しない場合は終了
            if len(listdata) < 100:
                break

        return jsonify({
            "status": "success",
            "listdata": totallistdata,
            "count": len(totallistdata),
            "next_offset": offset + len(totallistdata)
        })

    except requests.RequestException as e:
        return jsonify({"status": "error", "error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
