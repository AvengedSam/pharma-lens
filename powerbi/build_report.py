"""Writes the report (PBIR) of PharmaLens.Report: its theme and three pages, Overview, Drug profile
and Data quality.

Layout on a 1280 x 900 canvas: a white rounded header bar with pill page buttons, a row of five
KPI cards, white rounded panels on a light aqua canvas, and a column of three insight cards on
the right. Teal is US spending, violet is Medicaid, coral is used only for safety signals.

Run from the repo root: python powerbi/build_report.py
Then check with: powerbi-report-author validate powerbi/PharmaLens.Report
"""

import hashlib
import json
import uuid
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
REPORT_DIR = ROOT / "PharmaLens.Report"
REPORT = REPORT_DIR / "definition"
PAGES = REPORT / "pages"
RESOURCES = REPORT_DIR / "StaticResources" / "RegisteredResources"
SERVING = ROOT.parent / "serving"

VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
THEME_SCHEMA = "https://raw.githubusercontent.com/microsoft/powerbi-desktop-samples/main/Report%20Theme%20JSON%20Schema/reportThemeSchema-2.153.json"
THEME_NAME = "PharmaLensAqua"

# colours
CANVAS = "#E3F2F5"
OUTSPACE = "#F5FAFB"
CARD = "#FFFFFF"
SHADOW = "#6FA6B3"
INK = "#1F2D33"
BODY = "#3B4A50"
MUTED = "#5B6B73"
SOFT = "#8A9AA1"
RULE = "#E4EDEF"
TEAL = "#009AA0"         # US spending (Part D)
TEAL_DARK = "#0B6E73"
VIOLET = "#8A6FD0"       # Medicaid
CORAL = "#E0566F"        # safety signals only
BAR = "#93D3D8"          # single-series bars
NEUTRAL_POINT = "#9FC3CB"
HEAT_LOW = "#F1FAFA"
HEAT_HIGH = "#4DBDC0"
PILL_ON = "#B6E2E8"
PILL_OFF = "#EFF2F3"

SPARK = "#2F3E46"       # sparklines, dark and thin

DEFAULT_DRUG = "semaglutide"

# grid, in the proportions of the reference layout: 23 px side margins, 16 px gaps between tiles,
# columns 600 / 312 / 290, 30 px under the header bar and 20 px under the KPI row
PAGE_W, PAGE_H = 1280, 900
LEFT, WIDTH = 23, 1234
COL_LEFT = (23, 536)
COL_MID = (575, 376)
COL_RIGHT = (967, 290)
DQ_LEFT = (23, 612)       # data quality page: wider match table
DQ_MID = (651, 300)
HEADER = (12, 72)
KPI_ROW = (112, 108)
ROW_2 = (242, 280)
ROW_3 = (538, 294)
FOOTER = (846, 44)
INSIGHT_ROWS = [(242, 186), (444, 186), (646, 186)]
KPI_X = [23, 273, 523, 773, 1023]
KPI_W = 234

MEDDRA = ("MedDRA® the Medical Dictionary for Regulatory Activities terminology is the international medical "
          "terminology developed under the auspices of the International Council for Harmonisation of Technical "
          "Requirements for Pharmaceuticals for Human Use (ICH). MedDRA® trademark is registered by ICH.")
SOURCES = ("Sources: Medicare Part D and Medicaid drug spending (CMS), FAERS (FDA), RxNorm and RxNav (NLM), "
           "National List of Essential Medicines 2022, ceiling prices (NPPA), Jan Aushadhi sales (PIB), Index of "
           "Industrial Production (MoSPI).")


# ---------- expression helpers ----------

def hex_id(*parts: str, n: int = 20) -> str:
    return hashlib.sha1("/".join(parts).encode()).hexdigest()[:n]


def lit(value) -> dict:
    if isinstance(value, bool):
        v = "true" if value else "false"
    elif isinstance(value, (int, float)):
        v = f"{value}D"
    else:
        v = "'" + str(value).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": v}}}


def whole(value: int) -> dict:
    return {"expr": {"Literal": {"Value": f"{value}L"}}}


def solid(colour: str) -> dict:
    return {"solid": {"color": lit(colour)}}


def column(table: str, name: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def measure(table: str, name: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def query_ref(field: dict) -> str:
    kind = "Column" if "Column" in field else "Measure"
    return f"{field[kind]['Expression']['SourceRef']['Entity']}.{field[kind]['Property']}"


def projection(field: dict, display: str | None = None) -> dict:
    kind = "Column" if "Column" in field else "Measure"
    out = {"field": field, "queryRef": query_ref(field), "nativeQueryRef": field[kind]["Property"]}
    if display:
        out["displayName"] = display
    return out


def entry(selector: dict | None = None, **kwargs) -> dict:
    """One formatting entry. Dict values pass through, everything else becomes a literal."""
    item = {"properties": {k: (v if isinstance(v, dict) else lit(v)) for k, v in kwargs.items()}}
    if selector is not None:
        item["selector"] = selector
    return item


DEFAULT = {"id": "default"}


def wildcard(field: dict, matching: int = 1) -> dict:
    return {"data": [{"dataViewWildcard": {"matchingOption": matching}}], "metadata": query_ref(field)}


def gradient(field: dict, low: str, high: str) -> dict:
    return {"solid": {"color": {"expr": {"FillRule": {
        "Input": field,
        "FillRule": {"linearGradient2": {
            "min": {"color": {"Literal": {"Value": f"'{low}'"}}},
            "max": {"color": {"Literal": {"Value": f"'{high}'"}}},
            "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}},
        }}}}}}}


# ---------- containers ----------

def padding(top: int, right: int, bottom: int, left: int) -> list:
    return [entry(top=top, right=right, bottom=bottom, left=left)]


def soft_shadow() -> list:
    return [entry(show=True, color=solid(SHADOW), position="Outer", preset="Custom", transparency=84,
                  shadowBlur=14, shadowDistance=3, shadowSpread=0, angle=90)]


def panel(title: str | None, subtitle: str | dict | None = None, pad: int = 12) -> dict:
    """White rounded panel with a soft shadow, the look of every chart and table."""
    vco = {
        "background": [entry(show=True, color=solid(CARD), transparency=0)],
        "border": [entry(show=True, color=solid(CARD), radius=16, width=1)],
        "dropShadow": soft_shadow(),
        "padding": padding(pad + 2, pad + 4, pad, pad + 4),
        "visualHeader": [entry(show=False)],
    }
    if title:
        vco["title"] = [entry(show=True, text=title, fontSize=11, fontFamily="Segoe UI Semibold",
                              fontColor=solid(INK), alignment="left")]
    else:
        vco["title"] = [entry(show=False)]
    if not subtitle:
        vco["subTitle"] = [entry(show=False)]
    else:
        text = {"expr": subtitle} if isinstance(subtitle, dict) else lit(subtitle)
        vco["subTitle"] = [entry(show=True, text=text, fontSize=9, fontFamily="Segoe UI",
                                 fontColor=solid(MUTED), alignment="left", titleWrap=True)]
    return vco


def bare() -> dict:
    """No container at all: for sparklines and plain text."""
    return {
        "background": [entry(show=False)],
        "border": [entry(show=False)],
        "dropShadow": [entry(show=False)],
        "title": [entry(show=False)],
        "padding": padding(0, 0, 0, 0),
        "visualHeader": [entry(show=False)],
    }


def card_surface() -> dict:
    """The card's own white rounded surface; the container layer stays off (no box in a box)."""
    return {
        "fillCustom": [entry(DEFAULT, show=True, fillColor=solid(CARD), transparency=0)],
        "shapeCustomRectangle": [entry(tileShape="rectangleRoundedByPixel", rectangleRoundedCurve=whole(16))],
        "shadowCustom": [entry(DEFAULT, show=True, color=solid(SHADOW), transparency=84, shadowBlur=14,
                               shadowDistance=3, shadowSpread=0, angle=90, position="Outer")],
        "outline": [entry(DEFAULT, show=False)],
    }


def reference_label(value_field: dict, ref_field: dict, colour: str, size: int) -> dict:
    """A caption under the card value, bound to a text measure."""
    field_id = "field-" + str(uuid.uuid5(uuid.NAMESPACE_URL, query_ref(value_field) + "/" + query_ref(ref_field)))
    ref = {"data": [{"dataViewWildcard": {"matchingOption": 0}}], "metadata": query_ref(value_field),
           "id": field_id, "order": 0}
    return {
        "referenceLabel": [
            entry(DEFAULT, backgroundShow=False, paddingUniform=whole(0)),
            {"properties": {"value": {"expr": ref_field}}, "selector": ref},
        ],
        "referenceLabelValue": [entry(DEFAULT, valueFontSize=size, valueFontColor=solid(colour),
                                      valueFontFamily="Segoe UI", textWrap=True)],
        "referenceLabelTitle": [entry({"metadata": query_ref(value_field), "id": field_id}, show=False)],
        "referenceLabelLayout": [entry(DEFAULT, position="below", arrangement="rows", style="sentence",
                                       horizontalAlignment="left", labelSpace=0)],
    }


# ---------- page ----------

class Page:
    def __init__(self, name: str, display: str):
        self.name = name
        self.display = display
        self.visuals = []

    def add(self, key: str, x: int, y: int, w: int, h: int, visual: dict) -> None:
        assert x >= 0 and y >= 0 and x + w <= PAGE_W and y + h <= PAGE_H, (self.display, key)
        z = (len(self.visuals) + 1) * 1000
        filters = visual.pop("filterConfig", None)
        how = visual.pop("howCreated", None)
        item = {
            "$schema": VISUAL_SCHEMA,
            "name": hex_id(self.name, key),
            "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
            "visual": visual,
        }
        if filters:
            item["filterConfig"] = filters
        if how:
            item["howCreated"] = how
        self.visuals.append(item)

    def write(self) -> None:
        folder = PAGES / self.name
        if (folder / "visuals").exists():
            for old in (folder / "visuals").glob("*/visual.json"):
                old.unlink()
                old.parent.rmdir()
        (folder / "visuals").mkdir(parents=True, exist_ok=True)
        page = {
            "$schema": PAGE_SCHEMA, "name": self.name, "displayName": self.display,
            "displayOption": "FitToPage", "height": PAGE_H, "width": PAGE_W,
            "objects": {
                "background": [{"properties": {"color": solid(CANVAS), "transparency": lit(0)}}],
                "outspace": [{"properties": {"color": solid(OUTSPACE), "transparency": lit(0)}}],
            },
        }
        dump(folder / "page.json", page)
        for v in self.visuals:
            dump(folder / "visuals" / v["name"] / "visual.json", v)


def dump(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


# ---------- visuals ----------

def paragraphs(runs: list, align: str = "left") -> list:
    """runs: (text, font size px, colour, bold), one paragraph each."""
    return [{"textRuns": [{"value": text, "textStyle": {
                "fontFamily": "Segoe UI Semibold" if bold else "Segoe UI",
                "fontSize": f"{size}px", "color": colour}}],
             "horizontalTextAlignment": align}
            for text, size, colour, bold in runs]


def textbox(runs: list, align: str = "left", boxed: bool = False) -> dict:
    vco = panel(None, pad=14) if boxed else bare()
    return {"visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": paragraphs(runs, align)}}]},
            "visualContainerObjects": vco}


def header_bar(title: str, strap: str) -> dict:
    vco = panel(None)
    vco["border"] = [entry(show=True, color=solid(CARD), radius=32, width=1)]
    vco["padding"] = padding(8, 28, 4, 28)
    return {"visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": paragraphs(
                [(strap, 12, BODY, False), (title, 20, INK, True)], align="right")}}]},
            "visualContainerObjects": vco}


def nav_button(label: str, target: str, active: bool) -> dict:
    return {
        "visualType": "actionButton",
        "objects": {
            "text": [entry(show=True),
                     entry(DEFAULT, text=label, fontSize=10, bold=True, fontFamily="Segoe UI Semibold",
                           fontColor=solid(INK), horizontalAlignment="center", verticalAlignment="middle",
                           topMargin=whole(0), bottomMargin=whole(0), leftMargin=whole(0), rightMargin=whole(0))],
            "icon": [entry(show=False), entry(DEFAULT, placement="left")],
            "fill": [entry(show=True), entry(DEFAULT, fillColor=solid(PILL_ON if active else PILL_OFF), transparency=0)],
            "outline": [entry(show=False)],
            "shape": [entry(tileShape="pill"), entry(DEFAULT, tileShape="pill")],
        },
        "visualContainerObjects": {
            "background": [entry(show=False)],
            "border": [entry(show=False)],
            "dropShadow": [entry(show=False)],
            "padding": padding(0, 0, 0, 0),
            "visualHeader": [entry(show=False)],
            "visualLink": [entry(show=True, type="PageNavigation", navigationSection=target)],
        },
        "drillFilterOtherVisuals": True,
        "howCreated": "InsertVisualButton",
    }


def kpi_card(label: str, value: dict, caption: dict | None, caption_colour: str = MUTED,
             value_colour: str = INK, units: int = 0, precision: int | None = None) -> dict:
    return {"_kpi": dict(label=label, value=value, caption=caption, caption_colour=caption_colour,
                         value_colour=value_colour, units=units, precision=precision)}


def plain_card(field: dict, size: int, colour: str, font: str = "Segoe UI", units: int | None = None,
               precision: int | None = None, wrap: bool = False) -> dict:
    """A card that shows one value and nothing else: no label, box or padding."""
    value_props = dict(fontSize=size, fontFamily=font, fontColor=solid(colour), horizontalAlignment="left",
                       textWrap=wrap)
    if units is not None:
        value_props["labelDisplayUnits"] = units
    if precision is not None:
        value_props["labelPrecision"] = whole(precision)
    return {"visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": [projection(field)]}}},
            "objects": {
                "value": [entry(DEFAULT, **value_props)],
                "label": [entry(DEFAULT, show=False)],
                "layout": [entry(DEFAULT, paddingUniform=whole(0))],
                "padding": [entry(DEFAULT, paddingUniform=whole(0))],
                "cardCalloutArea": [entry(paddingUniform=whole(0))],
                "divider": [entry(DEFAULT, show=False)],
                "fillCustom": [entry(DEFAULT, show=False)],
                "outline": [entry(DEFAULT, show=False)],
            },
            "visualContainerObjects": bare()}


def insight_card(heading: str, value: dict, sentence: dict) -> dict:
    return {"_insight": dict(heading=heading, value=value, sentence=sentence)}


def insight_value(value: dict, sentence: dict) -> dict:
    """Highlight value with its sentence underneath, both wrapping. Sizes match static_insight."""
    return {"visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": [projection(value)]}}},
            "objects": {
                "value": [entry(DEFAULT, fontSize=13, fontFamily="Segoe UI Semibold", fontColor=solid(TEAL),
                                horizontalAlignment="left", textWrap=True)],
                "label": [entry(DEFAULT, show=True, text={"expr": sentence}, position="belowValue", textWrap=True,
                                fontSize=9, fontFamily="Segoe UI", bold=False, fontColor=solid(BODY),
                                horizontalAlignment="left")],
                "layout": [entry(DEFAULT, paddingUniform=whole(0))],
                "padding": [entry(DEFAULT, paddingUniform=whole(0))],
                "cardCalloutArea": [entry(paddingUniform=whole(0))],
                "divider": [entry(DEFAULT, show=False)],
                "fillCustom": [entry(DEFAULT, show=False)],
                "outline": [entry(DEFAULT, show=False)],
            },
            "visualContainerObjects": bare()}


def static_insight(heading: str, highlight: str, body: str) -> dict:
    box = textbox([(heading, 13, INK, True), (highlight, 17, TEAL, True), (body, 12, BODY, False)], boxed=True)
    box["visualContainerObjects"]["padding"] = padding(14, 16, 10, 16)
    return box


def sparkline(category: dict, value: dict, colour: str) -> dict:
    return {
        "visualType": "lineChart",
        "query": {"queryState": {"Category": {"projections": [projection(category)]},
                                 "Y": {"projections": [projection(value)]}}},
        "objects": {
            "categoryAxis": [entry(show=False, gridlineShow=False)],
            "valueAxis": [entry(show=False, gridlineShow=False)],
            "legend": [entry(show=False)],
            "labels": [entry(show=False)],
            "lineStyles": [entry(strokeWidth=whole(2), showMarker=False, areaShow=False)],
            "dataPoint": [entry({"metadata": query_ref(value)}, fill=solid(colour))],
        },
        "visualContainerObjects": bare(),
    }


def line_chart(title: str, subtitle: str, category: dict, series: list) -> dict:
    return {
        "visualType": "lineChart",
        "query": {"queryState": {"Category": {"projections": [projection(category)]},
                                 "Y": {"projections": [projection(f) for f, _ in series]}}},
        "objects": {
            "categoryAxis": [entry(axisType="Categorical", gridlineShow=False, fontSize=8, labelColor=solid(MUTED),
                                   showAxisTitle=False)],
            "valueAxis": [entry(show=True, labelDisplayUnits="1000000000", labelPrecision=whole(0), fontSize=9,
                                labelColor=solid(MUTED), showAxisTitle=False, gridlineShow=True,
                                gridlineStyle="dotted", gridlineColor=solid(RULE))],
            "legend": [entry(show=True, position="Top", fontSize=9, labelColor=solid(BODY))],
            "labels": [entry(show=False)],
            "lineStyles": [entry(strokeWidth=whole(2), showMarker=False)],
            "dataPoint": [entry({"metadata": query_ref(f)}, fill=solid(c)) for f, c in series],
        },
        "visualContainerObjects": panel(title, subtitle),
    }


def bar_chart(title: str, subtitle: str, category: dict, value: dict, sort_field: dict, ascending: bool) -> dict:
    return {
        "visualType": "clusteredBarChart",
        "query": {"queryState": {"Category": {"projections": [projection(category)]},
                                 "Y": {"projections": [projection(value)]}},
                  "sortDefinition": {"sort": [{"field": sort_field,
                                               "direction": "Ascending" if ascending else "Descending"}],
                                     "isDefaultSort": False}},
        "objects": {
            "categoryAxis": [entry(show=True, fontSize=9, labelColor=solid(MUTED), showAxisTitle=False,
                                   gridlineShow=False, innerPadding=whole(35))],
            "valueAxis": [entry(show=False, gridlineShow=False)],
            "legend": [entry(show=False)],
            "labels": [entry(show=True, fontSize=9, color=solid(BODY), labelDisplayUnits=1, labelPrecision=whole(0))],
            "dataPoint": [entry(defaultColor=solid(BAR)), entry({"metadata": query_ref(value)}, fill=solid(BAR))],
        },
        "visualContainerObjects": panel(title, subtitle),
    }


def table(title: str, subtitle, fields: list, sort_by: dict | None = None, ascending: bool = False,
          heat: dict | None = None, signal: dict | None = None, widths: list | None = None,
          row_padding: int = 3) -> dict:
    values = [entry(fontSize=9, fontColorPrimary=solid(INK), fontColorSecondary=solid(INK),
                    backColorPrimary=solid(CARD), backColorSecondary=solid(CARD), wordWrap=True)]
    if heat:
        values.append({"properties": {"backColor": gradient(heat, HEAT_LOW, HEAT_HIGH)}, "selector": wildcard(heat)})
    if signal:
        values.append({"properties": {"fontColor": {"solid": {"color": {"expr": {"Conditional": {"Cases": [{
            "Condition": {"Comparison": {"ComparisonKind": 0, "Left": signal,
                                         "Right": {"Literal": {"Value": "'Signal'"}}}},
            "Value": {"Literal": {"Value": f"'{CORAL}'"}}}]}}}}}},
            "selector": wildcard(signal)})
    visual = {
        "visualType": "tableEx",
        "query": {"queryState": {"Values": {"projections": [projection(f, d) for f, d in fields]}}},
        "objects": {
            "columnHeaders": [entry(autoSizeColumnWidth=False, columnAdjustment="growToFit", fontSize=9,
                                    fontFamily="Segoe UI Semibold", fontColor=solid(MUTED), backColor=solid(CARD))],
            "total": [entry(totals=False)],
            "values": values,
            "grid": [entry(gridVertical=False, gridHorizontal=True, gridHorizontalColor=solid(RULE),
                           outlineColor=solid(CARD), rowPadding=whole(row_padding))],
        },
        "visualContainerObjects": panel(title, subtitle),
    }
    if widths:
        visual["objects"]["columnHeaders"][0]["properties"]["columnAdjustment"] = lit("fixedWidth")
        visual["objects"]["columnWidth"] = [{"properties": {"value": lit(w)},
                                              "selector": {"metadata": query_ref(f)}}
                                             for (f, _), w in zip(fields, widths) if w]
    if sort_by:
        visual["query"]["sortDefinition"] = {"sort": [{"field": sort_by,
                                                       "direction": "Ascending" if ascending else "Descending"}],
                                             "isDefaultSort": False}
    return visual


def heat_matrix(title: str, subtitle: str | None, rows: dict, cols: dict, value: dict, filters: list) -> dict:
    return {
        "visualType": "pivotTable",
        "query": {"queryState": {"Rows": {"projections": [projection(rows)]},
                                 "Columns": {"projections": [projection(cols)]},
                                 "Values": {"projections": [projection(value)]}},
                  "sortDefinition": {"sort": [{"field": value, "direction": "Descending"}], "isDefaultSort": False}},
        "objects": {
            "subTotals": [entry(rowSubtotals=False, columnSubtotals=False)],
            "columnHeaders": [entry(fontSize=9, fontFamily="Segoe UI Semibold", fontColor=solid(MUTED),
                                    backColor=solid(CARD), autoSizeColumnWidth=True, columnAdjustment="growToFit")],
            "rowHeaders": [entry(fontSize=9, fontColor=solid(INK), backColor=solid(CARD))],
            "values": [entry(fontSize=9, fontColorPrimary=solid(INK), fontColorSecondary=solid(INK),
                             backColorPrimary=solid(CARD), backColorSecondary=solid(CARD)),
                       {"properties": {"backColor": gradient(value, HEAT_LOW, HEAT_HIGH)}, "selector": wildcard(value)}],
            "grid": [entry(gridVertical=False, gridHorizontal=False, outlineColor=solid(CARD), rowPadding=whole(2))],
        },
        "visualContainerObjects": panel(title, subtitle),
        "filterConfig": {"filters": filters},
    }


