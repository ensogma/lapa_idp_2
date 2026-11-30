import os
import socket
from dotenv import load_dotenv
from flask import Flask, jsonify

load_dotenv()

DATA_FILE = os.getenv("DATA_FILE", "/data/counter.txt")
PORT = int(os.getenv("PORT", 8000))

app = Flask(__name__)


def read_counter():
    if not os.path.exists(DATA_FILE):
        return 0
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        content = f.read().strip()
        return int(content) if content else 0


@app.route("/view", methods=["GET"])
def view_counter():
    try:
        count = read_counter()
        return jsonify({
            "counter": count,
            "container": socket.gethostname(),
            "data_file": DATA_FILE
        }), 200
    except OSError as e:
        return jsonify({
            "error": "Не удалось прочитать файл счётчика",
            "details": str(e),
            "container": socket.gethostname(),
            "data_file": DATA_FILE
        }), 500


@app.route("/inc", methods=["GET", "POST"])
def inc_counter():
    try:
        count = read_counter() + 1
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            f.write(str(count))

        return jsonify({
            "counter": count,
            "container": socket.gethostname(),
            "data_file": DATA_FILE
        }), 200
    except OSError as e:
        return jsonify({
            "error": "Запись в файл невозможна (вероятно, том смонтирован только для чтения)",
            "details": str(e),
            "container": socket.gethostname(),
            "data_file": DATA_FILE
        }), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)

