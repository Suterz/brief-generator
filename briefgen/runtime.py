"""Pinned llama.cpp invocation and individually recorded model transactions."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from .contracts import canonical, digest, read, save, validate


class ModelResponseError(ValueError):
    """The saved completion could not be parsed or did not satisfy its schema."""
    def __init__(self, message, raw_path):
        super().__init__(message)
        self.raw_path = raw_path


class ModelOutputLimit(ValueError):
    """Generation exhausted its token budget; the raw response was saved."""


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def request(url, data=None, timeout=180):
    return build_opener(ProxyHandler({})).open(
        Request(url, data, {"Content-Type": "application/json"}), timeout=timeout)


def completion(endpoint, data, timeout):
    try:
        with request(endpoint + "/v1/chat/completions", data if isinstance(data, bytes) else canonical(data),
                     timeout) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            payload = json.loads(error.read(8192))
            message = payload["error"]["message"]
        except (ValueError, TypeError, KeyError):
            raise error
        raise RuntimeError(f"local completion failed ({error.code}): {message}") from error


def generation_schema(value):
    """The pinned llama.cpp cannot compile arbitrary JSON Schema regexes."""
    if isinstance(value, dict):
        return {key: generation_schema(item) for key, item in value.items() if key != "pattern"}
    if isinstance(value, list):
        return [generation_schema(item) for item in value]
    return value


def tandem_context():
    context = int(os.getenv("BRIEFGEN_TANDEM_CONTEXT", "8192"))
    if context not in (8192, 12288):
        raise ValueError("DeepSeek context must be 8192 or 12288 tokens")
    return context


@contextmanager
def model_server(runtime, weights, lease, log, flags=(), environment=None, owner_file=None, context=8192):
    with lease.open("a") as lock, log.open("a") as stream:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if owner_file and owner_file.exists():
            owner = read(owner_file)
            if process_identity(owner["pid"]) == owner["process_identity"]:
                raise RuntimeError(f"previous GPU runtime PID {owner['pid']} still exists; see {owner['log']}")
            owner_file.unlink()
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        command = [str(runtime), "-m", str(weights), "--host", "127.0.0.1", "--port", str(port),
                    "-c", str(context), "-ngl", "99", "-np", "1", "--jinja", *flags]
        process = None
        previous_handler = None

        def on_term(_signum, _frame):
            raise SystemExit(128 + signal.SIGTERM)

        if owner_file and threading.current_thread() is threading.main_thread():
            previous_handler = signal.signal(signal.SIGTERM, on_term)
        try:
            if owner_file:
                command = [sys.executable, "-B", "-m", "briefgen.runtime_child", str(os.getpid()), *command]
            process = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, env=environment)
            if owner_file:
                identity = process_identity(process.pid)
                if identity is not None:
                    save(owner_file, {"pid": process.pid, "parent_pid": os.getpid(),
                                      "process_identity": identity, "log": str(log)})
            print(f"briefgen: runtime PID {process.pid} started by {os.getpid()}", file=stream, flush=True)
            until = time.monotonic() + 120
            while time.monotonic() < until and process.poll() is None:
                try:
                    with request(base + "/health", timeout=2) as response:
                        if json.load(response).get("status") == "ok":
                            break
                except (URLError, TimeoutError):
                    time.sleep(.25)
            else:
                raise RuntimeError(f"local model is unavailable; see {log.name}")
            yield base
        finally:
            try:
                if process is not None and process.poll() is None:
                    print(f"briefgen: sending SIGTERM to PID {process.pid}", file=stream, flush=True)
                    process.terminate()
                    try:
                        process.wait(10)
                    except subprocess.TimeoutExpired:
                        print(f"briefgen: sending SIGKILL to PID {process.pid}", file=stream, flush=True)
                        process.kill()
                        try:
                            process.wait(5)
                        except subprocess.TimeoutExpired as error:
                            message = f"GPU runtime PID {process.pid} survived SIGKILL; see {log.name}"
                            print(f"briefgen: {message}", file=stream, flush=True)
                            raise RuntimeError(message) from error
                if owner_file:
                    owner_file.unlink(missing_ok=True)
            finally:
                if previous_handler is not None:
                    signal.signal(signal.SIGTERM, previous_handler)


def process_identity(pid):
    try:
        proc = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except FileNotFoundError:
        return None
    if proc[0] in {"Z", "X"}:
        return None
    return [Path("/proc/sys/kernel/random/boot_id").read_text().strip(), proc[19]]


class Calls:
    @classmethod
    def for_tandem(cls, out, root, lease):
        weights = sorted((root / "models/deepseek").glob("*IQ2_XS-00001-of-00006.gguf"))
        if len(weights) != 1:
            raise ValueError("expected one pinned DeepSeek first shard")
        return cls(out, root / "runtime/tandem/bin/llama-server", weights[0], lease)

    def __init__(self, out, runtime, weights, lease):
        self.out, self.runtime, self.weights, self.lease = out, runtime, weights, lease
        self.identity = None
        self.endpoint = None

    @contextmanager
    def tandem(self, root, *, reasoning="off", reasoning_format=None, reasoning_budget=None):
        if reasoning not in {"off", "on"}:
            raise ValueError("expected explicit reasoning mode")
        flags = ["-t", "8", "-cmoe", "--moe-cache-mib", "4096", "--reasoning", reasoning]
        if reasoning_format is not None:
            flags.extend(("--reasoning-format", reasoning_format))
        if reasoning_budget is not None:
            flags.extend(("--reasoning-budget", str(reasoning_budget)))
        context = tandem_context()
        environment = {**os.environ, "LLAMA_MOE_SHARE_TUNE": "0", "LLAMA_MOE_ARENA_RESERVE_MIB": "8192",
                       "LD_LIBRARY_PATH": os.pathsep.join((str(self.runtime.parent),
                           str(root / "runtime/toolchain/lib"), os.getenv("LD_LIBRARY_PATH", "")))}
        pin = read(self.weights.parent / "pinned-files.json")
        if not (self.weights.parent / "verified").is_file():
            raise ValueError("DeepSeek shard verification is missing")
        manifest = {row["path"]: row["lfs"]["oid"] for row in pin["files"]}
        if sha(self.weights) != manifest[self.weights.name]:
            raise ValueError("DeepSeek first shard differs from the verified manifest")
        self.identity = {"model": "DeepSeek V4.1 Flash/tandem",
                         "runtime_sha256": sha(self.runtime), "weights_sha256": manifest[self.weights.name],
                          "weights_revision": pin["revision"], "shards": manifest, "tandem_flags": flags,
                          "context_tokens": context}
        with model_server(self.runtime, self.weights, self.lease, self.out / "model.log", flags,
                          environment, root / "runtime/tandem/gpu-runtime-owner.json", context=context) as endpoint:
            self.endpoint = endpoint
            try:
                yield self
            finally:
                self.endpoint = None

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
        input_path = path.with_suffix(".input.json")
        payload = {"call": meta, "packet": packet, "schema": schema}
        raw_path = path.with_suffix(".response.json")
        if raw_path.exists() and (not input_path.exists() or read(input_path) != payload):
            raise ValueError(f"{name}: raw checkpoint inputs changed")
        save(input_path, payload)
        if not raw_path.exists():
            if self.endpoint:
                raw = completion(self.endpoint, request_data, 900)
            else:
                with model_server(self.runtime, self.weights, self.lease, self.out / "model.log") as endpoint:
                    raw = completion(endpoint, request_data, 180)
            save(raw_path, raw)
        choice = read(raw_path)["choices"][0]
        if choice.get("finish_reason") == "length":
            raise ModelOutputLimit(f"{name}: local model exhausted its token budget")
        try:
            result = validate(schema, json.loads(choice["message"]["content"]))
        except (ValueError, TypeError, KeyError) as error:
            raise ModelResponseError(f"{name}: invalid structured response: {error}", raw_path) from error
        save(path, {"call": meta, "output": result, "wall_seconds": round(time.monotonic()-started, 3)})
        return result
