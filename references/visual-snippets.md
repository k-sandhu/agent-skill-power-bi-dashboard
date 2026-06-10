# Visual Snippets (PBIR-Legacy)

Known-good visual shapes for `report.json` (`sections[].visualContainers[]`). The bundled
template and these snippets were validated by opening them in Power BI Desktop. Copy or
generate these shapes; do not invent visual JSON from memory — schema-plausible guesses
are the main cause of reports that lint clean but fail to render.

## Contents

- Preferred Path: Helper CLI
- Container Shape
- Field Binding Reference
- Raw Config Examples
- Slicer Modes
- Layout Grid

## Preferred Path: Helper CLI

`scripts/powerbi_report_helpers.py` builds these shapes mechanically, which avoids the
most common authoring failure: malformed stringified `config` JSON. Use it for every
add-page/add-visual edit unless you need something it cannot express.

```bash
# Validate structure after any manual edit
python scripts/powerbi_report_helpers.py validate <project>.Report/report.json

# New page
python scripts/powerbi_report_helpers.py add-page <project>.Report/report.json \
    --name ReportSectionDetail --display "Detail"

# Page title textbox
python scripts/powerbi_report_helpers.py add-textbox <project>.Report/report.json \
    --section ReportSectionDetail --name DetailTitle --text "Category Detail" \
    --x 24 --y 16 --width 1232 --height 48

# Data visuals: --column / --measure take Table.Field=Role and are repeatable
python scripts/powerbi_report_helpers.py add-visual <project>.Report/report.json \
    --section ReportSectionDetail --name BarUnitsByProduct --type clusteredBarChart \
    --column "Product.Product=Category" --measure "Sales.Total Units=Y" \
    --x 24 --y 80 --width 608 --height 280 --title "Units by Product"

python scripts/powerbi_report_helpers.py add-visual <project>.Report/report.json \
    --section ReportSectionDetail --name SlicerYear --type slicer \
    --column "Date.Year=Values" --x 1000 --y 80 --width 256 --height 120
```

`--z` and `--tab-order` default to max-in-section + 1. Every visual gets an explicit
tab order, which accessibility lint requires.

## Container Shape

Every entry in `visualContainers[]` has numeric `x`, `y`, `z`, `width`, `height`, a
string `filters` (usually `"[]"`), and a **stringified JSON** `config`:

```json
{
  "config": "<stringified JSON, see below>",
  "filters": "[]",
  "height": 240, "width": 608, "x": 24, "y": 216, "z": 6
}
```

The parsed `config` must contain `name` (unique in the report, letters/digits/_/-),
`layouts[0].position` (same x/y/z/width/height plus `tabOrder`), and `singleVisual`.
Data visuals need `singleVisual.visualType`, `projections`, and `prototypeQuery`;
textboxes/shapes/images/buttons need neither projections nor prototypeQuery.

## Field Binding Reference

Projection roles by visual type (the role is the key in `projections`):

| visualType | Roles |
|---|---|
| `card` | `Values` (one measure) |
| `multiRowCard` | `Values` |
| `slicer` | `Values` (one column) |
| `lineChart`, `areaChart` | `Category` (axis column), `Y` (measures), optional `Series` |
| `clusteredBarChart`, `clusteredColumnChart`, `barChart`, `columnChart` | `Category`, `Y`, optional `Series` |
| `pieChart`, `donutChart` | `Category`, `Y` |
| `scatterChart` | `Category` (details), `X`, `Y` |
| `waterfallChart` | `Category`, `Y` |
| `treemap` | `Group`, `Values` |
| `tableEx` | `Values` (columns and measures in display order) |
| `pivotTable` | `Rows`, `Columns`, `Values` |
| `kpi` | `Indicator`, `TrendAxis`, `Goal` |

`prototypeQuery` mirrors the projections: every `queryRef` in `projections` must match a
`Select[].Name`, formatted `Table.Field`. Columns use a `Column` select, measures a
`Measure` select. `From[].Name` is a short alias referenced by `SourceRef.Source`.

## Raw Config Examples

Card (parsed form of the stringified `config`):

```json
{
  "name": "CardTotalRevenue",
  "layouts": [{"id": 0, "position": {"x": 24, "y": 80, "z": 2, "width": 288, "height": 120, "tabOrder": 1}}],
  "singleVisual": {
    "visualType": "card",
    "projections": {"Values": [{"queryRef": "Sales.Total Revenue", "active": true}]},
    "prototypeQuery": {
      "Version": 2,
      "From": [{"Name": "s", "Entity": "Sales", "Type": 0}],
      "Select": [{
        "Measure": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": "Total Revenue"},
        "Name": "Sales.Total Revenue",
        "NativeReferenceName": "Total Revenue"
      }]
    },
    "drillFilterOtherVisuals": true
  }
}
```

Line chart over two tables (column + measure, with stable ordering):

```json
{
  "name": "LineRevenueTrend",
  "layouts": [{"id": 0, "position": {"x": 24, "y": 216, "z": 6, "width": 608, "height": 240, "tabOrder": 5}}],
  "singleVisual": {
    "visualType": "lineChart",
    "projections": {
      "Category": [{"queryRef": "Date.YearMonth", "active": true}],
      "Y": [{"queryRef": "Sales.Total Revenue"}]
    },
    "prototypeQuery": {
      "Version": 2,
      "From": [{"Name": "d", "Entity": "Date", "Type": 0}, {"Name": "s", "Entity": "Sales", "Type": 0}],
      "Select": [
        {"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "YearMonth"},
         "Name": "Date.YearMonth", "NativeReferenceName": "YearMonth"},
        {"Measure": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": "Total Revenue"},
         "Name": "Sales.Total Revenue", "NativeReferenceName": "Total Revenue"}
      ],
      "OrderBy": [{"Direction": 1, "Expression": {"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "YearMonth"}}}]
    },
    "drillFilterOtherVisuals": true
  }
}
```

Title textbox (no projections/prototypeQuery):

```json
{
  "name": "TitleTextbox",
  "layouts": [{"id": 0, "position": {"x": 24, "y": 16, "z": 1, "width": 1232, "height": 48, "tabOrder": 0}}],
  "singleVisual": {
    "visualType": "textbox",
    "drillFilterOtherVisuals": true,
    "objects": {
      "general": [{
        "properties": {
          "paragraphs": [{"textRuns": [{"value": "Sales Overview", "textStyle": {"fontSize": "20pt", "fontWeight": "bold"}}]}]
        }
      }]
    }
  }
}
```

Visual title via objects (what `add-visual --title` emits):

```json
"objects": {
  "title": [{"properties": {
    "show": {"expr": {"Literal": {"Value": "true"}}},
    "text": {"expr": {"Literal": {"Value": "'Revenue by Category'"}}}
  }}]
}
```

String literals inside `objects` use single quotes inside the `Value` string; numbers
take a `D` suffix (for example `"100D"`); booleans are bare `"true"`/`"false"`.

## Slicer Modes

Default slicer rendering is a vertical list. Pick the mode from the data shape
(see model-report-rules.md) and set it via `objects.data.mode`:

```json
"objects": {"data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}]}
```

Modes: `'Basic'` (list), `'Dropdown'`, `'Between'` (numeric/date range), `'RelativeDate'`.
Date-range slicers bind a date column to `Values` and use `'Between'`.

## Layout Grid

The template page is 1280x720 with a 24px gutter. Reuse its bands when adding visuals:

- Title band: y 16, height 48
- KPI band: y 80, height 120; card width 288, slicer width 296
- Chart band: y 216, height 240; two charts of width 608 at x 24 and x 648
- Detail band: y 472, height 224, full width 1232

Compute x/width so columns do not overlap (`x + width + 24 <= next x`); the linter
rejects overlapping bounding boxes. Give every visual a unique ascending `tabOrder`
matching the visual reading order, and keep `z` unique per page.
