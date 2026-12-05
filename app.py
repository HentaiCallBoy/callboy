
from flask import Flask, jsonify, request
from flask_cors import CORS
import requests

app = Flask(__name__)
CORS(app)


# 取得するWebサイトを固定
TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search?q=%E5%88%9D%E9%9F%B3%E3%83%9F%E3%82%AF&targets=title&fields=contentId,title,viewCounter&filters[viewCounter][gte]=10000&_sort=-viewCounter&_offset=0&_limit=3&_context=apiguide"


# トップページ
@app.route("/")
def home():
    return "Python Server is Running!"


# Pythonとの接続確認
@app.route("/api/hello")
def hello():
    return jsonify({
        "message": "Pythonとの接続に成功しました！",
        "status": "success"
    })
# Webスクレイピング
@app.route("/api/scrape", methods=["POST"])
def scrape():

    try:
        # HTMLから送信されたテキストを受信
        data = request.get_json()
        text = data.get("text", "")
        TARGET_URL = "https://snapshot.search.nicovideo.jp/api/v2/snapshot/video/contents/search?q="+text+"&targets=tags&fields=contentId,title,viewCounter,commentCounter&filters[viewCounter][gte]=10000&_sort=-viewCounter&_offset=0&_limit=100&_context=apiguide"
        # 受信したテキストをPythonで使用
        print("HTMLから受信:", text)

        # HTMLを取得
        response = requests.get(
            TARGET_URL,
            headers={
                "User-Agent": "Mozilla/5.0"
            },
            timeout=20
        )

        response.raise_for_status()
        # JSONデータを取得
        json_data = response.json()
        # 動画情報をlistに保存
        video_list = json_data["data"]
        title_list = []
        for video in video_list:
            title_list.append(video["title"])
        return jsonify({
    "listdata": listdata,
    "status": "success"
})
        return jsonify({
            "html": response.text,
            "received_text": text,
            "status": "success"
        })

    except requests.RequestException as e:
        return jsonify({
            "error": str(e),
            "status": "error"
        }), 500

    except (ValueError, TypeError, AttributeError) as e:
        return jsonify({
            "error": str(e),
            "status": "error"
        }), 400

# サーバー起動
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
