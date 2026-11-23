import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from opinionlab.llm.server import serve


class ServerTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        model = directory / "model.gguf"
        model.touch()
        self.args = SimpleNamespace(
            template=Path("configs/llm-qwen3.5.json"), model=model, device="none",
            gpu_layers=None, context_size=None, llama_server="llama-server",
            runtime=directory / "runtime.json",
        )
        self.enterContext(patch("opinionlab.llm.server.platform.platform", return_value="test"))
        self.launch = self.enterContext(patch("opinionlab.llm.server.subprocess.run"))
        self.launch.return_value.returncode = 0

    def test_restart_reuses_identical_runtime(self):
        self.assertEqual(serve(self.args), 0)
        original = self.args.runtime.read_bytes() + b"\n"
        self.args.runtime.write_bytes(original)

        self.assertEqual(serve(self.args), 0)
        self.assertEqual(self.args.runtime.read_bytes(), original)
        self.assertEqual(self.launch.call_count, 2)

    def test_restart_preserves_conflicting_or_invalid_runtime(self):
        serve(self.args)
        saved = self.args.runtime.read_bytes()
        self.args.context_size = 8192

        for case, existing in (("different settings", saved), ("invalid JSON", b"invalid JSON")):
            with self.subTest(case=case):
                self.args.runtime.write_bytes(existing)
                with self.assertRaises(ValueError):
                    serve(self.args)
                self.assertEqual(self.args.runtime.read_bytes(), existing)
                self.launch.assert_called_once()
