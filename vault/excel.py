"""Portable, in-memory Excel export for Revisit. No macros or external data links."""

from io import BytesIO
from typing import Any

from xlsxwriter import Workbook
from xlsxwriter.worksheet import Worksheet

from .finance import project, sensitivity

USD = "#,##0.00;[Red](#,##0.00);0.00"
MULT = '0.00"x";[Red](0.00"x");0.00"x"'
PCT = "0.00%;[Red](0.00%);0.00%"
RATE = "0.0000%"
YEARS = "CDEFG"
D = dict[str, Any]


class Model:
    """Shared layout for the base case and auditable sensitivity runs."""

    def __init__(self, book: Workbook, deal: D, score: D):
        self.book, self.d, self.score = book, deal, score
        self.formats = {}
        self.summary = self.sheet("Summary", "Revisit   /   Five-year buyout screen")
        self.inputs = self.sheet("Inputs", "01   /   Editable assumptions")
        self.debt = self.sheet("Debt", "02   /   Cash flow and debt waterfall")
        self.grid = self.sheet("Sensitivities", "03   /   Equity IRR sensitivities")
        self.cases = self.sheet("Cases", "04   /   Scenario calculations")

    def fmt(self, key: str = "value", number: str = "General"):
        styles = {
            "title": dict(
                font_size=14, bold=True, bg_color="#113A33", font_color="white"
            ),
            "section": dict(bold=True, bg_color="#DDEDE7", font_color="#174A40"),
            "header": dict(align="right", bold=True, bg_color="#E8EFEC"),
            "input": dict(font_color="#1446B0", bg_color="#F1F6FF", align="right"),
            "link": dict(font_color="#00804F", align="right"),
            "value": dict(align="right", font_color="#101916"),
            "note": dict(font_color="#435852", text_wrap=True, indent=1),
            "output": dict(
                font_color="#13362D", bold=True, bg_color="#DEF1E8", align="right"
            ),
            "center": dict(bold=True, border=2, border_color="#006A50", align="right"),
            "bad": dict(font_color="#912D1F", bg_color="#FDE5D5"),
            "good": dict(font_color="#0B5942", bg_color="#DBF1E7"),
        }
        if (key, number) not in self.formats:
            opts = dict(
                font_name="Helvetica Neue",
                font_size=10,
                valign="vcenter",
                num_format=number,
                font_color="#1E332E",
            )
            opts.update(styles.get(key, {}))
            self.formats[key, number] = self.book.add_format(opts)
        return self.formats[key, number]

    def sheet(self, name: str, title: str) -> Worksheet:
        ws = self.book.add_worksheet(name)
        ws.hide_gridlines(2)
        ws.set_tab_color("#185445" if name != "Inputs" else "#1446B0")
        ws.set_default_row(15 if name == "Cases" else 19)
        ws.set_column("A:A", 2)
        ws.set_column("B:B", 32)
        ws.set_column("C:G", 17)
        ws.set_row(1, 30)
        ws.merge_range("B2:G2", "  " + title, self.fmt("title"))
        ws.freeze_panes(3, 2)
        ws.set_landscape()
        ws.set_paper(9)
        ws.fit_to_pages(1, 0 if name == "Cases" else 1)
        ws.set_margins(0.3, 0.3, 0.4, 0.45)
        ws.set_footer("&LRevisit  /  Prototype   •   USD millions&R&A   |   &P of &N")
        return ws

    def band(
        self,
        ws: Worksheet,
        row: int,
        text: str,
        style: str = "section",
        height: int = 22,
    ) -> None:
        ws.set_row(row - 1, height)
        ws.merge_range(f"B{row}:G{row}", text, self.fmt(style))

    def formula(
        self,
        ws: Worksheet,
        cell: str,
        expr: str,
        number: str = USD,
        value: Any = "",
        style: str = "value",
    ) -> None:
        ws.write_formula(
            cell,
            "=" + expr,
            self.fmt(style, number),
            value if value is not None else "",
        )

    def drivers(self) -> None:
        d, ws = self.d, self.inputs
        self.band(
            ws,
            3,
            "Blue cells are editable. Rates are percentages. USD amounts are in millions.",
            "note",
        )
        self.band(ws, 4, "Closing terms and operating assumptions")
        inputs = [
            (
                "Enterprise value",
                d["ev"],
                USD,
                "Purchase on a cash-free, debt-free basis.",
            ),
            (
                "Entry EBITDA",
                d["e"],
                USD,
                "Updated EBITDA before the first growth period.",
            ),
            (
                "Total debt",
                d["debt"],
                USD,
                "Includes the subordinated tranche. Keep below entry EV.",
            ),
            (
                "Subordinated debt",
                d.get("sub", 0),
                USD,
                "Bullet principal. Cash interest is paid every year.",
            ),
            (
                "Senior cash rate",
                self.score["rate"] / 100,
                RATE,
                "Effective annual rate including any scenario shift.",
            ),
            (
                "Subordinated rate",
                d.get("subRate", 11) / 100,
                RATE,
                "Fixed annual cash coupon.",
            ),
            (
                "Mandatory amortisation",
                d.get("amort", 0) / 100,
                PCT,
                "Percentage of original senior debt due annually.",
            ),
            (
                "Excess cash sweep",
                d.get("sweep", 100) / 100,
                PCT,
                "After mandatory principal. Only senior debt is swept.",
            ),
            (
                "Transaction fees / EV",
                d.get("tx", 0) / 100,
                PCT,
                "Costs funded by sponsor equity at close.",
            ),
            (
                "EBITDA growth",
                d["growth"] / 100,
                PCT,
                "Constant annual growth over five years.",
            ),
            (
                "Cash conversion",
                d["conversion"] / 100,
                PCT,
                "EBITDA converted to cash before interest.",
            ),
            ("Exit EV / EBITDA", d["x"], MULT, "Applied to year-five EBITDA."),
            (
                "Maximum debt / EBITDA",
                d.get("maxLev", 10),
                MULT,
                "Gross leverage at entry and each year-end.",
            ),
            (
                "Minimum interest coverage",
                d.get("minCover", 1),
                MULT,
                "EBITDA divided by annual cash interest.",
            ),
            (
                "Sponsor IRR hurdle",
                d["h"] / 100,
                PCT,
                "Used for the fee-inclusive maximum purchase EV.",
            ),
            (
                "Archived EBITDA",
                d["oldE"],
                USD,
                "Prior economics with other structural assumptions fixed.",
            ),
            (
                "Archived senior rate",
                d["oldR"] / 100,
                RATE,
                "Prior borrowing cost before the rate scenario.",
            ),
        ]
        for i, (label, val, fmt, note) in enumerate(inputs, 5):
            ws.write_string(f"B{i}", label, self.fmt("label"))
            ws.write_number(f"C{i}", val, self.fmt("input", fmt))
            ws.merge_range(f"D{i}:G{i}", note, self.fmt("note"))
            ws.set_row(i - 1, 26)
            low = -0.99 if i == 14 else 0.000001 if i in (5, 6, 16, 20) else 0
            high = (
                1.1
                if i == 9
                else 1
                if fmt in (RATE, PCT)
                else 100
                if fmt == MULT
                else 1e7
            )
            ws.data_validation(
                f"C{i}",
                dict(
                    validate="decimal",
                    criteria="between",
                    minimum=low,
                    maximum=high,
                    ignore_blank=False,
                ),
            )
        self.band(ws, 23, "Closing checks")
        ws.write_string("B24", "Input validity", self.fmt("label"))
        self.formula(
            ws,
            "C24",
            "IF(AND(COUNT(C5:C21)=17,C5>C7,C7>=C8,MIN(C5:C6,C16,C20)>0,"
            'MIN(C7:C13,C15:C21)>=0,C14>=-0.99,MAX(C11:C13,C15)<=1),"OK","CHECK")',
            "General",
            "OK",
            "output",
        )
        self.band(ws, 26, "Assumption source and timing")
        self.band(
            ws,
            27,
            f"Archived {d['date']}    /    Updated {d['asof']}    /    {d['source']}",
            "note",
            72,
        )
        self.band(
            ws,
            28,
            "The senior rate is a snapshot. This workbook never connects to a market feed.",
            "note",
        )

    def waterfall(
        self,
        ws: Worksheet,
        start: int,
        title: str,
        e_ref: str,
        r_ref: str,
        e: float,
        rate: float,
    ) -> None:
        """Each block has its own five-year debt schedule and constraint checks."""
        model = project(self.d, e, rate)
        self.band(ws, start, title)
        labels = [
            "Entry EBITDA",
            "Senior cash rate",
            "Entry leverage",
            "Projection",
            "EBITDA",
            "Cash before interest",
            "Opening senior debt",
            "Senior interest",
            "Subordinated interest",
            "Total cash interest",
            "Cash after interest",
            "Mandatory principal",
            "Additional sweep",
            "Closing senior debt",
            "Closing subordinated debt",
            "Gross debt",
            "Retained cash",
            "Gross leverage",
            "Interest coverage",
            "Debt roll-forward difference",
            "Entry leverage breach",
            "Annual leverage breach",
            "Coverage breach",
            "Cash shortfall",
            "Failed tests",
        ]
        for n, label in enumerate(labels, 1):
            ws.write_string(
                f"B{start + n}", label, self.fmt("section" if n == 4 else "label")
            )

        def ref(n: int) -> str:
            return f"$C${start + n}"

        self.formula(ws, f"C{start + 1}", e_ref, USD, e, "link")
        self.formula(ws, f"C{start + 2}", r_ref, RATE, rate / 100, "link")
        self.formula(
            ws,
            f"C{start + 3}",
            f"IF({ref(1)}>0,Inputs!C7/{ref(1)},0)",
            MULT,
            self.d["debt"] / e if e else 0,
        )
        for year, (col, rec) in enumerate(zip(YEARS, model["schedule"]), 1):
            prev = chr(ord(col) - 1)

            def cell(n: int) -> str:
                return f"{col}{start + n}"

            ws.write_string(cell(4), f"Year {year}", self.fmt("header"))
            prior_ebitda = ref(1) if year == 1 else f"{prev}{start + 5}"
            prior_senior = "Inputs!C7-Inputs!C8" if year == 1 else f"{prev}{start + 14}"
            prior_cash = "0" if year == 1 else f"{prev}{start + 17}"
            checks = [
                int(year == 1 and self.d["debt"] / e > self.d.get("maxLev", 10) + 1e-9),
                int(rec["leverage"] > self.d.get("maxLev", 10) + 1e-9),
                int(
                    rec["coverage"] is not None
                    and rec["coverage"] < self.d.get("minCover", 1) - 1e-9
                ),
                int(rec["cash"] < -1e-9),
            ]
            rows = [
                (f"{prior_ebitda}*(1+Inputs!C14)", rec["ebitda"], USD),
                (
                    f"{cell(5)}*Inputs!C15",
                    rec["ebitda"] * self.d["conversion"] / 100,
                    USD,
                ),
                (prior_senior, rec["opening"], USD),
                (f"{cell(7)}*{ref(2)}", rec["senior_interest"], USD),
                ("Inputs!C8*Inputs!C10", rec["sub_interest"], USD),
                (f"SUM({cell(8)}:{cell(9)})", rec["interest"], USD),
                (f"{cell(6)}-{cell(10)}", rec["flow"], USD),
                (
                    f"MIN({cell(7)},(Inputs!C7-Inputs!C8)*Inputs!C11)",
                    rec["required"],
                    USD,
                ),
                (
                    f"MIN({cell(7)}-{cell(12)},MAX(0,{cell(11)}-{cell(12)})*Inputs!C12)",
                    rec["sweep"],
                    USD,
                ),
                (f"{cell(7)}-{cell(12)}-{cell(13)}", rec["senior"], USD),
                ("Inputs!C8", rec["sub"], USD),
                (f"SUM({cell(14)}:{cell(15)})", rec["debt"], USD),
                (f"{prior_cash}+{cell(11)}-{cell(12)}-{cell(13)}", rec["cash"], USD),
                (f"IF({cell(5)}>0,{cell(16)}/{cell(5)},0)", rec["leverage"], MULT),
                (
                    f'IF({cell(10)}>0,{cell(5)}/{cell(10)},"N/M")',
                    rec["coverage"] if rec["coverage"] is not None else "N/M",
                    MULT,
                ),
                (f"{cell(7)}-{cell(14)}-{cell(12)}-{cell(13)}", 0, USD),
                (f"--({ref(3)}>Inputs!C17+1E-9)" if year == 1 else "0", checks[0], "0"),
                (f"--({cell(18)}>Inputs!C17+1E-9)", checks[1], "0"),
                (f"--AND({cell(10)}>0,{cell(19)}<Inputs!C18-1E-9)", checks[2], "0"),
                (f"--({cell(17)}< -1E-9)", checks[3], "0"),
                (f"SUM({cell(21)}:{cell(24)})", sum(checks), "0"),
            ]
            for n, (expr, cached, fmt) in enumerate(rows, 5):
                style = (
                    "output"
                    if n in (10, 11, 16, 17, 25)
                    else "link"
                    if expr.startswith("Inputs!")
                    else "value"
                )
                self.formula(ws, cell(n), expr, fmt, cached, style)
        ws.conditional_format(
            f"C{start + 25}:G{start + 25}",
            dict(type="cell", criteria=">", value=0, format=self.fmt("bad")),
        )

    def outputs(self) -> None:
        ws, d, m = self.summary, self.d, self.score["m"]
        self.band(
            ws,
            3,
            f"{d['name']}    /    {d['buyer']}    /    {d['sector']}    /    {d['asof']}",
            "note",
            36,
        )
        self.band(
            ws,
            4,
            "Prototype   •   USD millions   •   Five annual periods   •   Change blue cells on Inputs.",
            "note",
        )
        self.band(ws, 6, "Closing sources and uses")
        self.band(ws, 16, "Exit bridge and sponsor economics")
        self.band(ws, 27, "Model controls")
        inputs = [
            (
                7,
                "Purchase EV",
                "Inputs!C5",
                d["ev"],
                USD,
                "Assumes a cash-free, debt-free acquisition.",
            ),
            (
                8,
                "Transaction fees",
                "C7*Inputs!C13",
                m["fees"],
                USD,
                "Paid at closing, distinct from the advisory fee estimate.",
            ),
            (9, "Total uses", "SUM(C7:C8)", d["ev"] + m["fees"], USD, ""),
            (
                11,
                "Senior debt",
                "Inputs!C7-Inputs!C8",
                d["debt"] - d.get("sub", 0),
                USD,
                "Amortising with a sweep on excess annual cash.",
            ),
            (
                12,
                "Subordinated debt",
                "Inputs!C8",
                d.get("sub", 0),
                USD,
                "Principal remains outstanding through exit.",
            ),
            (
                13,
                "Sponsor equity",
                "C9-Inputs!C7",
                m["entry_equity"],
                USD,
                "Equity funds all uses beyond the two debt tranches.",
            ),
            (14, "Total sources", "SUM(C11:C13)", d["ev"] + m["fees"], USD, ""),
            (
                17,
                "Entry EV / EBITDA",
                'IF(Inputs!C6>0,C7/Inputs!C6,"Check")',
                m["entry_multiple"],
                MULT,
                "",
            ),
            (18, "Exit EV / EBITDA", "Inputs!C16", d["x"], MULT, ""),
            (
                19,
                "Exit EV",
                "Debt!G9*C18",
                m["exit_ev"],
                USD,
                "Year-five EBITDA multiplied by the exit multiple.",
            ),
            (20, "Less gross debt", "Debt!G20", m["schedule"][-1]["debt"], USD, ""),
            (
                21,
                "Add retained cash",
                "Debt!G21",
                m["schedule"][-1]["cash"],
                USD,
                "A negative balance indicates an unfunded shortfall.",
            ),
            (
                22,
                "Exit equity",
                "MAX(0,C19-C20+C21)",
                m["exit_equity"],
                USD,
                "No interim distributions or incremental debt draws.",
            ),
            (
                23,
                "Sponsor MOIC",
                'IF(C28="OK",C22/C13,"Check")',
                m["multiple"],
                MULT,
                "",
            ),
            (
                24,
                "Five-year equity IRR",
                'IF(C28="OK",C23^(1/5)-1,"Check")',
                m["irr"] / 100,
                PCT,
                "Illustrative IRR. Review failed tests before using.",
            ),
            (
                25,
                "Maximum EV at hurdle",
                'IF(C28="OK",(Inputs!C7+C22/(1+Inputs!C19)^5)/(1+Inputs!C13),"Check")',
                self.score["ceiling"],
                USD,
                "Fixed borrowing. Credit failures can rule out the bid.",
            ),
            (
                28,
                "Calculation integrity",
                'IF(AND(Inputs!C24="OK",ABS(C14-C9)<1E-7,MAX(Debt!C24:G24)<1E-7,MIN(Debt!C24:G24)>-1E-7),"OK","Check")',
                "OK",
                "General",
                "Checks inputs, sources less uses and the senior roll-forward.",
            ),
            (
                29,
                "Failed credit and cash tests",
                "SUM(Debt!C29:G29)",
                len(m["issues"]),
                "0",
                "See Debt for annual tests. No revolver is assumed.",
            ),
            (
                30,
                "Decision readiness",
                'IF(OR(C28<>"OK",C29>0),"Blocked","Screen only")',
                "Blocked" if m["issues"] else "Screen only",
                "General",
                "Fictional prototype. Validate cash conversion and loan terms.",
            ),
            (
                31,
                "Archived IRR",
                'IF(C28="OK",(MAX(0,Cases!G9*C18-Cases!G20+Cases!G21)/C13)^(1/5)-1,"Check")',
                self.score["old"] / 100,
                PCT,
                "Uses archived EBITDA and senior rate with current deal terms.",
            ),
            (
                32,
                "IRR hurdle",
                "Inputs!C19",
                d["h"] / 100,
                PCT,
                "The return threshold remains separate from credit checks.",
            ),
        ]
        for row, label, expr, val, fmt, note in inputs:
            ws.write_string(f"B{row}", label, self.fmt("label"))
            style = (
                "output"
                if row in (9, 14, 22, 23, 24, 28, 30)
                else "link"
                if "!" in expr
                else "value"
            )
            self.formula(ws, f"C{row}", expr, fmt, val, style)
            if note:
                ws.merge_range(f"D{row}:G{row}", note, self.fmt("note"))
                ws.set_row(row - 1, 25)
        ws.conditional_format(
            "C30",
            dict(
                type="text",
                criteria="containing",
                value="Blocked",
                format=self.fmt("bad"),
            ),
        )

    def sensitivities(self) -> None:
        ws, d = self.grid, self.d
        data = sensitivity(d, self.score["rate"])
        self.band(
            ws,
            3,
            "Center cells show the current case. Green clears the IRR hurdle. A dash indicates infeasible terms.",
            "note",
            30,
        )
        self.band(ws, 5, "Entry EV / EBITDA down   ×   Exit EV / EBITDA across")
        self.band(ws, 13, "Senior rate down   ×   Entry EBITDA across, USD millions")
        self.band(ws, 21, "Reading the tables")
        self.band(
            ws,
            22,
            "The first table reprices entry EV at fixed EBITDA and debt. Transaction fees scale with the bid.",
            "note",
            30,
        )
        self.band(
            ws,
            23,
            "The second table changes entry EBITDA at fixed purchase EV. Each cell has its own five-year schedule on Cases.",
            "note",
            30,
        )
        self.band(
            ws,
            24,
            "A case is excluded for a credit breach, funding shortfall, invalid input, nonpositive exit multiple or EV at or below debt.",
            "note",
            32,
        )
        ws.write_string("B26", "IRR hurdle", self.fmt("label"))
        self.formula(ws, "C26", "Inputs!C19", PCT, d["h"] / 100, "link")
        for mult, top, key in [(True, 6, "multiples"), (False, 14, "funding")]:
            table = data[key]
            ws.write_string(
                f"B{top}",
                "Entry / Exit" if mult else "Rate / EBITDA",
                self.fmt("section"),
            )
            for i, col in enumerate(YEARS):
                offset = i - 2
                row = top + 1 + i
                self.formula(
                    ws,
                    f"{col}{top}",
                    f"Inputs!C16+({offset}/2)"
                    if mult
                    else f"Inputs!C6*(1+{offset}/10)",
                    MULT if mult else USD,
                    table["cols"][i],
                    "header",
                )
                self.formula(
                    ws,
                    f"B{row}",
                    f"IF(Inputs!C6>0,Inputs!C5/Inputs!C6+({offset}/2),0)"
                    if mult
                    else f"MAX(0,Inputs!C9+({offset}/100))",
                    MULT if mult else RATE,
                    table["rows"][i] if mult else table["rows"][i] / 100,
                    "header",
                )
            for i, row in enumerate(range(top + 1, top + 6)):
                for j, col in enumerate(YEARS):
                    if mult:
                        ev = f"$B{row}*Inputs!C6"
                        equity = f"MAX(0,Debt!G9*{col}$6-Debt!G20+Debt!G21)"
                        denom = f"({ev}*(1+Inputs!C13)-Inputs!C7)"
                        block = f"OR({ev}<=Inputs!C7,{col}$6<=0,Summary!C29>0)"
                    else:
                        start = 4 + 28 * (1 + i * 5 + j)
                        self.waterfall(
                            self.cases,
                            start,
                            f"Funding sensitivity   /   {col}{row}",
                            f"Sensitivities!{col}14",
                            f"Sensitivities!B{row}",
                            table["cols"][j],
                            table["rows"][i],
                        )
                        equity = f"MAX(0,Cases!G{start + 5}*Inputs!C16-Cases!G{start + 16}+Cases!G{start + 17})"
                        denom = "Summary!C13"
                        block = f"SUM(Cases!C{start + 25}:G{start + 25})>0"
                    expr = f'IF(OR(Summary!C28<>"OK",{block}),"–",({equity}/{denom})^(1/5)-1)'
                    v = table["values"][i][j]
                    self.formula(
                        ws,
                        f"{col}{row}",
                        expr,
                        PCT,
                        v / 100 if v is not None else "–",
                        "center" if i == j == 2 else "value",
                    )
            for op, style in [(">=", "good"), ("<", "bad")]:
                ws.conditional_format(
                    f"C{top + 1}:G{top + 5}",
                    dict(
                        type="formula",
                        criteria=f"=AND(ISNUMBER(C{top + 1}),C{top + 1}{op}$C$26-1E-11)",
                        format=self.fmt(style),
                    ),
                )

    def build(self) -> None:
        self.drivers()
        self.outputs()
        self.band(
            self.debt,
            3,
            "Annual interest uses opening balances. N/M means no cash interest. Negative cash signals a funding gap.",
            "note",
            30,
        )
        self.waterfall(
            self.debt,
            4,
            "Current case",
            "Inputs!C6",
            "Inputs!C9",
            self.d["e"],
            self.score["rate"],
        )
        self.band(
            self.cases,
            3,
            "Annual case schedules supporting archived IRR and the funding sensitivity.",
            "note",
        )
        self.waterfall(
            self.cases,
            4,
            "Archived case",
            "Inputs!C20",
            "Inputs!C21",
            self.d["oldE"],
            self.d["oldR"],
        )
        self.sensitivities()
        self.cases.set_h_pagebreaks([31 + 28 * i for i in range(25)])
        self.cases.repeat_rows(0, 2)


def export_model(d: D, score: D) -> bytes:
    """Produce an XLSX without sending deal data to any external service."""
    out = BytesIO()
    options = {
        "in_memory": True,
        "strings_to_formulas": False,
        "strings_to_urls": False,
    }
    with Workbook(out, options) as workbook:
        Model(workbook, d, score).build()
    return out.getvalue()
