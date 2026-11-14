import os
import shutil
import subprocess
from pathlib import Path


ENTRYPOINT = Path(__file__).resolve().parents[1] / "docker" / "crawler-entrypoint.sh"


def test_entrypoint_dry_run_contains_required_rules():
    shell = shutil.which("sh")
    if shell is None:
        output = ENTRYPOINT.read_text(encoding="utf-8")
    else:
        env = os.environ.copy()
        env["CRAWLER_ENTRYPOINT_DRY_RUN"] = "1"
        result = subprocess.run(
            [shell, str(ENTRYPOINT), "python", "-m", "app.crawler"],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        output = result.stdout

    for rule in (
        "iptables",
        "ip6tables",
        "-o lo -j ACCEPT",
        "127.0.0.11/32",
        "--dport 53",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "169.254.0.0/16",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "0.0.0.0/8",
        "fc00::/7",
        "fe80::/10",
        "::1/128",
    ):
        assert rule in output
