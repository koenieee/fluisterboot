#!/usr/bin/env python3
"""Zet de Pi Zero in een EasyEDA Pro .epro om naar de EE04 (XIAO ESP32-S3).

Alleen Schematic2 (hoort bij PCB "SMALLER") wordt aangepast:
  - PI1 en zijn netlabels eruit;
  - J2: 5-polige kabel naar het EE04 (5V, 3V3, GND, SDA, SCL);
  - J1: 3-pins header voor het relais (5V, GND, RELAY_PWM), dezelfde als J1 op de PCB;
  - R2/R3: 2k2-pull-ups op SDA_3V3/SCL_3V3;
  - AQMH PWM/IN1/IN2 van de Pi-GPIO's naar PCA-kanaal 5/6/7 (S6/S7/S8).
Netten en kanalen: zie ../README.md §2 en src/kanalen.rs. De PCB blijft zoals
hij is; in EasyEDA "Ontwerp → PCB bijwerken vanuit schema" doet de rest.

    tools/epro_esp32.py <in.epro> <uit.epro>
"""
import argparse, json, secrets, zipfile

SHEET = "SHEET/557045becfa965f7/1.esch"
PI = "e9"
PI_WIRES = {"w40", "w41", "w42", "w43", "w44", "w45", "w46", "w47", "w48", "w49", "w61", "w62"}
RENAME = {"w7": "AQMH_IN1", "w9": "AQMH_IN2", "w10": "AQMH_PWM"}  # AQMH IN1 / IN2 / PWM
RES_DEVICE = "b0fa23b19e15ff0b"  # RESISTORPTH-1/4W, zelfde als R1
HDR3_DEVICE = "cfdae9cc59d7808f"  # Header-Male-2.54_1x3, zelfde als J9
RELAY_UID = "gge9_0"  # Unique ID van J1 (relais) op PCB SMALLER
TITLE = "FluisterbootESP32"

# J2: pinnen van boven naar beneden, (naam op het symbool, net)
EE04_PINS = [
    ("5V", "+5V"),
    ("3V3", "+3V3"),
    ("GND", "GND"),
    ("SDA GPIO42 J4.2", "SDA_3V3"),
    ("SCL GPIO41 J4.1", "SCL_3V3"),
]
# J1 (relais): pinnen op het symbool van onder naar boven, zoals op de PCB
RELAY_PINS = ["+5V", "GND", "RELAY_PWM"]

NOTE = [
    "EE04 (XIAO ESP32-S3) via kabel op J2:",
    "  J2.1 +5V",
    "  J2.2 +3V3     XIAO 3V3",
    "  J2.3 GND",
    "  J2.4 SDA_3V3  GPIO42  EE04 J4.2",
    "  J2.5 SCL_3V3  GPIO41  EE04 J4.1",
    "J1: relais, 1 +5V, 2 GND, 3 RELAY_PWM",
    "R2/R3 2k2: pull-ups tegen C64/C65 (300 pF) op het EE04",
    "PCA9685 @0x40: S1 SPEED_PWM, S6 AQMH_PWM, S7 AQMH_IN1, S8 AQMH_IN2, S16 RELAY_PWM",
]


def uid():
    return secrets.token_hex(8)


def rec(*a):
    return json.dumps(list(a), separators=(",", ":"), ensure_ascii=False)


def header_symbol(title, pins):
    """1×N-header, pinnen rechts, pin 1 bovenaan (y omhoog)."""
    n = len(pins)
    top = (n - 1) * 5
    bot = top - (n - 1) * 10
    w = 90
    out = [
        rec("DOCTYPE", "SYMBOL", "1.1"),
        rec("HEAD", {"originX": 0, "originY": 0, "version": "2", "symbolType": 2}),
        rec("PART", "", {"BBOX": [-w, bot - 10, 20, top + 10]}),
        rec("LINESTYLE", "st1", None, 0, None, 1, 0),
        rec("RECT", "e0", -w, top + 10, 0, bot - 10, 0, 0, 0, "st1", 0),
        rec("FONTSTYLE", "st2", None, None, None, 9.72222, 0, 0, 0, 0, 2, 2),
        rec("FONTSTYLE", "st3", None, None, None, 9.72222, 0, 0, 0, 0, 2, 0),
        rec("FONTSTYLE", "st4", None, None, None, 6.75, 0, 0, 0, 0, 2, 0),
    ]
    e = 1
    for i, (name, _) in enumerate(pins):
        y = top - i * 10
        p = f"e{e}"
        out += [
            rec("PIN", p, 1, None, 20, y, 20, 180, None, 0, 0),
            rec("ATTR", f"e{e+1}", p, "NAME", name, 0, 1, -2, y - 3, 0, "st2", 0),
            rec("ATTR", f"e{e+2}", p, "NUMBER", str(i + 1), 0, 1, 5, y + 1, 0, "st3", 0),
            rec("ATTR", f"e{e+3}", p, "Pin Type", "Undefined", 0, 0, None, None, 0, "st4", 0),
        ]
        e += 4
    out += [
        rec("ATTR", f"e{e}", "", "Name", title, 0, 0, None, None, 0, "st4", 0),
        rec("ATTR", f"e{e+1}", "", "Designator", "J?", 0, 0, None, None, 0, "st4", 0),
    ]
    return "\n".join(out) + "\n"


