"""Entry point for hosts such as PythonAnywhere: their WSGI file imports `application` from here."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from app import create_app  # noqa: E402  (create_app reads the .env file by itself)

application = create_app()
