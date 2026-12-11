"""Unprivileged entry point for the Omaguard widget."""

import base64
import fcntl
import hashlib
import inspect
import ipaddress
import json
import os
from pathlib import Path
import re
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


def config_sections(data):
    return re.split(r"(?im)(^[^\S\r\n]*\[(?:Interface|Peer)\][^\S\r\n]*(?:#[^\r\n]*)?\r?\n)",
                    data.decode("utf-8"))


def section_indexes(sections, kind):
    return [i for i in range(1, len(sections), 2) if sections[i].strip().lower().startswith("[" + kind + "]")]


def config_value(section, key):
    matches = re.findall(rf"(?im)^[^\S\r\n]*{key}[^\S\r\n]*=([^#\r\n]*)", section)
    return ", ".join(value.strip() for value in matches if value.strip())


def set_config_value(section, key, value, validate):
    if value == config_value(section, key):
        return section
    if any(char in value for char in "\r\n#\x00"):
        raise Failure("invalidEdit")
    value = validate(value)
    line = f"{key} = {value}\n" if value else ""
    pattern = rf"(?im)^[^\S\r\n]*{key}[^\S\r\n]*=[^\r\n]*(?:\r?\n|\Z)"
    return line + re.sub(pattern, "", section)


def address_list(value, parse):
    if not value.strip():
        return ""
    try:
        return ", ".join(str(parse(item.strip())) for item in value.split(","))
    except ValueError as error:
        raise Failure("invalidEdit") from error


def endpoint_value(value):
    value = value.strip()
    if not value:
        return ""
    host, sep, port = value.rpartition(":")
    if not sep or not port.isascii() or not port.isdigit() or len(port) > 5 or not 1 <= int(port) <= 65535:
        raise Failure("invalidEdit")
    if host.startswith("[") and host.endswith("]"):
        try:
            ipaddress.IPv6Address(host[1:-1])
        except ValueError as error:
            raise Failure("invalidEdit") from error
    elif not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", host):
        raise Failure("invalidEdit")
    if any(char in value for char in "\r\n#"):
        raise Failure("invalidEdit")
    return value


def edit_fields(data):
    sections = config_sections(data)
    indexes = section_indexes(sections, "interface")
    if len(indexes) != 1:
        raise Failure("invalidFile")
    return {
        "digest": hashlib.sha256(data).hexdigest(),
        "addresses": config_value(sections[indexes[0] + 1], "Address"),
        "peers": [{"endpoint": config_value(sections[i + 1], "Endpoint"),
                   "allowedIPs": config_value(sections[i + 1], "AllowedIPs")}
                  for i in section_indexes(sections, "peer")],
    }


def edited_config(data, fields):
    sections = config_sections(data)
    indexes = section_indexes(sections, "interface")
    peers = section_indexes(sections, "peer")
    if len(indexes) != 1 or len(peers) != len(fields["peers"]):
        raise Failure("invalidEdit")
    i = indexes[0] + 1
    sections[i] = set_config_value(sections[i], "Address", fields["addresses"],
                                   lambda value: address_list(value, ipaddress.ip_interface))
    for i, peer in zip(peers, fields["peers"]):
        sections[i + 1] = set_config_value(sections[i + 1], "Endpoint", peer["endpoint"], endpoint_value)
        sections[i + 1] = set_config_value(sections[i + 1], "AllowedIPs", peer["allowedIPs"],
                                           lambda value: address_list(value, lambda item: ipaddress.ip_network(item, strict=False)))
    edited = "".join(sections).encode("utf-8")
    if len(edited) > system.LIMIT:
        raise Failure("invalidEdit")
    return edited


def profile(name):
    return PROFILES / (system.valid_name(name) + ".conf")


# These published system.py helpers use the same metrics code as the
# standalone helper identified by this digest.
LEGACY_METRICS_ARTIFACT = "06528abef0605b0e90f3f551897a7b51c60ae9cfbb0618160223ee48088022ce"
LEGACY_METRICS_HELPERS = {
    "0749d4bad269bfee48fb40aec4d89bf331c16ab926eccec83bc00b681f921170",
    "55f89bb4f5aa43a925b64dcafb1f38e45415fb5022a8cc3c59c5e0c1bd582a63",
    "be0522287e62f9584dd904c21ac49be7c604a3cffc8af978566eab94f2baec1a",
}


METRICS_FUNCTIONS = (
    system.Failure, system.valid_name, system.interface_index, system.paths, system.active_index,
    system.wireguard_links, system.unit_names, system.metrics, system.caller, system.emit,
)
METRICS_RUNTIME = str(system.RUNTIME)


def metrics_helper_code():
    # Install only the code needed by the passwordless metrics entry point.
    preamble = (
        "#!/usr/bin/python -I\n"
        "import json\nimport os\nimport re\nimport socket\nimport subprocess\nimport sys\nimport time\n"
        "from pathlib import Path\n\n"
        f"NAME = re.compile({system.NAME.pattern!r})\n"
        f"RUNTIME = Path({METRICS_RUNTIME!r})\n"
    )
    entry = """
if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "metrics":
        emit(lambda: metrics(caller(), sys.argv[2]))
    else:
        print(json.dumps({"ok": False, "error": "operationFailed"}))
"""
    return (preamble + "\n\n".join(inspect.getsource(item) for item in METRICS_FUNCTIONS) + entry).encode("utf-8")


def helper_ready():
    try:
        if not os.access(system.HELPER, os.X_OK) or system.POLICY.read_bytes() != system.POLICY_DATA:
            return False
        installed = system.HELPER.read_bytes()
        expected = metrics_helper_code()
        if installed == expected:
            return True
        return (
            hashlib.sha256(expected).hexdigest() == LEGACY_METRICS_ARTIFACT
            and hashlib.sha256(installed).hexdigest() in LEGACY_METRICS_HELPERS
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
    save_new_profile(destination, data)
    return {"selected": name, **snapshot()}


def save_new_profile(destination, data):
    fd, temporary = tempfile.mkstemp(dir=PROFILES, prefix=".")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.link(temporary, destination)
    except FileExistsError as error:
        raise Failure("duplicate") from error
    finally:
        Path(temporary).unlink(missing_ok=True)


def elevate(action, name="", data=b"", approval="", **options):
    request = {"action": action, "name": name, "approval": approval, "data": base64.b64encode(data).decode("ascii"), **options}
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


def save_profile(name, data, current, fields, mode, approval, service, service_active):
    if fields["digest"] != current["digest"]:
        raise Failure("profileChanged")
    if fields.get("name", name) != name:
        raise Failure("invalidEdit")
    destination = profile(name)
    updated = edited_config(data, fields)
    if updated == data:
        return {"edited": True, "selected": name, **snapshot()}
    digest = hashlib.sha256(updated).hexdigest()
    remembered = approved()
    active = current["active"] or service_active
    if active and current["hooks"] and remembered.get(name) != digest:
        if mode not in ("once", "remember") or approval != digest:
            return {"confirmHooks": True, "digest": digest}

    system.atomic_write(destination, updated, 0o600)
    try:
        if active or service:
            elevate("editService" if service else "reconnect", name, updated,
                    previous=current["digest"], serviceActive=service_active,
                    directActive=current["active"] and not service_active)
    except (Failure, OSError, subprocess.SubprocessError):
        system.atomic_write(destination, data, 0o600)
        raise
    if mode == "remember" and current["hooks"] and approval == digest:
        remembered[name] = digest
        system.atomic_write(TRUST, json.dumps(remembered).encode(), 0o600)
    return {"edited": True, "selected": name, "transition": "connected" if active else "", **snapshot()}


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
        elevate(action, data=metrics_helper_code())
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
        if action in ("editFields", "saveProfile"):
            service_active = name in system.unit_names("list-units", "active")
            if current["conflict"] and not service_active:
                raise Failure("pairFirst")
            if action == "editFields":
                return {"editFields": edit_fields(data)}
            service = service_active or name in system.boot_enabled([name]) or (STORE / "units" / name).exists()
            mode, digest = extra[1:]
            fields = sys.stdin.buffer.readline(system.LIMIT * 2 + 1)
            if len(fields) > system.LIMIT * 2:
                raise Failure("invalidEdit")
            return save_profile(name, data, current, json.loads(fields), mode, digest, service, service_active)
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
