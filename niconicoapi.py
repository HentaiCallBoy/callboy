
import requests
import time
from concurrent.futures import ThreadPoolExecutor
import json
import os
import base64
from savefunction import (
    load_data,
    save_data,
    get_json_files,
    delete_json
)
from urllib.parse import quote
from datetime import datetime, timezone, timedelta
BATCH_SIZE = 2500
API_LIMIT = 100
MAX_WORKERS = 25



def getdata100(apisetting):

    retryable_status = [
        429,
        500,
        502,
        503,
        504
    ]

    for attempt in range(MAX_RETRIES):

        try:

            response = requests.get(
                TARGET_URL,
                params=apisetting,
                headers={
                    "User-Agent": "Mozilla/5.0"
                },
                timeout=30
            )

            # --------------------------------------
            # リトライ対象のHTTPステータス
            # --------------------------------------

            if response.status_code in retryable_status:

                retry_after = response.headers.get(
                    "Retry-After"
                )

                if retry_after and retry_after.isdigit():

                    wait_time = int(retry_after)

                else:

                    wait_time = 4 * (2 ** attempt)

                print(
                    "●"+f"HTTP {response.status_code} "
                    "●"+f"offset:{apisetting['_offset']} "
                    f"●待機:{wait_time}秒",
                    flush=True
                )

                time.sleep(wait_time)

                continue

            response.raise_for_status()

            result = response.json()

            return result.get("data", [])

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ) as e:

            wait_time = 4 * (2 ** attempt)

            print(
                f"●通信エラー "
                f"●offset:{apisetting['_offset']} "
                f"●待機:{wait_time}秒 "
                f"●詳細:{e}",
                flush=True
            )

            time.sleep(wait_time)

    raise Exception(
        f"●API取得に失敗しました: "
        f"offset={apisetting['_offset']}"
    )


# ==================================================
# APIを並列取得
# ==================================================

def getdata(
    params,
    start_offset,
    request_count=25
):

    apisettings = []

    for i in range(request_count):

        current_offset = (
            start_offset + i * API_LIMIT
        )

        # APIのoffset上限を超えない
        if current_offset >= MAX_OFFSET:
            break

        apisetting = params.copy()

        apisetting["_offset"] = current_offset

        apisettings.append(apisetting)

    if not apisettings:
        return []

    with ThreadPoolExecutor(
        max_workers=MAX_WORKERS
    ) as executor:

        results = list(
            executor.map(
                getdata100,
                apisettings
            )
        )

    return results


# ==================================================
# APIから最大2500件取得
#
# year=None  : 従来の全期間検索
# year=2020  : 2020年だけ検索
# ==================================================

def get_api_batch(
    text,
    offset,
    radio,
    request_count=25,
    year=None
):

    if offset < 0:
        raise ValueError("offsetが不正です")

    if offset >= MAX_OFFSET:
        return []

    # ----------------------------------------------
    # 並び順
    # ----------------------------------------------

    sort = (
        "-viewCounter"
        if radio
        else "-commentCounter"
    )

    # ----------------------------------------------
    # 基本検索条件
    # ----------------------------------------------

    params = {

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

        "_limit": API_LIMIT,

        "_context": "apiguide"
    }

    # ----------------------------------------------
    # 投稿年の検索条件
    # ----------------------------------------------

    if year is not None:

        params[
            "filters[startTime][gte]"
        ] = (
            f"{year}-01-01T00:00:00+09:00"
        )

        params[
            "filters[startTime][lt]"
        ] = (
            f"{year + 1}-01-01T00:00:00+09:00"
        )

    # ----------------------------------------------
    # 取得リクエスト数を調整
    # ----------------------------------------------

    remaining_requests = (
        MAX_OFFSET - offset
    ) // API_LIMIT

    request_count = min(
        request_count,
        remaining_requests
    )

    if request_count <= 0:
        return []

    # ----------------------------------------------
    # API取得
    # ----------------------------------------------

    results = getdata(
        params,
        offset,
        request_count
    )

    # ----------------------------------------------
    # 複数の結果を結合
    # ----------------------------------------------

    listdata = []

    for batch in results:

        listdata.extend(batch)

    # ----------------------------------------------
    # データ整形
    # ----------------------------------------------

    return format_data(listdata)


# ==================================================
# APIから最大2500件取得して保存
#
# 既存の /api/scrape 用
# ==================================================

def get500data(
    text,
    offset,
    radio
):

    if offset < 0:
        raise ValueError("offsetが不正です")

    # ----------------------------------------------
    # ① GitHubから既存データを読み込む
    # ----------------------------------------------

    old_data, sha = load_data(text)

    if old_data is None:
        old_data = []

    print(
        "●検索文字:",
        text,
        flush=True
    )

    print(
        "●要求offset:",
        offset,
        flush=True
    )

    print(
        "●保存済み件数:",
        len(old_data),
        flush=True
    )

    target_end = offset + BATCH_SIZE

    changed = False

    # ----------------------------------------------
    # ② 要求範囲のデータが不足している間だけ取得
    # ----------------------------------------------

    while len(old_data) < target_end:

        current_offset = len(old_data)

        remaining = (
            target_end - current_offset
        )

        request_count = min(
            MAX_WORKERS,
            (
                remaining + API_LIMIT - 1
            ) // API_LIMIT
        )

        print(
            "●ニコニコAPIから取得:",
            text,
            flush=True
        )

        print(
            "●取得offset:",
            current_offset,
            flush=True
        )

        print(
            "●取得リクエスト数:",
            request_count,
            flush=True
        )

        listdataed = get_api_batch(
            text,
            current_offset,
            radio,
            request_count
        )

        print(
            "●今回のAPI取得件数:",
            len(listdataed),
            flush=True
        )

        if not listdataed:

            print(
                "●APIからデータが返されませんでした",
                flush=True
            )

            break

        listdataed = listdataed[:remaining]

        # ------------------------------------------
        # ③ データを追加
        # ------------------------------------------

        old_data.extend(listdataed)

        changed = True

        print(
            "●現在の取得件数:",
            len(old_data),
            flush=True
        )

    # ----------------------------------------------
    # ④ GitHubへ保存
    # ----------------------------------------------

    if changed:

        old_data, sha = save_data(
            text,
            old_data,
            sha
        )

    # ----------------------------------------------
    # ⑤ 要求された範囲を返す
    # ----------------------------------------------

    result = old_data[
        offset:target_end
    ]

    print(
        "●返却件数:",
        len(result),
        flush=True
    )

    return result
