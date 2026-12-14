"""Install a built wheel into a throwaway venv and check it works.

Run it on the exact file that is about to be published. PyPI never lets a
version be uploaded twice, so a wheel that fails here must not ship. It checks
what a user gets from `pip install`: the one command runs and reports its
version, the bundled data is inside the package, `mahoraga bench verify`
recomputes every claim in this checkout's `experiments/claims.json`, and the
packaged demo bench reports through `mahoraga demo` and `mahoraga audit report`.

    python scripts/smoke_wheel.py dist/mahoraga_audit-2.1.0-py3-none-any.whl

Everything runs from an empty directory with an empty HOME, so the source tree
and the real ~/.mahoraga-v2 can never be what is being tested. Only the claims
manifest and its committed results are read from the checkout.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Resolved inside the venv, against the installed copy only.
INSPECT = """
import json, pathlib, mahoraga
root = pathlib.Path(mahoraga.__file__).parent
demo = root / "demo" / "data"
print(json.dumps({
    "package": str(root),
    "pricing": (root / "audit" / "pricing.json").is_file(),
    "demo": demo.is_dir() and any(demo.iterdir()),
}))
"""

# Copies the packaged demo bench to argv[1] and prints the repo path it reports under.
INSTALL_DEMO = """
import sys, pathlib
from mahoraga import demo
demo.install(pathlib.Path(sys.argv[1]))
print(demo.DEMO_REPO)
"""


class Report:
    def __init__(self) -> None:
        self.failed: list[str] = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f"  ({detail})" if detail else ""), flush=True)
        if not ok:
            self.failed.append(name)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("wheel", type=Path)
    ap.add_argument("--claims", type=Path, default=ROOT / "experiments" / "claims.json",
                    help="claims manifest to verify with the installed copy (default: this checkout's)")
    args = ap.parse_args()
    wheel = args.wheel.resolve()
    name = re.match(r"[^-]+-([^-]+)-", wheel.name)
    if not wheel.is_file() or not name:
        print(f"not a wheel: {wheel}", file=sys.stderr)
        return 2
    version = name.group(1)

    report = Report()
    with tempfile.TemporaryDirectory(prefix="mahoraga-smoke-") as tmp:
        tmp_path = Path(tmp)
        home, cwd = tmp_path / "home", tmp_path / "cwd"
        home.mkdir()
        cwd.mkdir()
        # Nothing from the caller's setup (bench roots, Ollama URLs) may leak in.
        env = {
            k: v for k, v in os.environ.items()
            if not k.startswith(("MAHORAGA_", "OLLAMA_")) and k != "PYTHONPATH"
        }
        env["HOME"] = str(home)

        print(f"Installing {wheel.name} into a fresh venv (Python {sys.version.split()[0]})", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(tmp_path / "venv")], check=True)
        bin_dir = tmp_path / "venv" / "bin"
        # Wheels only, as on a machine with no compiler.
        subprocess.run(
            [str(bin_dir / "python"), "-m", "pip", "install", "--disable-pip-version-check", "-q",
             "--only-binary=:all:", str(wheel)],
            check=True,
        )

        def run(*cmd: str, extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [str(bin_dir / cmd[0]), *cmd[1:]], cwd=cwd, env={**env, **(extra or {})},
                capture_output=True, text=True, timeout=300,
            )

        print("Checking the install", flush=True)
        report.check("`mahoraga --help` exits 0", run("mahoraga", "--help").returncode == 0)
        report.check("there is no `orch` (the router's command)", not (bin_dir / "orch").exists())
        out = run("mahoraga", "version")
        report.check(f"`mahoraga version` prints {version}", out.returncode == 0 and version in out.stdout,
                     out.stdout.strip()[:60])

        found = json.loads(run("python", "-c", INSPECT).stdout)
        report.check("the code runs from the installed copy", "site-packages" in found["package"], found["package"])
        report.check("audit/pricing.json is in the package", found["pricing"])
        report.check("demo dataset is in the package", found["demo"])

        print(f"Verifying {args.claims}", flush=True)
        out = run("mahoraga", "bench", "verify", "--claims", str(args.claims))
        last = (out.stdout.strip().splitlines() or [""])[-1]
        report.check("`mahoraga bench verify` passes on every claim", out.returncode == 0, last[:90])

        print("Reporting the demo bench", flush=True)
        out = run("mahoraga", "demo")
        report.check("`mahoraga demo` prints the packaged bench's report",
                     out.returncode == 0 and "18 real commits" in out.stdout and "5/18" in out.stdout,
                     (out.stderr or out.stdout).strip()[-120:] if out.returncode else "")
        demo_root = tmp_path / "demo"
        out = run("python", "-c", INSTALL_DEMO, str(demo_root))
        report.check("the demo bench installs", out.returncode == 0, out.stderr.strip()[-120:])
        if out.returncode == 0:
            repo = out.stdout.strip()
            out = run("mahoraga", "audit", "report", repo, extra={"MAHORAGA_AGENTBENCH_ROOT": str(demo_root)})
            report.check("`mahoraga audit report` reads the demo bench",
                         out.returncode == 0 and "resolved" in out.stdout and "no attempts yet" not in out.stdout,
                         (out.stderr or out.stdout).strip()[-120:] if out.returncode else "")
        report.check("nothing was written to HOME", not any(home.iterdir()),
                     ", ".join(p.name for p in home.iterdir()))

    print("PASS" if not report.failed else f"FAILED: {', '.join(report.failed)}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
