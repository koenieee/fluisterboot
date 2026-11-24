#!/bin/bash
# Python met build123d, bd_warehouse, trimesh en pytest, zonder venv te beheren (vraagt uv).
#
#   ./py -m pytest mechaniek/stuurkop/tests mechaniek/bootkastje/tests -q   snelle tests
#   cd mechaniek/stuurkop && ../../py stuur_slinger.py                       printdelen
#
# De versies staan vast (zie ook mechaniek/requirements.txt), zodat een model over een half
# jaar nog hetzelfde bouwt.
exec uv run --no-project --quiet --with-requirements "$(dirname "$0")/mechaniek/requirements.txt" \
  python "$@" 2> >(grep -v Fontconfig >&2)
