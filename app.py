"""
app.py — QuestScript Web UI Backend
Flask wrapper that runs `python main.py game.adv` as a subprocess,
streams its stdout to the frontend via Server-Sent Events (SSE),
and relays frontend input back to the process's stdin.

CRITICAL: main.py, lexer.py, and parser.py are NEVER touched.
"""

import os
import sys
import queue
import threading
import subprocess
from flask import Flask, Response, request, jsonify, send_from_directory, stream_with_context

app = Flask(__name__, static_folder=".")

# ---------------------------------------------------------------------------
# Global process state (one game session at a time)
# ---------------------------------------------------------------------------
_process: subprocess.Popen | None = None
_output_queue: queue.Queue = queue.Queue()
_process_lock = threading.Lock()

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _reader_thread(proc: subprocess.Popen, q: queue.Queue):
    """Read stdout line-by-line from the subprocess and enqueue each line."""
    try:
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", errors="replace")
            q.put(("line", line))
    except Exception as e:
        q.put(("error", str(e)))
    finally:
        proc.stdout.close()
        ret = proc.wait()
        q.put(("exit", str(ret)))


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return send_from_directory(SCRIPT_DIR, "index.html")


@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory(SCRIPT_DIR, filename)


@app.route("/api/run", methods=["POST"])
def run_script():
    """Start (or restart) the compiler/VM subprocess."""
    global _process, _output_queue

    with _process_lock:
        # Kill any existing process
        if _process and _process.poll() is None:
            try:
                _process.stdin.close()
            except Exception:
                pass
            _process.kill()
            _process.wait()

        # Fresh queue
        _output_queue = queue.Queue()

        script_path = os.path.join(SCRIPT_DIR, "main.py")
        game_file   = os.path.join(SCRIPT_DIR, "game.adv")

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        _process = subprocess.Popen(
            [sys.executable, "-u", script_path, game_file],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,   # merge stderr -> stdout
            cwd=SCRIPT_DIR,
            bufsize=0,
            env=env,
        )

        # Background thread drains stdout
        t = threading.Thread(
            target=_reader_thread,
            args=(_process, _output_queue),
            daemon=True,
        )
        t.start()

    return jsonify({"status": "started"})


@app.route("/api/stream")
def stream():
    """Server-Sent Events endpoint -- pushes each output line to the browser."""

    @stream_with_context
    def generate():
        while True:
            try:
                kind, data = _output_queue.get(timeout=30)
            except queue.Empty:
                yield ": keep-alive\n\n"
                continue

            # SSE format: escape embedded newlines in data field
            safe = data.replace("\r", "").replace("\n", "\\n")
            yield f"event: {kind}\ndata: {safe}\n\n"

            if kind == "exit":
                break

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        },
    )


@app.route("/api/input", methods=["POST"])
def send_input():
    """Relay a user input line to the subprocess stdin."""
    global _process

    body = request.get_json(silent=True) or {}
    text = body.get("input", "")

    with _process_lock:
        if _process is None or _process.poll() is not None:
            return jsonify({"status": "error", "message": "No process running"}), 400
        try:
            _process.stdin.write((text + "\n").encode("utf-8"))
            _process.stdin.flush()
        except BrokenPipeError:
            return jsonify({"status": "error", "message": "Process stdin closed"}), 400

    return jsonify({"status": "ok"})


@app.route("/api/kill", methods=["POST"])
def kill_script():
    """Terminate the current subprocess."""
    global _process
    with _process_lock:
        if _process and _process.poll() is None:
            try:
                _process.stdin.close()
            except Exception:
                pass
            _process.kill()
            _process.wait()
    return jsonify({"status": "killed"})


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 46)
    print("  QuestScript Web UI -- starting on :5000")
    print("=" * 46)
    print("  Open http://localhost:5000 in your browser")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
