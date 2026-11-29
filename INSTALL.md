# Installing Readscore

Readscore is a single Python process. The only package manager involved is
`pip`; nothing is installed system-wide and no service needs starting or
configuring.

## Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.11+ | `python3 --version`. Built and tested on CPython 3.11. |
| pip | Comes with Python (`python3 -m pip --version`). |
| ~200 MB disk | Gradio, matplotlib and their wheels. |
| A modern browser | Chrome, Firefox, Safari or Edge. |

No database server, no Redis, no message broker, no Node toolchain, no
environment variables are required.

## 1. Install dependencies, create the schema and seed the demo data

```bash
bash install.sh
```

`install.sh` runs `pip install -r requirements.txt`, creates `readscore.db`,
seeds the demo account and five demo analyses, verifies that the app imports and
then **exits**. It never starts the server, so it is safe to run again at any
time (the seed is idempotent).

If you prefer to run the steps by hand:

```bash
python3 -m pip install --upgrade pip setuptools wheel   # 1a. tooling
python3 -m pip install -r requirements.txt              # 1b. dependencies
python3 -m app.seed                                     # 1c. schema + demo data (own step)
```

## 2. Start the app

```bash
python3 app.py
```

It prints `Readscore listening on http://0.0.0.0:7860`. Open that address: `/`
serves the sign-in page (HTTP 200) and, once you are signed in, continues to the
workspace at `/app`.

Alternatives:

```bash
PORT=9000 python3 app.py                                 # custom port
uvicorn app.main:app --host 0.0.0.0 --port 8000          # plain ASGI entrypoint
```

Whichever command you use, the app creates and seeds the database on startup if
it is missing, so a fresh clone always boots into a populated app.

## 3. Sign in

Open the printed address. The sign-in card shows the demo credentials and a
*Use demo credentials* button:

| Username | Email | Password |
| --- | --- | --- |
| `cenius` | `cenius@cenius.ai` | `cenius` |

After signing in you land on the Analyze tab with a sample already in the paste
box; press **Analyze text** and the Results tab opens with the scores,
highlighting, charts and suggestions.

## 4. Run the tests

```bash
pytest -q
```

## Optional configuration

Copy `.env.example` to `.env` only if your launcher loads dotenv files; every
key is optional and the app reads plain environment variables:

```bash
SESSION_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))") \
  python3 app.py
```

Set `COOKIE_SECURE=true` when the app is served over HTTPS.

## Troubleshooting

- **`Address already in use`** - a previous run is still holding the port. Stop
  it, or start Readscore with `PORT=9000 python3 app.py`.
- **The sign-in page says "Incorrect username or password"** - run
  `python3 -m app.seed`; it repairs the demo password if it ever drifted.
- **Empty history after deleting `readscore.db`** - that is expected: the file
  holds everything and is recreated (and re-seeded) on the next start.