def header_footprint(base, fuid, title, n):
    """1×N, 2,54 mm, op basis van HDR-TH_3P-P2.54-V: pin 1 vierkant, links."""
    keep = [l for l in base.splitlines() if not l.startswith(('["HEAD"', '["ATTR"', '["POLY"', '["PAD"'))]
    head = rec("HEAD", {"editorVersion": "2.2.C", "importFlag": 0, "uuid": fuid, "title": title, "source": ""})
    x0 = -(n - 1) * 50
    hx = n * 50
    out = keep[:1] + [head] + keep[1:]
    out += [
        rec("ATTR", "e1", 0, "", 3, None, None, "Name", title, 0, 0, "default", 67.5, 6, 0, 0, 3, 0, 0, 0, 0, False),
        rec("ATTR", "e2", 0, "", 3, None, None, "Device", title, 0, 0, "default", 67.5, 6, 0, 0, 3, 0, 0, 0, 0, False),
        rec("ATTR", "e3", 0, "", 3, None, None, "Designator", "?", 0, 0, "default", 67.5, 6, 0, 0, 3, 0, 0, 0, 0, False),
        rec("ATTR", "e4", 0, "", 3, None, None, "Footprint", title, 0, 0, "default", 67.5, 6, 0, 0, 3, 0, 0, 0, 0, False),
        rec("POLY", "e5", 0, "", 3, 8, [-hx, 50, "L", hx, 50, "L", hx, -50, "L", -hx, -50, "L", -hx, 50], 0),
        rec("POLY", "e6", 0, "", 3, 8, [-hx + 100, 50, "L", -hx + 100, -50], 0),
    ]
    for i in range(n):
        shape = ["RECT", 62, 70.866, 0] if i == 0 else ["ELLIPSE", 70.866, 70.866]
        out.append(rec("PAD", f"e{10+i}", 0, "", 12, str(i + 1), x0 + i * 100, 0, 0,
                       ["ROUND", 47.244, 47.244], shape, [], 0, 0, 90 if i == 0 else 0, 1, 0, 4, 4, 0, 0, 0))
    return "\n".join(out) + "\n"


