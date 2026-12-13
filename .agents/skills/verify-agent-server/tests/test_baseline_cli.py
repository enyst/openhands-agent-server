"""Round-trip both maintenance CLIs with real Git object databases."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main


SKILLS = Path(__file__).resolve().parents[2]


class BaselineCliTest(TestCase):
    def check_cli(self, repo, skill, command, object_format):
        installed = repo / ".agents" / "skills" / skill
        shutil.copytree(SKILLS / skill, installed)
        index = installed / "references" / "feature-map" / "README.md"
        driver, *verbs = command.split()
        cli = [str(installed / "scripts" / driver), *verbs]
        env = {
            **os.environ,
            "CONTROL_AGENT_SERVER_PYTHON": sys.executable,
            "SDK_MAP_PYTHON": sys.executable,
        }

        def git(*args):
            return subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    "-c",
                    "commit.gpgSign=false",
                    *args,
                ],
                cwd=repo,
                text=True,
            ).strip()

        def run(*args, expected=0):
            result = subprocess.run(
                [*cli, *args], cwd=repo, env=env, capture_output=True, text=True
            )
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            return json.loads(result.stdout)

        git("init", "-q", "-b", "main", f"--object-format={object_format}")
        git("commit", "-q", "--allow-empty", "-m", "import")
        base = git("rev-parse", "HEAD")
        self.assertEqual(len(base), 40 if object_format == "sha1" else 64)
        (repo / "delta").write_text("next")
        git("add", "delta")
        git("commit", "-qm", "next")
        target = git("rev-parse", "HEAD")
        git("update-ref", "refs/remotes/origin/main", target)

        run("baseline", "--set", base)
        self.assertEqual(run("baseline")["sha"], base)
        self.assertEqual(run("owners", "--target", target)["changed"], 1)
        prefix = base[:12] if object_format == "sha1" else base[:40]
        index.write_text(index.read_text().replace(base, prefix))
        self.assertEqual(run("baseline")["resolved_sha"], base)
        self.assertEqual(run("owners", "--target", base)["changed"], 0)
        run("baseline", "--set", prefix)
        self.assertEqual(run("baseline")["sha"], base)

        git("switch", "-qc", "side")
        git("commit", "-q", "--allow-empty", "-m", "side")
        git("tag", "collision", base)
        git("branch", "collision", target)
        git("branch", "000000000000", target)
        before = index.read_text()
        for ref in [
            "HEAD",
            "collision",
            "missing-ref",
            "000000000000",
            base[:6],
            "f" * 65,
            base[:41] if object_format == "sha256" else base + "0",
            "f" * len(base),
        ]:
            run("baseline", "--set", ref, expected=2)
            self.assertEqual(index.read_text(), before)

        index.write_text(before.replace(base, git("rev-parse", "HEAD")))
        run("owners", "--target", target, expected=2)

    def test_baseline_round_trip(self):
        for fmt in ["sha1", "sha256"]:
            for skill, command in [
                ("verify-agent-server", "control-agent-server map"),
                ("verify-sdk", "sdk-map"),
            ]:
                with self.subTest(fmt=fmt, skill=skill), TemporaryDirectory() as temp:
                    self.check_cli(Path(temp), skill, command, fmt)


if __name__ == "__main__":
    main()
