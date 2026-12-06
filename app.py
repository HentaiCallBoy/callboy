
from flask import Flask, jsonify, request
from flask_cors import CORS
from niconicoapi import getdata
import requests
import json
import os
import traceback

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


# JSONファイル名を作成
def get_filename(text):
    return f"{text}.json"


# JSONデータを保存
def save_data(listdata, text):

    filename = get_filename(text)

    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            olddata = json.load(f)
    else:
        olddata = []

    olddata.extend(listdata)

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(olddata, f, ensure_ascii=False)

    print("保存先:", os.path.abspath(filename))
    print("保存件数:", len(olddata))


# JSONデータを読み込む
def load_data(text):

    filename = get_filename(text)

    if os.path.exists(filename):

        with open(filename, "r", encoding="utf-8") as f:
            listdata = json.load(f)

        print("JSON読み込み:", filename)
        print("読み込み件数:", len(listdata))

        return listdata

    print("JSONファイルなし:", filename)

    return None


# APIパラメータを作成
def getparams(text, radio):

    sort = "-viewCounter" if radio else "-commentCounter"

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
        "_sort": sort,
        "_offset": 0,
        "_limit": 100,
        "_context": "apiguide"
    }


# 500件のデータをAPIから取得
def get500data(text, offset, radio):

    params = getparams(text, radio)

    results = getdata(params, offset)

    listdata = []

    for batch in results:
        listdata.extend(batch)

    return listdata


# データをHTML用に変換
def format_data(listdata):

    return [
        [
            item["viewCounter"],
            item["commentCounter"],
            item["mylistCounter"],
            item["likeCounter"],
            item["lengthSeconds"],
            item["startTime"],
            " ".join(item["tags"])
                if isinstance(item["tags"], list)
                else item["tags"],
            item["contentType"]
        ]
        for item in listdata
    ]


# 検索結果の総件数を取得
@app.route("/api/count", methods=["POST"])
def count():

    try:

        data = request.get_json(silent=True) or {}

        text = data.get("text", "")
        radio = data.get("radio", False)

        if not text:
            return jsonify({
                "status": "error",
                "error": "検索文字が入力されていません"
            }), 400

        params = getparams(text, radio)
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

        print("COUNT ERROR")
        traceback.print_exc()

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


# データ取得
@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:

        data = request.get_json(silent=True) or {}

        text = data.get("text", "")
        offset = int(data.get("offset", 0))
        radio = data.get("radio", False)

        if not text:
            return jsonify({
                "status": "error",
                "error": "検索文字が入力されていません"
            }), 400

        # ① JSONファイルを確認
        listdata = load_data(text)

        # ② JSONが存在する場合は全件読み込む
        if listdata is not None:

            result_data = listdata
            source = "json"

        # ③ JSONが存在しない場合はAPIから500件取得
        else:

            result_data = get500data(text, offset, radio)

            save_data(result_data, text)

            source = "api"

        # ④ HTML用に変換
        result = format_data(result_data)

        # ⑤ HTMLに返す
        return jsonify({
            "status": "success",
            "listdata": result,
            "count": len(result),
            "next_offset": offset + len(result),
            "source": source
        })

    except Exception as e:

        print("SCRAPE ERROR")
        traceback.print_exc()

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


# サーバー動作確認
@app.route("/")
def home():

    return "Python Server is Running!"


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )
