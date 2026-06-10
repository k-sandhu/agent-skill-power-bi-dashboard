"""Helpers for authoring and validating Desktop-compatible Power BI report files.

These helpers intentionally cover only the fragile file-shape work. Dashboard-specific
modeling, layout, and visual selection should stay in the directly authored artifacts.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


PBIR_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json"

# Visual types with no field bindings; exempt from projections/prototypeQuery checks.
NON_DATA_VISUAL_TYPES = {"textbox", "shape", "basicShape", "image", "actionButton"}


def legacy_default_theme_config(version: str = "5.68") -> dict[str, Any]:
    """Return a conservative PBIR-Legacy report config with Desktop theme metadata."""

    return {
        "version": version,
        "themeCollection": {
            "baseTheme": {
                "name": "CY25SU12",
                "version": {"visual": "2.5.0", "page": "2.3.0", "report": "3.1.0"},
                "type": 2,
            }
        },
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
        "settings": {
            "useNewFilterPaneExperience": True,
            "allowChangeFilterTypes": True,
            "useStylableVisualContainerHeader": True,
            "exportDataMode": 1,
            "useDefaultAggregateDisplayName": True,
            "useEnhancedTooltips": True,
        },
    }


def legacy_default_resource_packages() -> list[dict[str, Any]]:
    """Return a matching SharedResources entry for the default legacy base theme."""

    return [
        {
            "resourcePackage": {
                "disabled": False,
                "items": [
                    {
                        "name": "CY25SU12",
                        "path": "BaseThemes/CY25SU12.json",
                        "type": 202,
                    }
                ],
                "name": "SharedResources",
                "type": 2,
            }
        }
    ]


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_definition_pbir(report_dir: Path, dataset_path: str, version: str = "1.0") -> None:
    """Write definition.pbir.

    Use version "1.0" for PBIR-Legacy root report.json. Use "4.0" only when
    editing folder-based PBIR from a Desktop/Fabric-created baseline or template.
    """

    write_json(
        report_dir / "definition.pbir",
        {
            "$schema": PBIR_SCHEMA,
            "version": version,
            "datasetReference": {"byPath": {"path": dataset_path}},
        },
    )


def legacy_literal(value: str | bool | int | float) -> dict[str, Any]:
    if isinstance(value, bool):
        literal = "true" if value else "false"
    elif isinstance(value, (int, float)):
        literal = f"{value}D"
    else:
        literal = "'" + str(value).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": literal}}}


def legacy_field(table: str, name: str, role: str, kind: str = "column", display_name: str | None = None) -> dict[str, str]:
    """Return a compact field spec for legacy visual helpers.

    kind must be "column" or "measure".
    """

    if kind not in {"column", "measure"}:
        raise ValueError("kind must be 'column' or 'measure'")
    return {
        "table": table,
        "name": name,
        "role": role,
        "kind": kind,
        "displayName": display_name or name,
        "queryRef": f"{table}.{name}",
    }


def _source_aliases(fields: list[dict[str, str]]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    used: set[str] = set()
    for field in fields:
        table = field["table"]
        if table in aliases:
            continue
        base = "".join(ch for ch in table.lower() if ch.isalpha())[:1] or "s"
        alias = base
        suffix = 1
        while alias in used:
            suffix += 1
            alias = f"{base}{suffix}"
        aliases[table] = alias
        used.add(alias)
    return aliases


def legacy_query_parts(fields: list[dict[str, str]]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    aliases = _source_aliases(fields)
    projections: dict[str, list[dict[str, Any]]] = {}
    selects: list[dict[str, Any]] = []

    for field in fields:
        projections.setdefault(field["role"], []).append({"queryRef": field["queryRef"], "active": True})
        expression = {"SourceRef": {"Source": aliases[field["table"]]}}
        if field["kind"] == "measure":
            select = {
                "Measure": {"Expression": expression, "Property": field["name"]},
                "Name": field["queryRef"],
                "NativeReferenceName": field["displayName"],
            }
        else:
            select = {
                "Column": {"Expression": expression, "Property": field["name"]},
                "Name": field["queryRef"],
                "NativeReferenceName": field["displayName"],
            }
        selects.append(select)

    prototype_query = {
        "Version": 2,
        "From": [{"Name": alias, "Entity": table, "Type": 0} for table, alias in aliases.items()],
        "Select": selects,
    }
    return projections, prototype_query


def legacy_visual_container(
    *,
    name: str,
    visual_type: str,
    fields: list[dict[str, str]],
    x: float,
    y: float,
    width: float,
    height: float,
    z: float,
    title: str | None = None,
    tab_order: int | None = None,
) -> dict[str, Any]:
    projections, prototype_query = legacy_query_parts(fields)
    visual_config: dict[str, Any] = {
        "name": name,
        "layouts": [
            {
                "id": 0,
                "position": {
                    "x": x,
                    "y": y,
                    "z": z,
                    "width": width,
                    "height": height,
                    "tabOrder": tab_order if tab_order is not None else int(z),
                },
            }
        ],
        "singleVisual": {
            "visualType": visual_type,
            "projections": projections,
            "prototypeQuery": prototype_query,
            "drillFilterOtherVisuals": True,
        },
    }
    if title:
        visual_config["singleVisual"]["objects"] = {
            "title": [{"properties": {"show": legacy_literal(True), "text": legacy_literal(title)}}]
        }
    return {
        "config": json.dumps(visual_config, separators=(",", ":")),
        "filters": "[]",
        "height": height,
        "width": width,
        "x": x,
        "y": y,
        "z": z,
    }


def legacy_report_json(
    sections: list[dict[str, Any]],
    *,
    version: str = "5.68",
    layout_optimization: int = 0,
) -> dict[str, Any]:
    return {
        "config": json.dumps(legacy_default_theme_config(version), separators=(",", ":")),
        "layoutOptimization": layout_optimization,
        "resourcePackages": legacy_default_resource_packages(),
        "sections": sections,
    }


def legacy_section(
    *,
    name: str,
    display_name: str,
    visual_containers: list[dict[str, Any]],
    width: float = 1280,
    height: float = 720,
    display_option: int = 1,
) -> dict[str, Any]:
    return {
        "config": "{}",
        "displayName": display_name,
        "displayOption": display_option,
        "filters": "[]",
        "height": height,
        "name": name,
        "visualContainers": visual_containers,
        "width": width,
    }


def validate_legacy_report_json(report: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    config_text = report.get("config")
    if not isinstance(config_text, str):
        errors.append("report.json top-level config must be a string")
    else:
        try:
            config = json.loads(config_text)
            if not isinstance(config.get("themeCollection"), dict) or not isinstance(
                config.get("themeCollection", {}).get("baseTheme"), dict
            ):
                errors.append("report.json top-level config missing themeCollection.baseTheme")
        except Exception as exc:
            errors.append(f"report.json top-level config is invalid JSON: {exc}")
    if not isinstance(report.get("resourcePackages"), list) or not report.get("resourcePackages"):
        errors.append("report.json resourcePackages must include Desktop theme/shared resources")
    sections = report.get("sections")
    if not isinstance(sections, list) or not sections:
        return ["report.json must contain a non-empty sections array"]

    for section_index, section in enumerate(sections):
        for key in ("name", "displayName", "width", "height", "visualContainers"):
            if key not in section:
                errors.append(f"sections[{section_index}] missing {key}")
        containers = section.get("visualContainers")
        if not isinstance(containers, list):
            errors.append(f"sections[{section_index}].visualContainers must be an array")
            continue
        for visual_index, container in enumerate(containers):
            for key in ("config", "filters", "x", "y", "z", "width", "height"):
                if key not in container:
                    errors.append(f"sections[{section_index}].visualContainers[{visual_index}] missing {key}")
            config_text = container.get("config")
            if not isinstance(config_text, str):
                errors.append(f"sections[{section_index}].visualContainers[{visual_index}].config must be a string")
                continue
            try:
                config = json.loads(config_text)
            except Exception as exc:
                errors.append(f"sections[{section_index}].visualContainers[{visual_index}].config is invalid JSON: {exc}")
                continue
            single_visual = config.get("singleVisual")
            if not isinstance(single_visual, dict):
                errors.append(f"sections[{section_index}].visualContainers[{visual_index}] missing singleVisual")
                continue
            visual_type = single_visual.get("visualType")
            if not visual_type:
                errors.append(f"sections[{section_index}].visualContainers[{visual_index}] missing visualType")
            if visual_type not in NON_DATA_VISUAL_TYPES:
                if "projections" not in single_visual:
                    errors.append(f"sections[{section_index}].visualContainers[{visual_index}] missing projections")
                if "prototypeQuery" not in single_visual:
                    errors.append(f"sections[{section_index}].visualContainers[{visual_index}] missing prototypeQuery")
    return errors


def legacy_textbox_container(
    *,
    name: str,
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    z: float,
    tab_order: int | None = None,
    font_size_pt: int = 20,
    bold: bool = True,
) -> dict[str, Any]:
    """Return a title/label textbox visual container (no field bindings)."""

    text_style: dict[str, Any] = {"fontSize": f"{font_size_pt}pt"}
    if bold:
        text_style["fontWeight"] = "bold"
    visual_config = {
        "name": name,
        "layouts": [
            {
                "id": 0,
                "position": {
                    "x": x,
                    "y": y,
                    "z": z,
                    "width": width,
                    "height": height,
                    "tabOrder": tab_order if tab_order is not None else int(z),
                },
            }
        ],
        "singleVisual": {
            "visualType": "textbox",
            "drillFilterOtherVisuals": True,
            "objects": {
                "general": [
                    {"properties": {"paragraphs": [{"textRuns": [{"value": text, "textStyle": text_style}]}]}}
                ]
            },
        },
    }
    return {
        "config": json.dumps(visual_config, separators=(",", ":")),
        "filters": "[]",
        "height": height,
        "width": width,
        "x": x,
        "y": y,
        "z": z,
    }


def validate_folder_pbir_structure(report_dir: Path) -> list[str]:
    errors: list[str] = []
    definition = report_dir / "definition"
    pages_dir = definition / "pages"
    for required in (definition / "report.json", definition / "version.json", pages_dir / "pages.json"):
        if not required.exists():
            errors.append(f"missing {required.relative_to(report_dir)}")
    if not (pages_dir / "pages.json").exists():
        return errors

    pages = json.loads((pages_dir / "pages.json").read_text(encoding="utf-8"))
    for page_name in pages.get("pageOrder", []):
        page_dir = pages_dir / page_name
        page_json = page_dir / "page.json"
        if not page_json.exists():
            errors.append(f"missing pages/{page_name}/page.json")
            continue
        page_data = json.loads(page_json.read_text(encoding="utf-8"))
        if page_data.get("name") != page_name:
            errors.append(f"page name mismatch for {page_name}")
        visuals_dir = page_dir / "visuals"
        if visuals_dir.exists():
            for visual_dir in visuals_dir.iterdir():
                if not visual_dir.is_dir():
                    continue
                visual_json = visual_dir / "visual.json"
                if not visual_json.exists():
                    errors.append(f"missing visual.json for {visual_dir.name}")
                    continue
                visual_data = json.loads(visual_json.read_text(encoding="utf-8"))
                if visual_data.get("name") != visual_dir.name:
                    errors.append(f"visual name mismatch for {visual_dir.name}")
    return errors


# --------------------------------------------------------------------------- CLI


def _load_report(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _save_report(path: Path, report: dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(report, indent=2, ensure_ascii=True) + "\n")


def _find_section(report: dict[str, Any], name: str) -> dict[str, Any]:
    for section in report.get("sections", []):
        if section.get("name") == name:
            return section
    known = ", ".join(s.get("name", "?") for s in report.get("sections", []))
    raise SystemExit(f"ERROR: section {name!r} not found. Sections: {known}")


def _existing_visual_names(section: dict[str, Any]) -> set[str]:
    names: set[str] = set()
    for container in section.get("visualContainers", []):
        try:
            names.add(json.loads(container["config"])["name"])
        except Exception:
            continue
    return names


def _next_z_and_tab(section: dict[str, Any]) -> tuple[int, int]:
    max_z = 0
    max_tab = 0
    for container in section.get("visualContainers", []):
        max_z = max(max_z, int(container.get("z", 0)))
        try:
            position = json.loads(container["config"])["layouts"][0]["position"]
            max_tab = max(max_tab, int(position.get("tabOrder", 0)))
        except Exception:
            continue
    return max_z + 1, max_tab + 1


def _parse_field_specs(columns: list[str], measures: list[str]) -> list[dict[str, str]]:
    fields: list[dict[str, str]] = []
    for kind, specs in (("column", columns), ("measure", measures)):
        for spec in specs:
            if "=" not in spec:
                raise SystemExit(f"ERROR: field spec {spec!r} must look like Table.Field=Role (e.g. Sales.Total Revenue=Y)")
            ref, role = spec.rsplit("=", 1)
            if "." not in ref:
                raise SystemExit(f"ERROR: field spec {spec!r} must qualify the field as Table.Field")
            table, name = ref.split(".", 1)
            fields.append(legacy_field(table.strip(), name.strip(), role.strip(), kind=kind))
    if not fields:
        raise SystemExit("ERROR: at least one --column or --measure is required")
    return fields


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Edit and validate PBIR-Legacy report.json files with known-good visual shapes."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="Structurally validate a legacy report.json")
    p_validate.add_argument("report", type=Path)

    p_page = sub.add_parser("add-page", help="Append an empty page (section)")
    p_page.add_argument("report", type=Path)
    p_page.add_argument("--name", required=True, help="Section name, e.g. ReportSectionDetail (letters/digits/_/-)")
    p_page.add_argument("--display", required=True, help="Page display name shown on the tab")
    p_page.add_argument("--width", type=int, default=1280)
    p_page.add_argument("--height", type=int, default=720)

    p_visual = sub.add_parser("add-visual", help="Append a data visual to a page")
    p_visual.add_argument("report", type=Path)
    p_visual.add_argument("--section", required=True, help="Section name the visual is added to")
    p_visual.add_argument("--name", required=True, help="Unique visual name, letters/digits/_/- only")
    p_visual.add_argument("--type", required=True, dest="visual_type",
                          help="Native visual type, e.g. card, slicer, lineChart, clusteredBarChart, clusteredColumnChart, pieChart, donutChart, tableEx, pivotTable")
    p_visual.add_argument("--column", action="append", default=[],
                          help="Column binding Table.Column=Role (repeatable). Roles: Category, Y, Values, Series, X, Rows, Tooltips")
    p_visual.add_argument("--measure", action="append", default=[],
                          help="Measure binding Table.Measure=Role (repeatable)")
    p_visual.add_argument("--x", type=float, required=True)
    p_visual.add_argument("--y", type=float, required=True)
    p_visual.add_argument("--width", type=float, required=True)
    p_visual.add_argument("--height", type=float, required=True)
    p_visual.add_argument("--z", type=int, default=None)
    p_visual.add_argument("--tab-order", type=int, default=None)
    p_visual.add_argument("--title", default=None, help="Optional visual title text")

    p_text = sub.add_parser("add-textbox", help="Append a title/label textbox to a page")
    p_text.add_argument("report", type=Path)
    p_text.add_argument("--section", required=True)
    p_text.add_argument("--name", required=True)
    p_text.add_argument("--text", required=True)
    p_text.add_argument("--x", type=float, required=True)
    p_text.add_argument("--y", type=float, required=True)
    p_text.add_argument("--width", type=float, required=True)
    p_text.add_argument("--height", type=float, required=True)
    p_text.add_argument("--z", type=int, default=None)
    p_text.add_argument("--tab-order", type=int, default=None)
    p_text.add_argument("--font-size", type=int, default=20)

    args = parser.parse_args(argv)
    report_path: Path = args.report
    if not report_path.is_file():
        raise SystemExit(f"ERROR: {report_path} not found")
    report = _load_report(report_path)

    if args.command == "validate":
        errors = validate_legacy_report_json(report)
        if errors:
            for error in errors:
                print(f"ERROR: {error}")
            return 1
        print("legacy report.json structure: OK")
        return 0

    if args.command == "add-page":
        if any(s.get("name") == args.name for s in report.get("sections", [])):
            raise SystemExit(f"ERROR: section {args.name!r} already exists")
        report.setdefault("sections", []).append(
            legacy_section(name=args.name, display_name=args.display,
                           visual_containers=[], width=args.width, height=args.height)
        )
        _save_report(report_path, report)
        print(f"added page {args.name} ({args.display})")
        return 0

    section = _find_section(report, args.section)
    if args.name in _existing_visual_names(section):
        raise SystemExit(f"ERROR: visual name {args.name!r} already exists in section {args.section!r}")
    next_z, next_tab = _next_z_and_tab(section)
    z = args.z if args.z is not None else next_z
    tab_order = args.tab_order if args.tab_order is not None else next_tab

    if args.command == "add-visual":
        fields = _parse_field_specs(args.column, args.measure)
        container = legacy_visual_container(
            name=args.name, visual_type=args.visual_type, fields=fields,
            x=args.x, y=args.y, width=args.width, height=args.height,
            z=z, tab_order=tab_order, title=args.title,
        )
    else:
        container = legacy_textbox_container(
            name=args.name, text=args.text,
            x=args.x, y=args.y, width=args.width, height=args.height,
            z=z, tab_order=tab_order, font_size_pt=args.font_size,
        )
    section.setdefault("visualContainers", []).append(container)
    _save_report(report_path, report)
    print(f"added {args.command.replace('add-', '')} {args.name} to {args.section} at ({args.x},{args.y}) {args.width}x{args.height}, tabOrder {tab_order}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
