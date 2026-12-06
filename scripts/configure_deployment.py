"""Create local deployment secrets once; never print or overwrite credentials."""

import argparse
import os
from pathlib import Path
import secrets
from urllib.parse import urlparse

parser = argparse.ArgumentParser()
parser.add_argument("--origin", default="http://localhost:8080")
args = parser.parse_args()
try:
    origin = urlparse(args.origin)
    port = origin.port
except ValueError:
    parser.error("--origin has an invalid host or port")
if (
    origin.scheme not in ("http", "https")
    or not origin.hostname
    or origin.path not in ("", "/")
    or origin.query
    or origin.fragment
    or origin.username
    or origin.password
    or "*" in args.origin
    or (port is not None and not 1 <= port <= 65535)
    or any(c.isspace() for c in args.origin)
):
    parser.error(
        "--origin must be a single HTTP(S) origin, without a path or credentials"
    )
if origin.scheme != "https" and origin.hostname not in ("localhost", "127.0.0.1", "::1"):
    parser.error("Public production origins require HTTPS")
path = Path(__file__).resolve().parents[1] / ".env.production"
try:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    parser.exit(0, ".env.production already exists; preserved existing credentials.\n")
with os.fdopen(fd, "w") as output:
    output.write(
        f"POSTGRES_USER=dealpal\nPOSTGRES_DB=dealpal\nPOSTGRES_PASSWORD={secrets.token_hex(32)}\nADMIN_TOKEN={secrets.token_hex(32)}\nFRONTEND_ORIGIN={args.origin.rstrip('/')}\nBIND_ADDRESS=127.0.0.1\nHTTP_PORT=8080\nRELEASE_TAG=local\n"
    )
print("Created .env.production with private permissions. No secrets printed.")
