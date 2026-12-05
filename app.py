from flask import Flask, jsonify, request
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


# データを取得する関数
def getdata(apisetting):

    response = requests.get(
        TARGET_URL,
        params=apisetting,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=20
    )

    response.raise_for_status()

    json_data = response.json()

    listdata = json_data["data"]

    return listdata


@app.route("/")
def home():
    return "Python Server is Running!"


@app.route("/api/hello")
def hello():
    return jsonify({
        "message": "Pythonとの接続に成功しました！",
        "status": "success"
    })


@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:

        # HTMLからテキストを受信
        data = request.get_json()
        text = data.get("text", "")

        print("HTMLから受信:", text)

        # APIに送信するパラメータ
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

        # totalCountを取得するためのパラメータ
        firstparams = params.copy()
        firstparams["_limit"] = 100

        response = requests.get(
            TARGET_URL,
            params=firstparams,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20
        )

        response.raise_for_status()

        json_data = response.json()

        totalcount = json_data["meta"]["totalCount"]

        print("総検索件数:", totalcount)

        # 全データを保存するリスト
        offcount = 0
        totallistdata = []

        # 100件ずつ取得
        while offcount < totalcount:

            params["_offset"] = offcount

            listdata = getdata(params)

            totallistdata.extend(listdata)

            offcount += 100

            print("取得済み:", len(totallistdata))

        # HTMLにデータを送信
        return jsonify({
            "received_text": text,
            "status": "success",
            "totalcount": totalcount,
            "listdata": totallistdata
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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
