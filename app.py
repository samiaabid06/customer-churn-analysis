"""WSGI entrypoint. Vercel detects this file and serves the `app` object.

Locally you can also run `flask --app app run`, or simply `python run_app.py`.
"""
from web import create_app

app = create_app()
