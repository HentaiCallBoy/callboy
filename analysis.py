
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
            "yearly_count": {},
            "yearly_views_count": {}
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

        average_views[str(year)] = average

        # その年の動画数
        yearly_count[str(year)] = len(videos)

    # 年ごとの再生数別投稿数
    yearly_views_count = {}

    view_ranges = [
        "0～999回",
        "1,000～9,999回",
        "10,000～99,999回",
        "100,000～999,999回",
        "1,000,000回以上"
    ]

    for year, videos in year_data.items():

        # その年の再生数別の投稿数
        counts = {
            range_name: 0
            for range_name in view_ranges
        }

        for item in videos:

            # 個別動画の再生数
            video_views = item[1]

            if video_views < 1000:
                counts["0～999回"] += 1

            elif video_views < 10000:
                counts["1,000～9,999回"] += 1

            elif video_views < 100000:
                counts["10,000～99,999回"] += 1

            elif video_views < 1000000:
                counts["100,000～999,999回"] += 1

            else:
                counts["1,000,000回以上"] += 1

        yearly_views_count[str(year)] = counts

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
        "yearly_count": yearly_count,

        # 年ごとの再生数別投稿数
        "yearly_views_count": yearly_views_count
    }

    return result
