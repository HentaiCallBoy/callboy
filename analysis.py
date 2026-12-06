
def basic_statistics(data):

    # データが空の場合
    if not data:
        return {
            "総動画数": 0,
            "平均再生数": 0,
            "再生数の中央値": 0,
            "最大再生数": 0,
            "平均コメント数": 0,
            "平均マイリスト数": 0
        }

    # 各項目を取り出す
    views = [item[1] for item in data]
    comments = [item[2] for item in data]
    mylists = [item[3] for item in data]

    # 統計計算
    result = {
        "total_videos": len(data),
        "average_views": sum(views) / len(views),
        "median_views": sorted(views)[len(views) // 2],
        "max_views": max(views),
        "average_comments": sum(comments) / len(comments),
        "average_mylists": sum(mylists) / len(mylists)
    }

    return result
