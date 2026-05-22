# Power BI Desktop Compatibility

Use this reference whenever the target is local Power BI Desktop, when choosing report storage, or when debugging Desktop load/render errors.

## Contents

- Current Microsoft Guidance
- Format Selection
- PBIR Folder Structure
- PBIR-Legacy Compatibility Structure
- Legacy Visual Container Skeleton
- Desktop-Compatible TMDL Notes
- Error Triage
- Validation Rule

## Current Microsoft Guidance

As of the last skill review date, Microsoft documents:

- Power BI Projects (PBIP) are preview.
- PBIR is the source-control-friendly enhanced report format for externally editable reports.
- TMDL is the source-control-friendly semantic model format.
- PBIR-Legacy `report.json` is required for `definition.pbir` version `1.0`, but Microsoft does not document it as the modern externally editable report format.
- PBIR `definition\` is required when saving reports in enhanced metadata format.

Recheck `references/microsoft-docs.md` before relying on these defaults for a new Desktop release.

## Format Selection

Preferred:

- Semantic model: TMDL.
- Report: PBIR folder format from a Desktop/Fabric-created PBIR project or template.
- `definition.pbir` version: `4.0+`.

Compatibility path:

- Report: PBIR-Legacy root `report.json`.
- `definition.pbir` version: `1.0`.
- Use for existing legacy projects, repair, or explicit draft compatibility work.

Do not claim Desktop render compatibility for directly authored report metadata until Desktop, Fabric, or an equivalent loader proves pages and visuals render.

## PBIR Folder Structure

```text
<project>.Report/
  definition.pbir
  definition/
    report.json
    version.json
    pages/
      pages.json
      <page_name>/
        page.json
        visuals/
          <visual_id>/
            visual.json
            mobile.json
```

`definition.pbir` example:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
  "version": "4.0",
  "datasetReference": {
    "byPath": {
      "path": "../<project>.SemanticModel"
    }
  }
}
```

PBIR files must validate against their own `$schema` declarations.

## PBIR-Legacy Compatibility Structure

```text
<project>.Report/
  definition.pbir
  report.json
```

`definition.pbir`:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
  "version": "1.0",
  "datasetReference": {
    "byPath": {
      "path": "../<project>.SemanticModel"
    }
  }
}
```

Minimal Desktop-compatible legacy `report.json` shape:

```json
{
  "config": "{\"version\":\"5.68\",\"themeCollection\":{\"baseTheme\":{\"name\":\"CY25SU12\",\"version\":{\"visual\":\"2.5.0\",\"page\":\"2.3.0\",\"report\":\"3.1.0\"},\"type\":2}},\"activeSectionIndex\":0,\"defaultDrillFilterOtherVisuals\":true,\"settings\":{\"useNewFilterPaneExperience\":true,\"allowChangeFilterTypes\":true,\"useStylableVisualContainerHeader\":true,\"exportDataMode\":1,\"useDefaultAggregateDisplayName\":true,\"useEnhancedTooltips\":true}}",
  "layoutOptimization": 0,
  "resourcePackages": [
    {
      "resourcePackage": {
        "disabled": false,
        "items": [
          {
            "name": "CY25SU12",
            "path": "BaseThemes/CY25SU12.json",
            "type": 202
          }
        ],
        "name": "SharedResources",
        "type": 2
      }
    }
  ],
  "sections": [
    {
      "config": "{}",
      "displayName": "Overview",
      "displayOption": 1,
      "filters": "[]",
      "height": 720,
      "name": "ReportSectionOverview",
      "visualContainers": [],
      "width": 1280
    }
  ]
}
```

The exact base theme name/version can vary by Desktop release. Prefer theme metadata from a Desktop-created project using the same Desktop version.

## Legacy Visual Container Skeleton

Each entry in `sections[].visualContainers[]` must include:

```json
{
  "config": "{\"name\":\"...\",\"layouts\":[...],\"singleVisual\":{...}}",
  "filters": "[]",
  "height": 300,
  "width": 500,
  "x": 24,
  "y": 80,
  "z": 1
}
```

The stringified `config` JSON should include:

- `name`
- `layouts[0].position`
- `singleVisual.visualType`
- `singleVisual.projections`
- `singleVisual.prototypeQuery`

Use known native visual type strings from Desktop-generated files or proven fixtures.

## Desktop-Compatible TMDL Notes

For local Desktop drafts, emit a conservative TMDL subset:

- Do not emit relationship `cardinality:`.
- Do not emit culture `contentType:`.
- Do not emit direct table-level `description:` unless loader validation proves support.
- Keep rich descriptions and synonyms in manifest or supported metadata when Desktop rejects them in TMDL.

## Error Triage

| Desktop error | Likely cause | Required remediation |
|---|---|---|
| `Unsupported property - cardinality` | Relationship TMDL includes unsupported property | Remove `cardinality:` from `relationships.tmdl` |
| `Unsupported property - contentType` | Culture TMDL includes unsupported property | Remove `contentType:` or omit culture file |
| `Unsupported property - description` | TMDL description emitted in unsupported context | Remove direct unsupported description properties |
| `Cannot read properties of undefined (reading 'customTheme')` | Missing or incomplete report theme metadata | Repair `themeCollection` and resource package metadata; prefer metadata from Desktop-created project |
| `Cannot read properties of undefined (reading 'visualContainers')` | Report storage mode and report shape mismatch, or Desktop cannot hydrate report metadata | Verify `definition.pbir` version and use Desktop/Fabric-created PBIR baseline or legacy compatibility repair |
| Data loads but no report pages appear | Report layer ignored or wrong report storage mode | Check `definition.pbir` version, `definition/` versus root `report.json`, page order, and opened project path |

## Validation Rule

Never promote a build to `DESKTOP_VERIFIED` unless Desktop or an equivalent supported loader proves:

- the semantic model loads,
- at least one report page is visible,
- at least one visual renders,
- no blocking Desktop error appears.

A model-only load is not Desktop report validation.
