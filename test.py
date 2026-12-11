import subprocess

process = subprocess.Popen(
    [
        "render",
        "logs",
        "--resources",
        "srv-dc9rd50jo6nc739cg2bg",
        "--tail"
    ],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    encoding="utf-8",
    bufsize=1
)

for line in process.stdout:
    log = line.rstrip("\n")

    print(log)

    # ここにログを処理するコードを書ける