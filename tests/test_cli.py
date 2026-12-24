import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
TOOL = str(ENGINE / "hubdeck")


class Cli(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        fake = self.home / "fake-bin" / "systemctl"   # never the live user manager
        fake.parent.mkdir()
        fake.write_text("#!/bin/sh\nexit 0\n")
        fake.chmod(0o755)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("HUBDECK_", "XDG_"))}
        self.env = dict(env, HOME=str(self.home), PATH=f"{fake.parent}{os.pathsep}{env['PATH']}")

    def run_tool(self, *args, **env):
        return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, env={**self.env, **env}, timeout=60)

    def test_install_keeps_the_config_and_an_edited_unit(self):
        self.assertEqual(self.run_tool("install").returncode, 0)
        config = self.home / ".config/hubdeck/config.toml"
        unit = self.home / ".config/systemd/user/hubdeck.service"
        self.assertIn(f'ExecStart="{ENGINE / "hubdeck"}" serve', unit.read_text())
        config.write_text("[server]\nport = 9999\n")
        unit.write_text(unit.read_text() + "# mine\n")
        self.run_tool("install")
        self.assertEqual(json.loads(self.run_tool("config").stdout)["server"]["port"], 9999)
        self.run_tool("uninstall")
        self.assertTrue(unit.exists())
        self.assertTrue(config.exists())

    def test_the_two_variables_move_the_config(self):
        moved = self.home / "instance"
        self.assertEqual(self.run_tool("config", "--path", HUBDECK_HOME=str(moved)).stdout.strip(), str(moved / "config.toml"))
        named = str(self.home / "other.toml")
        self.assertEqual(self.run_tool("config", "--path", HUBDECK_HOME=str(moved), HUBDECK_CONFIG=named).stdout.strip(), named)

    def test_doctor_reports_a_broken_config(self):
        self.assertEqual(self.run_tool("doctor", "--json").returncode, 0)
        config = self.home / ".config/hubdeck/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text("[server\n")
        done = self.run_tool("doctor", "--json")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.run_tool("config").returncode, 2)


if __name__ == "__main__":
    unittest.main()
