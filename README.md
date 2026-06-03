# Power BI Dashboard Skill

An AI agent instruction pack for creating and maintaining Power BI PBIP projects as source-controlled files.

The package is designed for teams who want AI-assisted Power BI development without treating the output as a black box. It guides an agent to author the underlying project files directly, validate what can be validated deterministically, and produce a manifest that explains what was built, what was checked, and what still needs human review in Power BI Desktop or Fabric.

## Capability Checklist

| Included | Capability | What It Covers |
|---|---|---|
| ✓ | PBIP project authoring | Creates and edits source-controlled `.pbip`, semantic model, report, data, validation, and manifest files. |
| ✓ | Semantic model generation | Authors TMDL tables, partitions, relationships, measures, model defaults, and date/model metadata. |
| ✓ | Power Query source wiring | Uses local files, folders, web/API patterns, database/connectors, or mock data without embedding credentials. |
| ✓ | Static M safeguards | Flags clear generated Power Query M hazards such as malformed table functions, suspicious double-brace indexing, and unbalanced function calls. |
| ✓ | Report lifecycle planning | Captures audience, business questions, KPI definitions, page roles, interactions, security/RLS, deployment target, refresh, accessibility, and performance assumptions. |
| ✓ | Report file authoring | Works with PBIR folder reports and PBIR-Legacy compatibility reports, including pages, visuals, interactions, layout, themes, bookmarks, tooltips, drillthrough, and navigation metadata. |
| ✓ | Deterministic linting | Checks project shape, JSON structure, TMDL presence, visual references, layout overlap, storage mismatches, and privacy risks. |
| ✓ | Model safety checks | Flags unresolved references, measure/column name collisions, unsupported Desktop TMDL properties, and BPA-style critical issues. |
| ✓ | Desktop compatibility guidance | Documents known Power BI Desktop load/render, refresh, DAX, and screenshot validation failures with remediation paths. |
| ✓ | Windows Desktop smoke testing | Opens `.pbip`, `.pbir`, or `.pbix` in Power BI Desktop, checks UI/log errors, and captures process-bound validation output where possible. |
| ✓ | Packaging and handoff | Produces `BUILD_MANIFEST.md`, validation outputs, status labels, known limitations, and next-step guidance. |
| ✓ | Regression fixtures | Includes valid report, collision, report-storage mismatch, and M/measure serialization failure fixtures for linter checks. |

## What This Helps You Do

- Build new Power BI PBIP dashboard/report projects.
- Modify existing PBIP semantic models and reports.
- Generate TMDL semantic model files, Power Query M partitions, DAX measures, and PBIR report metadata.
- Plan and document the report experience from requirements through deployment handoff: page inventory, visual interactions, bookmarks, drillthrough, tooltip pages, accessibility, performance, refresh, RLS/security, and publishing constraints.
- Package reviewable deliverables with data profiles, validation outputs, and a `BUILD_MANIFEST.md`.
- Catch common PBIP, TMDL, PBIR, model, visual reference, layout, and privacy issues before opening the project in Power BI Desktop.
- Avoid common Desktop-only failures by requiring refresh/load checks, row-count checks, live DAX smoke tests where tooling exists, and screenshot proof before claiming Desktop verification.

This is most useful when you want actual Power BI project artifacts on disk, not just advice about dashboard design or DAX syntax.

## How To Use It

Install or place this folder where your agent harness can discover skills or instruction files, then ask the agent to use it by name.

Example prompt:

```text
Use $agent-skill-power-bi-dashboard to build a Power BI PBIP dashboard for monthly operating metrics using mock data. Include validation outputs and a BUILD_MANIFEST.md.
```

Example using an existing file:

```text
Use $agent-skill-power-bi-dashboard to create a PBIP report from <path-to-input.csv>. Build an overview page, a category analysis page, and a detail page.
```

Example modifying an existing project:

```text
Use $agent-skill-power-bi-dashboard to update <path-to-project.pbip>. Add a variance analysis page and validate the changed report files.
```

If you do not provide a data source, the agent should ask whether to use mock data, a local file or folder, a web/API source, a database connector, or an existing PBIP/model/report.

## What You Get

A typical standalone build contains:

```text
<project>.pbip
<project>.SemanticModel/
<project>.Report/
data/
validation/
.gitignore
BUILD_MANIFEST.md
```

The manifest is the main handoff document. It records the data source, assumptions, model and report counts, validation results, known limitations, first-open prompts, and recommended next steps.

## Validation Philosophy

Power BI project files can pass JSON checks and still fail to render in Power BI Desktop. This skill separates deterministic validation from Desktop verification.

It uses three status labels:

- `DRAFT`: artifacts exist, but at least one required check was unavailable, skipped, incomplete, or failed.
- `VALIDATED`: deterministic checks passed, including lint, schema or structure checks, model checks, report references, layout, and privacy checks.
- `DESKTOP_VERIFIED`: the project is `VALIDATED` and was also opened or loaded by a supported tool with data refresh/load state known, expected row counts present, live DAX smoke passing where tooling exists, and at least one report page and visual rendered.

If Power BI Desktop, Fabric, XMLA, TOM, Tabular Editor, or another loader is unavailable, the skill should say so rather than implying the artifact was fully verified.

## Included Tools

The repository includes a deterministic lint script:

```bash
python scripts/powerbi_lint.py <project-or-version-root> --format json --output <validation/powerbi_lint.json>
```

The linter checks project shape, core JSON files, TMDL presence, generated M red flags, measure collisions/metadata pollution, PBIR/PBIR-Legacy structure, visual references where possible, empty reports, layout overlaps, report density, path limits, excluded cache/settings files, stale validation artifacts, and privacy risks.

On Windows, the repository also includes a Power BI Desktop smoke-test script:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/powerbi_desktop_smoke.ps1 -ReportPath <project.pbip-or-report.pbix> -OutputDir <validation-dir>
```

The smoke test opens Power BI Desktop, checks UI text and recent trace logs for blocking load/render errors, writes a JSON result, and captures a screenshot from the target Desktop window handle when possible. If Windows cannot capture the window directly, the script records the fallback screenshot method in JSON.

Basic regression checks:

```bash
python -m py_compile scripts/powerbi_lint.py
python scripts/powerbi_lint.py tests/fixtures/valid_legacy_pbip --format json
python scripts/powerbi_lint.py tests/fixtures/measure_column_collision --format json
python scripts/powerbi_lint.py tests/fixtures/mismatched_report_storage --format json
python scripts/powerbi_lint.py tests/fixtures/m_and_measure_lint_failures --format json
```

The valid fixture should pass. The collision, mismatched-storage, and M/measure failure fixtures should fail with the expected lint finding codes.

## Repository Contents

```text
agent-skill-power-bi-dashboard/
  SKILL.md                              # Harness-neutral skill/instruction entrypoint
  README.md                            # Human-facing overview
  agents/
    openai.yaml                        # Skill display metadata
  references/
    build-workflow.md                  # Build phases and escalation rules
    microsoft-docs.md                  # Microsoft documentation links
    model-report-rules.md              # Modeling and report design rules
    output-contract.md                 # Expected deliverable structure
    powerbi-desktop-compatibility.md   # Desktop/PBIR compatibility notes
    validation-rules.md                # Validation requirements and triage
  scripts/
    powerbi_desktop_smoke.ps1          # Windows Desktop open/render smoke test
    powerbi_lint.py                    # Deterministic project linter
    powerbi_report_helpers.py          # PBIR/PBIR-Legacy helper utilities
  tests/
    fixtures/                          # Minimal lint regression fixtures
```

## Requirements

- An AI agent harness that can read Markdown instructions, edit files, and run shell/Python commands.
- Python 3 for the bundled validation script.
- Power BI Desktop, Fabric, XMLA/TOM tooling, or Tabular Editor if you want stronger model or open/render validation.

The skill can still produce draft artifacts without Desktop tooling, but it should label them honestly.

## Safety And Data Handling

The skill is intentionally conservative about sensitive information:

- It should not write passwords, access tokens, private keys, API key values, or credential-bearing connection strings into project files.
- API keys should be represented by Power Query credential prompts or key names, not embedded secret values.
- Local Power BI cache/settings files such as `.pbi/localSettings.json` and `.pbi/cache.abf` should not be packaged.
- Real data persisted in filters, slicers, sample extracts, manifests, or validation outputs should be disclosed.

Review generated artifacts before publishing them or committing them to a shared repository.

## Known Limitations

- Directly authored PBIR can be schema-valid but still fail Desktop rendering without a Desktop/Fabric-created baseline.
- Some validations require external Microsoft or Power BI tooling that may not be installed locally.
- Power BI file formats and Fabric Git behavior change over time; compatibility-sensitive work should recheck current Microsoft documentation.
- The skill does not publish reports, configure gateways, create credentials, assign workspace/app permissions, apply sensitivity labels, or replace business review of model logic and metrics.

## Project Maintainers

The detailed behavior lives in `SKILL.md` and the files under `references/`. Keep this README focused on what human users need to understand before installing, trying, or reviewing the skill.

When changing the skill:

- Update `SKILL.md` when the agent workflow changes.
- Update `references/` when validation rules, file contracts, or compatibility guidance changes.
- Update `scripts/powerbi_lint.py` when a repeated validation can be automated.
- Run the regression checks above before publishing changes.
