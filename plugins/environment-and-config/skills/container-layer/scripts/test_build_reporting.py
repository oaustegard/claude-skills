"""A failed cache push is reported; ENV values expand $VAR like Docker."""

import argparse
import os
import unittest
from unittest import mock

from . import cli, layer_cache
from .containerfile import ContainerfileExecutor, Instruction


class TestEnvExpansion(unittest.TestCase):
    def test_env_expands_variables(self):
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin"}):
            ex = ContainerfileExecutor()
            for args in ("PATH=$PATH:/x", "B ${PATH}:/y", "C='$PATH'", r"D=\$PATH"):
                ex._exec_env(Instruction(1, "ENV", args, args))
            self.assertEqual(ex.env["PATH"], "/usr/bin:/x")
            self.assertEqual(ex.env["B"], "/usr/bin:/x:/y")
            self.assertEqual(ex.env["C"], "$PATH")
            self.assertEqual(ex.env["D"], "$PATH")


class TestCachePushFailure(unittest.TestCase):
    def test_build_command_fails_when_push_fails(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            cf = os.path.join(tmp, "Containerfile")
            with open(cf, "w") as fh:
                fh.write(f"SNAPSHOT {tmp}\n")
            args = argparse.Namespace(containerfile=cf, repo="o/r", token="t",
                                      name=None, invalidate_on=None, no_cache=False)
            with mock.patch.object(layer_cache, "_find_release", side_effect=OSError("boom")):
                with self.assertRaises(SystemExit) as caught:
                    cli.cmd_build(args)
            self.assertEqual(caught.exception.code, 1)


class TestEnvVarsReported(unittest.TestCase):
    def test_env_set_by_the_build_is_in_the_result(self):
        with mock.patch.dict(os.environ, {}):
            result = ContainerfileExecutor().execute([Instruction(1, "ENV", "CL_X=1", "ENV CL_X=1")])
            self.assertEqual(result.env_vars, {"CL_X": "1"})


if __name__ == "__main__":
    unittest.main()
