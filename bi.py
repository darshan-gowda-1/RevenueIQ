"""Build a self-contained Power BI project from the customer cube."""

import base64, json, zlib
import pandas as pd
from pipeline import ROOT, OUT

BASE = "https://developer.microsoft.com/json-schemas/fabric/item/"
P = ROOT / "powerbi"
R = P / "RevenueIQ.Report"
M = P / "RevenueIQ.SemanticModel"
D = R / "definition"


def put(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj, indent=2), encoding="utf8")


def meta(kind, version="1.0.0", **kw):
    return {
        "$schema": BASE + "report/definition/" + kind + "/" + version + "/schema.json",
        **kw,
    }


def imported(name, frame):
    types = {
        "i": ("int64", "Int64.Type"),
        "f": ("double", "type number"),
        "O": ("string", "type text"),
    }
    cols = []
    conversions = []
    for col in frame.columns:
        typ, cast = types[frame[col].dtype.kind]
        cols.append(dict(name=col, dataType=typ, sourceColumn=col, summarizeBy="none"))
        conversions.append('{"' + col + '", ' + cast + "}")
    data = base64.b64encode(
        zlib.compress(frame.to_json(orient="values", double_precision=8).encode(), 9)[
            2:-4
        ]
    ).decode()
    chunks = ", ".join(
        '"' + data[i : i + 16000] + '"' for i in range(0, len(data), 16000)
    )
    expr = [
        "let",
        "    Encoded = Text.Combine({" + chunks + "}),",
        "    Rows = Json.Document(Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.Deflate)),",
        "    Source = Table.FromRows(Rows, {"
        + ", ".join('"' + c + '"' for c in frame.columns)
        + "}),",
        "    Typed = Table.TransformColumnTypes(Source, {"
        + ", ".join(conversions)
        + '}, "en-US")',
        "in",
        "    Typed",
    ]
    return dict(
        name=name,
        columns=cols,
        partitions=[
            dict(name=name, mode="import", source=dict(type="m", expression=expr))
        ],
    )


def export():
    df = pd.read_csv(OUT / "customers.csv.gz")
    cube = df.groupby(
        ["arm", "cohort", "channel", "area", "recency"], as_index=False
    ).agg(
        assigned=("customer_id", "size"),
        buyers=("conversion", "sum"),
        visits=("visit", "sum"),
        revenue=("spend", "sum"),
        prior=("history", "sum"),
    )
    cube.columns = [
        "Campaign",
        "Segment",
        "Channel",
        "Area",
        "Months",
        "Assigned",
        "Purchasers",
        "Visited",
        "Amount",
        "Historical",
    ]
    trial = imported("Trial", cube)
    tables = [trial] + [
        imported(n, pd.DataFrame({n: values}))
        for n, values in [
            ("Budget", [100, 200, 300, 500, 1000, 2000]),
            ("Margin", [0.2, 0.3, 0.4, 0.5, 0.6]),
            ("Cost", [0.01, 0.03, 0.05, 0.10, 0.20, 0.30]),
        ]
    ]
    number = "#,0"
    money = "$#,0.00;($#,0.00);$0.00"
    rate = "0.00%"
    definitions = {
        "Customers": ("SUM(Trial[Assigned])", number),
        "Buyers": ("SUM(Trial[Purchasers])", number),
        "Visitors": ("SUM(Trial[Visited])", number),
        "Sales": ("SUM(Trial[Amount])", money),
        "Conversion": ("DIVIDE([Buyers],[Customers])", rate),
        "Visit rate": ("DIVIDE([Visitors],[Customers])", rate),
        "Spend per buyer": ("DIVIDE([Sales],[Buyers])", money),
        "Sales per person": ("DIVIDE([Sales],[Customers])", money),
        "Prior spend": ("DIVIDE(SUM(Trial[Historical]),[Customers])", money),
        "Control rate": ('CALCULATE([Conversion],Trial[Campaign]="Control")', rate),
        "Control sales": (
            'CALCULATE([Sales per person],Trial[Campaign]="Control")',
            money,
        ),
        "Conversion gap": ("[Conversion]-[Control rate]", rate),
        "Relative lift": ("DIVIDE([Conversion gap],[Control rate])", rate),
        "Extra sales per person": ("[Sales per person]-[Control sales]", money),
        "Sends": (
            'IF(SELECTEDVALUE(Trial[Campaign])="Control",0,MIN(CALCULATE([Customers],REMOVEFILTERS(Trial[Campaign])),INT(DIVIDE(SELECTEDVALUE(Budget[Budget],300),SELECTEDVALUE(Cost[Cost],0.05)))))',
            number,
        ),
        "Send cost": ("[Sends]*SELECTEDVALUE(Cost[Cost],0.05)", money),
        "Projected sales lift": ("[Sends]*[Extra sales per person]", money),
        "Projected profit": (
            "[Projected sales lift]*SELECTEDVALUE(Margin[Margin],0.4)-[Send cost]",
            money,
        ),
        "Projected ROI": ("DIVIDE([Projected profit],[Send cost])", rate),
    }
    trial["measures"] = [
        dict(name=k, expression=v, formatString=f) for k, (v, f) in definitions.items()
    ]
    put(
        P / "RevenueIQ.pbip",
        dict(
            version="1.0",
            artifacts=[dict(report=dict(path="RevenueIQ.Report"))],
            settings=dict(enableAutoRecovery=True),
        ),
    )
    put(
        M / "definition.pbism",
        {
            "$schema": BASE + "semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "1.0",
            "settings": {},
        },
    )
    put(
        M / "model.bim",
        dict(
            name="RevenueIQ",
            compatibilityLevel=1567,
            model=dict(
                culture="en-US",
                defaultPowerBIDataSourceVersion="powerBI_V3",
                sourceQueryCulture="en-US",
                tables=tables,
            ),
        ),
    )
    put(
        R / "definition.pbir",
        {
            "$schema": BASE + "report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../RevenueIQ.SemanticModel"}},
        },
    )
    put(D / "version.json", {**meta("versionMetadata"), "version": "2.0.0"})
    put(
        D / "report.json",
        meta(
            "report",
            "2.0.0",
            themeCollection={
                "baseTheme": dict(
                    name="CY24SU10",
                    type="SharedResources",
                    reportVersionAtImport="5.59",
                )
            },
        ),
    )
    pages = [
        (
            "Executive overview",
            ["Channel", "Area", "Segment"],
            [
                ("Campaign", "Sales"),
                ("Campaign", "Conversion"),
                ("Segment", "Customers"),
                ("Campaign", "Sales per person"),
            ],
        ),
        (
            "Customer intelligence",
            ["Campaign", "Area", "Channel"],
            [
                ("Segment", "Prior spend"),
                ("Segment", "Conversion"),
                ("Months", "Customers"),
                ("Segment", "Sales"),
            ],
        ),
        (
            "Marketing funnel",
            ["Segment", "Channel", "Area"],
            [
                ("Campaign", "Visitors"),
                ("Campaign", "Buyers"),
                ("Channel", "Visit rate"),
                ("Channel", "Spend per buyer"),
            ],
        ),
        (
            "Experiment effects",
            ["Segment", "Area", "Channel"],
            [
                ("Campaign", "Conversion gap"),
                ("Campaign", "Relative lift"),
                ("Campaign", "Extra sales per person"),
                ("Campaign", "Customers"),
            ],
        ),
        (
            "Budget scenarios",
            ["Budget", "Cost", "Margin"],
            [
                ("Campaign", "Sends"),
                ("Campaign", "Projected sales lift"),
                ("Campaign", "Projected profit"),
                ("Campaign", "Projected ROI"),
            ],
        ),
    ]
    ids = [f"{i + 1:020x}" for i in range(len(pages))]
    put(
        D / "pages/pages.json",
        meta("pagesMetadata", pageOrder=ids, activePageName=ids[0]),
    )

    def ref(col, measure=False):
        table = col if col in ("Budget", "Cost", "Margin") else "Trial"
        field = {
            "Measure" if measure else "Column": dict(
                Expression={"SourceRef": {"Entity": table}}, Property=col
            )
        }
        return {
            "projections": [
                {"field": field, "queryRef": table + "." + col, "nativeQueryRef": col}
            ]
        }

    for idx, (title, filters, charts) in enumerate(pages):
        parent = D / "pages" / ids[idx]
        put(
            parent / "page.json",
            meta(
                "page",
                "2.0.0",
                name=ids[idx],
                displayName=title,
                displayOption="FitToPage",
                height=760,
                width=1280,
            ),
        )
        for j in range(7):
            name = f"{100 * idx + j + 10:020x}"
            if j < 3:
                state = {"Values": ref(filters[j])}
                pos = (15 + 420 * j, 10, 408, 142)
                typ = "slicer"
            else:
                x, y = charts[j - 3]
                state = {"Category": ref(x), "Y": ref(y, True)}
                pos = (15 + 630 * ((j - 3) % 2), 165 + 295 * ((j - 3) // 2), 615, 280)
                typ = "clusteredColumnChart"
            position = dict(zip(("x", "y", "width", "height"), pos), z=j, tabOrder=j)
            visual = dict(
                visualType=typ,
                query=dict(queryState=state),
                drillFilterOtherVisuals=True,
            )
            put(
                parent / "visuals" / name / "visual.json",
                meta(
                    "visualContainer",
                    "2.1.0",
                    name=name,
                    position=position,
                    visual=visual,
                ),
            )


if __name__ == "__main__":
    export()
