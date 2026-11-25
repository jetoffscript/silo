#!/bin/zsh
cd "${0:A:h}"
exec .venv/bin/python pixel_server.py --open
