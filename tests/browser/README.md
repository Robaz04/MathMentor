# Browser SIT

From repository root, use Python 3.12 and Node.js compatible with `frontend/package.json`. Install Playwright in a development environment only:

```sh
python -m pip install -r backend/requirements.txt playwright==1.66.0
npm --prefix frontend ci
python -m playwright install chromium --only-shell
python tests/browser/sit.py
```

Reuse an existing Playwright install on `PYTHONPATH` if available. Example for this Windows Bash workspace:

```sh
PYTHONPATH="$LOCALAPPDATA/Temp/opencode/mathmentor-browser" python tests/browser/sit.py
```

Runner starts and stops Vite, real FastAPI, and an authenticated HTTP inference stub on separate `127.0.0.1` ports. Frontend dotenv loading is disabled; runner overrides backend inference URL and token with local-only values. Browser requests are limited to Vite and FastAPI origins. No live Colab or app changes.

Tests cover a three-problem mixed solve/skip session from a larger matching pool, three hints and score deductions, full and partial Summary, transcript open/close, Finish clearing the session, pending-turn refresh and HTTP 503 retry, resume, opt-in worked solutions after wrong and correct answers, ticket survival across unrelated turns and refresh, solution network retry and expiry, layout at 360/768/1280 px, and keyboard controls at 360 px. Chromium only; mobile viewport emulation does not test a real device or software keyboard. Stub responses do not validate model quality.