def tile_map(title: str, subtitle: str | None) -> dict:
    """US tile map as a matrix: rows and columns are tile positions, each cell holds a state code and
    is shaded by that state's Part D drug cost. White grid lines leave a gap between tiles."""
    label = measure("State", "State tile label")
    cost = measure("US state spend", "State drug cost, latest year")
    tile_row = column("State", "Tile row")
    hidden_header = dict(fontSize=6, fontColor=solid(CARD), backColor=solid(CARD))
    return {
        "visualType": "pivotTable",
        "query": {"queryState": {
            "Rows": {"projections": [projection(tile_row, " ")]},
            "Columns": {"projections": [projection(column("State", "Tile column"), " ")]},
            "Values": {"projections": [projection(label, "State")]},
        }},
        "objects": {
            "subTotals": [entry(rowSubtotals=False, columnSubtotals=False)],
            "columnHeaders": [entry(autoSizeColumnWidth=False, columnAdjustment="fixedWidth", defaultColumnWidth=17,
                                    **hidden_header)],
            "rowHeaders": [entry(**hidden_header)],
            "values": [entry(fontSize=7, fontColorPrimary=solid(INK), fontColorSecondary=solid(INK),
                             backColorPrimary=solid(CARD), backColorSecondary=solid(CARD)),
                       {"properties": {"backColor": gradient(cost, "#D3EEF0", "#3AAAB0")},
                        "selector": wildcard(label)}],
            "columnFormatting": [{"properties": {"alignment": lit("Center")}, "selector": {"metadata": query_ref(label)}}],
            "grid": [entry(gridVertical=True, gridVerticalColor=solid(CARD), gridVerticalWeight=whole(2),
                           gridHorizontal=True, gridHorizontalColor=solid(CARD), gridHorizontalWeight=whole(2),
                           outlineColor=solid(CARD), rowPadding=whole(4))],
        },
        "visualContainerObjects": panel(title, subtitle),
    }


def signal_plot() -> dict:
    status = column("Side effects", "Signal status")

    def status_is(value: str) -> dict:
        return {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": status,
                                                     "Right": {"Literal": {"Value": f"'{value}'"}}}}}]}

    return {
        "visualType": "scatterChart",
        "query": {"queryState": {
            "Category": {"projections": [projection(column("Side effect", "Side effect"))]},
            "Series": {"projections": [projection(status, "Signal rule")]},
            "X": {"projections": [projection(measure("Side effects", "Cases with side effect"), "Cases")]},
            "Y": {"projections": [projection(measure("Side effects", "PRR"))]},
            "Tooltips": {"projections": [projection(measure("Side effects", "Chi-square"))]},
        }},
        "objects": {
            "categoryAxis": [entry(show=True, logAxisScale=True, fontSize=9, labelColor=solid(MUTED),
                                   showAxisTitle=True, titleText="Cases reporting it (log scale)", titleFontSize=9,
                                   titleColor=solid(MUTED), gridlineShow=False)],
            "valueAxis": [entry(show=True, logAxisScale=True, fontSize=9, labelColor=solid(MUTED),
                                showAxisTitle=True, titleText="PRR (log scale)", titleFontSize=9,
                                titleColor=solid(MUTED), gridlineShow=True, gridlineStyle="dotted",
                                gridlineColor=solid(RULE))],
            "legend": [entry(show=True, position="Top", fontSize=9, labelColor=solid(BODY))],
            "bubbles": [entry(markerShape="circle", bubbleSize=whole(-6))],
            "dataPoint": [entry(status_is("Signal"), fill=solid(CORAL)),
                          entry(status_is("Below the signal rule"), fill=solid(NEUTRAL_POINT))],
            "y1AxisReferenceLine": [entry({"id": "1"}, show=True, displayName="PRR 2", value=2, lineColor=solid(CORAL),
                                          style="dashed", width=1, transparency=30, position="back",
                                          dataLabelShow=True, dataLabelText="Name", dataLabelColor=solid(CORAL))],
        },
        "visualContainerObjects": panel(
            "Side effect signals for this drug",
            "Each dot is a side effect. Coral dots meet the rule: PRR at least 2, chi-square at least 4, 3 or more cases."),
    }


def drug_slicer() -> dict:
    return {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [projection(column("Drug", "Drug"))]}}},
        "objects": {
            "data": [entry(mode="Dropdown")],
            "selection": [entry(strictSingleSelect=True)],
            "header": [entry(show=True, text="Choose a drug", fontFamily="Segoe UI",
                             textSize=10, fontColor=solid(MUTED))],
            "items": [entry(fontFamily="Segoe UI Semibold", textSize=12, fontColor=solid(INK))],
            "general": [{"properties": {"filter": {"filter": {
                "Version": 2,
                "From": [{"Name": "d", "Entity": "Drug", "Type": 0}],
                "Where": [{"Condition": {"In": {
                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "Drug"}}],
                    "Values": [[{"Literal": {"Value": f"'{DEFAULT_DRUG}'"}}]]}}}],
            }}}}],
        },
        "visualContainerObjects": panel(None, pad=10),
    }


