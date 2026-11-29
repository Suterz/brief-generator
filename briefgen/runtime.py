"""Pinned llama.cpp invocation and individually recorded model transactions."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from .contracts import canonical, digest, read, save, validate


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def request(url, data=None):
    return build_opener(ProxyHandler({})).open(
        Request(url, data, {"Content-Type": "application/json"}), timeout=180)


def generation_schema(value):
    """The pinned llama.cpp cannot compile arbitrary JSON Schema regexes."""
    if isinstance(value, dict):
        return {key: generation_schema(item) for key, item in value.items() if key != "pattern"}
    if isinstance(value, list):
        return [generation_schema(item) for item in value]
    return value


@contextmanager
def model_server(runtime, weights, lease, log):
    with lease.open("a") as lock, log.open("a") as stream:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        command = [str(runtime), "-m", str(weights), "--host", "127.0.0.1", "--port", str(port),
                   "-c", "8192", "-ngl", "99", "-np", "1", "--jinja"]
        with subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT) as process:
            try:
                until = time.monotonic() + 120
                while time.monotonic() < until and process.poll() is None:
                    try:
                        with request(base + "/health") as response:
                            if json.load(response).get("status") == "ok":
                                break
                    except (URLError, TimeoutError):
                        time.sleep(.25)
                else:
                    raise RuntimeError(f"local model is unavailable; see {log.name}")
                yield base
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(10)
                    except subprocess.TimeoutExpired:
                        process.kill()


class Calls:
    def __init__(self, out, runtime, weights, lease):
        self.out, self.runtime, self.weights, self.lease = out, runtime, weights, lease
        self.identity = None

    def __call__(self, name, skill, packet, schema, tokens=1800):
        started = time.monotonic()
        if self.identity is None:
            self.identity = {"runtime_sha256": sha(self.runtime), "weights_sha256": sha(self.weights)}
        config = {"temperature": 0, "seed": 437, "max_tokens": tokens}
        instructions = skill.read_text()
        request_data = {"messages": [{"role": "system", "content": instructions},
                                     {"role": "user", "content": canonical(packet).decode()}],
                        "response_format": {"type": "json_schema",
                                            "json_schema": {"name": "result", "schema": generation_schema(schema)}}, **config}
        path = self.out / f"{name}.json"
        meta = {**self.identity, "skill": "/".join(skill.parts[-3:]), "skill_sha256": sha(skill),
                "input_sha256": digest(packet), "schema_sha256": digest(schema),
                "generation_schema_sha256": digest(generation_schema(schema)), **config}
        if path.exists():
            receipt = read(path)
            if receipt["call"] != meta:
                raise ValueError(f"{name}: checkpoint inputs changed")
            return validate(schema, receipt["output"])
        save(path.with_suffix(".input.json"), {"call": meta, "packet": packet, "schema": schema})
        raw_path = path.with_suffix(".response.json")
        if not raw_path.exists():
            with model_server(self.runtime, self.weights, self.lease, self.out / "model.log") as endpoint:
                with request(endpoint + "/v1/chat/completions", canonical(request_data)) as response:
                    raw = json.load(response)
            save(raw_path, raw)
        choice = read(raw_path)["choices"][0]
        if choice.get("finish_reason") == "length":
            raise ValueError(f"{name}: local model exhausted its token budget")
        result = validate(schema, json.loads(choice["message"]["content"]))
        save(path, {"call": meta, "output": result, "wall_seconds": round(time.monotonic()-started, 3)})
        return result
