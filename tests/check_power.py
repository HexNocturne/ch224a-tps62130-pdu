"""Check Rev A electrical invariants on an exported JLCEDA netlist."""

import argparse
import itertools
import json
from pathlib import Path
import re


def verify(data):
    parts = {p["props"]["Designator"]: p for p in data["components"].values()}
    nets = {
        r: {str(p["number"]): p["net"] for p in c["pinInfoMap"].values()}
        for r, c in parts.items()
    }

    def pin(ref, n):
        return nets[ref][str(n)]

    def pair(ref):
        return {pin(ref, 1), pin(ref, 2)}

    def val(ref):
        return parts[ref]["props"]["Value"]

    def ohm(ref):
        m = re.fullmatch(r"([\d.]+)k(?:\s+.*)?", val(ref))
        if not m:
            raise ValueError(f"{ref}: expected resistance in kilohms")
        return float(m[1]) * 1000

    def require(condition, label):
        if not condition:
            raise ValueError(label)

    # Grayhill drawing: 2 selects 1/4 and 5 selects 3/6. Each common is ground.
    require(pin("SW1", 2) == pin("SW1", 5) == "GND", "switch commons")
    require(not pin("SW1", 4) and not pin("SW1", 6), "unused throws must be open")
    taps = [pin("U1", 9), pin("SW1", 1), pin("SW1", 3), "GND"]
    require(len(set(taps)) == 4 and all(taps), "distinct CFG1 ladder nodes")
    for i, ref in enumerate(("R1", "R2", "R3")):
        require(pair(ref) == set(taps[i : i + 2]), ref + " series ladder connectivity")

    def effective(a, b):
        r = ohm("R1")
        if a in ("up", "both"):
            return r
        r += ohm("R2")
        if b in ("up", "both"):
            return r
        return r + ohm("R3")

    contacts = ("up", "down", "open", "both")
    transitions = [effective(a, b) for a, b in itertools.product(contacts, repeat=2)]
    require(set(transitions) == {6800, 24000, 56000}, "invalid transition resistance")
    states = []
    nominal = {9: 6800, 12: 24000, 15: 56000}
    for (a, b), expected in zip(itertools.product((0, 1), repeat=2), (9, 9, 12, 15)):
        r = effective(("up", "down")[a], ("up", "down")[b])
        require(abs(r / nominal[expected] - 1) <= 0.01, "incorrect DIP resistance")
        states.append(dict(positions=[a, b], ohms=round(r, 2), volts=expected))
    for ref, nums in {"U1": (1, 8), "U6": (3,), "U4": (5,)}.items():
        require(all(pin(ref, n) == "VBUS" for n in nums), ref + " input")
    require(
        pin("U1", 10) == pin("R4", 1)
        and pin("R4", 2) == pin("Q1", 1)
        and pin("Q1", 2) == "VBUS"
        and pin("Q1", 3) == pin("R30", 1)
        and pin("R30", 2) == pin("U4", 1),
        "active-low PD enable chain",
    )
    require(
        pin("U4", 6) == pin("J3", 1) == "VPD"
        and pin("U4", 3) == pin("U2", 13)
        and pin("U2", 4) == pin("U3", 13),
        "power good sequencing",
    )
    for num, ext, prv, gpio, wire in [(2, 5, 3, 2, "SCL"), (3, 4, 2, 3, "SDA")]:
        require(pin("J2", num) == pin("U5", ext) == wire + "_EXT", "external " + wire)
        transistor = "Q3" if wire == "SCL" else "Q2"
        require(
            pin("U1", gpio) == pin(transistor, 3) == "PD_" + wire
            and pin(transistor, 2) == pin("U5", prv) == "MCU_" + wire,
            "private " + wire,
        )
        contacts = {ref for ref, pins in nets.items() if wire + "_EXT" in pins.values()}
        require(
            contacts == {"J2", "U5", "R43" if wire == "SCL" else "R42"}, "header bypass"
        )
    ratings = {}
    for ref in parts:
        if ref.startswith("C") and {"VBUS", "VPD"}.intersection(nets[ref].values()):
            m = re.search(r"\b(\d+(?:\.\d+)?)\s*V\b", val(ref))
            require(
                m and float(m[1]) >= 25, f"{ref}: input capacitor below 25 V or unknown"
            )
            ratings[ref] = float(m[1])
    outputs = []
    for idx, target in [(1, 5.0), (2, 3.3)]:
        u = "U" + str(idx + 1)
        require("TPS62130A" in val(u), u + " model")
        require(
            all(pin(u, n) == "GND" for n in (6, 7, 8, 15, 16, 17))
            and all(pin(u, n) == "VPD" for n in (10, 11, 12)),
            u + " grounds, FSW and input",
        )
        top, low = f"R{idx}1", f"R{idx}2"
        rail = pin("J3", idx + 2)
        require(
            pair(top) == {rail, pin(u, 5)}
            and pair(low) == {pin(u, 5), "GND"}
            and pin(u, 14) == rail,
            u + " Kelvin feedback",
        )
        v = 0.8 * (1 + ohm(top) / ohm(low))
        require(abs(v - target) < 0.01, u + " output voltage")
        outputs.append(round(v, 4))
    return dict(
        dipStates=states,
        maximumBreakResistanceOhms=max(transitions),
        outputsVolts=outputs,
        checkedCapacitorsVolts=ratings,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist", type=Path)
    print(json.dumps(verify(json.loads(p.parse_args().netlist.read_text())), indent=2))
