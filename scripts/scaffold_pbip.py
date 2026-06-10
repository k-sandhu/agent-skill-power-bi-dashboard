#!/usr/bin/env python3
"""Scaffold a new PBIP project from the bundled known-good starter template.

The template (assets/template) is a complete PBIP project: TMDL semantic model
(Sales fact, Product dimension, marked Date dimension), a PBIR-Legacy report
with one Overview page (title, three cards, slicer, line chart, bar chart,
table), and deterministic sample CSVs. Scaffolding copies it, renames the
project, rewrites the Power Query data paths to absolute paths under the new
project, and runs the deterministic linter so the build starts from a clean,
Desktop-loadable baseline instead of hand-authored files.

Usage:
    python scripts/scaffold_pbip.py --name SalesKpi --dest C:\\pbip-out

Creates C:\\pbip-out\\SalesKpi\\ containing SalesKpi.pbip, SalesKpi.Report,
SalesKpi.SemanticModel, data/generated sample CSVs, and .gitignore.

Notes:
- Power Query File.Contents requires absolute paths, so the scaffolded
  project is bound to its location. Re-run path rewriting (or edit the three
  partition source expressions) if the project is moved.
- Keep --dest short and outside OneDrive/SharePoint sync folders; Power BI
  Desktop has a 260-character path limit and synced folders break saves.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

TEMPLATE_NAME = "Starter"
DATA_DIR_TOKEN = "__DATA_DIR__"
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
TEXT_SUFFIXES = {".pbip", ".pbir", ".pbism", ".json", ".tmdl", ".md", ".gitignore", ".txt"}


def is_text_file(path: Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES or path.name == ".gitignore"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="Project name (letters, digits, _ and -; must start with a letter)")
    parser.add_argument("--dest", required=True, help="Directory the project folder is created in")
    parser.add_argument("--skip-lint", action="store_true", help="Skip the post-scaffold lint run")
    args = parser.parse_args(argv)

    name = args.name
    if not NAME_PATTERN.match(name):
        print(f"ERROR: project name {name!r} must match {NAME_PATTERN.pattern} (PBIR and path safe).")
        return 2
    if name == TEMPLATE_NAME:
        print(f"ERROR: pick a name other than the template name {TEMPLATE_NAME!r}.")
        return 2

    skill_root = Path(__file__).resolve().parent.parent
    template = skill_root / "assets" / "template"
    if not template.is_dir():
        print(f"ERROR: template not found at {template}.")
        return 2

    dest_root = Path(args.dest).resolve()
    project_dir = dest_root / name
    if project_dir.exists():
        print(f"ERROR: {project_dir} already exists; refusing to overwrite. Pick another name or remove it first.")
        return 2

    if len(str(project_dir)) > 120:
        print(f"WARNING: {project_dir} is a long base path; Power BI Desktop fails beyond 260-character file paths.")
    if "onedrive" in str(project_dir).lower() or "sharepoint" in str(project_dir).lower():
        print("WARNING: destination looks like a OneDrive/SharePoint folder; Desktop saves to synced folders are unsupported.")

    data_dir = project_dir / "data" / "generated"

    for src in sorted(template.rglob("*")):
        rel = src.relative_to(template)
        target_rel = Path(*[part.replace(TEMPLATE_NAME, name) for part in rel.parts])
        target = project_dir / target_rel
        if src.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if is_text_file(src):
            text = src.read_text(encoding="utf-8")
            text = text.replace(TEMPLATE_NAME, name)
            text = text.replace(DATA_DIR_TOKEN, str(data_dir))
            with open(target, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        else:
            shutil.copyfile(src, target)

    print(f"Scaffolded {project_dir}")
    print(f"  open in Desktop : {project_dir / (name + '.pbip')}")
    print(f"  sample data     : {data_dir}")

    if not args.skip_lint:
        lint = skill_root / "scripts" / "powerbi_lint.py"
        result = subprocess.run([sys.executable, str(lint), str(project_dir)], capture_output=False)
        if result.returncode != 0:
            print("ERROR: scaffolded project failed lint; this indicates a corrupted template. Do not build on it.")
            return result.returncode
    print("Next steps: replace the sample CSVs or partition source expressions with the real data source,")
    print("rename/extend tables and measures in the .SemanticModel definition, and edit the report page")
    print("by copying visual snippets from references/visual-snippets.md. Re-run scripts/powerbi_lint.py after each change.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
