"""Bootstrap with only the Python standard library. Never execute upstream code."""

import argparse
import hashlib
import io
from pathlib import Path
from urllib.request import urlopen
import zipfile

from engine import ROOT, DATA

STARTER = "isc-chlangle/sc-developer-contest-setup"
REV = "90f15b90705043aab2cd79092db925acc3604a62"
CE = "intersystems-community/sco-community-setup-example"
CE_REV = "6e0119435e209739f59cb325ce68c5f5433b1f76"


def fetch(repo, rev, target, manifest):
    files = {}
    for line in (ROOT / manifest).read_text(encoding="ascii").splitlines():
        sha, name = line.split()
        files[name] = sha

    def matches(data, path):
        return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() == files[path]

    def dest(name):
        return target / Path(name).name

    missing = [name for name in files if not dest(name).exists()]
    for name in files:
        if dest(name).exists() and not matches(dest(name).read_bytes(), name):
            raise RuntimeError(
                f"Unexpected local contents: {dest(name)}. Preserve and move aside before retry."
            )
    if missing:
        url = f"https://codeload.github.com/{repo}/zip/{rev}"
        print("Fetching pinned inputs", url, flush=True)
        with urlopen(url, timeout=60) as r:
            archive = zipfile.ZipFile(io.BytesIO(r.read(16 * 1024 * 1024)))
        target.mkdir(parents=True, exist_ok=True)
        for name in missing:
            data = archive.read(f"{repo.split('/')[-1]}-{rev}/{name}")
            if not matches(data, name):
                raise RuntimeError("Upstream checksum mismatch: " + name)
            dest(name).write_bytes(data.replace(b"\r\n", b"\n"))
    print(f"Verified {len(files)} files in {target.name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["data", "prepare", "sco", "verify", "start"])
    args = parser.parse_args()
    fetch(STARTER, REV, DATA, "dataset.sha256")
    if args.command in ("prepare", "sco", "start"):
        folder = ROOT / ".local" / "gateway"
        fetch(CE, CE_REV, folder, "gateway.sha256")
        dest = ROOT / ".local" / "webgateway"
        dest.mkdir(exist_ok=True)
        (dest / "durable").mkdir(exist_ok=True)
        for name in ("CSP.conf", "CSP.ini"):
            if (
                not (dest / name).exists()
                or (dest / name).read_bytes() == (folder / name).read_bytes()
            ):
                raw = (folder / name).read_bytes()
                if name == "CSP.ini":
                    raw = raw.replace(
                        b"Server_Response_Timeout=60\n", b"Server_Response_Timeout=600\n"
                    )
                (dest / name).write_bytes(raw)
    if args.command in ("sco", "verify", "start"):
        import bridge

        if args.command in ("sco", "start"):
            import subprocess

            subprocess.run(["docker", "compose", "config", "--quiet"], cwd=ROOT, check=True)
            bridge.install()
        bridge.verify()
        if args.command == "start":
            import run

            run.main(["--sco"])


if __name__ == "__main__":
    main()
