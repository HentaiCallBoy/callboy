import requests
import time
TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search"
def getdata(apisetting):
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

