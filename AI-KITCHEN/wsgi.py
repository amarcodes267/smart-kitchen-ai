"""Production WSGI entrypoint for Gunicorn or Waitress."""
from app import app

if __name__ == "__main__":
    app.run()

