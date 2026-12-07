
from flask import Flask, jsonify, request
from flask_cors import CORS
from niconicoapi import get500data
from analysis import basic_statistics
from niconicoapi import load_data
import requests
import traceback

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"


# APIパラメータを作成
def getparams(text, radio):

    sort = "-viewCounter" if radio else "-commentCounter"

    return {
        "q": text,
        "targets": "tags",
        "fields": ("title,"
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
# データをHTML用に変換
# 検索結果の総件数を取得
@app.route("/api/count", methods=["POST"])
def count():
    try:
        print("count")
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
        totalcount = response.json()["meta"]["totalCount"]
        print(totalcount)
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
        if offset < 0:
            return jsonify({
                "status": "error",
                "error": "offsetが不正です"
            }), 400
        # APIから2500件取得
        result = get500data(
            text,
            offset,
            radio
        )
        # HTML用に変換

        print("取得offset:", offset)
        print("取得件数:", len(result))

        return jsonify({
            "status": "success",
            "listdata": result,
            "count": len(result),
            "next_offset": offset + len(result),
            "source": "api"
        })
    except Exception as e:
        print("SCRAPE ERROR")
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500
@app.route("/api/analyze", methods=["POST"])
def analyze():
    try:
        request_data = request.get_json(silent=True) or {}
        listdata = request_data.get("data", [])
        if not listdata:
            return jsonify({ "status": "error","error": "データがありません"}), 400
        statistics = basic_statistics(listdata)
        return jsonify({"status": "success","statistics": statistics})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error","error": str(e)}), 500
# ===================================
#====================================
@app.route("/api/stream", methods=["POST"])
def stream_data():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    if not text:
        return jsonify({
            "count": 0,
            "success": False
        }), 400
    def generate():
        count = 0
        try:
            while True:
                # APIからデータを取得
                result = get500data(
                    text,
                    offset,
                    radio
                )
                # 読み込めたデータ件数
                received = len(result)
                # 累計件数を更新
                count += received
                print("取得offset:", offset)
                print("今回の取得件数:", received)
                print("累計取得件数:", count)
                # JavaScriptに件数だけ送信
                yield json.dumps({
                    "count": count,
                    "success": True
                }) + "\n"
                # 次の取得位置
                offset += received
                # データがなければ終了
                if received == 0:
                    break
        except Exception:
            traceback.print_exc()
            yield json.dumps({
                "count": count,
                "success": False
            }) + "\n"
    return Response(
        generate(),
        content_type="application/x-ndjson; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )

# サーバー動作確認
@app.route("/")
def home():

    return "Python Server is Running!"


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )
