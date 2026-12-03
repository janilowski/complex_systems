import os
import platform
import shlex
import subprocess
from urllib.parse import urlsplit

from opinionlab import storage

from .schemas import Runtime


def serve(args):
    template = storage.read_json(args.template, Runtime)
    url = urlsplit(template.server_url)
    if url.scheme != "http" or url.hostname not in ("127.0.0.1", "::1"):
        raise ValueError("llama-server requires a local HTTP address")
    model = args.model.resolve(strict=True)
    if not model.is_file():
        raise ValueError(f"Expected a GGUF file: {model}")
    if args.gpu_layers is not None and (args.device == "none" or args.gpu_layers <= 0):
        raise ValueError("--gpu-layers requires a GPU device and a positive layer count")

    hashes = template.gguf_sha256
    if len(hashes) == 1:
        hashes = {model.name: next(iter(hashes.values()))}
    elif model.name not in hashes:
        raise ValueError("Model filename must match a GGUF shard in the runtime template")

    hardware = platform.platform()
    backend = "CPU"
    if args.device != "none":
        devices = subprocess.run(
            [args.llama_server, "--list-devices"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        ).stdout
        for line in devices.splitlines():
            name, _, description = line.strip().partition(":")
            if name == args.device and description:
                hardware = f"{hardware}; {description.strip()}"
                backend = name.rstrip("0123456789")
                break
        else:
            raise ValueError(f"Device {args.device} unavailable. Run {args.llama_server} --list-devices.")

    context = args.context_size if args.context_size is not None else template.context_size
    layers = args.gpu_layers if args.gpu_layers is not None else ("0" if args.device == "none" else "all")
    command = [
        args.llama_server, "--model", str(model), "--alias", template.model_id,
        "--host", url.hostname, "--port", str(url.port or 80), "--ctx-size", str(context),
        "--parallel", "1", "--no-context-shift", "--jinja", "--reasoning", "off",
        "--device", args.device, "--gpu-layers", str(layers),
    ]
    runtime = Runtime.model_validate({
        **template.model_dump(),
        "launch_command": subprocess.list2cmdline(command) if os.name == "nt" else shlex.join(command),
        "hardware": hardware,
        "backend": backend,
        "context_size": context,
        "gguf_sha256": hashes,
    })
    try:
        storage.write_json(args.runtime, runtime)
    except FileExistsError:
        if storage.read_json(args.runtime, Runtime) != runtime:
            raise ValueError(f"Server settings differ from {args.runtime}\nExpected: {storage.read_json(args.runtime, Runtime)}\nGot: {runtime}") from None

    return subprocess.run(command).returncode
