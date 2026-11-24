#!/usr/bin/env python3
"""Past een in EasyEDA bewerkte export aan (V2 en later, na epro_esp32.py).

  - AQMH PWM/IN1/IN2 naar PCA-kanaal 7/6/5 (S8/S7/S6);
  - R2/R3 (pull-ups op SDA_3V3/SCL_3V3) eruit, als ze er nog zijn;
  - level shifter in lijn met de PCA: LV3/HV3 = SCL, LV4/HV4 = SDA;
  - J2 (ESP-kabel) volgt daarop: J2.4 = SCL, J2.5 = SDA;
  - J1 (relais) omgedraaid: J1.1 = RELAY_PWM, J1.3 = +5V;
  - AQMH (U3) eruit, J3 ervoor in de plaats: 1×4-header in de volgorde van de
    AQMH-stekker, met losse draadjes naar de module (geen oranje stekker).
Onderdelen worden op designator en pinnaam gezocht, niet op id. Nog een keer
draaien op het resultaat verandert niets.

    tools/epro_edit.py <in.epro> <uit.epro>
"""
import argparse, json, re, zipfile

from epro_esp32 import header_footprint, header_symbol, uid

SHEET = "SHEET/557045becfa965f7/1.esch"
HDR3_FOOTPRINT = "3786f7221a08c1e6"  # HDR-TH_3P-P2.54-V (J9), basis voor de 4P
AQMH_TITLE = "AQMH-KABEL-1x4"
# J3: pinnen van boven naar beneden, zoals op de AQMH (5V0 van de module blijft los)
AQMH_PINS = [
    ("PWM", "AQMH_PWM"),
    ("IN1", "AQMH_IN1"),
    ("IN2", "AQMH_IN2"),
    ("COM", "GND"),
]
AQMH_XY = (545, 575)  # pinnen op x+20, waar de AQMH-netlabels al stonden

# (designator, pinnaam) → net
NETS = {
    ("P1", "PWM_S6"): "AQMH_IN2",
    ("P1", "PWM_S7"): "AQMH_IN1",
    ("P1", "PWM_S8"): "AQMH_PWM",
    ("U5", "LV3"): "SCL_3V3",
    ("U5", "HV3"): "SCL_5V",
    ("U5", "LV4"): "SDA_3V3",
    ("U5", "HV4"): "SDA_5V",
    ("J2", "4"): "SCL_3V3",
    ("J2", "5"): "SDA_3V3",
    ("J1", "1"): "RELAY_PWM",
    ("J1", "3"): "+5V",
}
# Pinnamen op het J2-symbool, per pinnummer
J2_NAMES = {"4": "SCL GPIO41 J4.1", "5": "SDA GPIO42 J4.2"}
DROP = {"R2", "R3"}

NOTE = {
    "R2/R3": None,
    "  J2.4": "  J2.4 SCL_3V3  GPIO41  EE04 J4.1",
    "  J2.5": "  J2.5 SDA_3V3  GPIO42  EE04 J4.2",
    "J1: relais": "J1: relais, 1 RELAY_PWM, 2 GND, 3 +5V",
    "PCA9685 @0x40":"PCA9685 @0x40: S1 SPEED_PWM, S6 AQMH_IN2, S7 AQMH_IN1, S8 AQMH_PWM, S16 RELAY_PWM",
}


