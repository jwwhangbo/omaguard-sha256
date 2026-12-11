"""Unprivileged entry point for the Omaguard widget."""

import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import system
from system import Failure

HOME = Path.home()
STORE = Path(os.getenv("XDG_DATA_HOME") or HOME / ".local/share") / "omaguard"
PROFILES = STORE / "profiles"
TRUST = STORE / "approved-hooks.json"
HOOKS = {"preup", "postup", "predown", "postdown"}
SYSTEM_CODE = Path(system.__file__)


def storage():
    os.umask(0o077)
    PROFILES.mkdir(mode=0o700, parents=True, exist_ok=True)
    STORE.chmod(0o700)
    PROFILES.chmod(0o700)


def approved():
    try:
        value = json.loads(TRUST.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def describe(name, data):
    try:
        config = data.decode("utf-8")
    except UnicodeError as error:
        raise Failure("invalidFile") from error
    lines = [line.partition("#")[0].strip() for line in config.split("\n")]
    if "[Interface]" not in lines or "\x00" in config:
        raise Failure("invalidFile")
    hooks, addresses, endpoints, allowed_ips = [], [], [], []
    in_peer = False
    for line in lines:
        if line.startswith("["):
            in_peer = line.casefold() == "[peer]"
        key, separator, value = line.partition("=")
        if not separator:
            continue
        key, value = key.strip().lower(), value.strip()
        if key in HOOKS and value:
            hooks.append(key)
        if key == "address":
            addresses.extend(value.split(","))
        if key == "endpoint":
            endpoints.append(value)
        if key == "allowedips" and in_peer:
            allowed_ips.extend(part.strip() for part in value.split(",") if part.strip())
    allowed_ips_text = ", ".join(allowed_ips)
    digest = hashlib.sha256(data).hexdigest()
    _, marker = system.paths(os.getuid(), name)
    active = bool(system.active_index(marker, name))
    return {
        "name": name,
        "addresses": ", ".join(part.strip() for part in addresses)[:240],
        "endpoints": ", ".join(endpoints)[:240],
        "allowedIPs": allowed_ips_text if len(allowed_ips_text) <= 1024 else allowed_ips_text[:1023] + "…",
        "hooks": bool(hooks),
        "digest": digest,
        "active": active,
        "conflict": bool(system.interface_index(name)) and not active,
    }


def profile(name):
    return PROFILES / (system.valid_name(name) + ".conf")


def helper_ready():
    try:
        return (
            os.access(system.HELPER, os.X_OK)
            and system.POLICY.is_file()
            and system.HELPER.read_bytes() == SYSTEM_CODE.read_bytes()
        )
    except OSError:
        return False


def tools_installed():
    result = subprocess.run(
        ["/usr/bin/pacman", "-Q", "--", "wireguard-tools"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    return result.returncode == 0


def snapshot():
    if not tools_installed():
        return {"profiles": [], "helper": False, "tools": False}

    profiles = []
    live = system.wireguard_links()
    services = system.unit_names("list-units", "active")
    known = STORE / "units"
    saved = {path.stem for path in PROFILES.glob("*.conf")}
    known_names = {path.name for path in known.iterdir()} if known.is_dir() else set()
    candidates = saved | live.keys() | services | known_names
    enabled = system.boot_enabled(candidates)
    for name in sorted(candidates | enabled):
        try:
            system.valid_name(name)
            local = name in saved
            item = describe(name, system.private_read(profile(name))) if local else {"name": name}
            managed = bool(item.get("active"))
            service = name in services
            external = name in live and not managed and not service
            item.update(local=local, service=service, boot=name in enabled, external=external,
                        useService=service or (not managed and not external and name in enabled | known_names),
                        active=managed or service or external,
                        conflict=bool(item.get("conflict")) and not service and not external)
            profiles.append(item)
        except (Failure, OSError):
            continue
    return {
        "profiles": profiles,
        "helper": helper_ready(),
        "tools": True,
    }


def import_profile(name, data):
    destination = profile(name)
    describe(name, data)
    fd, temporary = tempfile.mkstemp(dir=PROFILES, prefix=".")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.link(temporary, destination)
    except FileExistsError as error:
        raise Failure("duplicate") from error
    finally:
        Path(temporary).unlink(missing_ok=True)
    return {"selected": name, **snapshot()}


def elevate(action, name="", data=b"", approval=""):
    request = {"action": action, "name": name, "approval": approval, "data": base64.b64encode(data).decode("ascii")}
    # Stream the reviewed worker and its immutable request over stdin. The
    # config and keys stay out of command arguments and the environment.
    source = SYSTEM_CODE.read_bytes()
    payload = source.rsplit(b'\nif __name__ == "__main__":', 1)[0]
    payload += b"\nemit(lambda: privileged_request(" + repr(request).encode("ascii") + b", caller()))\n"
    return call_authorized(["/usr/bin/python", "-I", "-"], payload)


def call_authorized(command, payload=None):
    result = subprocess.run(
        ["/usr/bin/pkexec", "--disable-internal-agent", *command],
        input=payload, capture_output=True, check=False,
    )
    if result.returncode:
        raise Failure("cancelled" if result.returncode == 126 else "authorizationFailed")
    try:
        reply = json.loads(result.stdout)
    except ValueError as error:
        raise Failure("operationFailed") from error
    if not reply["ok"]:
        raise Failure(reply["error"])
    return reply


def execute(args):
    storage()
    action, *extra = args
    if action == "list":
        return snapshot()
    if action == "listSystem":
        return elevate(action)
    if action == "importSystem":
        name = system.valid_name(extra[0])
        if profile(name).exists():
            raise Failure("duplicate")
        result = elevate(action, name)
        return import_profile(name, base64.b64decode(result["data"], validate=True))
    if action == "import":
        path = Path(extra[0])
        if path.suffix != ".conf":
            raise Failure("invalidFile")
        name = system.valid_name(extra[1] if len(extra) > 1 else path.stem)
        return import_profile(name, system.private_read(path))
    if action == "metrics":
        return call_authorized([str(system.HELPER), "metrics", system.valid_name(extra[0])])
    if action == "install":
        elevate(action, data=SYSTEM_CODE.read_bytes())
        return snapshot()

    name = system.valid_name(extra[0])
    with (STORE / "lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        destination = profile(name)
        if action in ("start", "stop", "enable", "disable"):
            mode, supplied = (extra[1:] or ["check", ""])
            remembered = approved()
            digest = supplied if mode in ("once", "remember") else remembered.get(name, "")
            data = system.private_read(destination) if destination.exists() and action == "enable" else b""
            result = elevate(action, name, data, digest)
            if result.get("confirmHooks"):
                return result
            if mode == "remember" and digest:
                remembered[name] = digest
                system.atomic_write(TRUST, json.dumps(remembered).encode(), 0o600)
            known = STORE / "units"
            known.mkdir(mode=0o700, exist_ok=True)
            (known / name).touch(mode=0o600)
            return {"transition": {"start": "connected", "stop": "disconnected"}.get(action, ""), **snapshot()}
        data = system.private_read(destination)
        current = describe(name, data)
        if action in ("up", "pair"):
            mode, digest = extra[1:]
            remembered = approved()
            if current["hooks"] and remembered.get(name) != current["digest"]:
                if mode not in {"once", "remember"} or digest != current["digest"]:
                    return {"confirmHooks": True, "digest": current["digest"]}
            elevate(action, name, data)
            if mode == "remember" and current["hooks"] and digest == current["digest"]:
                remembered[name] = digest
                system.atomic_write(TRUST, json.dumps(remembered).encode(), 0o600)
            return {"transition": "connected" if action == "up" else "", **snapshot()}
        if action in {"down", "remove"}:
            if action == "remove" and name in system.boot_enabled([name]):
                raise Failure("disableFirst")
            if action == "remove" and name in system.unit_names("list-units", "active"):
                elevate("stop", name)
                current["active"] = True
            elif action == "remove" and current["conflict"]:
                raise Failure("pairFirst")
            elif current["active"]:
                elevate("down", name)
            if action == "remove":
                destination.unlink()
                (STORE / "units" / name).unlink(missing_ok=True)
                remembered = approved()
                if name in remembered:
                    del remembered[name]
                    system.atomic_write(TRUST, json.dumps(remembered).encode(), 0o600)
            return {"transition": "disconnected" if current["active"] else "", **snapshot()}
    raise Failure("operationFailed")


if __name__ == "__main__":
    system.emit(lambda: execute(sys.argv[1:]))
