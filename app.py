
from flask import Flask, jsonify, request
from flask_cors import CORS
from niconicoapi import getdata
import requests
import json
import os

def save_data(listdata, text):
    filename = f"{text}.json"
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            olddata = json.load(f)
    else:
        olddata = []
    olddata.extend(listdata)
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(olddata, f, ensure_ascii=False)
    print("保存先:", filename)
    print("保存件数:", len(olddata))
def load_data(text):

    filename = f"{text}.json"

    if os.path.exists(filename):

        with open(filename, "r", encoding="utf-8") as f:
            listdata = json.load(f)

        print("読み込み件数:", len(listdata))
        return listdata

    else:
        print("保存データがありません:", filename)
        return None
app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


# APIパラメータを作成
def getparams(text):

    return {
        "q": text,
        "targets": "tags",
        "fields": (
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
@app.route("/api/scrape", methods=["POST"])
def scrape():
    try:
        data = request.get_json(silent=True) or {}

        text = data.get("text", "")
        offset = int(data.get("offset", 0))
        radio = data.get("radio", False)

        # ① JSONファイルがあるか確認
        listdata = load_data(text)

        # ② ファイルがなければAPI取得
        if listdata is None:
            listdata = get500data(text, offset, radio)

            # ③ 取得データを保存
            save_data(listdata, text)

        # ④ HTMLに返すデータを作成
        result = [
            [
                item["viewCounter"],
                item["commentCounter"],
                item["mylistCounter"],
                item["likeCounter"],
                item["lengthSeconds"],
                item["startTime"],
                " ".join(item["tags"]) if isinstance(item["tags"], list) else item["tags"],
                item["contentType"]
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
