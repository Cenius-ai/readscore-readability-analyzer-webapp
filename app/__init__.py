"""Readscore - readability analysis for English prose.

The package is organised as:

* :mod:`app.config`      - environment-driven settings with safe defaults
* :mod:`app.db`          - SQLite plumbing (schema + connections)
* :mod:`app.auth`        - PBKDF2 password hashing and server-side sessions
* :mod:`app.readability` - the textstat-backed scoring engine
* :mod:`app.repository`  - every SQL query, always scoped to a user id
* :mod:`app.seed`        - idempotent demo user + sample analyses
* :mod:`app.api`         - the JSON API mounted at /api
* :mod:`app.web`         - the sign-in page and session cookie routes
* :mod:`app.main`        - the FastAPI application factory
* :mod:`app.ui`          - the Gradio Blocks workspace
"""

__version__ = "1.0.0"
