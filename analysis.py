
import statistics

def basic_statistics(data):

    # データが空の場合
    if not data:
        return {
            "動画総数": 0,
            "平均再生数": 0,
            "再生数の中央値": 0,
            "最大再生数": 0,
            "平均コメント数": 0,
            "平均マイリスト数": 0,
            "average_views": {},
            "yearly_count": {}
        }

    # 各項目を取り出す
    views = [item[1] for item in data]
    comments = [item[2] for item in data]
    mylists = [item[3] for item in data]

    # 年ごとに動画を分類
    yearlist = {}

    for item in data:
        year = item[6]

        if year not in yearlist:
            yearlist[year] = []

        yearlist[year].append(item)

    # 年の昇順に並べ替える
    year_data = dict(sorted(yearlist.items()))

    # 年ごとの平均再生数
    average_views = {}

    # 年ごとの投稿数
    yearly_count = {}

    for year, videos in year_data.items():

        year_views = [item[1] for item in videos]

        average = sum(year_views) / len(year_views)

        average_views[year] = average

        # その年の動画数
        yearly_count[year] = len(videos)

    # 統計計算
    result = {
        "動画総数": len(data),
        "平均再生数": sum(views) / len(views),
        "再生数の中央値": statistics.median(views),
        "最大再生数": max(views),
        "平均コメント数": sum(comments) / len(comments),
        "平均マイリスト数": sum(mylists) / len(mylists),

        # 年ごとの平均再生数
        "average_views": average_views,

        # 年ごとの投稿数
        "yearly_count": yearly_count
    }

    return result
