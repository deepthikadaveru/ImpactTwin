"""Local Docker transport for the isolated ImpactTwin lab."""

import json
import re
import shutil
import subprocess

from ..config import settings


ROUTERS = frozenset(f"r{i}" for i in range(1, 6))


class LabAdapter:
    def __init__(self, distro=None):
        if distro is None:
            distro = settings.lab_wsl_distro
        if distro:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", distro):
                raise ValueError("Invalid local WSL distribution name.")
            self.command = ["wsl.exe", "--distribution", distro, "--user", "root", "--exec",
                            "/usr/bin/docker", "--host", "unix:///var/run/docker.sock"]
        else:
            self.command = ["docker"]

    def _run(self, *args, timeout=8, allowed=(0,)):
        if not shutil.which(self.command[0]):
            raise RuntimeError("The configured local Docker transport is unavailable.")
        try:
            result = subprocess.run([*self.command, *args], capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError("The local Docker command failed or timed out.") from exc
        if result.returncode not in allowed:
            raise RuntimeError((result.stderr or result.stdout or "Docker query failed").strip()[-500:])
        return result.stdout

    def containers(self):
        output = self._run("ps", "--no-trunc", "--filter", "label=containerlab=impacttwin",
                           "--format", "{{json .}}")
        rows = {}
        for line in output.splitlines():
            row = json.loads(line)
            name = row["Names"]
            if name in {f"clab-impacttwin-{router}" for router in ROUTERS}:
                rows[name.removeprefix("clab-impacttwin-")] = row
        return rows

    def status(self):
        try:
            containers = self.containers()
        except (RuntimeError, ValueError, KeyError) as exc:
            return {"available": False, "message": str(exc), "nodes": []}
        nodes = [{"name": r["Names"], "status": r["Status"], "image": r["Image"]}
                 for _, r in sorted(containers.items())]
        ready = containers.keys() == ROUTERS
        return {"available": ready, "message": "All five ImpactTwin containers detected." if ready else
                f"{len(nodes)} of five ImpactTwin containers detected.", "nodes": nodes}

    def exec(self, container, command, *, timeout=12, allowed=(0,)):
        if not re.fullmatch(r"[0-9a-f]{64}", container):
            raise ValueError("Expected the immutable ID of a verified lab router.")
        return self._run("exec", container, *command, timeout=timeout, allowed=allowed)
