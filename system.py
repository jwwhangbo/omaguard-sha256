#!/usr/bin/python -I
"""Privileged Omaguard operations. Only metrics is exposed without a prompt."""

import base64
import hashlib
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time

LIMIT = 256 * 1024
NAME = re.compile(r"[A-Za-z0-9_=+.-]{1,15}\Z")
RUNTIME = Path("/run/omaguard")
SYSTEM = Path("/etc/wireguard")
HELPER = Path("/usr/local/libexec/omaguard-metrics")
POLICY = Path("/usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy")
POLICY_DATA = b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN" "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <action id="io.github.jwwhangbo.omaguard.metrics">
    <description>Read statistics for your Omaguard tunnel</description>
    <message>Authentication is required to read Omaguard tunnel statistics</message>
    <defaults><allow_any>no</allow_any><allow_inactive>no</allow_inactive><allow_active>yes</allow_active></defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/local/libexec/omaguard-metrics</annotate>
  </action>
</policyconfig>
"""


class Failure(Exception):
    pass


def valid_name(name):
    if not NAME.fullmatch(name) or name in {".", ".."}:
        raise Failure("invalidName")
    return name


def interface_index(name):
    try:
        return socket.if_nametoindex(name)
    except OSError:
        return 0


def private_read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise Failure("invalidFile")
        data = stream.read(LIMIT + 1)
    if not data or len(data) > LIMIT:
        raise Failure("invalidFile")
    return data


def atomic_write(path, data, mode):
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".")
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def paths(uid, name):
    return RUNTIME / "private" / str(uid) / (name + ".conf"), RUNTIME / "status" / str(uid) / name


def active_index(marker, name):
    try:
        recorded = int(marker.read_text())
    except (OSError, ValueError):
        return 0
    return recorded if interface_index(name) == recorded else 0


def wireguard_links():
    result = subprocess.run(["/usr/bin/ip", "-j", "-d", "link", "show", "type", "wireguard"],
                            capture_output=True, check=False)
    if result.returncode:
        return {}
    return {link["ifname"]: link["ifindex"] for link in json.loads(result.stdout)}


def unit_names(command, state):
    result = subprocess.run(["/usr/bin/systemctl", command, "--state=" + state, "--plain",
                             "--no-legend", "--no-pager", "wg-quick@*.service"],
                            capture_output=True, text=True, check=False)
    names = set()
    for line in result.stdout.splitlines():
        unit = line.split()[0]
        if unit.startswith("wg-quick@") and unit.endswith(".service"):
            name = unit[len("wg-quick@"):-len(".service")]
            if NAME.fullmatch(name) and name not in (".", ".."):
                names.add(name)
    return names


def boot_enabled(names, *, root=None):
    # list-unit-files can omit enabled instances of a template. Include
    # boot links to discover offline instances, then query concrete units.
    config = (root or Path("/")) / "etc/systemd/system"
    candidates = set(names)
    for link in config.glob("*.wants/wg-quick@*.service"):
        candidates.add(link.name[len("wg-quick@"):-len(".service")])
    ordered = sorted(name for name in candidates if NAME.fullmatch(name) and name not in (".", ".."))
    if not ordered:
        return set()
    command = ["/usr/bin/systemctl"]
    if root is not None:
        command.append("--root=" + str(root))
    result = subprocess.run(command + ["is-enabled", "--"] + ["wg-quick@" + name + ".service" for name in ordered],
                            capture_output=True, text=True, check=False)
    return {name for name, state in zip(ordered, result.stdout.splitlines()) if state == "enabled"}


def service_action(action, name, data, approval):
    name = valid_name(name)
    config = SYSTEM / (name + ".conf")
    if action in ("enable", "start"):
        try:
            existing = private_read(config)
        except FileNotFoundError:
            if action != "enable" or not data:
                raise Failure("missingSystemConfig")
            existing = None
        if action == "enable" and existing is not None and data and data != existing:
            raise Failure("differentConfig")
        contents = existing if existing is not None else data
        digest = hashlib.sha256(contents).hexdigest()
        if re.search(rb"(?im)^\s*(?:PreUp|PostUp|PreDown|PostDown)\s*=", contents) and approval != digest:
            return {"confirmHooks": True, "digest": digest}
        if existing is None:
            SYSTEM.mkdir(mode=0o700, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=SYSTEM) as temp:
                temp.write(contents)
                temp.flush()
                os.link(temp.name, config)

    unit = "wg-quick@" + name + ".service"
    subprocess.run(["/usr/bin/systemctl", action, "--", unit], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {}


def change(uid, action, name, config):
    name = valid_name(name)
    RUNTIME.mkdir(mode=0o755, exist_ok=True)
    with (RUNTIME / "lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return change_locked(uid, action, name, config)


def change_locked(uid, action, name, config):
    snapshot, marker = paths(uid, name)
    active = active_index(marker, name)
    if action in ("up", "pair"):
        if active:
            raise Failure("alreadyActive")
        if action == "pair":
            index = wireguard_links().get(name)
            if not index or name in unit_names("list-units", "active"):
                raise Failure("nameInUse")
            for other in (RUNTIME / "status").glob("*/" + name):
                if active_index(other, name):
                    raise Failure("nameInUse")
        elif interface_index(name):
            raise Failure("nameInUse")
        if not config or len(config) > LIMIT:
            raise Failure("invalidFile")
        snapshot.parent.parent.mkdir(mode=0o700, exist_ok=True)
        snapshot.parent.mkdir(mode=0o700, exist_ok=True)
        marker.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        atomic_write(snapshot, config, 0o600)
        if action == "pair":
            if interface_index(name) != index:
                raise Failure("offline")
            atomic_write(marker, str(index).encode(), 0o644)
            return {}
    elif not active:
        if interface_index(name):
            raise Failure("nameInUse")
        snapshot.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        return {}

    # All hook output stays out of the UI and may contain secrets.
    with tempfile.TemporaryDirectory(dir=snapshot.parent) as directory:
        working_config = Path(directory) / snapshot.name
        atomic_write(working_config, snapshot.read_bytes(), 0o600)
        result = subprocess.run(
            ["/usr/bin/wg-quick", action, working_config],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=False, cwd="/", env={"PATH": "/usr/bin:/usr/sbin", "LC_ALL": "C"},
        )
    index = interface_index(name)
    if index and ((action == "up" and not result.returncode) or index == active):
        atomic_write(marker, str(index).encode(), 0o644)
    else:
        snapshot.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
    if result.returncode or (action == "up" and not index) or (action == "down" and index == active):
        raise Failure("connectFailed" if action == "up" else "disconnectFailed")
    return {}


def reconnect(uid, name, new_name, config):
    name, new_name = valid_name(name), valid_name(new_name)
    RUNTIME.mkdir(mode=0o755, exist_ok=True)
    with (RUNTIME / "lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return reconnect_locked(uid, name, new_name, config)


def reconnect_locked(uid, name, new_name, config):
    saved, marker = paths(uid, name)
    if not active_index(marker, name) or name in unit_names("list-units", "active"):
        raise Failure("profileChanged")
    if new_name != name and interface_index(new_name):
        raise Failure("nameInUse")
    previous = private_read(saved)
    try:
        change_locked(uid, "down", name, b"")
        change_locked(uid, "up", new_name, config)
    except (Failure, OSError, subprocess.SubprocessError) as error:
        try:
            if not active_index(marker, name):
                change_locked(uid, "up", name, previous)
        except (Failure, OSError, subprocess.SubprocessError) as rollback:
            raise Failure("reconnectRestoreFailed") from rollback
        raise Failure("editReconnectFailed") from error
    return {}


def edit_service(uid, name, config, expected, service_active, direct_active):
    name = valid_name(name)
    path = SYSTEM / (name + ".conf")
    try:
        previous = private_read(path)
    except FileNotFoundError as error:
        raise Failure("missingSystemConfig") from error
    if hashlib.sha256(previous).hexdigest() != expected:
        raise Failure("differentConfig")
    if service_active != (name in unit_names("list-units", "active")):
        raise Failure("profileChanged")
    _, marker = paths(uid, name)
    if not service_active and (direct_active != bool(active_index(marker, name))
                               or (not direct_active and interface_index(name))):
        raise Failure("profileChanged")
    installed = False
    try:
        if service_active:
            service_action("stop", name, b"", "")
        atomic_write(path, config, 0o600)
        installed = True
        if service_active:
            service_action("start", name, b"", hashlib.sha256(config).hexdigest())
        elif direct_active:
            reconnect_locked(uid, name, name, config)
    except (Failure, OSError, subprocess.SubprocessError) as error:
        try:
            if installed:
                atomic_write(path, previous, 0o600)
            if service_active and name not in unit_names("list-units", "active"):
                service_action("start", name, b"", hashlib.sha256(previous).hexdigest())
        except (Failure, OSError, subprocess.SubprocessError) as rollback:
            raise Failure("reconnectRestoreFailed") from rollback
        if isinstance(error, Failure):
            raise
        raise Failure("editReconnectFailed") from error
    return {}


def metrics(uid, name):
    name = valid_name(name)
    _, marker = paths(uid, name)
    index = active_index(marker, name)
    is_service = False
    if not index and name in unit_names("list-units", "active"):
        index = wireguard_links().get(name, 0)
        is_service = bool(index)
    if not index:
        raise Failure("offline")
    output = {}
    for kind in ("latest-handshakes", "transfer"):
        data = subprocess.check_output(["/usr/bin/wg", "show", name, kind], stderr=subprocess.DEVNULL, timeout=4)
        output[kind] = [line.split()[1:] for line in data.splitlines() if line.strip()]
    current = wireguard_links().get(name, 0) if is_service else active_index(marker, name)
    if current != index:
        raise Failure("offline")
    return {
        "index": index,
        "time": time.monotonic(),
        "handshake": max((int(row[0]) for row in output["latest-handshakes"]), default=0),
        "rx": sum(int(row[0]) for row in output["transfer"]),
        "tx": sum(int(row[1]) for row in output["transfer"]),
    }


def privileged_request(request, uid):
    # Keep status marker directories traversable by the desktop user.
    os.umask(0o022)
    action = request["action"]
    if action in ("enable", "disable", "start", "stop"):
        return service_action(action, request["name"], base64.b64decode(request["data"], validate=True),
                              request.get("approval", ""))
    if action in ("reconnect", "editService"):
        data = base64.b64decode(request["data"], validate=True)
        if not data or len(data) > LIMIT:
            raise Failure("invalidEdit")
        if action == "editService":
            RUNTIME.mkdir(mode=0o755, exist_ok=True)
            with (RUNTIME / "lock").open("ab") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                return edit_service(uid, request["name"], data, request["previous"],
                                    request["serviceActive"], request["directActive"])
        return reconnect(uid, request["name"], request["newName"], data)
    if action in ("up", "down", "pair"):
        return change(uid, action, request["name"], base64.b64decode(request.get("data", ""), validate=True))
    if action == "listSystem":
        names = sorted(path.stem for path in SYSTEM.glob("*.conf") if NAME.fullmatch(path.stem)
                       and not path.is_symlink() and path.is_file())
        return {"names": names}
    if action == "importSystem":
        path = SYSTEM / (valid_name(request["name"]) + ".conf")
        return {"data": base64.b64encode(private_read(path)).decode("ascii")}
    if action == "install":
        code = base64.b64decode(request["data"], validate=True)
        HELPER.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        atomic_write(HELPER, code, 0o755)
        atomic_write(POLICY, POLICY_DATA, 0o644)
        return {}
    raise Failure("operationFailed")


def caller():
    if os.geteuid() != 0 or not os.environ.get("PKEXEC_UID", "").isdigit():
        raise Failure("authorizationFailed")
    return int(os.environ["PKEXEC_UID"])


def emit(operation):
    try:
        result = operation()
        print(json.dumps({"ok": True, **result}))
    except Failure as error:
        print(json.dumps({"ok": False, "error": str(error)}))
    except (OSError, ValueError, subprocess.SubprocessError):
        print(json.dumps({"ok": False, "error": "operationFailed"}))


if __name__ == "__main__":
    # The installed Polkit action permits this read-only entry point.
    if len(sys.argv) == 3 and sys.argv[1] == "metrics":
        emit(lambda: metrics(caller(), sys.argv[2]))
    else:
        print(json.dumps({"ok": False, "error": "operationFailed"}))
