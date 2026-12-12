"""Device placement and checkpoint runtime provenance for the matched campaign."""
from hashlib import sha256
import platform
import sys

import torch


def resolve_device(requested):
    if requested == "auto":
        requested = "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(requested)
    if device.type == "cpu":
        return torch.device("cpu")
    if device.type != "cuda" or not torch.cuda.is_available():
        raise ValueError(f"Training device {requested!r} is unavailable")
    torch.cuda.set_device(device.index if device.index is not None else 0)
    return torch.device("cuda", torch.cuda.current_device())


def move_tree(value, device):
    if isinstance(value, torch.Tensor):
        return value.detach().to(device)
    if isinstance(value, dict):
        return {key: move_tree(item, device) for key, item in value.items()}
    if isinstance(value, tuple):
        return tuple(move_tree(item, device) for item in value)
    if isinstance(value, list):
        return [move_tree(item, device) for item in value]
    return value


def runtime_identity(device):
    row = {"device": device.type, "platform": platform.system(), "python": platform.python_version(),
           "torch": str(torch.__version__), "cuda": torch.version.cuda if device.type == "cuda" else None}
    if device.type == "cuda":
        row.update(accelerator=torch.cuda.get_device_name(device),
                   capability=list(torch.cuda.get_device_capability(device)))
    return row


def restore_rng(state, device, runtime, *, allow_transition=False):
    previous = state.get("execution", [])
    prior = previous[-1]["runtime"] if previous else {"device": "cpu", "torch": state["config"]["torch"]}
    changed = any(runtime.get(key) != value for key, value in prior.items())
    checkpoint_exists = "rng" in state
    if changed and checkpoint_exists and not allow_transition:
        raise ValueError("Checkpoint runtime changed. Explicitly authorize a matched comparison runtime migration.")
    if checkpoint_exists:
        torch.set_rng_state(state["rng"])
    if device.type == "cuda":
        if checkpoint_exists and prior["device"] == "cuda":
            if "cuda_rng" not in state:
                raise ValueError("CUDA checkpoint is missing its recorded RNG state")
            torch.cuda.set_rng_state(state["cuda_rng"], device)
        elif checkpoint_exists:
            # CPU and CUDA use different generators. Keep the CPU bytes and derive a reproducible CUDA start.
            seed_bytes = sha256(state["rng"].numpy().tobytes()).digest()[:8]
            torch.cuda.manual_seed(int.from_bytes(seed_bytes, "big"))
    if changed or not previous:
        state.setdefault("execution", []).append({"runtime": runtime,
            "from_runtime": prior if checkpoint_exists else None,
            "stage": state["stage"], "epoch": state["epoch"], "cursor": state["cursor"]})


def store_rng(state, device):
    state["rng"] = torch.get_rng_state()
    if device.type == "cuda":
        state["cuda_rng"] = torch.cuda.get_rng_state(device)


def peak_resources(device):
    result = {}
    if sys.platform.startswith("linux"):
        from resource import RUSAGE_SELF, getrusage
        result["peak_ram_bytes"] = getrusage(RUSAGE_SELF).ru_maxrss * 1024
    if device.type == "cuda":
        result.update(gpu_allocated_bytes=torch.cuda.memory_allocated(device),
                      gpu_peak_allocated_bytes=torch.cuda.max_memory_allocated(device),
                      gpu_peak_reserved_bytes=torch.cuda.max_memory_reserved(device))
    return result
