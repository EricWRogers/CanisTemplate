#!/usr/bin/env python3
"""Integration tests for the real capture wrapper; no display or engine needed."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("capture-runtime-scene.sh")


class CaptureRuntimeSceneTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="capture-script-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "fixture repo"
        for directory in ("scripts", "project_settings", "project", "bin", "scratch"):
            (self.root / directory).mkdir(parents=True, exist_ok=True)
        self.script = self.root / "scripts" / SCRIPT.name
        shutil.copy2(SCRIPT, self.script)
        (self.root / "project_settings/project.canis").write_text(
            'executableName: "Custom Runtime"\n'
        )
        runtime = self.root / "project/Custom Runtime"
        runtime.write_text(f"#!{sys.executable}\n" + '''import json, os, pathlib, sys
args = sys.argv[1:]
capture = pathlib.Path(args[args.index("--capture-dir") + 1])
record = {"args": args, "cwd": os.getcwd(), "capture_dir": str(capture),
          "environment": {key: os.environ.get(key) for key in
                          ("CANIS_EDITOR_RUNTIME", "CANIS_EDITOR",
                           "CANIS_WINDOW_WIDTH", "CANIS_WINDOW_HEIGHT")}}
pathlib.Path(os.environ["RECORD_PATH"]).write_text(json.dumps(record))
print("runtime stdout", flush=True)
print("runtime stderr", file=sys.stderr, flush=True)
mode = os.environ.get("RUNTIME_MODE", "success")
if mode != "missing":
    (capture / "scene_final_0001.png").write_bytes(b"controlled capture")
if mode == "fatal":
    print(os.environ["FATAL_MESSAGE"], flush=True)
if mode == "failure":
    sys.exit(17)
''')
        runtime.chmod(0o755)
        xvfb = self.root / "bin/xvfb-run"
        xvfb.write_text('#!/usr/bin/env bash\nset -eu\n[[ "$1" == -a ]]\nshift\nexec "$@"\n')
        xvfb.chmod(0o755)
        self.env = os.environ.copy()
        self.env.update(
            PATH=f"{self.root / 'bin'}:{self.env['PATH']}",
            TMPDIR=str(self.root / "scratch"),
            RECORD_PATH=str(self.root / "record.json"),
        )
        self.env.pop("RUNTIME_MODE", None)
        self.env.pop("FATAL_MESSAGE", None)

    def run_capture(self, *args, **environment):
        return subprocess.run(
            ["bash", str(self.script), *args], cwd=self.root.parent,
            env=self.env | environment, text=True, capture_output=True, timeout=10,
        )

    def test_invalid_arguments_are_rejected_before_runtime(self):
        cases = [
            ([], "Usage:"), (["scene"], "Usage:"),
            (["scene", "out.png", "640"], "Usage:"),
            (["scene", "out.png", "640", "480", "1", "extra"], "Usage:"),
            (["scene", "out.png", "abc", "480"], "positive integers"),
            (["scene", "out.png", "640", "2.5"], "positive integers"),
            (["scene", "out.png", "319", "480"], "at least 320"),
            (["scene", "out.png", "640", "239"], "at least 240"),
            (["scene", "out.png", "640", "480", "-1"], "STOP_SECONDS"),
            (["scene", "out.png", "640", "480", "nan"], "STOP_SECONDS"),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                result = self.run_capture(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertFalse((self.root / "record.json").exists())

    def test_success_copies_capture_and_persists_log_with_deterministic_cli(self):
        output = self.root / "results/scene.png"
        result = self.run_capture("assets/scenes/example.scene", "results/scene.png", "0640", "0480", "0.25")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.read_bytes(), b"controlled capture")
        log = output.with_suffix(".log")
        self.assertTrue(log.is_file(), "Runtime log must persist beside capture")
        self.assertEqual(log.read_text(), "runtime stdout\nruntime stderr\n")
        self.assertIn(str(log), result.stdout)
        record = json.loads((self.root / "record.json").read_text())
        self.assertEqual(record["cwd"], str(self.root / "project"))
        self.assertEqual(record["environment"], {
            "CANIS_EDITOR_RUNTIME": "0", "CANIS_EDITOR": "0",
            "CANIS_WINDOW_WIDTH": "0640", "CANIS_WINDOW_HEIGHT": "0480",
        })
        self.assertEqual(record["args"], [
            "--force-game-only", "--launch-scene", "assets/scenes/example.scene",
            "--fixed-delta", "0.0166667", "--stop-at", "0.25", "--capture-dir",
            record["capture_dir"], "--capture-final", "--offscreen",
        ])

    def test_fatal_load_diagnostics_reject_even_a_completed_capture(self):
        for message in ("Error loading shared object", "Failed loading GameCode",
                        "Fatal error", "Segmentation fault"):
            with self.subTest(message=message):
                output = self.root / "fatal.png"
                result = self.run_capture("scene", str(output), RUNTIME_MODE="fatal",
                                          FATAL_MESSAGE=message)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertFalse(output.exists())
                self.assertIn("fatal load/runtime error", result.stderr)
                self.assertIn(str(output.with_suffix(".log")), result.stderr)
                self.assertIn(message, output.with_suffix(".log").read_text())
                record = json.loads((self.root / "record.json").read_text())
                self.assertFalse(Path(record["capture_dir"]).exists())

    def test_subprocess_failure_keeps_log_and_never_copies_capture(self):
        result = self.run_capture("scene", "failed.png", RUNTIME_MODE="failure")
        self.assertEqual(result.returncode, 17)
        self.assertIn("See", result.stderr)
        self.assertIn(str(self.root / "failed.log"), result.stderr)
        self.assertEqual((self.root / "failed.log").read_text(),
                         "runtime stdout\nruntime stderr\n")
        self.assertFalse((self.root / "failed.png").exists())
        record = json.loads((self.root / "record.json").read_text())
        self.assertFalse(Path(record["capture_dir"]).exists())

    def test_capture_directory_honors_tmpdir_and_cleans_only_owned_directory(self):
        sentinel = self.root / "scratch/canis-scene-capture.unrelated"
        sentinel.mkdir()
        (sentinel / "keep").write_text("untouched")
        result = self.run_capture("scene", "temp.png")
        self.assertEqual(result.returncode, 0, result.stderr)
        record = json.loads((self.root / "record.json").read_text())
        capture = Path(record["capture_dir"])
        self.assertEqual(capture.parent, self.root / "scratch")
        self.assertFalse(capture.exists())
        self.assertEqual((sentinel / "keep").read_text(), "untouched")


if __name__ == "__main__":
    unittest.main(verbosity=2)
