"""Cold-open a temporary copy in LCEDA Pro; preserve ERC, DRC and both netlists."""

import argparse
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace

from check_power import verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cli", required=True)
    p.add_argument("--skill", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--probe-thermal-rules", action="store_true")
    p.add_argument(
        "--project",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "hardware/PDU.eprj3",
    )
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    scripts = args.skill.resolve() / "scripts"
    cli = runpy.run_path(str(args.skill.resolve() / "regressions/layout/run.py"))["cli"]
    invoke = runpy.run_path(str(scripts / "repair-pcb.py"))["invoke"]
    compare = runpy.run_path(str(scripts / "export-production.py"))["compare"]
    procurement_erc = runpy.run_path(str(scripts / "simulation_native.py"))[
        "procurement_erc"
    ]

    def save(name, value):
        (args.out / (name + ".json")).write_text(
            json.dumps(value, indent=2, ensure_ascii=False) + "\n"
        )

    with tempfile.TemporaryDirectory() as d:
        proj = Path(d) / "hardware" / args.project.name
        shutil.copytree(args.project.parent, proj.parent)
        sid = cli(args.cli, "open", "--headless", "--path", str(proj))["sessionId"]
        opts = SimpleNamespace(cli=args.cli, session=sid)
        try:
            for _ in range(100):
                boards = invoke(opts, "return await eda.dmt_Pcb.getAllPcbsInfo() || []")
                if boards:
                    break
                time.sleep(0.3)
            assert len(boards) == 1
            pages = invoke(
                opts, "return await eda.dmt_Schematic.getAllSchematicPagesInfo()"
            )
            assert len(pages) == 1

            def open_doc(uuid):
                if not invoke(
                    opts,
                    """const tab=await eda.dmt_EditorControl.openDocument(__CLI__.args.uuid);
                return await eda.dmt_EditorControl.waitForDocumentReady(tab,30000) &&
                (await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid===__CLI__.args.uuid;""",
                    {"uuid": uuid},
                ):
                    raise RuntimeError("document not ready")

            open_doc(pages[0]["uuid"])
            erc = invoke(opts, "return await eda.sch_Drc.check(true,false,true)")
            save("erc", erc)
            schematic = invoke(
                opts, 'return JSON.parse(await eda.sch_Netlist.getNetlist("JLCEDA"))'
            )
            save("schematic-netlist", schematic)
            open_doc(boards[0]["uuid"])
            regions = invoke(
                opts,
                """const drc = eda.pcb_Drc;
                const cfg = (await drc.getCurrentRuleConfiguration()).config;
                return {
                  bindings: await drc.getRegionRules(),
                  via: cfg.Physics['Via Size'].epVia,
                  defaultVia: cfg.Physics['Via Size'].viaSize,
                  holes: cfg.Spacing['Other Spacing'].epHole,
                  defaultSpacing: cfg.Spacing['Other Spacing'].otherClearance
                };""",
            )
            save("thermal-regions", regions)
            expected_regions = {f"THERM_EP_U{i}" for i in (1, 2, 3)}
            if {r["constraintName"] for r in regions["bindings"]} != expected_regions:
                raise RuntimeError("expected three dedicated EP regions")
            for binding in regions["bindings"]:
                if (
                    binding["Via Size"] != "epVia"
                    or binding["Other Spacing"] != "epHole"
                ):
                    raise RuntimeError(
                        f"unbound EP region: {binding['constraintName']}"
                    )
            if (
                regions["via"]["isSetDefault"]
                or regions["holes"]["isSetDefault"]
                or not regions["defaultVia"]["isSetDefault"]
                or not regions["defaultSpacing"]["isSetDefault"]
                or abs(regions["defaultVia"]["form"]["viaInnerdiameterMin"] - 0.30)
                > 0.0001
                or abs(regions["defaultVia"]["form"]["viaOuterdiameterMin"] - 0.50)
                > 0.0001
                or abs(regions["defaultSpacing"]["form"]["hole2Hole"] - 0.30) > 0.0001
                or abs(regions["via"]["form"]["viaInnerdiameterMin"] - 0.20) > 0.0001
                or abs(regions["via"]["form"]["viaOuterdiameterMin"] - 0.36) > 0.0001
                or abs(regions["holes"]["form"]["hole2Hole"] - 0.20) > 0.0001
            ):
                raise RuntimeError("unexpected EP-specific drill rules")
            drc = invoke(opts, "return await eda.pcb_Drc.checkDetailed()")
            save("drc", drc)
            pcb = invoke(
                opts, 'return JSON.parse(await eda.pcb_Net.getNetlist("JLCEDA"))'
            )
            save("pcb-netlist", pcb)
            pins = compare(schematic, pcb)
            save("pin-compare", pins)
            save("power", verify(schematic))
            if args.probe_thermal_rules:
                # This test edits only the disposable copy. An identical pair
                # outside the EP regions must still hit the template rules.
                probe = invoke(
                    opts,
                    """const m=1/.0254;
                    const probes=[];
                    for(const x of [65,65.4]){
                      const v=await eda.pcb_PrimitiveVia.create('GND',x*m,3*m,.20*m,.36*m);
                      if(!v?.primitiveId) throw Error('could not place control via');
                      probes.push(v.primitiveId);
                    }
                    const report=await eda.pcb_Drc.checkDetailed();
                    return {probes, violations: report.violations.filter(
                      r=>probes.includes(r.obj1)||probes.includes(r.obj2)
                    )};""",
                )
                save("outside-region-control", probe)
                codes = {v["errorType"] for v in probe["violations"]}
                if not {"Via Size", "Other Spacing"} <= codes:
                    raise RuntimeError(
                        "undersized control vias passed outside the EP regions"
                    )
        finally:
            cli(args.cli, "session", "close", "--session", sid)
    if not isinstance(erc, list) or not isinstance(drc.get("totalCount"), int):
        return 2
    sourcing_erc, other_erc = procurement_erc(erc, schematic)
    save("procurement-erc", sourcing_erc)
    print(
        "ERC",
        len(other_erc),
        "procurement warnings",
        len(sourcing_erc),
        "DRC",
        drc["totalCount"],
        "pins",
        pins["status"],
    )
    return int(
        bool(other_erc)
        or drc["totalCount"] != 0
        or drc.get("state") != "passed"
        or pins["status"] != "passed"
    )


if __name__ == "__main__":
    sys.exit(main())
