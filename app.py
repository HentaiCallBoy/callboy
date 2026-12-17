
from flask import Flask, jsonify, request, Response, render_template
from flask_cors import CORS
from niconicoapi import (
    get500data,
    get_api_batch,
    BATCH_SIZE,
    API_LIMIT,
    MAX_WORKERS
)
from savefunction import (
    load_data,
    save_data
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
# API取得：年ごとに分割、2500件ずつ
# GitHub読み込み：最初に1回
# GitHub保存：全年度の取得完了後に1回
#
# GitHubに既存データがある場合：
# JSONを読み込んで返すだけ。API取得はしない。
# ==================================================

@app.route("/api/stream", methods=["POST"])
def stream_data():
    try:
        data = request.get_json(silent=True) or {}
        text = data.get("text", "")
        offset = int(data.get("offset", 0))
        radio = data.get("radio", False)
        totalcount = int(data.get("totalcount", 0))
        print(f"adad{totalcount}", flush=True)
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
    def generate(text):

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

            # --------------------------------------
            # ④ GitHubに既存データがある場合
            # --------------------------------------

            if old_data is not None:

                print(
                    "GitHubに既存データあり",
                    flush=True
                )

                print(
                    "既存データ件数:",
                    len(old_data),
                    flush=True
                )

                # offset以降のデータを返す
                result_data = old_data[offset:]

                print(
                    "既存データ返却件数:",
                    len(result_data),
                    flush=True
                )

                # HTMLにデータを送信
                yield json.dumps({
                    "count": len(result_data),
                    "success": True,
                    "saved": True,
                    "total_saved": len(old_data),
                    "data": result_data
                }, ensure_ascii=False) + "\n"

                # 完了通知
                yield json.dumps({
                    "type": "done",
                    "success": True,
                    "total": len(old_data),
                    "received": len(result_data)
                }, ensure_ascii=False) + "\n"

                print(
                    "既存データの返却完了",
                    flush=True
                )

                # API取得処理には進まない
                return

            # --------------------------------------
            # ⑤ GitHubに既存データがない場合
            # --------------------------------------

            print(
                "GitHubに既存データなし",
                flush=True
            )
            savedata = []
            
            if totalcount > 20000:
                print("totalcountが20000を超えています", flush=True)
                print(
                "ニコニコAPI取得開始",
                flush=True
                )
                yield json.dumps({
                    "count": 0,
                    "success": True,
                    "message": "取得準備完了"
                }, ensure_ascii=False) + "\n"
                # --------------------------------------
                # ⑥ 取得する年を決める
                # --------------------------------------
                from datetime import datetime
                start_year = 2007
                end_year = datetime.now().year

                years = range(
                    start_year,
                    end_year + 1
                )

                # --------------------------------------
                # ⑦ 年ごとに取得する
                # --------------------------------------

                for year in years:

                    print(
                        "================================",
                        flush=True
                    )

                    print(
                        "投稿年:",
                        year,
                        flush=True
                    )

                    print(
                        "年別取得開始:",
                        year,
                        flush=True
                    )

                    year_offset = 0
                    year_count = 0

                    while True:

                        # 1回の取得リクエスト数
                        request_count = min(
                            MAX_WORKERS,
                            (BATCH_SIZE + API_LIMIT - 1)
                            // API_LIMIT
                        )

                        print(
                            "取得年:",
                            year,
                            flush=True
                        )

                        print(
                            "取得offset:",
                            year_offset,
                            flush=True
                        )

                        print(
                            "取得リクエスト数:",
                            request_count,
                            flush=True
                        )

                        # ----------------------------------
                        # ⑧ 指定した年の動画を取得
                        # ----------------------------------

                        listdataed = get_api_batch(
                            text,
                            year_offset,
                            radio,
                            request_count,
                            year
                        )

                        received = len(listdataed)

                        print(
                            "今回のAPI取得件数:",
                            received,
                            flush=True
                        )

                        # ----------------------------------
                        # ⑨ 取得できなければ次の年へ
                        # ----------------------------------

                        if received == 0:

                            print(
                                year,
                                "年の取得完了",
                                flush=True
                            )

                            break

                        # ----------------------------------
                        # ⑩ 取得データを保存用リストに追加
                        # ----------------------------------

                        savedata.extend(listdataed)

                        year_count += received
                        year_offset += received

                        changed = True

                        # ----------------------------------
                        # ⑪ 要求offset以降のデータを追加
                        # ----------------------------------

                        batch_start = len(savedata) - received

                        if batch_start + received > offset:

                            start_index = max(
                                0,
                                offset - batch_start
                            )

                            result_data.extend(
                                listdataed[start_index:]
                            )

                        count = len(result_data)

                        print(
                            year,
                            "年の取得件数:",
                            year_count,
                            flush=True
                        )

                        print(
                            "全年度の累計取得件数:",
                            len(savedata),
                            flush=True
                        )

                        # ----------------------------------
                        # ⑫ 進捗をJavaScriptに送信
                        # ----------------------------------

                        yield json.dumps({
                            "count": count,
                            "success": True,
                            "year": year,
                            "year_count": year_count,
                            "total_saved": len(savedata)
                        }, ensure_ascii=False) + "\n"

                        # ----------------------------------
                        # ⑬ offset上限の確認
                        # ----------------------------------

                        if year_offset >= 100000:

                            raise Exception(
                                f"{year}年の取得offsetが"
                                "100000に達しました。"
                                "この年は月単位などに"
                                "さらに分割する必要があります。"
                            )

                # --------------------------------------
                # ⑭ 全年度の取得完了
                # --------------------------------------

                print(
                    "全年度の取得完了",
                    flush=True
                )

                print(
                    "最終取得件数:",
                    len(savedata),
                    flush=True
                )
            else:
                _offset = 0
                _count = 0

                while True:

                    # 取得上限に達したら終了
                    if _offset >= totalcount:
                        break

                    request_count = min(
                        MAX_WORKERS,
                        (BATCH_SIZE + API_LIMIT - 1)
                        // API_LIMIT
                    )

                    print(
                        "取得offset:",
                        _offset,
                        flush=True
                    )

                    listdataed = get_api_batch(
                        text,
                        _offset,
                        radio,
                        request_count
                    )

                    received = len(listdataed)

                    print(
                        "今回のAPI取得件数:",
                        received,
                        flush=True
                    )

                    if received == 0:
                        break

                    savedata.extend(listdataed)

                    _count += received
                    _offset += received
                    changed = True

                    # offset以降のデータだけ返却
                    batch_start = len(savedata) - received

                    if batch_start + received > offset:

                        start_index = max(
                            0,
                            offset - batch_start
                        )

                        result_data.extend(
                            listdataed[start_index:]
                        )

                    count = len(result_data)

                    print(
                        "累計取得件数:",
                        len(savedata),
                        flush=True
                    )

                    # 進捗通知
                    yield json.dumps({
                        "count": count,
                        "success": True,
                        "total_saved": len(savedata)
                    }, ensure_ascii=False) + "\n"

                    if _offset >= 100000:
                        raise Exception(
                            "取得offsetが100000に達しました"
                        )

                print(
                    "全て取得完了",
                    flush=True
                )

                print(
                    "最終取得件数:",
                    len(savedata),
                    flush=True
                )


            # --------------------------------------
            # ⑮ GitHubへ1回だけ保存
            # --------------------------------------

            if changed:

                print(
                    "GitHub保存開始",
                    flush=True
                )

                yield json.dumps({
                    "count": count,
                    "success": True,
                    "saving": True
                }, ensure_ascii=False) + "\n"

                # GitHubのJSONを新規作成
                save_data(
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
                    "取得データがないため保存を省略",
                    flush=True
                )

            # --------------------------------------
            # ⑯ 最終データを送信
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

            # --------------------------------------
            # ⑰ 完了通知
            # --------------------------------------

            yield json.dumps({
                "type": "done",
                "success": True,
                "total": len(savedata),
                "received": len(result_data)
            }, ensure_ascii=False) + "\n"

            print(
                "全処理完了",
                flush=True
            )

        except Exception as e:

            print(
                "STREAM ERROR",
                flush=True
            )

            traceback.print_exc()

            yield json.dumps({
                "count": count,
                "success": False,
                "error": str(e)
            }, ensure_ascii=False) + "\n"

    # ----------------------------------------------
    # ⑱ ストリーミングレスポンス
    # ----------------------------------------------

    return Response(
        generate(text),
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
    return render_template("index.html")

# ==================================================
# サーバー起動
# ==================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )
