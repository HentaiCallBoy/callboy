
from flask import Flask, jsonify, request, Response
from flask_cors import CORS

from niconicoapi import get500data, load_data
from analysis import basic_statistics

import requests
import traceback
import json
# 1.Python / Flask
# 2./api/count を実行、リクエストから text と radio を取得
# 4.getparams() でAPI検索条件を作成
#       ↓
# 5._limit を 1 に設定
#       ↓
# 6.ニコニコ動画APIにリクエスト
#       ↓
# ニコニコ動画API
#       ↓
# 検索結果の総件数を取得
#       ↓
# Flaskに検索総件数を返す
#       ↓
# FlaskからJSONを返す
#       ↓
# { status, totalcount }

app = Flask(__name__)
CORS(app)

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"
def getparams(text, radio):
    sort = "-viewCounter" if radio else "-commentCounter"
    return {
        "q": text,
        "targets": "tags",
        "fields": (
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
        "_sort": sort,
        "_offset": 0,
        "_limit": 100,
        "_context": "apiguide"
    }
# 検索結果の総件数を取得、完成したから指定の範囲のコードは絶対にいじらないこと
# ここから範囲内
@app.route("/api/count", methods=["POST"])
# 2./api/count を実行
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

        print("検索総件数:", totalcount)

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
# ここまでが範囲内
# ==========================================
# データ取得（従来の方式）
# ==========================================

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

        result = get500data(
            text,
            offset,
            radio
        )
        print("======")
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


# ==========================================
# 統計分析
# ==========================================

@app.route("/api/analyze", methods=["POST"])
def analyze():

    try:
        request_data = request.get_json(silent=True) or {}

        listdata = request_data.get("data", [])

        if not listdata:
            return jsonify({
                "status": "error",
                "error": "データがありません"
            }), 400

        statistics = basic_statistics(listdata)

        return jsonify({
            "status": "success",
            "statistics": statistics
        })

    except Exception as e:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


# ==========================================
# ストリーミングでデータ取得
# ==========================================

@app.route("/api/stream", methods=["POST"])
def stream_data():

    try:
        data = request.get_json(silent=True) or {}

        text = data.get("text", "")
        offset = int(data.get("offset", 0))
        radio = data.get("radio", False)

        if not text:
            return jsonify({
                "count": 0,
                "success": False,
                "error": "検索文字が入力されていません"
            }), 400

        if offset < 0:
            return jsonify({
                "count": 0,
                "success": False,
                "error": "offsetが不正です"
            }), 400

    except (TypeError, ValueError) as e:

        return jsonify({
            "count": 0,
            "success": False,
            "error": str(e)
        }), 400

    def generate():

        count = 0
        current_offset = offset

        # 全動画データを保存するリスト
        savedata = []

        try:
            while True:

                # APIから動画データを取得
                result = get500data(
                    text,
                    current_offset,
                    radio
                )

                # 今回の取得件数
                received = len(result)

                # 累計取得件数
                count += received

                print("取得offset:", current_offset)
                print("今回の取得件数:", received)
                print("累計取得件数:", count)

                # 動画データを保存
                savedata.extend(result)

                # JavaScriptに進捗を送信
                yield json.dumps({
                    "count": count,
                    "success": True
                }, ensure_ascii=False) + "\n"

                # 取得件数が0なら終了
                if received == 0:

                    print("全データ取得完了")
                    print("最終取得件数:", len(savedata))

                    # 全動画データをHTMLに送信
                    yield json.dumps({
                        "data": savedata
                    }, ensure_ascii=False) + "\n"

                    break

                # 次の取得位置
                current_offset += received

        except Exception:

            print("STREAM ERROR")
            traceback.print_exc()

            yield json.dumps({
                "count": count,
                "success": False
            }, ensure_ascii=False) + "\n"

    return Response(
        generate(),
        content_type="application/x-ndjson; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


# ==========================================
# サーバー動作確認
# ==========================================

@app.route("/")
def home():

    return "Python Server is Running!"


# ==========================================
# サーバー起動
# ==========================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )
