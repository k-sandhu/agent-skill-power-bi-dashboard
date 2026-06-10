# Power BI Dashboard Skill

An AI agent instruction pack for creating and maintaining Power BI PBIP projects as
source-controlled files.

The package is built around one lesson learned the hard way: Power BI project files
authored from memory routinely pass schema checks and still fail to open in Power BI
Desktop. So instead of asking the agent to write fragile formats from scratch, the
skill ships a complete starter project that has been opened and rendered in Power BI
Desktop, a scaffolder that instantiates it, a helper CLI that makes report edits
mechanically, and a deterministic linter that runs after every change.

## What's Inside

| Piece | What it does |
|---|---|
| `assets/template/` | Complete known-good PBIP project: TMDL semantic model (Sales fact, Product dim, marked Date dim), PBIR-Legacy report (title, cards, slicer, line/bar charts, table), deterministic sample CSVs. Verified to render in Power BI Desktop. |
| `scripts/scaffold_pbip.py` | Copies the template under a new project name, rewrites Power Query data paths, runs the linter. New builds start green. |
| `scripts/powerbi_report_helpers.py` | Library + CLI (`add-page`, `add-visual`, `add-textbox`, `validate`) that generates correct stringified visual JSON instead of hand-editing it. |
| `scripts/powerbi_lint.py` | Deterministic linter: project shape, TMDL hazards, Power Query M red flags, measure/column collisions, visual references, layout overlap, tab order, naming, privacy, path limits. |
| `scripts/powerbi_desktop_smoke.ps1` | Windows-only: opens the project in Power BI Desktop, waits for the window to bind to the project (an open "Untitled" window is not a pass), scans UI/trace logs for blocking errors, captures a process-bound screenshot. `-Refresh` attempts a best-effort UI data refresh. |
| `references/` | Visual snippet library, modeling rules, Desktop error triage table, validation/delivery contract, Microsoft doc links. |
| `tests/fixtures/` | Lint regression fixtures (one valid project, three known-bad ones). |

## Quick Start

```text
Use $agent-skill-power-bi-dashboard to build a Power BI dashboard for monthly
operating metrics from <path-to-data.csv>, with an overview page and a detail page.
```

The agent will scaffold from the template, wire your data into the Power Query
partitions, shape the model and report, lint continuously, and (on Windows with
Desktop installed) prove the result opens before handing it over. If you don't name
a data source, it builds with deterministic mock data and says so.

Manual scaffold:

```bash
python scripts/scaffold_pbip.py --name MyDashboard --dest C:\pbip-projects
```

## Validation Philosophy

Power BI project files can pass JSON checks and still fail to render in Desktop, so
the skill separates deterministic validation from Desktop verification and labels
results honestly:

- `DRAFT` — artifacts exist, but a required check failed, was skipped, or unavailable.
- `VALIDATED` — linter and all statically checkable gates pass with zero errors.
- `DESKTOP_VERIFIED` — additionally, Power BI Desktop (or an equivalent loader)
  opened the project with pages and visuals rendering, evidenced by a process-bound
  screenshot.

A fresh PBIP opens with empty visuals until refreshed — that is normal; data loads
on refresh (banner click, `-Refresh`, or TOM refresh), and the skill reports
whether data load was proven or not.

## Regression Checks

```bash
python -m py_compile scripts/powerbi_lint.py scripts/powerbi_report_helpers.py scripts/scaffold_pbip.py
python scripts/powerbi_lint.py tests/fixtures/valid_legacy_pbip --format json
python scripts/powerbi_lint.py tests/fixtures/measure_column_collision --format json
python scripts/powerbi_lint.py tests/fixtures/mismatched_report_storage --format json
python scripts/powerbi_lint.py tests/fixtures/m_and_measure_lint_failures --format json
python scripts/scaffold_pbip.py --name RegressionCheck --dest <temp-dir>
```

The valid fixture and the scaffolded project must pass; the three bad fixtures must
fail with their expected finding codes.

## Repository Contents

```text
agent-skill-power-bi-dashboard/
  SKILL.md                              # Agent workflow entrypoint
  README.md                             # This file
  agents/openai.yaml                    # Skill display metadata
  assets/template/                      # Known-good PBIP starter project
  references/
    visual-snippets.md                  # Validated report visual shapes + helper CLI usage
    model-report-rules.md               # Modeling, M, DAX, chart/slicer selection rules
    powerbi-desktop-compatibility.md    # Format selection + Desktop error triage
    validation-and-delivery.md          # Gates, deliverable layout, manifest, escalation
    microsoft-docs.md                   # Official documentation links
  scripts/
    scaffold_pbip.py                    # Template instantiation
    powerbi_report_helpers.py           # Report editing library + CLI
    powerbi_lint.py                     # Deterministic project linter
    powerbi_desktop_smoke.ps1           # Desktop open/render smoke test (Windows)
  tests/fixtures/                       # Lint regression fixtures
```

## Requirements

- An AI agent harness that can read Markdown instructions, edit files, and run
  shell/Python commands.
- Python 3 for the bundled scripts.
- Optional: Power BI Desktop (Windows) for open/render verification; Tabular
  Editor/TOM/XMLA tooling for stronger model validation.

## Safety And Data Handling

- No passwords, tokens, API key values, or credential-bearing connection strings in
  any project file; API keys are referenced by name and supplied through Power BI
  credential storage.
- Local cache/settings files (`.pbi/localSettings.json`, `.pbi/cache.abf`) are never
  packaged.
- The linter's privacy scan flags secret- and PII-like patterns before delivery.

Review generated artifacts before publishing or committing them to a shared
repository.

## Known Limitations

- The template uses the PBIR-Legacy report format because it is the format proven to
  render from direct authoring; Desktop re-saves projects in modern PBIR on demand.
  Directly authored PBIR folder reports may fail Desktop hydration without a
  Desktop-created baseline.
- The Desktop smoke test's `-Refresh` is best-effort UI automation; authoritative
  data-load proof needs the in-app refresh or TOM tooling.
- Power BI file formats evolve; compatibility-sensitive work should recheck the
  Microsoft docs listed in `references/microsoft-docs.md`.
- The skill does not publish reports, configure gateways or credentials, assign
  permissions, or replace business review of metric logic.

## Maintainers

- `SKILL.md` owns the agent workflow; keep it lean.
- `assets/template/` is the load-bearing artifact: any change must re-pass
  `scaffold → lint → Desktop smoke` before merging.
- Automate repeated validations in `scripts/powerbi_lint.py`; record new Desktop
  failure modes in the triage table in `references/powerbi-desktop-compatibility.md`.
- Run the regression checks above before publishing changes.
