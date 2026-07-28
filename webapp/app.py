#!/usr/bin/env python3
"""
app.py — Interface web locale pour iridescent-dither.

Lancement :
    python3 app.py

Puis ouvre http://127.0.0.1:5050 dans ton navigateur.
Tout tourne en local : aucune donnée ne quitte ta machine.
"""

import os
import sys
import uuid
import threading
import traceback
import webbrowser
from flask import Flask, request, jsonify, send_file, render_template

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BASE_DIR))  # dither_core.py vit à la racine du repo
import dither_core
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

ALLOWED_EXT = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024  # 2 Go, garde-fou raisonnable en local

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES

# jobs[job_id] = {"status": "processing"|"done"|"error", "progress": 0-100,
#                 "output": path|None, "error": str|None, "input_name": str}
jobs = {}
jobs_lock = threading.Lock()


def process_job(job_id, input_path, output_path, params):
    def report(cur, total):
        with jobs_lock:
            if total:
                jobs[job_id]["progress"] = min(99, int(100 * cur / total))
            else:
                jobs[job_id]["progress"] = min(99, jobs[job_id]["progress"] + 1)

    try:
        dither_core.run(
            input_path, output_path,
            levels=params["levels"],
            bayer_size=params["bayer"],
            scale=params["scale"],
            crf=params["crf"],
            progress_callback=report,
        )
        with jobs_lock:
            jobs[job_id]["status"] = "done"
            jobs[job_id]["progress"] = 100
            jobs[job_id]["output"] = output_path
    except Exception as exc:
        traceback.print_exc()
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = str(exc)
    finally:
        try:
            os.remove(input_path)
        except OSError:
            pass


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/process", methods=["POST"])
def api_process():
    file = request.files.get("video")
    if file is None or file.filename == "":
        return jsonify({"error": "Aucune vidéo reçue."}), 400

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXT:
        return jsonify({"error": f"Format {ext or '?'} non supporté. Utilise mp4, mov, m4v, avi, mkv ou webm."}), 400

    try:
        levels = int(request.form.get("levels", 8))
        bayer = int(request.form.get("bayer", 4))
        scale = float(request.form.get("scale", 1.0))
        crf = int(request.form.get("crf", 18))
    except ValueError:
        return jsonify({"error": "Paramètres invalides."}), 400

    if bayer not in (2, 4, 8, 16):
        return jsonify({"error": "La taille Bayer doit être 2, 4, 8 ou 16."}), 400
    levels = max(2, min(32, levels))
    scale = max(0.1, min(1.0, scale))
    crf = max(0, min(51, crf))

    job_id = uuid.uuid4().hex
    input_path = os.path.join(UPLOAD_DIR, f"{job_id}{ext}")
    output_path = os.path.join(OUTPUT_DIR, f"{job_id}.mp4")
    file.save(input_path)

    with jobs_lock:
        jobs[job_id] = {
            "status": "processing",
            "progress": 0,
            "output": None,
            "error": None,
            "input_name": file.filename,
        }

    params = {"levels": levels, "bayer": bayer, "scale": scale, "crf": crf}
    thread = threading.Thread(target=process_job, args=(job_id, input_path, output_path, params), daemon=True)
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def api_status(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
        if job is None:
            return jsonify({"error": "Job inconnu."}), 404
        return jsonify({
            "status": job["status"],
            "progress": job["progress"],
            "error": job["error"],
        })


@app.route("/api/result/<job_id>")
def api_result(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
    if job is None or job["status"] != "done" or not job["output"]:
        return jsonify({"error": "Résultat indisponible."}), 404
    return send_file(job["output"], mimetype="video/mp4")


if __name__ == "__main__":
    port = 5050
    url = f"http://127.0.0.1:{port}"
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print(f"iridescent-dither tourne sur {url} (Ctrl+C pour arrêter)")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