def top_n_filter(key: str, table_name: str, col: str, order_table: str, order_col: str, n: int) -> dict:
    return {
        "name": "Filter" + hex_id("filter", key, n=24),
        "field": column(table_name, col),
        "type": "TopN",
        "filter": {
            "Version": 2,
            "From": [
                {"Name": "subquery", "Type": 2, "Expression": {"Subquery": {"Query": {
                    "Version": 2,
                    "From": [{"Name": "t", "Entity": table_name, "Type": 0},
                             {"Name": "o", "Entity": order_table, "Type": 0}],
                    "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col},
                                "Name": "field"}],
                    "OrderBy": [{"Direction": 2, "Expression": {"Aggregation": {
                        "Expression": {"Column": {"Expression": {"SourceRef": {"Source": "o"}}, "Property": order_col}},
                        "Function": 0}}}],
                    "Top": n}}}},
                {"Name": "t", "Entity": table_name, "Type": 0},
            ],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": col}}],
                "Table": {"SourceRef": {"Source": "subquery"}}}}}],
        },
        "howCreated": "User",
    }


# ---------- page furniture ----------

PAGE_IDS = {"Overview": "8a088590d50b44599a3f", "Drug profile": hex_id("page", "drug"),
            "Data quality": hex_id("page", "quality")}


def chrome(p: Page) -> None:
    """Header bar with the title on the right and one pill button per page on the left."""
    p.add("header", LEFT, HEADER[0], WIDTH, HEADER[1], header_bar(
        "Pharma Lens", "US drug spending, drug safety signals and an India lens"))
    for i, (label, page_id) in enumerate(PAGE_IDS.items()):
        p.add(f"nav_{i}", LEFT + 24 + i * 142, HEADER[0] + 16, 132, 40, nav_button(label, page_id, page_id == p.name))


def footer(p: Page, text: str) -> None:
    p.add("footer", LEFT, FOOTER[0], WIDTH, FOOTER[1], textbox([(text, 9, SOFT, False)]))


def kpi(p: Page, key: str, slot: int, card: dict, spark: dict | None = None) -> None:
    spec = card["_kpi"]
    x, (y, h) = KPI_X[slot], KPI_ROW
    tile = textbox([(spec["label"], 13, BODY, False)], boxed=True)
    tile["visualContainerObjects"]["padding"] = padding(14, 16, 8, 16)
    p.add(key, x, y, KPI_W, h, tile)
    value_w = 164 if spark else KPI_W - 16
    p.add(key + "_value", x + 2, y + 36, value_w, 44,
          plain_card(spec["value"], 20, spec["value_colour"], "Segoe UI Semibold", spec["units"], spec["precision"]))
    if spec["caption"]:
        p.add(key + "_change", x + 2, y + 80, KPI_W - 16, 22, plain_card(spec["caption"], 9, spec["caption_colour"]))
    if spark:
        p.add(key + "_spark", x + KPI_W - 98, y + 24, 86, 58, spark)


def insights(p: Page, cards: list) -> None:
    x, w = COL_RIGHT
    for (key, visual), (y, h) in zip(cards, INSIGHT_ROWS):
        spec = visual.get("_insight")
        if not spec:
            p.add(key, x, y, w, h, visual)
            continue
        tile = textbox([(spec["heading"], 13, INK, True)], boxed=True)
        tile["visualContainerObjects"]["padding"] = padding(14, 16, 10, 16)
        p.add(key, x, y, w, h, tile)
        p.add(key + "_value", x + 2, y + 32, w - 18, 78, insight_value(spec["value"], spec["sentence"]))


def latest_partd_year() -> int:
    path = (SERVING / "us_spend_yearly.parquet").as_posix()
    [(year,)] = duckdb.sql(f"select max(year) from read_parquet('{path}') where partd_spending_usd is not null").fetchall()
    return int(year)


# ---------- pages ----------

def overview(year: int) -> Page:
    p = Page(PAGE_IDS["Overview"], "Overview")
    chrome(p)
    year_col = column("Year", "Year")
    kpi(p, "kpi_spend", 0,
        kpi_card(f"Part D spending, {year}", measure("US spend", "Part D spending, latest year"),
                 measure("US spend", "Part D spending change"), TEAL_DARK, units=1000000000, precision=1),
        sparkline(year_col, measure("US spend", "Part D spending"), SPARK))
    kpi(p, "kpi_claims", 1,
        kpi_card(f"Part D claims, {year}", measure("US spend", "Part D claims, latest year"),
                 measure("US spend", "Part D claims change"), TEAL_DARK, units=1000000000, precision=2),
        sparkline(year_col, measure("US spend", "Part D claims"), SPARK))
    kpi(p, "kpi_cases", 2,
        kpi_card("FAERS cases analysed", measure("Side effects", "FAERS cases analysed"),
                 measure("Side effects", "FAERS period"), units=1000000, precision=2))
    kpi(p, "kpi_signals", 3,
        kpi_card("Side effect signals", measure("Side effects", "Side effect signals"),
                 measure("Side effects", "Side effect signals, all pairs note"), value_colour=CORAL,
                 units=1000, precision=1))
    kpi(p, "kpi_drugs", 4,
        kpi_card("Drugs covered", measure("Drug", "Drugs covered"), measure("Drug", "Drugs covered note"), units=1))

    p.add("spend_by_year", COL_LEFT[0], ROW_2[0], COL_LEFT[1], ROW_2[1], line_chart(
        "US drug spending by year, USD billions",
        "Medicaid leaves out rows CMS suppresses, so it is a floor. 2026 Medicaid covers two quarters.",
        year_col, [(measure("US spend", "Part D spending"), TEAL), (measure("US spend", "Medicaid reimbursed"), VIOLET)]))
    p.add("tile_map", COL_MID[0], ROW_2[0], COL_MID[1], ROW_2[1], tile_map(
        f"Part D drug cost by state, {year}", None))
    p.add("top_drugs", COL_LEFT[0], ROW_3[0], COL_LEFT[1], ROW_3[1], heat_matrix(
        "Top 10 drugs by Part D spending, USD millions",
        None,
        column("Drug", "Drug"), year_col, measure("US spend", "Part D spending (USD millions)"),
        [top_n_filter("matrix_top_drugs", "Drug", "Drug", "US spend", "Part D spending (USD)", 10)]))
    p.add("janaushadhi", COL_MID[0], ROW_3[0], COL_MID[1], ROW_3[1], bar_chart(
        "India: Jan Aushadhi store sales, crore INR",
        "Government generic medicine stores only. Not India's drug sales.",
        column("Jan Aushadhi sales", "Financial year"), measure("Jan Aushadhi sales", "Jan Aushadhi store sales"),
        column("Jan Aushadhi sales", "Financial year"), ascending=True))

    insights(p, [
        ("insight_top_drug", insight_card("Top drug by Part D spending",
                                          measure("US spend", "Top drug by Part D spending"),
                                          measure("US spend", "Top drug by Part D spending, sentence"))),
        ("insight_side_effect", insight_card("Most reported side effect",
                                             measure("Side effects", "Most reported side effect"),
                                             measure("Side effects", "Most reported side effect, sentence"))),
        ("insight_india", insight_card("India pharma production index",
                                       measure("Pharma production", "Production index, latest month"),
                                       measure("Pharma production", "Production index, sentence"))),
    ])
    footer(p, SOURCES + " Side effect names are MedDRA® terms; MedDRA® trademark is registered by ICH. "
              "A safety signal doesn't prove the drug caused the side effect. US and Indian prices are not compared.")
    return p


