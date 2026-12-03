# Contributing

Bug reports and ideas are welcome as [issues](https://github.com/maulikhorasiya14/wobble-rush/issues).
For a bug, include your browser, the round you were playing and the steps to reproduce it.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
playwright install chromium      # for the browser tests
WOBBLE_RELOAD=1 python run.py    # restarts when Python files change
```

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains how the code is organised. Most game
tuning (physics, qualifying spots, arenas) is in `game/levels.py`; race courses are in
`game/courses.py`.

## Before opening a pull request

```bash
pytest            # all tests
ruff check .      # Python lint
npx eslint@9 .    # JavaScript lint (needs Node.js)
```

GitHub runs the same checks on every push. Please branch from `main`, keep each pull
request to one change, and add a test when you change the rules or fix a bug.
