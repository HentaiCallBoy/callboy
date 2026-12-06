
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
        "total_videos": len(data),
        "average_views": sum(views) / len(views),
        "median_views": sorted(views)[len(views) // 2],
        "max_views": max(views),
        "average_comments": sum(comments) / len(comments),
        "average_mylists": sum(mylists) / len(mylists)
    }

    return result