def drug(year: int) -> Page:
    p = Page(PAGE_IDS["Drug profile"], "Drug profile")
    chrome(p)
    year_col = column("Year", "Year")
    p.add("slicer", KPI_X[0], KPI_ROW[0], KPI_W, KPI_ROW[1], drug_slicer())
    kpi(p, "kpi_spend", 1,
        kpi_card(f"Part D spending, {year}", measure("US spend", "Part D spending, latest year"),
                 measure("US spend", "Part D spending change"), TEAL_DARK, precision=2),
        sparkline(year_col, measure("US spend", "Part D spending"), SPARK))
    kpi(p, "kpi_claims", 2,
        kpi_card(f"Part D claims, {year}", measure("US spend", "Part D claims, latest year"),
                 measure("US spend", "Part D claims change"), TEAL_DARK, precision=2),
        sparkline(year_col, measure("US spend", "Part D claims"), SPARK))
    kpi(p, "kpi_cases", 3,
        kpi_card("FAERS cases naming it", measure("Side effects", "FAERS cases naming this drug"),
                 measure("Side effects", "FAERS period"), precision=1),
        sparkline(column("Side effects by quarter", "Quarter"),
                  measure("Side effects by quarter", "Cases by quarter"), CORAL))
    kpi(p, "kpi_signals", 4,
        kpi_card("Side effect signals", measure("Side effects", "Side effect signals"),
                 measure("Side effects", "Side effect signals, this drug note"), value_colour=CORAL))

    p.add("signals", COL_LEFT[0], ROW_2[0], COL_LEFT[1], ROW_2[1], signal_plot())
    p.add("spend_by_year", COL_MID[0], ROW_2[0], COL_MID[1], ROW_2[1], line_chart(
        "US spending on this drug, USD billions",
        "Medicaid leaves out rows CMS suppresses, so it is a floor. 2026 Medicaid covers two quarters.",
        year_col, [(measure("US spend", "Part D spending"), TEAL), (measure("US spend", "Medicaid reimbursed"), VIOLET)]))
    cases = measure("Side effects", "Cases with side effect")
    p.add("side_effects", COL_LEFT[0], ROW_3[0], COL_LEFT[1], ROW_3[1], table(
        "Reported side effects, most reported first",
        "Cases that name this drug as a suspect.",
        [(column("Side effect", "Side effect"), None), (cases, "Cases"),
         (measure("Side effects", "PRR"), None), (measure("Side effects", "Chi-square"), None),
         (measure("Side effects", "Signal"), None)],
        sort_by=cases, heat=cases, signal=measure("Side effects", "Signal")))
    p.add("ceiling_prices", COL_MID[0], ROW_3[0], COL_MID[1], ROW_3[1], table(
        "India: NPPA ceiling prices",
        measure("India essential medicines", "India status for this drug"),
        [(column("India ceiling prices", "Dosage form and strength"), "Form and strength"),
         (column("India ceiling prices", "Unit"), None),
         (column("India ceiling prices", "Ceiling price (INR)"), "Price (INR)")],
        sort_by=column("India ceiling prices", "Dosage form and strength"), ascending=True, widths=[190, 66, 80]))

    insights(p, [
        ("insight_signal", insight_card("Strongest signal",
                                        measure("Side effects", "Strongest signal for this drug"),
                                        measure("Side effects", "Strongest signal for this drug, sentence"))),
        ("insight_reported", insight_card("Most reported side effect",
                                          measure("Side effects", "Most reported side effect for this drug"),
                                          measure("Side effects", "Most reported side effect for this drug, sentence"))),
        ("insight_read_first", static_insight(
            "Read this first", "A signal is not proof",
            "It means the side effect is reported unusually often with this drug. Anyone can file a report and "
            "reports aren't checked. This isn't medical advice.")),
    ])
    footer(p, "Signal rule (Evans 2001): PRR at least 2, chi-square at least 4, at least 3 cases. " + MEDDRA)
    return p


