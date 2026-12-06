
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


# APIからデータを取得する関数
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


# APIパラメータを作成する関数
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


# 1000件のデータを5並列で取得する関数
import time
from concurrent.futures import ThreadPoolExecutor

def get1000data(text, offset):

    totallistdata = []

    def fetch_page(i):
        params = getparams(text)
        params["_offset"] = offset + i

        # リクエスト間隔を少し空ける
        time.sleep(1)

        return getdata(params)

    offsets = range(0, 1000, 100)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = executor.map(fetch_page, offsets)

        for listdata in results:
            totallistdata.extend(listdata)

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
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500

    except (ValueError, TypeError, AttributeError, KeyError) as e:
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 400


# データを取得
@app.route("/api/scrape", methods=["POST"])
def scrape():
    try:
        data = request.get_json()

        text = data.get("text", "")
        offset = int(data.get("offset", 0))

        listdata = get1000data(text, offset)

        # viewCounterとcommentCounterだけのリストに変換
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

    except (ValueError, TypeError, AttributeError, KeyError) as e:
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
