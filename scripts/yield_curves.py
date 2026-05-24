import csv
import os
from datetime import datetime

import linerapy


INSTRUMENT_COLS = {
    "Generator": ("generator", str),
    "Term":      ("tenor",     str),
    "Quote":     ("quote",     float),
    "In Use":    ("in use",    lambda v: v.strip().upper() == "TRUE"),
}


def load_yield_curves(path: str) -> dict:
    curves = {}

    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            value_date = datetime.strptime(row["Value Date"].strip(), "%d-%b-%y").date()
            curve_id   = row["ID"].strip()

            date_group = curves.setdefault(value_date, {})

            if curve_id not in date_group:
                date_group[curve_id] = {
                    "currency":    row["Currency"].strip(),
                    "instruments": {key: [] for key, _ in INSTRUMENT_COLS.values()},
                }

            inst = date_group[curve_id]["instruments"]
            for csv_col, (key, cast) in INSTRUMENT_COLS.items():
                inst[key].append(cast(row[csv_col].strip()))

    return curves


def coerce(value: str):
    v = value.strip()
    if v == "":          return None          # flag as absent
    if v.upper() == "TRUE":  return True
    if v.upper() == "FALSE": return False
    try:    return int(v)
    except ValueError: pass
    try:    return float(v)
    except ValueError: pass
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%d-%b-%y"):
        try:    return datetime.strptime(v, fmt).date()
        except ValueError: pass
    return v


def parse_row(row: dict) -> dict:
    result = {}
    for col, raw in row.items():
        value = coerce(raw)
        if value is None:        # skip absent fields entirely
            continue
        if "." in col:
            group, key = col.split(".", 1)
            result.setdefault(group, {})[key] = value
        else:
            result[col] = value
    return result


def load_swaps(path: str) -> dict:
    with open(path, newline="") as f:
        return {
            row["id"].strip(): parse_row(row)
            for row in csv.DictReader(f)
        }


if __name__ == '__main__':
    data_path = os.path.join(os.getcwd(), '..', 'data')
    yc_dict = load_yield_curves(os.path.join(data_path, 'yield_curves.csv'))

    yield_curves = {}
    for value_date in yc_dict.keys():
        yield_curve_data = yc_dict[value_date]

        for yield_curve_id in yield_curve_data.keys():
            yield_curve_dict = yield_curve_data[yield_curve_id]
            yield_curve_dict['id'] = yield_curve_id
            yield_curve_dict['value date'] = value_date

            yc = linerapy.YieldCurve(yield_curve_dict)

            yield_curves[yield_curve_id] = yc


    swaps = load_swaps(os.path.join(data_path, "swaps.csv"))

    print("Yield Curves: {}".format(len(yield_curves)))
    print("Swaps: {}".format(len(swaps)))

    curve_assignment = {
        "USD": "USD SOFR",
        "SGD": "SGD SORA",
        "GBP": "GBP SONIA",
        "CHF": "CHF SARON",
        "JPY": "JPY TONA"
    }

    for swap_id in swaps.keys():
        swap = swaps[swap_id]
        if swap['leg1']['currency'] != swap['leg1']['currency']:
            print("Cross currency swap is not supported.")
            continue

        yc = yield_curves[curve_assignment[swap['leg1']['currency']]]

        irs = linerapy.IRS(swap)
        result = irs.price(yc)
        print(result)
