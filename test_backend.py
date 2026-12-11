import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import backend
import system


CONFIG = b"[Interface]\nAddress = 10.8.0.2/24\n[Peer]\nEndpoint = <img src=test>\n"
HOOK = CONFIG + b"PostUp = echo sample\n"


class HelperCompatibilityTest(unittest.TestCase):
    def test_unrelated_system_update_keeps_installed_helper_ready(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            helper = root / "metrics"
            helper.write_bytes(backend.SYSTEM_CODE.read_bytes())
            helper.chmod(0o755)
            policy = root / "metrics.policy"
            policy.write_bytes(system.POLICY_DATA)
            updated = root / "system.py"
            updated.write_bytes(helper.read_bytes() + b"\n# Unrelated tunnel update\n")
            with patch.multiple(system, HELPER=helper, POLICY=policy), patch.object(backend, "SYSTEM_CODE", updated):
                self.assertTrue(backend.helper_ready())


    def test_helper_checks_metrics_code_and_policy(self):
        import subprocess

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            helper = root / "metrics"
            code = backend.metrics_helper_code()
            helper.write_bytes(code)
            helper.chmod(0o755)
            policy = root / "metrics.policy"
            policy.write_bytes(system.POLICY_DATA)
            with patch.multiple(system, HELPER=helper, POLICY=policy):
                self.assertTrue(backend.helper_ready())
                with patch.object(backend, "metrics_helper_code", return_value=code + b"\n# Metrics update\n"):
                    self.assertFalse(backend.helper_ready())
                policy.write_bytes(b"unexpected policy")
                self.assertFalse(backend.helper_ready())
            result = subprocess.check_output([str(helper), "install"], text=True)
            self.assertEqual(json.loads(result), {"ok": False, "error": "operationFailed"})


class BootDetectionTest(unittest.TestCase):
    def test_real_template_enable_and_disable(self):
        import shutil
        import subprocess

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            units = root / "usr/lib/systemd/system"
            units.mkdir(parents=True)
            shutil.copy("/usr/lib/systemd/system/wg-quick@.service", units)
            command = ["/usr/bin/systemctl", "--root=" + directory]
            def toggle(action):
                subprocess.run(command + [action, "wg-quick@og-test.service"], capture_output=True, check=True)
            self.assertEqual(system.boot_enabled(["og-test"], root=root), set())
            toggle("enable")
            self.assertEqual(system.boot_enabled(["another"], root=root), {"og-test"})
            toggle("disable")
            self.assertEqual(system.boot_enabled(["og-test", "another"], root=root), set())


class ProfilesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        location = Path(directory.name)
        store = location / "data"
        changes = patch.multiple(backend, STORE=store, PROFILES=store / "profiles", TRUST=store / "trust.json")
        changes.start()
        self.addCleanup(changes.stop)
        runtime = patch.object(system, "RUNTIME", location / "runtime")
        runtime.start()
        self.addCleanup(runtime.stop)
        self.live = {}
        self.services = set()
        self.enabled = set()
        links = patch.object(system, "wireguard_links", return_value=self.live)
        units = patch.object(system, "unit_names", side_effect=lambda command, _: self.services if command == "list-units" else self.enabled)
        boot = patch.object(system, "boot_enabled", return_value=self.enabled)
        boot.start()
        self.addCleanup(boot.stop)
        links.start()
        units.start()
        self.addCleanup(links.stop)
        self.addCleanup(units.stop)
        self.locations = location
        old_mask = os.umask(0o077)
        self.addCleanup(os.umask, old_mask)

    def test_import_is_private_and_duplicate_cannot_replace_it(self):
        config = self.locations / "test.conf"
        config.write_bytes(CONFIG)
        result = backend.execute(["import", str(config)])
        self.assertEqual(result["selected"], "test")
        self.assertEqual(result["profiles"][0]["endpoints"], "<img src=test>")
        self.assertEqual(config.read_bytes(), backend.profile("test").read_bytes())
        self.assertEqual(backend.profile("test").stat().st_mode & 0o777, 0o600)
        self.assertEqual(backend.PROFILES.stat().st_mode & 0o777, 0o700)
        config.write_bytes(HOOK)
        with self.assertRaisesRegex(system.Failure, "duplicate"):
            backend.execute(["import", str(config)])
        self.assertEqual(backend.profile("test").read_bytes(), CONFIG)

    def test_allowed_ips_from_all_peers_appear_in_saved_profile(self):
        config = self.locations / "allowed.conf"
        config.write_bytes(
            b"[Interface]\nAddress = 10.8.0.2/24\n"
            b"[Peer]\nAllowedIPs = 10.8.0.0/24, fd00::/64 # local networks\n"
            b"AllowedIPs = 192.168.1.0/24\n"
            b"[Peer]\nAllowedIPs = 0.0.0.0/0, ::/0\n"
        )
        backend.execute(["import", str(config)])
        profile = backend.execute(["list"])["profiles"][0]
        self.assertEqual(profile["addresses"], "10.8.0.2/24")
        self.assertEqual(profile["allowedIPs"], "10.8.0.0/24, fd00::/64, 192.168.1.0/24, 0.0.0.0/0, ::/0")

    def editable_profile(self):
        data = (
            b"[Interface]\nPrivateKey = key\nAddress = 10.8.0.2/24\nDNS = 1.1.1.1\n"
            b"[Peer]\nPublicKey = one\nEndpoint = one.example:51820\nAllowedIPs = 10.9.0.0/24\n"
            b"[Peer]\nPublicKey = two\nAllowedIPs = 10.10.0.0/24\n"
        )
        file = self.locations / "edit.conf"
        file.write_bytes(data)
        backend.execute(["import", str(file)])
        fields = backend.execute(["editFields", "edit"])["editFields"]
        return data, fields

    def save_fields(self, fields):
        stdin = type("Stdin", (), {"buffer": io.BytesIO(json.dumps(fields).encode())})()
        with patch.object(backend.sys, "stdin", stdin):
            return backend.execute(["saveProfile", "edit", "check", ""])

    def test_save_preserves_peer_mapping_and_other_settings(self):
        original, fields = self.editable_profile()
        fields["addresses"] = "10.8.0.3/24, fd00::2/64"
        fields["peers"][0] = {"endpoint": "[2001:db8::1]:51820", "allowedIPs": "10.12.0.0/24"}
        with patch.object(backend, "elevate") as elevate:
            result = self.save_fields(fields)
        saved = backend.profile("edit").read_bytes()
        self.assertEqual(result["selected"], "edit")
        self.assertIn(b"PrivateKey = key\n", saved)
        self.assertIn(b"DNS = 1.1.1.1\n", saved)
        self.assertTrue(saved.endswith(original[original.index(b"[Peer]\nPublicKey = two"):]))
        self.assertIn(b"Endpoint = [2001:db8::1]:51820\n", saved)
        elevate.assert_not_called()

    def test_save_rejects_an_interface_rename(self):
        original, fields = self.editable_profile()
        fields["name"] = "renamed"
        with patch.object(backend, "elevate") as elevate:
            with self.assertRaisesRegex(system.Failure, "invalidEdit"):
                self.save_fields(fields)
            elevate.assert_not_called()
        self.assertEqual(backend.profile("edit").read_bytes(), original)
        self.assertFalse(backend.profile("renamed").exists())

    def test_save_rejects_injected_directives(self):
        original, fields = self.editable_profile()
        fields["addresses"] = "fd00::2%test\nPostUp = echo injected"
        with self.assertRaisesRegex(system.Failure, "invalidEdit"):
            self.save_fields(fields)
        self.assertEqual(backend.profile("edit").read_bytes(), original)

    def test_active_save_reconnects_and_failed_save_restores_file(self):
        original, fields = self.editable_profile()
        fields["addresses"] = "10.8.0.3/24"
        _, marker = system.paths(os.getuid(), "edit")
        marker.parent.mkdir(parents=True)
        marker.write_text("42")
        with patch.object(system, "interface_index", return_value=42):
            with patch.object(backend, "elevate", side_effect=system.Failure("editReconnectFailed")):
                with self.assertRaisesRegex(system.Failure, "editReconnectFailed"):
                    self.save_fields(fields)
            self.assertEqual(backend.profile("edit").read_bytes(), original)
            with patch.object(backend, "elevate") as elevate:
                result = self.save_fields(fields)
            self.assertEqual(result["transition"], "connected")
            self.assertEqual(elevate.call_args.args[:2], ("reconnect", "edit"))
            self.assertIn(b"Address = 10.8.0.3/24", elevate.call_args.args[2])

    def test_service_restart_restores_previous_config_on_failure(self):
        self.services.add("edit")
        old, fields = self.editable_profile()
        fields["addresses"] = "10.8.0.3/24"
        new = backend.edited_config(old, fields)
        directory = self.locations / "system"
        directory.mkdir()
        path = directory / "edit.conf"
        path.write_bytes(old)

        def service(action, name, data, approval):
            if action == "stop":
                self.services.clear()
            elif path.read_bytes() == new:
                raise system.Failure("operationFailed")
            else:
                self.services.add(name)
            return {}

        digest = hashlib.sha256(old).hexdigest()
        with patch.object(system, "SYSTEM", directory), patch.object(system, "service_action", side_effect=service) as call:
            with self.assertRaisesRegex(system.Failure, "operationFailed"):
                system.edit_service(os.getuid(), "edit", new, digest, True, False)
        self.assertEqual(path.read_bytes(), old)
        self.assertIn("edit", self.services)
        self.assertEqual([entry.args[0] for entry in call.call_args_list], ["stop", "start", "start"])

    def test_hook_approval_is_bound_to_exact_content(self):
        config = self.locations / "test.conf"
        config.write_bytes(HOOK)
        backend.execute(["import", str(config)])
        with patch.object(backend, "elevate") as elevate:
            request = backend.execute(["up", "test", "check", ""])
            self.assertTrue(request["confirmHooks"])
            elevate.assert_not_called()
            backend.execute(["up", "test", "remember", request["digest"]])
            elevate.assert_called_once_with("up", "test", HOOK)
            elevate.reset_mock()
            backend.execute(["up", "test", "check", ""])
            elevate.assert_called_once_with("up", "test", HOOK)
            elevate.reset_mock()
            backend.profile("test").write_bytes(HOOK + b"# changed\n")
            self.assertTrue(backend.execute(["up", "test", "once", request["digest"]])["confirmHooks"])
            elevate.assert_not_called()

    def test_remove_keeps_profile_when_disconnect_fails(self):
        config = self.locations / "test.conf"
        config.write_bytes(CONFIG)
        backend.execute(["import", str(config)])
        _, marker = system.paths(os.getuid(), "test")
        marker.parent.mkdir(parents=True)
        marker.write_text("42")
        with patch.object(system, "interface_index", return_value=42):
            with patch.object(backend, "elevate", side_effect=system.Failure("disconnectFailed")) as elevate:
                with self.assertRaisesRegex(system.Failure, "disconnectFailed"):
                    backend.execute(["remove", "test"])
                elevate.assert_called_once_with("down", "test")
            self.assertTrue(backend.profile("test").exists())
            with patch.object(backend, "elevate"):
                result = backend.execute(["remove", "test"])
            self.assertEqual(result["transition"], "disconnected")
            self.assertFalse(backend.profile("test").exists())

    def test_privileged_snapshot_used_for_down(self):
        observed = []
        index = 0

        def simulate(command, **_):
            nonlocal index
            observed.append(command[-1].read_bytes())
            index = 42 if command[1] == "up" else 0
            return type("Result", (), {"returncode": 0})()

        with patch.object(system, "interface_index", side_effect=lambda _: index), patch.object(system.subprocess, "run", side_effect=simulate):
            system.change(1000, "up", "test", HOOK)
            _, marker = system.paths(1000, "test")
            self.assertEqual(system.active_index(marker, "test"), 42)
            system.change(1000, "down", "test", b"")
            self.assertEqual(system.active_index(marker, "test"), 0)
        self.assertEqual(observed, [HOOK, HOOK])

    def test_failed_up_does_not_claim_an_external_interface(self):
        with patch.object(system, "interface_index", side_effect=[0, 41]), patch.object(
            system.subprocess, "run", return_value=type("Result", (), {"returncode": 1})()
        ):
            with self.assertRaisesRegex(system.Failure, "connectFailed"):
                system.change(1000, "up", "test", HOOK)
        snapshot, marker = system.paths(1000, "test")
        self.assertFalse(marker.exists())
        self.assertFalse(snapshot.exists())

    def test_discover_and_stop_systemd_tunnel_then_offer_reconnect(self):
        self.live.update(home=10, travel=12)
        self.services.add("home")
        rows = {p["name"]: p for p in backend.execute(["list"])["profiles"]}
        self.assertTrue(rows["home"]["useService"])
        self.assertTrue(rows["travel"]["external"])
        self.assertFalse(rows["travel"]["useService"])
        with patch.object(backend, "elevate", return_value={}) as elevate:
            backend.execute(["stop", "home"])
            elevate.assert_called_once_with("stop", "home", b"", "")
        self.services.clear()
        del self.live["home"]
        row = backend.snapshot()["profiles"][0]
        self.assertTrue(row["useService"])
        self.assertFalse(row["active"])

    def test_pair_records_existing_interface_without_bouncing_it(self):
        self.live["home"] = 42
        with patch.object(system, "interface_index", return_value=42), patch.object(system.subprocess, "run") as run:
            system.change(1000, "pair", "home", CONFIG)
            run.assert_not_called()
            snapshot, marker = system.paths(1000, "home")
            self.assertEqual(snapshot.read_bytes(), CONFIG)
            self.assertEqual(system.active_index(marker, "home"), 42)

    def test_boot_switch_preserves_existing_config_and_live_state(self):
        directory = self.locations / "system"
        with patch.object(system, "SYSTEM", directory), patch.object(system.subprocess, "run") as run:
            warning = system.service_action("enable", "home", HOOK, "")
            self.assertTrue(warning["confirmHooks"])
            run.assert_not_called()
            system.service_action("enable", "home", HOOK, warning["digest"])
            config = directory / "home.conf"
            self.assertEqual(config.read_bytes(), HOOK)
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)
            self.assertEqual(run.call_args.args[0], ["/usr/bin/systemctl", "enable", "--", "wg-quick@home.service"])
            with self.assertRaisesRegex(system.Failure, "differentConfig"):
                system.service_action("enable", "home", CONFIG, "")
            self.assertEqual(config.read_bytes(), HOOK)
            system.service_action("disable", "home", b"", "")
            self.assertEqual(run.call_args.args[0], ["/usr/bin/systemctl", "disable", "--", "wg-quick@home.service"])

    def test_metrics_aggregate_peers(self):
        _, marker = system.paths(1000, "test")
        marker.parent.mkdir(parents=True)
        marker.write_text("42")
        with patch.object(system, "interface_index", return_value=42), patch.object(
            system.subprocess, "check_output", side_effect=[b"a\t123\nb\t456\n", b"a\t10\t20\nb\t30\t40\n"]
        ):
            result = system.metrics(1000, "test")
        self.assertEqual((result["handshake"], result["rx"], result["tx"]), (456, 40, 60))

    def test_metrics_work_for_active_systemd_service(self):
        self.live["smsoft"] = 17
        self.services.add("smsoft")
        with patch.object(
            system.subprocess, "check_output", side_effect=[b"a\t789\n", b"a\t100\t250\n"]
        ):
            result = system.metrics(1000, "smsoft")
        self.assertEqual((result["index"], result["handshake"], result["rx"], result["tx"]), (17, 789, 100, 250))

        self.services.clear()
        with self.assertRaisesRegex(system.Failure, "offline"):
            system.metrics(1000, "smsoft")


if __name__ == "__main__":
    unittest.main()
