"""Build the public, tab-local trial using only verified contest data and Firline code."""

from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / ".local" / "site" / "Firline"


def build():
    SITE.mkdir(parents=True, exist_ok=True)
    if any(SITE.iterdir()):
        raise SystemExit("Use an empty .local/site/Firline directory for a fresh build.")
    web = ROOT / "web"
    for asset in ("yard.js", "app.js", "mark.svg", "fonts/Barlow600.woff2", "fonts/Mono.woff2",
                  "fonts/Plex.woff2", "fonts/Barlow-OFL.txt", "fonts/Mono-OFL.txt", "fonts/Plex-OFL.txt"):
        (SITE / asset).parent.mkdir(exist_ok=True)
        copyfile(web / asset, SITE / asset)
    css = (web / "style.css").read_text(encoding="utf8").replace("url(/fonts/", "url(./fonts/")
    (SITE / "style.css").write_text(css, encoding="utf8")
    html = (web / "index.html").read_text(encoding="utf8")
    html = html.replace('href="/', 'href="./').replace('src="/', 'src="./')
    html = html.replace('<script defer src="./app.js">', '<script defer src="./trial.js"></script>\n    <script defer src="./app.js">')
    html = html.replace('Loading orders…', 'Loading the Dec 11 snapshot…')
    (SITE / "index.html").write_text(html, encoding="utf8")
    (SITE / ".nojekyll").touch()
    for name in ("trial.js", "worker.js", "NOTICE.txt"):
        copyfile(HERE / name, SITE / name)
    copyfile(ROOT / "LICENSE", SITE / "LICENSE.txt")
    (SITE / "data").mkdir()
    copyfile(ROOT / "data/harrisburg.json", SITE / "data/harrisburg.json")
    # Never enumerate .local. It may contain developer notes and live issue history.
    with ZipFile(SITE / "dispatch.zip", "w", ZIP_DEFLATED, compresslevel=9) as z:
        for name in ("engine.py", "planning.py", "climate.py", "weather.py", "run.py",
                     "firline_lots.py", "data/harrisburg.json"):
            z.write(ROOT / name, name)
        z.write(HERE / "trial.py", "trial.py")
        for row in (ROOT / "dataset.sha256").read_text().splitlines():
            digest, source = row.split()
            file = Path(source).name
            payload = (ROOT / ".local" / "dataset" / file).read_bytes().replace(b"\r\n", b"\n")
            if sha256(payload).hexdigest() != digest:
                raise ValueError("Unverified input: " + file)
            if file not in ("locations.csv", "demandPlan.csv", "inventoryThresholds.csv", "carriers.csv"):
                z.writestr("dataset/" + file, payload)
    print("Trial ready in .local/site/Firline")


if __name__ == "__main__":
    build()
