import requests
import time
from concurrent.futures import ThreadPoolExecutor
import json
import os
import glob
    
TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"

def delete_json(bool):
    files = glob.glob("*.json")
    if bool==False:
        for filename in files:
            name = os.path.splitext(filename)[0]
            print(name)
    else:
        for filename in files:
            os.remove(filename)
        print(f"{len(files)}個のJSONファイルを削除しました")

def save_data(text,data):
    filename = f"{text}.json"
    with open(filename, "a", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
        
def format_data(listdata):
    result = []
    for item in listdata:
        tags = item.get("tags", [])
        if isinstance(tags, list):
            tags = " ".join(tags)
        result.append([
            item.get("viewCounter"),
            item.get("commentCounter"),
            item.get("mylistCounter"),
            item.get("likeCounter"),
            item.get("lengthSeconds"),
            item.get("startTime"),
            tags,
            item.get("contentType")
        ])
    return result
    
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


# APIから最大2500件取得
def get500data(text, offset, radio):
    filename = f"{text}.json"
    delete_json(False)
    if os.path.exists(filename):
        print("ファイルが存在します")
        with open(filename, "r", encoding="utf-8") as f:
            listdataed = json.load(f)
            print(listdataed)
            print("JSONファイル読み込み完了")
            print("保存件数:", len(listdataed))
            if len(listdataed) > 0:
                print("最初のデータ:")
                print(json.dumps(listdataed[0], ensure_ascii=False, indent=4))
    else:
        print("ファイルが存在しません")
        sort = "-viewCounter" if radio else "-commentCounter"
        params = {
            "q": text,
            "targets": "tags",
            "fields": (
            "viewCounter,"
            "commentCounter,"
            "mylistCounter,"
            "likeCounter,"
            "lengthSeconds,"
            "startTime,"
            "tags,"
            "contentType"),
            "filters[viewCounter][gte]": 10,
            "_sort": sort,
            "_offset": 0,
            "_limit": 100,
            "_context": "apiguide"}
        results = getdata(params, offset)
        listdata = []
        for batch in results:
            listdata.extend(batch)
        listdataed=format_data(listdata)
        save_data(text,listdataed)
    return listdataed
