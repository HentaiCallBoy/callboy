
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
import time

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


# APIからデータを取得する関数
# 429エラーの場合は待機して再試行
def getdata(apisetting):

    for attempt in range(6):

        response = requests.get(
            TARGET_URL,
            params=apisetting,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30
        )

        if response.status_code == 429:

            retry_after = response.headers.get("Retry-After")

            if retry_after and retry_after.isdigit():
                wait_time = int(retry_after)
            else:
                wait_time = 5 * (2 ** attempt)

            print(
                "429エラー",
                "offset:", apisetting["_offset"],
                "待機:", wait_time, "秒"
            )

            time.sleep(wait_time)
            continue

        response.raise_for_status()

        return response.json()["data"]

    raise Exception(
        f"429エラーが続いたため取得を中断: offset={apisetting['_offset']}"
    )


# APIパラメータを作成
def getparams(text):

    return {
        "q": text,
        "targets": "tags",
        "fields": "viewCounter,commentCounter",
        "filters[viewCounter][gte]": 10,
        "_sort": "-commentCounter",
        "_offset": 0,
        "_limit": 100,
        "_context": "apiguide"
    }


# 1000件のデータを取得
def get1000data(text, offset,bool):

    totallistdata = []

    for i in range(0, 1000, 100):

        params = getparams(text)
        params["_offset"] = offset + i

        listdata = getdata(params)

        totallistdata.extend(listdata)

        print(
            "取得 offset:", offset + i,
            "取得件数:", len(listdata),
            "ボタン:", bool
        )

        if len(listdata) < 100:
            break

        # APIへの連続アクセスを避ける
        time.sleep(2)

    return totallistdata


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
        radio = data.get("radio")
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


# データを取得
@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:
        data = request.get_json()

        text = data.get("text", "")
        offset = int(data.get("offset", 0))
        radio = data.get("radio")
        listdata = get1000data(text, offset,radio)

        # 再生数とコメント数だけに変換
        result = [
            [
                item["viewCounter"],
                item["commentCounter"]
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
