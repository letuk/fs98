"""Run reccmp for every built target and write the progress overview.

    report.cmd            # all targets
    report.cmd SIM1       # selected targets

For each target in reccmp-project.yml with a build under build/<ID>/ this writes
reports/<ID>.html (searchable diff view), <ID>.json, <ID>.svg and <ID>.log.
reports/index.html and reports/OVERVIEW.md summarize all targets. Targets that were
not selected keep the results of their last run.
"""
import argparse
import datetime
import hashlib
import html
import json
from pathlib import Path
import subprocess
import sys

from reccmp.formats import detect_image
from reccmp.project.config import BuildFile, BuildFileTarget, ProjectFile, UserFile, UserFileTarget
from reccmp.types import EntityType

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "original"
BUILD = ROOT / "build"
REPORTS = ROOT / "reports"
RECCMP = ROOT / ".venv/Scripts/reccmp-reccmp.exe"
TITLE = "Flight Simulator 98 reconstruction"


def find_original(target):
    """Find the retail image by name and verify its hash, wherever it is installed."""
    for path in sorted(ORIGINAL.rglob(target.filename)):
        if hashlib.sha256(path.read_bytes()).hexdigest() == target.hash.sha256:
            return path
    return None


def write_paths(targets, originals):
    """Write the machine-local reccmp files with the paths of all available images."""
    UserFile(targets={name: UserFileTarget(path=path) for name, path in originals.items() if path}
             ).write_file(ROOT / "reccmp-user.yml")
    built = {}
    for name, target in targets.items():
        image, pdb = BUILD / name / target.filename, BUILD / name / f"{name}.pdb"
        if image.is_file() and pdb.is_file():
            built[name] = BuildFileTarget(path=image, pdb=pdb)
    BUILD.mkdir(exist_ok=True)
    BuildFile(project=ROOT, targets=built).write_file(BUILD / "reccmp-build.yml")
    return built


def run_reccmp(name):
    """Return whether reccmp succeeded. Its output goes to the log."""
    outputs = {kind: REPORTS / f"{name}.{kind}" for kind in ("html", "json", "svg")}
    for path in outputs.values():
        path.unlink(missing_ok=True)
    command = [str(RECCMP), "--target", name, "--no-color"]
    for kind, path in outputs.items():
        command += [f"--{kind}", str(path)]
    result = subprocess.run(command, cwd=BUILD, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (REPORTS / f"{name}.log").write_bytes(result.stdout)
    return result.returncode == 0 and all(path.is_file() for path in outputs.values())


def summarize(name, target, original):
    row = {"name": name, "file": target.filename, "code": "-", "compared": "-",
           "exact": "-", "effective": "-", "average": "-", "report": False}
    if original:
        text = next(iter(detect_image(original).sections))
        row["code"] = f"{text.virtual_size:,}"
    path = REPORTS / f"{name}.json"
    if path.is_file():
        rows = [entry for entry in json.loads(path.read_bytes())["data"]
                if entry["type"] == EntityType.FUNCTION.value and entry.get("recomp") and not entry.get("stub")]
        exact = sum(entry["matching"] == 1 for entry in rows)
        row.update(report=True, compared=len(rows), exact=exact,
                   effective=sum(entry["matching"] == 1 or bool(entry.get("effective")) for entry in rows))
        if rows:
            row["average"] = f"{sum(entry['matching'] for entry in rows) / len(rows):.1%}"
    return row


def write_overview(rows):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    columns = (("Retail code bytes", "code"), ("Compared", "compared"), ("Exact", "exact"),
               ("Effective", "effective"), ("Average match", "average"))
    note = ("Compared counts the functions that reccmp pairs with a rebuilt function. "
            "It does not measure the reconstructed share of the binary.")

    lines = ["# Reconstruction overview", "", f"Generated {stamp} by `scripts/report.py`. {note}", "",
             "| Target | " + " | ".join(title for title, _ in columns) + " | Report |",
             "| --- |" + " ---: |" * len(columns) + " --- |"]
    for row in rows:
        report = f"[{row['name']}.html]({row['name']}.html)" if row["report"] else "not available"
        lines.append(f"| {row['name']} ({row['file']}) | "
                     + " | ".join(str(row[key]) for _, key in columns) + f" | {report} |")
    (REPORTS / "OVERVIEW.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    cells = []
    for row in rows:
        name = html.escape(row["name"])
        report = (f'<img src="{name}.svg" alt="" height="64"> <a href="{name}.html">diff report</a>'
                  if row["report"] else "not available")
        cells.append(f"<tr><td><b>{name}</b><br><small>{html.escape(row['file'])}</small></td>"
                     + "".join(f"<td>{row[key]}</td>" for _, key in columns) + f"<td>{report}</td></tr>")
    (REPORTS / "index.html").write_text(
        f"<!doctype html><html lang='en'><meta charset='utf-8'><title>{TITLE}</title>"
        "<style>body{font-family:system-ui,sans-serif;margin:2em}table{border-collapse:collapse}"
        "td,th{border:1px solid #ccc;padding:.4em .7em;text-align:left;vertical-align:middle}</style>"
        f"<h1>{TITLE}</h1><p>Generated {stamp}. {note}</p><table><tr><th>Target</th>"
        + "".join(f"<th>{title}</th>" for title, _ in columns) + "<th>reccmp</th></tr>"
        + "".join(cells) + "</table></html>\n", encoding="utf-8")


def main():
    targets = ProjectFile.from_file(ROOT / "reccmp-project.yml").targets
    parser = argparse.ArgumentParser(prog="report.cmd", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("targets", nargs="*", type=str.upper, metavar="TARGET",
                        help=f"Any of {', '.join(targets)} (default: all built targets)")
    args = parser.parse_args()
    if unknown := [name for name in args.targets if name not in targets]:
        parser.error(f"unknown target {', '.join(unknown)}; known: {', '.join(targets)}")

    originals = {name: find_original(target) for name, target in targets.items()}
    built = write_paths(targets, originals)
    REPORTS.mkdir(exist_ok=True)
    failed = False
    for name in args.targets or targets:
        if not originals[name]:
            print(f"{name}: no {targets[name].filename} with the expected hash below original/", file=sys.stderr)
            failed = True
        elif name not in built:
            print(f"{name}: not built, run build.cmd {name}", file=sys.stderr)
            failed = True
        elif not run_reccmp(name):
            print(f"{name}: reccmp failed, see reports/{name}.log", file=sys.stderr)
            failed = True

    rows = [summarize(name, target, originals[name]) for name, target in targets.items()]
    write_overview(rows)
    for row in rows:
        print(f"{row['name']}: {row['exact']}/{row['compared']} exact, average {row['average']}")
    print("Wrote reports/index.html and reports/OVERVIEW.md")
    return failed


if __name__ == "__main__":
    sys.exit(main())
