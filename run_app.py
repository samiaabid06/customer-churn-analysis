"""Start the web app for local use. Run with: python run_app.py"""
import os

from web import create_app

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    print(f"Open http://127.0.0.1:{port} in your browser. Press Ctrl+C to stop.")
    create_app().run(host="127.0.0.1", port=port, debug=debug)