class Sheet:
    def __init__(self, text):
        self.lines = text.splitlines()
        self.n = 5000

    def id(self, p="e"):
        self.n += 1
        return f"{p}{self.n}"

    def drop(self, ids):
        def keep(l):
            r = json.loads(l)
            return not (r[0] in ("COMPONENT", "WIRE") and r[1] in ids or r[0] == "ATTR" and r[2] in ids)
        self.lines = [l for l in self.lines if keep(l)]

    def rename_net(self, wire, net):
        for i, l in enumerate(self.lines):
            r = json.loads(l)
            if r[0] == "ATTR" and r[2] == wire and r[3] == "NET":
                r[4] = net
                self.lines[i] = rec(*r)

    def component(self, device, symbol, footprint, name, des, x, y, value="", rot=0, unique_id=None):
        c = self.id()
        self.lines += [
            rec("COMPONENT", c, "", x, y, rot, 0, {}, 0),
            rec("ATTR", self.id(), c, "Device", device, 0, 0, None, None, 0, "st1", 0),
            rec("ATTR", self.id(), c, "Symbol", symbol, 0, 0, None, None, 0, "st1", 0),
            rec("ATTR", self.id(), c, "Footprint", footprint, 0, 0, None, None, 0, "st1", 0),
            rec("ATTR", self.id(), c, "Name", name, 0, 0, None, None, 0, "st5", 0),
            rec("ATTR", self.id(), c, "Designator", des, 0, 1, x - 20, y + 45 if value == "" else y + 12, 0, "st5", 0),
            rec("ATTR", self.id(), c, "Value", value, 0, 1 if value else 0, x + 5, y + 12, 0, "st5", 0),
        ]
        if unique_id:
            self.lines.append(rec("ATTR", self.id(), c, "Unique ID", unique_id, 0, 0, None, None, 0, "st1", 0))

    def label(self, x1, y1, x2, y2, net, rot=0):
        w = self.id("w")
        self.lines += [
            rec("WIRE", w, [[x1, y1, x2, y2]], "st6", 0),
            rec("ATTR", self.id(), w, "NET", net, 0, 1, (x1 + x2) / 2, (y1 + y2) / 2, rot, "st1", 0),
        ]

    def text(self, x, y, lines):
        self.lines.append(rec("FONTSTYLE", "st50", None, None, None, 9, 0, 0, 0, 0, 1, 0))
        for i, t in enumerate(lines):
            self.lines.append(rec("TEXT", self.id(), x, y - i * 14, 0, t, "st50"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    a = ap.parse_args()

    zin = zipfile.ZipFile(a.src)
    files = {i.filename: zin.read(i) for i in zin.infolist()}
    proj = json.loads(files["project.json"])
    proj["config"]["title"] = TITLE

    base_fp = files["FOOTPRINT/3786f7221a08c1e6.efoo"].decode()
    parts = {}
    for key, title, fptitle, pins in [
        ("ee04", "EE04-KABEL-1x5", "HDR-TH_5P-P2.54-V", EE04_PINS),
    ]:
        s, f, d = uid(), uid(), uid()
        files[f"SYMBOL/{s}.esym"] = header_symbol(title, pins).encode()
        files[f"FOOTPRINT/{f}.efoo"] = header_footprint(base_fp, f, fptitle, len(pins)).encode()
        proj["symbols"][s] = {"uuid": s, "title": title, "display_title": title, "docType": 2, "type": 2,
                              "description": "", "desc": "", "source": "", "version": ""}
        proj["footprints"][f] = {"uuid": f, "title": fptitle, "display_title": fptitle, "docType": 4, "type": 4,
                                 "description": "", "desc": "", "source": "", "version": ""}
        proj["devices"][d] = {"uuid": d, "title": title, "description": "",
                              "attributes": {"Symbol": s, "Footprint": f, "Name": title, "Designator": "J?",
                                             "Value": "", "Description": ""},
                              "images": None, "tag": {}, "source": "", "version": "",
                              "symbol_type": 2, "footprint_type": 4}
        parts[key] = (d, s, f, title)
    res = proj["devices"][RES_DEVICE]["attributes"]
    hdr3 = proj["devices"][HDR3_DEVICE]["attributes"]

    sh = Sheet(files[SHEET].decode())
    sh.drop({PI} | PI_WIRES)
    for w, net in RENAME.items():
        sh.rename_net(w, net)

    # J2 op de plek van de Pi; pinnen rechts op x+20, pin 1 bovenaan
    x, y = 250, 640
    d, s, f, title = parts["ee04"]
    sh.component(d, s, f, title, "J2", x, y)
    top = (len(EE04_PINS) - 1) * 5
    for i, (_, net) in enumerate(EE04_PINS):
        py = y + top - i * 10
        sh.label(x + 20, py, x + 40, py, net)

    # J1 (relais) eronder; pinnen rechts op x+15, pin 1 op y-10 (zoals J9)
    x, y = 250, 540
    sh.component(HDR3_DEVICE, hdr3["Symbol"], hdr3["Footprint"], "Relais 5vdc", "J1", x, y, unique_id=RELAY_UID)
    for i, net in enumerate(RELAY_PINS):
        py = y - 10 + i * 10
        sh.label(x + 15, py, x + 35, py, net)

    # Pull-ups: pin 1 op x-19.843, pin 2 op x+20.157 (zoals R1)
    for des, y, net in [("R2", 470, "SDA_3V3"), ("R3", 440, "SCL_3V3")]:
        x = 314.843
        sh.component(RES_DEVICE, res["Symbol"], res["Footprint"], res["Name"], des, x, y, "2k2")
        sh.label(275, y, 295, y, net)
        sh.label(335, y, 355, y, "+3V3")

    # PCA S6/S7/S8 → AQMH PWM/IN1/IN2; P1 staat op (525, 430), PWM_Sn op (30n, -180)
    for n, net in [(6, "AQMH_PWM"), (7, "AQMH_IN1"), (8, "AQMH_IN2")]:
        sh.label(525 + 30 * n, 250, 525 + 30 * n, 210, net, 90)

    sh.text(660, 620, NOTE)
    files[SHEET] = ("\n".join(sh.lines) + "\n").encode()
    files["project.json"] = json.dumps(proj, ensure_ascii=False, separators=(",", ":")).encode()

    with zipfile.ZipFile(a.dst, "w", zipfile.ZIP_DEFLATED) as zout:
        names = [i.filename for i in zin.infolist()]
        names += sorted(n for n in files if n not in names)
        for n in names:
            zout.writestr(n, files[n])


if __name__ == "__main__":
    main()
