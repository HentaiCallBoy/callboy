@app.route("/api/scrape")
def scrape():

    import requests

    url = "https://www.google.co.jp"

    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15
        )

        response.raise_for_status()

        # 取得したHTMLをそのまま返す
        return jsonify({
            "html": response.text,
            "status": "success"
        })

    except requests.RequestException as e:
        return jsonify({
            "error": str(e),
            "status": "error"
        }), 500
