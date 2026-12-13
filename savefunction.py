
import os
import json
import time
import base64
from datetime import datetime
import requests
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
TARGET_URL = (
    "https://snapshot.search.nicovideo.jp/"
    "api/v2/snapshot/video/contents/search"
)
API_LIMIT = 100
MAX_WORKERS = 25
MAX_OFFSET = 100000
MAX_RETRIES = 6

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
# GitHub APIヘッダー
# ==================================================
def format_data(data):

    formatted_data = []

    for item in data:

        # 投稿日時を取得
        start_time = datetime.fromisoformat(
            item.get("startTime", "")
        )

        formatted_data.append([

            # タイトル
            item.get("title", ""),

            # 再生数
            item.get("viewCounter", 0),

            # コメント数
            item.get("commentCounter", 0),

            # マイリスト数
            item.get("mylistCounter", 0),

            # いいね数
            item.get("likeCounter", 0),

            # 動画時間
            item.get("lengthSeconds", 0),

            # 投稿年
            start_time.year,

            # 投稿月
            start_time.month,

            # 投稿日
            start_time.day,

            # タグ
            item.get("tags", ""),

            # コンテンツタイプ
            item.get("contentType", "")
        ])

    return formatted_data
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
    print("OWNER:", GITHUB_OWNER)
    print("REPO:", GITHUB_REPO)
    print("BRANCH:", GITHUB_BRANCH)
    print("TOKEN設定:", bool(GITHUB_TOKEN))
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

        return data[0], sha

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
        [updated_data],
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
            print("●" + filename)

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
        f"●{deleted_count}個のJSONファイルを削除しました",
        flush=True
    )

    return deleted_count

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

            if response.status_code in retryable_status:

                retry_after = response.headers.get(
                    "Retry-After"
                )

                if retry_after and retry_after.isdigit():
                    wait_time = int(retry_after)
                else:
                    wait_time = 4 * (2 ** attempt)

                print(
                    f"●HTTP {response.status_code} "
                    f"●offset:{apisetting['_offset']} "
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
