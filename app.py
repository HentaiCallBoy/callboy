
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


# 100件単位のAPI取得をまとめる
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


# データ取得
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

        # ① APIから検索総件数を取得
        totalcount = get_totalcount(text, radio)

        print("検索総件数:", totalcount)

        # ② JSONファイルを読み込む
        listdata = load_data(text)

        if listdata is None:
            listdata = []

        # ③ 取得済み件数を確認
        current_count = len(listdata)

        print("現在の保存件数:", current_count)

        # ④ 不足分をAPIから取得
        while current_count < totalcount:

            remaining = totalcount - current_count

            # 100件単位で必要なリクエスト数を計算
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

            # APIからデータが返らなければ終了
            if not new_data:
                print("APIからデータが返されませんでした")
                break

            # 総件数を超えないように調整
            new_data = new_data[:remaining]

            # JSONに追加保存
            save_data(new_data, text)

            # メモリ上のデータにも追加
            listdata.extend(new_data)

            current_count = len(listdata)

            print(
                f"取得済み: {current_count} / {totalcount}"
            )

        # ⑤ HTML用に変換
        result = format_data(listdata)

        print("HTML送信件数:", len(result))

        # ⑥ HTMLに返す
        return jsonify({
            "status": "success",
            "listdata": result,
            "count": len(result),
            "totalcount": totalcount,
            "source": "json"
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
