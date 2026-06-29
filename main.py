import os
import logging
import socket
import threading
import webbrowser

from app import app
import routes  # noqa: F401


def pick_port(preferred: int = 5050) -> int:
    """Use preferred port, or try the next few if something else is using it."""
    for port in range(preferred, preferred + 10):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return preferred


PORT = pick_port(int(os.environ.get("PORT", "5050")))

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    def open_browser_when_ready():
        import time
        time.sleep(2)
        webbrowser.open(f"http://127.0.0.1:{PORT}")

    if os.environ.get("OPEN_BROWSER", "1") == "1":
        threading.Thread(target=open_browser_when_ready, daemon=True).start()

    print("")
    print("==========================================")
    print("  Long Lost Song is running")
    print(f"  Open in browser: http://127.0.0.1:{PORT}")
    print("  Press Ctrl+C in this window to quit")
    print("==========================================")
    print("")

    app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)