def data_quality() -> Page:
    p = Page(PAGE_IDS["Data quality"], "Data quality")
    chrome(p)
    for slot, (key, label, name) in enumerate([
        ("kpi_partd", "Part D spending matched", "Part D spending matched"),
        ("kpi_medicaid", "Medicaid spending matched", "Medicaid spending matched"),
        ("kpi_faers", "FAERS mentions matched", "FAERS mentions matched"),
        ("kpi_nppa", "NPPA prices matched", "India ceiling prices matched"),
    ]):
        kpi(p, key, slot, kpi_card(label, measure("Match rates", name), measure("Match rates", name + " note"),
                                   value_colour=TEAL_DARK))
    kpi(p, "kpi_prr", 4, kpi_card("PRR cross-check", measure("Side effects", "PRR check result"),
                                  measure("Side effects", "PRR check note"), value_colour=TEAL_DARK))

    matched = measure("Match rates", "Matched share")
    p.add("match_rates", DQ_LEFT[0], ROW_2[0], DQ_LEFT[1], ROW_3[0] + ROW_3[1] - ROW_2[0], table(
        "How much of each source matched a drug",
        "Rows under each source show how matches were made. (medium) is lower confidence.",
        [(column("Match rates", "Source name"), "Source"), (matched, "Matched"),
         (column("Match rates", "Measure"), "What was matched")],
        heat=matched, widths=[146, 64, 360], row_padding=2))
    p.add("freshness", DQ_MID[0], ROW_2[0], DQ_MID[1], 360, table(
        "Latest data in each source", None,
        [(column("Source freshness", "Source"), None), (column("Source freshness", "Latest period"), "Latest")],
        widths=[172, 90]))
    p.add("method", DQ_MID[0], ROW_2[0] + 376, DQ_MID[1], ROW_3[0] + ROW_3[1] - ROW_2[0] - 376, textbox([
        ("How names are matched", 13, INK, True),
        ("Every source names drugs differently. Names are matched to RxNorm ingredients locally first, then "
         "through RxNav name search. A match made only on a cleaned or completed name counts as medium "
         "confidence. Supplies such as needles and test strips are left out of the drug rows.", 12, BODY, False),
    ], boxed=True))
    insights(p, [
        ("insight_rule", static_insight("Signal rule", "PRR ≥ 2, χ² ≥ 4, 3+ cases",
                                        "From Evans 2001. PRR compares how often a side effect is reported with a "
                                        "drug against all other drugs.")),
        ("insight_terms", static_insight("Side effect terms", "950 most reported",
                                         "MedDRA allows under 1,000 terms in a publication. A test fails the "
                                         "build at 1,000.")),
        ("insight_tests", static_insight("Checked on every push", "Tests in CI",
                                         "Unique keys, every drug known, PRR recomputes from the published counts, "
                                         "and match rates stay above their floors.")),
    ])
    footer(p, SOURCES + " " + MEDDRA)
    return p


# ---------- theme ----------

def theme_json() -> dict:
    return {
        "$schema": THEME_SCHEMA,
        "name": "",
        "dataColors": [TEAL, VIOLET, CORAL, "#5BB8D6", TEAL_DARK, "#B0A6E3", "#F2A0AE", SOFT],
        "good": TEAL, "neutral": SOFT, "bad": CORAL,
        "maximum": HEAT_HIGH, "center": "#A8DEDF", "minimum": HEAT_LOW, "null": CARD,
        "foreground": INK, "foregroundNeutralSecondary": MUTED, "foregroundNeutralTertiary": SOFT,
        "background": CARD, "backgroundLight": RULE, "backgroundNeutral": "#D5E3E6",
        "tableAccent": TEAL,
        "textClasses": {
            "callout": {"fontSize": 22, "fontFace": "Segoe UI Semibold", "color": INK},
            "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": INK},
            "header": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": INK},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": INK},
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": False}],
                "border": [{"show": False}],
                "dropShadow": [{"show": False}],
            }},
        },
    }


def write_theme() -> str:
    theme = theme_json()
    digest = hashlib.sha1(json.dumps(theme, sort_keys=True).encode()).hexdigest()[:10]
    name = f"{THEME_NAME}-{digest}.json"
    theme["name"] = name
    RESOURCES.mkdir(parents=True, exist_ok=True)
    for old in RESOURCES.glob(f"{THEME_NAME}-*.json"):
        if old.name != name:
            old.unlink()
    dump(RESOURCES / name, theme)
    report_path = REPORT / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["themeCollection"]["customTheme"] = {
        "name": name,
        "reportVersionAtImport": report["themeCollection"]["baseTheme"]["reportVersionAtImport"],
        "type": "RegisteredResources",
    }
    packages = [pk for pk in report.get("resourcePackages", []) if pk["type"] != "RegisteredResources"]
    packages.append({"name": "RegisteredResources", "type": "RegisteredResources",
                     "items": [{"name": name, "path": name, "type": "CustomTheme"}]})
    report["resourcePackages"] = packages
    report.setdefault("objects", {})["outspacePane"] = [{"properties": {"expanded": lit(False)}}]
    dump(report_path, report)
    return name


def main() -> None:
    year = latest_partd_year()
    pages = [overview(year), drug(year), data_quality()]
    keep = {p.name for p in pages}
    for folder in PAGES.iterdir():
        if folder.is_dir() and folder.name not in keep:
            raise SystemExit(f"unexpected page folder {folder.name}")
    for page in pages:
        page.write()
    dump(PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [p.name for p in pages],
        "activePageName": pages[0].name,
    })
    theme = write_theme()
    print("wrote", ", ".join(f"{p.display} ({len(p.visuals)} visuals)" for p in pages), "| theme", theme)


if __name__ == "__main__":
    main()
