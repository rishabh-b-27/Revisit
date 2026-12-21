"""Make an offline showcase solely from a fixed fictional record and two public assets."""

import json, shutil, sys
from pathlib import Path
from vault.finance import clean, screen, sensitivity
from vault.excel import export_model

ROOT = Path(__file__).resolve().parent


def build(target: Path) -> None:
    source = ROOT / "showcase"
    target.mkdir(parents=True, exist_ok=True)
    deal = clean(json.loads((source / "deal.json").read_text()))
    reading = json.loads((source / "reading.json").read_text())
    cases = []
    for i, shift in enumerate([800, 400, 0]):
        score = screen(deal, shift, benchmark=4.17)
        assert score["status"] == ["Parked", "Monitor", "Revisit"][i]
        cases.append({**deal, **score, "tables": sensitivity(deal, score["rate"])})
        (target / f"Meridian-{i}.xlsx").write_bytes(export_model(deal, score))
    (target / "cases.js").write_text(
        "const cases="
        + json.dumps(cases)
        + ";\nconst reading="
        + json.dumps(reading)
        + ";\n"
    )
    for f in ("index.html", "demo.js", "demo.css"):
        shutil.copyfile(source / f, target / f)
    for f in ("model.js", "style.css"):
        shutil.copyfile(ROOT / f, target / f)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "demo")
