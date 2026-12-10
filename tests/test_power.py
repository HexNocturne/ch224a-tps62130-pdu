"""Inject electrical faults into a fresh CLI netlist; original files are read-only."""
import copy
import json
from pathlib import Path
import sys

from check_power import verify


def regress(source):
    verify(source)
    outcomes = []
    faults = [
        ("open permanent ladder", "R3", "2", "OPEN"),
        ("request 20 V by resistor", "R3", "Value", "96k 0.1%"),
        ("external SCL bypass", "J2", "2", "PD_SCL"),
        ("underspecified PVIN capacitor", "C22", "Value", "10u 16V X7R"),
        ("low-frequency mode", "U2", "7", "VOUT5"),
        ("reversed PG sequencing", "U3", "13", "VBUS"),
        ("5 V output programmed high", "R11", "Value", "205k 0.1%"),
        ("raw rail bypasses protection", "J3", "1", "VBUS"),
    ]
    for name, ref, field, value in faults:
        data = copy.deepcopy(source)
        c = next(c for c in data["components"].values() if c["props"]["Designator"] == ref)
        if field == "Value":
            c["props"][field] = value
        else:
            next(pin for pin in c["pinInfoMap"].values() if str(pin["number"]) == field)["net"] = value
        try:
            verify(data)
        except ValueError as e:
            outcomes.append({"fault": name, "detected": str(e)})
        else:
            raise AssertionError(name)
    return outcomes


if __name__ == "__main__":
    print(json.dumps(regress(json.loads(Path(sys.argv[1]).read_text())), indent=2))
