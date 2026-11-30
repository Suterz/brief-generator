"""Unix-socket adapter for running the research worker without direct egress."""
import argparse
import json
import os
from pathlib import Path
import socket
from socketserver import BaseRequestHandler, UnixStreamServer
import sys

from . import fetch

MAX_MESSAGE = 2 * 1024 * 1024
ALLOWED = {"wikimedia": fetch.wikimedia, "crossref": fetch.crossref,
           "brave": fetch.brave, "publisher-index": fetch.publisher_index,
           "publisher-native": fetch.publisher_native}


def message(stream):
    with stream.makefile("rb") as source:
        line = source.readline(MAX_MESSAGE + 1)
    if len(line) > MAX_MESSAGE:
        raise ValueError("broker message too large")
    return json.loads(line)


def send(stream, content):
    stream.sendall(json.dumps(content, ensure_ascii=False).encode() + b"\n")


class Handler(BaseRequestHandler):
    def handle(self):
        self.request.settimeout(45)
        try:
            action, value, snapshots = message(self.request)
            if not isinstance(value, str) or not value.strip() or len(value) > 750:
                raise ValueError("invalid broker query")
            if action == "document":
                target = Path(snapshots).resolve(strict=True)
                if not target.is_relative_to(self.server.snapshot_root):
                    raise ValueError("snapshot destination is outside the private run store")
                result = fetch.fetch(value, target)
            else:
                result = ALLOWED[action](value)
        except (ValueError, KeyError, OSError) as error:
            result = {"error": str(error) or type(error).__name__, "requests": 0}
        send(self.request, result)


def client(location, action, value, store):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(45)
        connection.connect(os.fspath(location))
        send(connection, [action, value, str(store.resolve())])
        return message(connection)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", type=Path)
    parser.add_argument("snapshot_root", type=Path)
    args = parser.parse_args()
    mask = os.umask(0o077)
    try:
        with UnixStreamServer(str(args.socket), Handler) as server:
            server.snapshot_root = args.snapshot_root.resolve(strict=True)
            try:
                server.serve_forever()
            finally:
                args.socket.unlink(missing_ok=True)
    finally:
        os.umask(mask)


if __name__ == "__main__":
    sys.exit(main())
