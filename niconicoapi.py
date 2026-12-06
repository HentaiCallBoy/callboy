
import requests
import time
from concurrent.futures import ThreadPoolExecutor
import json
import os
import base64
from urllib.parse import quote
from datetime import datetime

TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"

# GitHub設定
GITHUB_OWNER = os.environ.get("GITHUB_OWNER")
GITHUB_REPO = os.environ.get("GITHUB_REPO")
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")

GITHUB_API = (
    f"https://api.github.com/repos/"
    f"{GITHUB_OWNER}/{GITHUB_REPO}/contents/data"
)


# GitHub APIヘッダー
def github_headers():

    if not all([GITHUB_OWNER, GITHUB_REPO, GITHUB_TOKEN]):
        raise Exception("GitHub環境変数が設定されていません")

    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }


# ファイルURL
def get_github_url(text):
    filename = quote(f"{text}.json", safe="")
    return f"{GITHUB_API}/{filename}"


# GitHubからJSONを読み込む
def load_data(text):
    url = get_github_url(text)

    response = requests.get(
        url,
        headers=github_headers(),
        params={"ref": GITHUB_BRANCH},
        timeout=30
    )

    if response.status_code == 404:
        return None, None

    response.raise_for_status()

    result = response.json()
    sha = result["sha"]

    # GitHub APIから内容を取得
    encoded_content = result.get("content", "")

    if encoded_content.strip():
        content = base64.b64decode(
            encoded_content
        ).decode("utf-8")

    else:
        # APIのcontentが空ならダウンロードURLから取得
        download_url = result.get("download_url")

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

    # 空ファイルの場合
    if not content.strip():
        return [], sha

    try:
        return json.loads(content), sha

    except json.JSONDecodeError as e:
        raise Exception(
            f"JSONの解析に失敗しました: {text}.json "
            f"詳細: {e}"
        )

    if response.status_code == 404:
        return None, None

    response.raise_for_status()

    result = response.json()

    content = base64.b64decode(
        result["content"]
    ).decode("utf-8")

    return json.loads(content), result["sha"]


# GitHubにJSONを保存する
def save_data(text, data):

    old_data, sha = load_data(text)

    if old_data is None:
        old_data = []

    # 新しいデータを追加
    old_data.extend(data)

    content = json.dumps(
        old_data,
        ensure_ascii=False,
        indent=4
    )

    encoded = base64.b64encode(
        content.encode("utf-8")
    ).decode("utf-8")

    payload = {
        "message": f"Update {text}.json",
        "content": encoded,
        "branch": GITHUB_BRANCH
    }

    # 既存ファイルならSHAを指定
    if sha:
        payload["sha"] = sha

    response = requests.put(
        get_github_url(text),
        headers=github_headers(),
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    print("GitHub保存完了:", text)
    print("保存件数:", len(old_data))

    return old_data


# JSONファイル一覧
def get_json_files():
    response = requests.get(
        GITHUB_API,
        headers=github_headers(),
        params={"ref": GITHUB_BRANCH},
        timeout=30)
    if response.status_code == 404:
        return []
    response.raise_for_status()
    return [
        item["name"]
        for item in response.json()
        if item["type"] == "file"
        and item["name"].endswith(".json")]

# JSONファイル削除
def delete_json(delete=False):
    files = get_json_files()
    if not delete:
        for filename in files:
            print(filename)
        return files
    for filename in files:
        url = f"{GITHUB_API}/{quote(filename, safe='')}"
        response = requests.get(
            url,
            headers=github_headers(),
            params={"ref": GITHUB_BRANCH},
            timeout=30
        )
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
    print(f"{len(files)}個のJSONファイルを削除しました")
    
def format_data(listdata):
    result = []
    for item in listdata:
        # 投稿日時を分解
        date = datetime.fromisoformat(item["startTime"])
        year = date.year
        month = date.month
        day = date.day
        # タグを文字列に変換
        tags = item.get("tags", [])
        if isinstance(tags, list):
            tags = " ".join(tags)
        result.append([
            item.get("title"),
            item.get("viewCounter"),
            item.get("commentCounter"),
            item.get("mylistCounter"),
            item.get("likeCounter"),
            item.get("lengthSeconds"),
            year,
            month,
            day,
            tags,
            item.get("contentType")
        ])

    return result


# APIから100件取得
def getdata100(apisetting):

    for attempt in range(6):

        response = requests.get(
            TARGET_URL,
            params=apisetting,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30
        )

        if response.status_code != 429:
            response.raise_for_status()
            return response.json()["data"]

        retry_after = response.headers.get("Retry-After")

        wait_time = (
            int(retry_after)
            if retry_after and retry_after.isdigit()
            else 2 * (2 ** attempt)
        )

        print(
            f"429エラー offset:{apisetting['_offset']} "
            f"待機:{wait_time}秒"
        )

        time.sleep(wait_time)

    raise Exception(
        f"429エラーが続いたため中断: offset={apisetting['_offset']}"
    )


# APIを並列取得
def getdata(params, start_offset, request_count=25):

    apisettings = []

    for i in range(request_count):

        apisetting = params.copy()

        apisetting["_offset"] = start_offset + i * 100

        apisettings.append(apisetting)

    with ThreadPoolExecutor(max_workers=25) as executor:

        results = list(
            executor.map(getdata100, apisettings)
        )

    return results


# APIから最大2500件取得してGitHubに保存

def get500data(text, offset, radio):

    # ① GitHubから既存データを読み込む
    old_data, sha = load_data(text)

    # ② 既存データがある場合
    if old_data is not None:

        # 要求されたoffsetまでデータがあるか確認
        if len(old_data) > offset:

            print("GitHubからデータを取得:", text)
            print("保存済み件数:", len(old_data))

            return old_data[offset:offset + 2500]

    else:
        old_data = []

    # ③ 保存済みデータが足りない場合はAPIを取得
    print("ニコニコAPIから取得:", text)
    print("取得offset:", offset)

    sort = "-viewCounter" if radio else "-commentCounter"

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
        "_limit": 100,
        "_context": "apiguide"
    }

    # 2500件を取得
    results = getdata(params, offset)

    listdata = []

    for batch in results:
        listdata.extend(batch)

    # ④ 整形
    listdataed = format_data(listdata)

    # ⑤ GitHubに追加保存
    if listdataed:
        save_data(text, listdataed)

    return listdataed