def rec(*a):
    return json.dumps(list(a), separators=(",", ":"), ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    a = ap.parse_args()

    zin = zipfile.ZipFile(a.src)
    files = {i.filename: zin.read(i) for i in zin.infolist()}
    proj = json.loads(files["project.json"])

    rows = [json.loads(l) for l in files[SHEET].decode().splitlines()]
    attrs = {}
    for r in rows:
        if r[0] == "ATTR":
            attrs.setdefault(r[2], {})[r[3]] = r[4]
    ends = {}
    for r in rows:
        if r[0] == "WIRE":
            for x1, y1, x2, y2 in r[2]:
                ends.setdefault((x1, y1), set()).add(r[1])
                ends.setdefault((x2, y2), set()).add(r[1])

    def symbol(comp):
        return f"SYMBOL/{attrs[comp[1]]['Symbol']}.esym"

    def pins(comp):
        """Pin-eind op het blad, op pinnaam én op pinnummer."""
        sym = [json.loads(l) for l in files[symbol(comp)].decode().splitlines()]
        out = {}
        for key in ("NAME", "NUMBER"):
            names = {q[2]: q[4] for q in sym if q[0] == "ATTR" and q[3] == key}
            out.update({names[q[1]]: (comp[3] + q[4], comp[4] + q[5]) for q in sym if q[0] == "PIN"})
        return out

    comps = {attrs[r[1]].get("Designator"): r for r in rows if r[0] == "COMPONENT"}

    sym = [json.loads(l) for l in files[symbol(comps["J2"])].decode().splitlines()]
    number = {q[2]: q[4] for q in sym if q[0] == "ATTR" and q[3] == "NUMBER"}
    for q in sym:
        if q[0] == "ATTR" and q[3] == "NAME" and number.get(q[2]) in J2_NAMES:
            q[4] = J2_NAMES[number[q[2]]]
    files[symbol(comps["J2"])] = ("\n".join(rec(*q) for q in sym) + "\n").encode()

    rename, drop = {}, set()
    for (des, pin), net in NETS.items():
        (w,) = ends[pins(comps[des])[pin]]
        rename[w] = net
    for des in DROP & comps.keys():
        drop.add(comps[des][1])
        for pt in pins(comps[des]).values():
            drop |= ends.get(pt, set())

    # AQMH → J3: zelfde component-id (en Unique ID, dus dezelfde plek op de PCB),
    # ander symbool en footprint; de netlabels aan de AQMH-pinnen gaan mee naar J3
    aqmh, replace, extra = comps.get("U3"), {}, []
    if aqmh and attrs[aqmh[1]].get("Name") == "AQMH3615NS":
        wires = set().union(*(ends.get(pt, set()) for pt in pins(aqmh).values()))
        wire = next(r for r in rows if r[0] == "WIRE" and r[1] in wires)
        text = next(r for r in rows if r[0] == "TEXT")
        drop |= wires
        s, f, d = uid(), uid(), uid()
        files[f"SYMBOL/{s}.esym"] = header_symbol(AQMH_TITLE, AQMH_PINS).encode()
        files[f"FOOTPRINT/{f}.efoo"] = header_footprint(
            files[f"FOOTPRINT/{HDR3_FOOTPRINT}.efoo"].decode(), f, "HDR-TH_4P-P2.54-V", len(AQMH_PINS)).encode()
        proj["footprints"][f] = {"uuid": f, "title": "HDR-TH_4P-P2.54-V", "display_title": "HDR-TH_4P-P2.54-V",
                                 "docType": 4, "type": 4, "description": "", "desc": "", "source": "", "version": ""}
        proj["symbols"][s] = {"uuid": s, "title": AQMH_TITLE, "display_title": AQMH_TITLE, "docType": 2, "type": 2,
                              "description": "", "desc": "", "source": "", "version": ""}
        proj["devices"][d] = {"uuid": d, "title": AQMH_TITLE, "description": "",
                              "attributes": {"Symbol": s, "Footprint": f, "Name": AQMH_TITLE,
                                             "Designator": "J?", "Value": "", "Description": ""},
                              "images": None, "tag": {}, "source": "", "version": "",
                              "symbol_type": 2, "footprint_type": 4}
        replace = {"Device": d, "Symbol": s, "Footprint": f, "Name": AQMH_TITLE, "Designator": "J3"}

        n = max(int(m[1]) for r in rows if isinstance(r[1], str) for m in [re.fullmatch(r"[ew](\d+)", r[1])] if m)
        x, y = AQMH_XY
        top = (len(AQMH_PINS) - 1) * 5
        for i, (_, net) in enumerate(AQMH_PINS):
            py = y + top - i * 10
            n += 2
            extra += [rec("WIRE", f"w{n}", [[x + 20, py, x + 40, py]], wire[3], 0),
                      rec("ATTR", f"e{n+1}", f"w{n}", "NET", net, 0, 1, x + 30, py, 0, "st1", 0)]
        extra.append(rec("TEXT", f"e{n+2}", text[2], text[3] - 98, 0,
                         "J3: AQMH, 1 AQMH_PWM, 2 AQMH_IN1, 3 AQMH_IN2, 4 GND (COM)", text[6]))

    out = []
    for r in rows:
        if r[0] in ("COMPONENT", "WIRE") and r[1] in drop or r[0] == "ATTR" and r[2] in drop:
            continue
        if r[0] == "COMPONENT" and aqmh and r[1] == aqmh[1] and replace:
            r[3], r[4] = AQMH_XY
        if r[0] == "ATTR" and aqmh and r[2] == aqmh[1] and r[3] in replace:
            r[4] = replace[r[3]]
        if r[0] == "ATTR" and r[2] in rename and r[3] == "NET":
            r[4] = rename[r[2]]
        if r[0] == "TEXT":
            key = next((k for k in NOTE if r[5].startswith(k)), None)
            if key and NOTE[key] is None:
                continue
            if key:
                r[5] = NOTE[key]
        out.append(rec(*r))
    out += extra

    files[SHEET] = ("\n".join(out) + "\n").encode()
    files["project.json"] = json.dumps(proj, ensure_ascii=False, separators=(",", ":")).encode()

    with zipfile.ZipFile(a.dst, "w", zipfile.ZIP_DEFLATED) as zout:
        names = [i.filename for i in zin.infolist()]
        names += sorted(n for n in files if n not in names)
        for n in names:
            zout.writestr(n, files[n])


if __name__ == "__main__":
    main()
