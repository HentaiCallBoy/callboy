import requests
import time
from concurrent.futures import ThreadPoolExecutor
TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"
def getdata100(apisetting):
    for attempt in range(6):
        # API取得
        response = requests.get(
            TARGET_URL,
            params=apisetting,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30)
        # 429エラー以外なら正常処理へ
        if response.status_code != 429:
            response.raise_for_status()
            return response.json()["data"]

        # 待機時間を決定
        retry_after = response.headers.get("Retry-After")

        wait_time = (
            int(retry_after)
            if retry_after and retry_after.isdigit()
            else 5 * (2 ** attempt)
        )

        print(f"429エラー offset:{apisetting['_offset']} 待機:{wait_time}秒")

        # 待機して次の試行へ
        time.sleep(wait_time)

    raise Exception(f"429エラーが続いたため中断: offset={apisetting['_offset']}")
def getdata(apisetting):
    max_work=5
    apisettings = []
    for offset in range(max_work):
        apisetting = params.copy()
        apisetting["_offset"] = offset*100
        apisettings.append(apisetting)
    with ThreadPoolExecutor(max_workers=max_work) as executor:
        results = list(executor.map(getdata, apisettings))
    print(results)

