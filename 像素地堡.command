#!/bin/zsh
cd -- "${0:A:h}" || exit 1
if [[ -x .venv/bin/python ]]; then
  exec .venv/bin/python pixel_server.py --open
fi
exec python3 pixel_server.py --offline --open
