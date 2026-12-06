
def basic_statistics(data):

    # データが空の場合
    if not data:
        return {
           "total_videos": 0,
          "average_views": 0,
         "median_views": 0,
           "max_views": 0,
           "average_comments": 0,
            "average_mylists": 0
        }

    # 各項目を取り出す
    views = [item[1] for item in data]
    comments = [item[2] for item in data]
    mylists = [item[3] for item in data]
    likes = [item[4] for item in data]
    lengthSeconds = [item[5] for item in data]
    years = [item[6] for item in data]
    months = [item[7] for item in data]
    days = [item[8] for item in data]
    tags = [item[9] for item in data]
    types = [item[10] for item in data]
    yearlist = {}
    for item in data:
        year = item[6]
        if year not in yearlist:
            yearlist[year] = []
        yearlist[year].append(item)
        year_data = dict(sorted(yearlist.items()))
    print(yearlist)
    average_views = {}
    for year, videos in year_data.items():
        views = [item[1] for item in videos]
        average = sum(views) / len(views)
        average_views[year] = average
    # 統計計算
    result = {
    "動画総数": len(data),
    "平均再生数": sum(views) / len(views),
    "再生数の中央値": sorted(views)[len(views) // 2],
    "最大再生数": max(views),
    "平均コメント数": sum(comments) / len(comments),
    "平均マイリスト数": sum(mylists) / len(mylists),
    "average_views": average_views
}

    return result
