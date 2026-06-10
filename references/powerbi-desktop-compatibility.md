# Power BI Desktop Compatibility

Read this when Desktop throws an error, when choosing report storage for an unusual
case, or before claiming Desktop validation.

## Contents

- Format Selection
- Evidence Status
- Desktop Runtime Validation
- Error Triage
- Validation Rule

## Format Selection

- **New from-scratch builds**: PBIR-Legacy via the bundled template (`definition.pbir`
  version `1.0` + root `report.json`). This is the path proven to render from
  direct authoring.
- **Existing Desktop/Fabric-created PBIR projects** (`definition.pbir` version `4.0+`
  with `definition/`): stay in PBIR folder format; validate every edited file against
  its own declared `$schema`; preserve object names.
- Never mix: a version `1.0` report with only `definition/` files (or both storage
  styles at once) is a blocking storage mismatch — Desktop expects root
  `report.json` with `sections[].visualContainers[]` for version `1.0`.

Microsoft documents PBIR as the modern source-control-friendly format and
PBIR-Legacy as not externally editable; in practice, directly authored PBIR folder
reports have failed Desktop hydration without a Desktop-created baseline, while
directly authored PBIR-Legacy renders. Disclose this tradeoff when the user asks for
PBIR specifically: offer to start from a Desktop-created PBIR baseline they provide,
or deliver PBIR-Legacy that Desktop can re-save as PBIR.

## Evidence Status

- Desktop May 2026 was observed failing to hydrate a directly authored PBIR folder
  report (`definition.pbir` 4.0) by looking for legacy `visualContainers`, even
  though every file passed schema checks.
- Desktop 2.155 (June 2026, Store) opened and rendered the bundled template
  (PBIR-Legacy: textbox, cards, slicer, line/bar charts, table; TMDL model with
  relationships and marked date table) scaffolded by `scripts/scaffold_pbip.py` —
  smoke status PASS with window title bound to the project.

Re-verify with the smoke script after Desktop upgrades; record results here.

## Desktop Runtime Validation

Layers, in order — passing one does not prove the next:

1. Static lint proves file shape only.
2. Desktop open (smoke `status: PASS`, which requires the window title to bind to
   the project — an open "Untitled" window proves nothing) proves load + render.
3. Refresh (`-Refresh`, or TOM `RequestRefresh(Full)` against the local Analysis
   Services instance) proves imported data loads. PBIP projects open with empty
   visuals and a "tables are incomplete or no data" banner until refreshed — that
   banner is the expected pre-refresh state, not a failure.
4. Row counts and DAX smoke (`EVALUATE ROW("v", [Measure])` via ADOMD) prove the
   model computes. Modern Desktop models can reject XMLA `ProcessFull`; use TOM.
5. The smoke screenshot (process-bound `window_print`) is the render evidence.

Desktop does not watch project files: restart it (or re-run the smoke) after
external edits before judging whether changes loaded.

## Error Triage

| Desktop error | Likely cause | Remediation |
|---|---|---|
| `Unsupported property - cardinality` | `cardinality:` in relationships.tmdl | Remove it; supported relationship metadata expresses cardinality |
| `Unsupported property - contentType` | `contentType:` in culture TMDL | Remove it or omit the culture file |
| `Unsupported property - description` | table-level `description:` | Remove; keep descriptions in the manifest |
| `Property QueryGroup ... refers to an object which cannot be found` | `queryGroup:` without a declared `queryGroup` object | Declare the group or remove the property |
| `The '<name>' measure cannot be created because a column with the same name already exists` (`PFE_XL_MEASURE_COLUMN_ALREADY_EXIST`) | measure/column name collision | Rename the measure; update DAX and visual `queryRef` values |
| Measure returns `SYNTAXERROR` / live expression contains `formatString:` | multi-line TMDL measure polluted the DAX | Re-serialize as single-line `measure <name> = <DAX>` |
| `M Engine error: Token ',' expected.` | malformed generated M (double braces, bad list args) | Fix per Generated M Safety rules; re-lint |
| `Cannot read properties of undefined (reading 'visualContainers')` | report storage mismatch, or direct-authored PBIR folder report Desktop cannot hydrate | Use the template (PBIR-Legacy, `definition.pbir` 1.0 + root report.json) or a Desktop-created PBIR baseline |
| `Cannot read properties of undefined (reading 'customTheme')` | missing/incomplete theme metadata | Restore `themeCollection.baseTheme` + matching `resourcePackages` entry (template has both) |
| Page/visual disappears after rename/copy | folder/JSON `name` mismatch or non-compliant name | Restore exact name alignment; letters/digits/_/- only |
| `Values for the 'pageBinding.name' property must be unique` | copied pages/drillthrough/tooltips share a binding name | Assign unique pageBinding names |
| Bookmark state disappears after copy | bookmark references pages/visuals absent from the target | Copy dependencies or repair references before save |
| Cards show `(Blank)` / "tables have incomplete or no data" | data not refreshed yet (normal for fresh PBIP) | Refresh (smoke `-Refresh` or TOM); then check row counts |
| External M edits disappear | `.pbi/unappliedChanges.json` was applied over them | Inspect/clear stale unapplied changes before editing |
| Power Query privacy/firewall prompt | cross-privacy-boundary merge | Set privacy levels; avoid unsafe merges |
| Save/open errors, long paths, synced folders | >260-char paths or OneDrive/SharePoint target | Short local output root |
| Data loads but no report pages | wrong storage mode or wrong project opened | Check `definition.pbir` version vs files present; confirm the opened path |
| Desktop opens a blank "Untitled" window instead of the project, no error dialog | model files break the Desktop TMDL idiom: a `relationships.tmdl` with no relationship objects, a boolean property written as an indented block, missing `ref table` lines, or `database.tmdl` without `compatibilityLevel` (each verified to cause this on Desktop 2.155) | Run `powerbi_lint.py` — it errors on all of these; align model files with the template idiom |

## Validation Rule

Never claim `DESKTOP_VERIFIED` unless the smoke (or an equivalent loader) proved:
model loads, at least one page and visual render with the window bound to the
project, screenshot captured (process-bound, or fallback clearly labeled), and no
blocking UI/log errors. Add refresh + row counts + DAX smoke when claiming the data
layer works. A model-only load is not report validation.
