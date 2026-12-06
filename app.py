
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

# HTMLへ一度に送信する件数
BATCH_SIZE = 1000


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


# 検索結果の総件数を取得
def get_totalcount(text, radio):

    params = getparams(text, radio)
    params["_limit"] = 1

    response = requests.get(
        TARGET_URL,
        params=params,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )

    response.raise_for_status()

    return response.json()["meta"]["totalCount"]


# APIから最大2500件取得
def get_batch(text, offset, radio, request_count):

    params = getparams(text, radio)

    results = getdata(
        params,
        offset,
        request_count
    )

    listdata = []

    for batch in results:
        listdata.extend(batch)

    return listdata


# APIから全件取得してJSONに保存
def collect_all_data(text, radio, totalcount):

    listdata = load_data(text)

    if listdata is None:
        listdata = []

    current_count = len(listdata)

    print("現在の保存件数:", current_count)
    print("目標件数:", totalcount)

    while current_count < totalcount:

        remaining = totalcount - current_count

        # 25並列を維持
        request_count = min(
            25,
            (remaining + 99) // 100
        )

        print(
            f"API取得開始 offset:{current_count} "
            f"リクエスト数:{request_count}"
        )

        new_data = get_batch(
            text,
            current_count,
            radio,
            request_count
        )

        if not new_data:
            raise Exception(
                f"API取得が途中で終了しました。取得済み:{current_count}"
            )

        new_data = new_data[:remaining]

        save_data(new_data, text)

        listdata.extend(new_data)

        current_count = len(listdata)

        print(
            f"取得済み: {current_count} / {totalcount}"
        )

    return len(listdata)


# データをHTML用に変換
def format_data(listdata):

    result = []

    for item in listdata:

        tags = item.get("tags", [])

        if isinstance(tags, list):
            tags = " ".join(tags)

        result.append([
            item.get("viewCounter"),
            item.get("commentCounter"),
            item.get("mylistCounter"),
            item.get("likeCounter"),
            item.get("lengthSeconds"),
            item.get("startTime"),
            tags,
            item.get("contentType")
        ])

    return result


# 検索総件数を取得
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

        totalcount = get_totalcount(text, radio)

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


# 全件取得・JSON保存
@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:

        data = request.get_json(silent=True) or {}

        text = data.get("text", "")
        radio = data.get("radio", False)

        if not text:
            return jsonify({
                "status": "error",
                "error": "検索文字が入力されていません"
            }), 400

        totalcount = get_totalcount(text, radio)

        saved_count = collect_all_data(
            text,
            radio,
            totalcount
        )

        return jsonify({
            "status": "success",
            "totalcount": totalcount,
            "saved_count": saved_count
        })

    except Exception as e:

        print("SCRAPE ERROR")
        traceback.print_exc()

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


# JSONから1000件ずつ読み込む
@app.route("/api/file", methods=["POST"])
def read_file():

    try:

        data = request.get_json(silent=True) or {}

        text = data.get("text", "")
        offset = int(data.get("offset", 0))

        if not text:
            return jsonify({
                "status": "error",
                "error": "検索文字が入力されていません"
            }), 400

        if offset < 0:
            return jsonify({
                "status": "error",
                "error": "offsetが不正です"
            }), 400

        listdata = load_data(text)

        if listdata is None:
            return jsonify({
                "status": "error",
                "error": "JSONファイルがありません"
            }), 404

        # 指定された位置から1000件取得
        batch = listdata[offset:offset + BATCH_SIZE]

        # HTML用に変換
        result = format_data(batch)

        print(
            f"JSON送信: {offset}～{offset + len(result)} "
            f"/ {len(listdata)}"
        )

        return jsonify({
            "status": "success",
            "listdata": result,
            "count": len(result),
            "totalcount": len(listdata),
            "next_offset": offset + len(result)
        })

    except Exception as e:

        print("FILE ERROR")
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
