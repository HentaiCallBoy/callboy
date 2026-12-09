
import requests
import time
from concurrent.futures import ThreadPoolExecutor
import json
import os
import base64
from urllib.parse import quote
from datetime import datetime, timezone, timedelta


# ==================================================
# 基本設定
# ==================================================

TARGET_URL = (
    "https://snapshot.search.nicovideo.jp/"
    "api/v2/snapshot/video/contents/search"
)


# ==================================================
# GitHub設定
# ==================================================

GITHUB_OWNER = os.environ.get("GITHUB_OWNER")
GITHUB_REPO = os.environ.get("GITHUB_REPO")
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")

GITHUB_API = (
    f"https://api.github.com/repos/"
    f"{GITHUB_OWNER}/{GITHUB_REPO}/contents/data"
)


# ==================================================
# 取得設定
# ==================================================

BATCH_SIZE = 2500
API_LIMIT = 100

# 同時アクセス数を抑制
MAX_WORKERS = 25

# APIのoffset上限
MAX_OFFSET = 100000

# リトライ回数
MAX_RETRIES = 6


# ==================================================
# GitHub APIヘッダー
# ==================================================

def github_headers():

    if not all([
        GITHUB_OWNER,
        GITHUB_REPO,
        GITHUB_TOKEN
    ]):
        raise Exception(
            "GitHub環境変数が設定されていません"
        )

    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }


# ==================================================
# GitHubファイルURL
# ==================================================

def get_github_url(text):

    filename = quote(
        f"{text}.json",
        safe=""
    )

    return f"{GITHUB_API}/{filename}"


# ==================================================
# GitHubからJSONを読み込む
# ==================================================

def load_data(text):

    url = get_github_url(text)

    response = requests.get(
        url,
        headers=github_headers(),
        params={
            "ref": GITHUB_BRANCH
        },
        timeout=30
    )

    if response.status_code == 404:
        return None, None

    response.raise_for_status()

    result = response.json()

    sha = result["sha"]

    encoded_content = result.get(
        "content",
        ""
    )

    if encoded_content.strip():

        content = base64.b64decode(
            encoded_content
        ).decode("utf-8")

    else:

        download_url = result.get(
            "download_url"
        )

        if not download_url:
            raise Exception(
                f"GitHubのJSON内容が空です: {text}.json"
            )

        raw_response = requests.get(
            download_url,
            headers=github_headers(),
            timeout=60
        )

        raw_response.raise_for_status()

        content = raw_response.text

    if not content.strip():
        return [], sha

    try:

        data = json.loads(content)

        if not isinstance(data, list):
            raise Exception(
                "JSONの形式がリストではありません"
            )

        return data, sha

    except json.JSONDecodeError as e:

        raise Exception(
            f"JSONの解析に失敗しました: "
            f"{text}.json 詳細: {e}"
        )


# ==================================================
# GitHubにJSONを保存する
# updated_dataには保存する全データを渡す
# ==================================================

def save_data(text, updated_data, sha):

    # ① JSONに変換

    print(
        "●JSON変換開始",
        flush=True
    )

    start_time = time.time()

    content = json.dumps(
        updated_data,
        ensure_ascii=False,
        indent=4
    )

    print(
        "●JSON変換完了:",
        round(time.time() - start_time, 2),
        "秒",
        flush=True
    )

    # ② Base64に変換

    print(
        "●Base64変換開始",
        flush=True
    )

    encoded = base64.b64encode(
        content.encode("utf-8")
    ).decode("utf-8")

    print(
        "●Base64変換完了",
        flush=True
    )

    print(
        "●保存データサイズ:",
        len(encoded),
        "bytes",
        flush=True
    )

    # ③ GitHubへの送信データ

    payload = {
        "message": f"Update {text}.json",
        "content": encoded,
        "branch": GITHUB_BRANCH
    }

    if sha:
        payload["sha"] = sha

    # ④ GitHubに保存

    print(
        "●GitHub保存開始:",
        text,
        flush=True
    )

    print(
        "●保存件数:",
        len(updated_data),
        flush=True
    )

    start_time = time.time()

    response = requests.put(
        get_github_url(text),
        headers=github_headers(),
        json=payload,
        timeout=(15, 120)
    )

    print(
        "●GitHub応答時間:",
        round(time.time() - start_time, 2),
        "秒",
        flush=True
    )

    print(
        "●GitHub応答ステータス:",
        response.status_code,
        flush=True
    )

    if response.status_code == 409:

        raise Exception(
            "GitHubの保存競合が発生しました。"
            "同じJSONファイルが別のWorkerから"
            "更新された可能性があります。"
        )

    if response.status_code == 422:

        raise Exception(
            f"GitHubへの保存に失敗しました: "
            f"{response.text}"
        )

    response.raise_for_status()

    # ⑤ 新しいSHAを取得

    new_sha = response.json()["content"]["sha"]

    print(
        "●GitHub保存完了:",
        text,
        flush=True
    )

    print(
        "●保存件数:",
        len(updated_data),
        flush=True
    )

    print(
        "●新しいSHA:",
        new_sha,
        flush=True
    )

    return updated_data, new_sha


# ==================================================
# JSONファイル一覧
# ==================================================

def get_json_files():

    files = []
    page = 1

    while True:

        response = requests.get(
            GITHUB_API,
            headers=github_headers(),
            params={
                "ref": GITHUB_BRANCH,
                "per_page": 100,
                "page": page
            },
            timeout=30
        )

        if response.status_code == 404:
            return files

        response.raise_for_status()

        items = response.json()

        if not items:
            break

        files.extend([
            item["name"]
            for item in items
            if item["type"] == "file"
            and item["name"].endswith(".json")
        ])

        if len(items) < 100:
            break

        page += 1

    return files


# ==================================================
# JSONファイル削除
# ==================================================

def delete_json(delete=False):

    files = get_json_files()

    if not delete:

        for filename in files:
            print("●"+filename)

        return files

    deleted_count = 0

    for filename in files:

        url = (
            f"{GITHUB_API}/"
            f"{quote(filename, safe='')}"
        )

        response = requests.get(
            url,
            headers=github_headers(),
            params={
                "ref": GITHUB_BRANCH
            },
            timeout=30
        )

        if response.status_code == 404:
            continue

        response.raise_for_status()

        sha = response.json()["sha"]

        response = requests.delete(
            url,
            headers=github_headers(),
            json={
                "message": f"Delete {filename}",
                "sha": sha,
                "branch": GITHUB_BRANCH
            },
            timeout=30
        )

        response.raise_for_status()

        deleted_count += 1

        print(
            "●削除完了:",
            filename,
            flush=True
        )

    print(
        "●"+f"{deleted_count}個のJSONファイルを削除しました",
        flush=True
    )

    return deleted_count


# ==================================================
# データ整形
# ==================================================

def format_data(listdata):

    result = []

    for item in listdata:

        start_time = item.get("startTime")

        if not start_time:
            continue

        date = datetime.fromisoformat(
            start_time.replace("Z", "+00:00")
        )

        # 日本時間に変換
        date = date.astimezone(
            timezone(timedelta(hours=9))
        )

        tags = item.get("tags", [])

        if isinstance(tags, list):

            tags = " ".join(tags)

        elif not isinstance(tags, str):

            tags = ""

        result.append([

            item.get("title"),

            item.get("viewCounter"),

            item.get("commentCounter"),

            item.get("mylistCounter"),

            item.get("likeCounter"),

            item.get("lengthSeconds"),

            date.year,

            date.month,

            date.day,

            tags,

            item.get("contentType")

        ])

    return result


# ==================================================
# APIから100件取得
# ==================================================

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
