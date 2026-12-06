
from flask import Flask, jsonify, request
from flask_cors import CORS
from niconicoapi import getdata
import requests

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


# APIパラメータを作成
def getparams(text):

    return {
        "q": text,
        "targets": "tags",
        "fields": (
    "contentId,"
    "title,"
    "viewCounter,"
    "commentCounter,"
    "mylistCounter,"
    "likeCounter,"
    "lengthSeconds,"
    "startTime,"
    "tags,"
    "contentType"
),
        "filters[viewCounter][gte]": 10,
        "_sort": "-commentCounter",
        "_offset": 0,
        "_limit": 100,
        "_context": "apiguide"
    }


# 500件のデータを取得（5並列）
def get500data(text, offset, radio):

    params = getparams(text)

    # niconicoapi.pyに並列取得を依頼
    results = getdata(params, offset)

    # 5つの取得結果を1つのリストにまとめる
    listdata = [
        item
        for batch in results
        for item in batch
    ]

    print(
        "取得 offset:", offset,
        "取得件数:", len(listdata),
        "ボタン:", radio
    )

    return listdata


# サーバー動作確認
@app.route("/")
def home():

    return "Python Server is Running!"


# 総件数を取得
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
            timeout=30
        )

        response.raise_for_status()

        json_data = response.json()
        totalcount = json_data["meta"]["totalCount"]

        return jsonify({
            "status": "success",
            "totalcount": totalcount
        })

    except Exception as e:

        print("countエラー:", repr(e))

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


# 500件ずつデータを取得
@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:
        data = request.get_json()

        text = data.get("text", "")
        offset = int(data.get("offset", 0))
        radio = data.get("radio")

        listdata = get500data(text, offset, radio)

        # 再生数とコメント数だけに変換
        result = [
            [
                item["viewCounter"],
                item["commentCounter"],
                item["mylistCounter"],
                item["likeCounter"],
                item["lengthSeconds"],
                item["startTime"],
                item["tags"],
                item["contentType"],
            ]
            for item in listdata
        ]

        return jsonify({
            "status": "success",
            "listdata": result,
            "count": len(result),
            "next_offset": offset + len(result)
        })

    except Exception as e:

        import traceback
        traceback.print_exc()

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
