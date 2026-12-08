
from flask import Flask, jsonify, request, Response
from flask_cors import CORS

from niconicoapi import (
    get500data,
    load_data,
    get_api_batch,
    save_data,
    BATCH_SIZE,
    API_LIMIT,
    MAX_WORKERS
)

from analysis import basic_statistics

import requests
import traceback
import json


app = Flask(__name__)
CORS(app)

TARGET_URL = (
    "https://snapshot.search.nicovideo.jp/"
    "api/v2/snapshot/video/contents/search"
)


# ==================================================
# API検索条件を作成
# ==================================================

def getparams(text, radio):
    sort = (
        "-viewCounter"
        if radio
        else "-commentCounter"
    )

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


# ==================================================
# 検索結果の総件数を取得
# 完成したから指定の範囲のコードは絶対にいじらないこと
# ここから範囲内
# ==================================================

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


# ==================================================
# 2500件を取得して返す
# ==================================================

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

        print("======", flush=True)
        print("取得offset:", offset, flush=True)
        print("取得件数:", len(result), flush=True)

        return jsonify({
            "status": "success",
            "listdata": result,
            "count": len(result),
            "next_offset": offset + len(result),
            "source": "api"
        })

    except Exception as e:
        print("SCRAPE ERROR", flush=True)
        traceback.print_exc()

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


# ==================================================
# 統計分析
# ==================================================

@app.route("/api/analyze", methods=["POST"])
def analyze():

    try:

        data = request.get_json(silent=True) or {}

        text = data.get("text", "")

        if not text:
            return jsonify({
                "status": "error",
                "error": "検索文字が入力されていません"
            }), 400

        # GitHubから既存データを読み込む
        savedata, sha = load_data(text)

        if savedata is None:
            savedata = []

        # Pythonで統計計算
        result = basic_statistics(savedata)

        return jsonify({
            "status": "success",
            "statistics": result
        })

    except Exception as e:

        traceback.print_exc()

        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


# ==================================================
# 全データをストリーミング取得
#
# API取得：2500件ずつ
# GitHub読み込み：最初に1回
# GitHub保存：全取得完了後に1回
# ==================================================

@app.route("/api/stream", methods=["POST"])
def stream_data():

    # ----------------------------------------------
    # ① リクエストを受け取る
    # ----------------------------------------------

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

    # ----------------------------------------------
    # ② ストリーミング処理
    # ----------------------------------------------

    def generate():

        count = 0
        savedata = []
        result_data = []
        sha = None
        changed = False

        try:

            # --------------------------------------
            # ③ GitHubから既存データを読み込む
            # --------------------------------------

            print(
                "GitHub既存データ読み込み開始:",
                text,
                flush=True
            )

            old_data, sha = load_data(text)

            if old_data is None:
                old_data = []

            savedata = old_data.copy()

            print(
                "保存済み件数:",
                len(savedata),
                flush=True
            )

            # --------------------------------------
            # ④ 既存データのうち要求範囲を取得
            # --------------------------------------

            if offset < len(savedata):

                result_data.extend(
                    savedata[offset:]
                )

            count = len(result_data)

            # 初期進捗を送信
            yield json.dumps({
                "count": count,
                "success": True
            }, ensure_ascii=False) + "\n"

            # --------------------------------------
            # ⑤ 既存データの続きから取得
            # --------------------------------------

            current_offset = len(savedata)

            while True:

                # 2500件分のリクエスト数
                request_count = min(
                    MAX_WORKERS,
                    (BATCH_SIZE + API_LIMIT - 1) // API_LIMIT
                )

                print(
                    "ニコニコAPIから取得:",
                    text,
                    flush=True
                )

                print(
                    "取得offset:",
                    current_offset,
                    flush=True
                )

                print(
                    "取得リクエスト数:",
                    request_count,
                    flush=True
                )

                # ----------------------------------
                # ⑥ APIから最大2500件取得
                # ----------------------------------

                listdataed = get_api_batch(
                    text,
                    current_offset,
                    radio,
                    request_count
                )

                received = len(listdataed)

                print(
                    "今回のAPI取得件数:",
                    received,
                    flush=True
                )

                # ----------------------------------
                # ⑦ データがなければ終了
                # ----------------------------------

                if received == 0:

                    print(
                        "全データ取得完了",
                        flush=True
                    )

                    break

                # ----------------------------------
                # ⑧ 全データ保存用リストに追加
                # ----------------------------------

                batch_start = current_offset

                savedata.extend(listdataed)

                changed = True

                # ----------------------------------
                # ⑨ 要求offset以降のデータを追加
                # ----------------------------------

                if batch_start + received > offset:

                    start_index = max(
                        0,
                        offset - batch_start
                    )

                    result_data.extend(
                        listdataed[start_index:]
                    )

                current_offset += received

                count = len(result_data)

                print(
                    "累計取得件数:",
                    count,
                    flush=True
                )

                print(
                    "現在の保存予定件数:",
                    len(savedata),
                    flush=True
                )

                # ----------------------------------
                # ⑩ 進捗をJavaScriptに送信
                # ----------------------------------

                yield json.dumps({
                    "count": count,
                    "success": True
                }, ensure_ascii=False) + "\n"

            # --------------------------------------
            # ⑪ 全取得完了後にGitHubへ保存
            # --------------------------------------

            if changed:

                print(
                    "全データ取得完了。GitHub保存開始",
                    flush=True
                )

                # 保存開始を通知
                yield json.dumps({
                    "count": count,
                    "success": True,
                    "saving": True
                }, ensure_ascii=False) + "\n"

                # GitHubへの保存は1回だけ
                savedata, sha = save_data(
                    text,
                    savedata,
                    sha
                )

                print(
                    "GitHub保存完了",
                    flush=True
                )

            else:

                print(
                    "新規取得データがないため保存を省略",
                    flush=True
                )

            # --------------------------------------
            # ⑫ 最終データを送信
            # --------------------------------------

            print(
                "最終返却件数:",
                len(result_data),
                flush=True
            )

            yield json.dumps({
                "count": len(result_data),
                "success": True,
                "saved": True,
                "data": result_data
            }, ensure_ascii=False) + "\n"

        except Exception as e:

            print("STREAM ERROR", flush=True)
            traceback.print_exc()

            yield json.dumps({
                "count": count,
                "success": False,
                "error": str(e)
            }, ensure_ascii=False) + "\n"

    # ----------------------------------------------
    # ⑬ ストリーミングレスポンス
    # ----------------------------------------------

    return Response(
        generate(),
        content_type="application/x-ndjson; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


# ==================================================
# サーバー起動確認
# ==================================================

@app.route("/")
def home():
    return "Python Server is Running!"


# ==================================================
# サーバー起動
# ==================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )
