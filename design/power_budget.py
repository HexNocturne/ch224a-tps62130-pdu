"""Estimate the input contract needed by the two regulated rails and the raw rail."""

import argparse
import json
import math


def budget(volts, contract, eta5, eta33, load5, load33, raw):
    if not all(
        math.isfinite(x) for x in (volts, contract, eta5, eta33, load5, load33, raw)
    ):
        raise ValueError("inputs must be finite")
    if volts not in (9, 12, 15) or min(contract, eta5, eta33) <= 0:
        raise ValueError("use a supported voltage, positive contract and efficiency")
    if max(eta5, eta33) > 1 or min(load5, load33, raw) < 0 or max(load5, load33) > 3:
        raise ValueError("efficiency must be <=1 and rail currents within ratings")
    converter = (5 * load5 / eta5 + 3.3 * load33 / eta33) / volts
    available = contract - converter
    return dict(
        pd_V=volts,
        contract_A=contract,
        required_A=round(converter + raw, 4),
        rawRailAllowance_A=round(max(0, available), 4),
        margin_A=round(available - raw, 4),
        withinContract=available >= raw,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name, default in (
        ("contract", 3),
        ("eta5", 0.9),
        ("eta33", 0.9),
        ("load5", 3),
        ("load33", 3),
        ("raw", 0),
    ):
        p.add_argument("--" + name, type=float, default=default)
    args = vars(p.parse_args())
    print(json.dumps([budget(v, **args) for v in (9, 12, 15)], indent=2))
