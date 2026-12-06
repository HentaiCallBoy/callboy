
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

    # 統計計算
    result = {
    "動画総数": len(data),
    "平均再生数": sum(views) / len(views),
    "再生数の中央値": sorted(views)[len(views) // 2],
    "最大再生数": max(views),
    "平均コメント数": sum(comments) / len(comments),
    "平均マイリスト数": sum(mylists) / len(mylists)
}

    return result
