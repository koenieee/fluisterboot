#!/usr/bin/env python3
"""Firmware flashen via Bluetooth vanaf de pc (protocol: docs/api/BLE.md).

Eerst één keer koppelen: bluetoothctl → agent KeyboardOnly, default-agent, scan le, KEY2 3 s op de boot,
pair <MAC van de boot> en pas bij "Enter passkey" de pincode van het e-paper intikken. Daarna (vanuit firmware/):
    uv run --with bleak ../tools/ble_ota.py target-ble/xtensa-esp32s3-espidf/release/flstrboot.bin <MAC>
Proeven (moeten allebei met een fout eindigen, de boot draait gewoon door):
    ... ble_ota.py <bin> --test-sha     meldt een verkeerde sha256: de ESP weigert na het laatste byte
    ... ble_ota.py <bin> --test-kapot   één byte omgedraaid, sha van het kapotte bestand: de sha klopt,
                                        esp_ota_set_boot_partition keurt het image af
Snelheid: 1,8 MB in 35–64 s. De boot neemt één verbinding: telefoon eerst los.
"""
import asyncio, json, sys, hashlib, struct, time
STUK=180  # stuk op `verzoek`, vlag meegeteld (ble_kader::STUK)
from bleak import BleakClient
ANT="9a60ff5b-030a-4471-87e9-37afddc7d93d"; VZ="9a60ff5c-030a-4471-87e9-37afddc7d93d"; OTA="9a60ff5e-030a-4471-87e9-37afddc7d93d"
MAC=next((a for a in sys.argv[2:] if a.count(":")==5), None) or sys.exit("geef het MAC-adres van de boot mee (bluetoothctl devices)")
data=bytearray(open(sys.argv[1],"rb").read())
sha=hashlib.sha256(data).hexdigest()
if "--test-sha" in sys.argv:
    sha="00"*32; print("proef: verkeerde sha256")
if "--test-kapot" in sys.argv:
    data[len(data)//2]^=0xFF; sha=hashlib.sha256(data).hexdigest(); print("proef: byte", len(data)//2, "omgedraaid")
data=bytes(data)
async def main():
    async with BleakClient(MAC, timeout=15) as c:
        try:
            await c._backend._acquire_mtu()
        except Exception as e: print("mtu niet opgevraagd", e)
        print("mtu", c.mtu_size)
        buf=bytearray(); q=asyncio.Queue(); st={"ontv":0,"n":0,"klaar":False,"fout":None,"gat":False}; ev=asyncio.Event()
        def cb(_, d):
            buf.extend(d[1:])
            if d[0]==1: q.put_nowait(bytes(buf)); buf.clear()
        def ocb(_, d):
            m=json.loads(d); st["n"]+=1
            if "ontvangen" in m: st["ontv"]=m["ontvangen"]
            if m.get("gat"): st["gat"]=True
            if m.get("klaar"): st["klaar"]=True
            if "fout" in m: st["fout"]=m["fout"]
            ev.set()
        await c.start_notify(ANT, cb); await c.start_notify(OTA, ocb)
        raw=json.dumps({"m":"POST","p":"/ota/begin","b":{"grootte":len(data),"sha256":sha}}).encode()
        # Eén stuk: vlag + bericht moet binnen STUK bytes passen
        if 1+len(raw)>STUK: sys.exit(f"/ota/begin-bericht te lang: {1+len(raw)} > {STUK} bytes")
        await c.write_gatt_char(VZ, bytes([1])+raw, response=True)
        # Het antwoord komt na het wissen van flash: enkele seconden
        a=json.loads(await asyncio.wait_for(q.get(),60)); print("begin", a)
        if a["code"]!=200: return
        stuk=a["json"]["stuk"]; venster=a["json"]["venster"]
        vooruit=venster*a["json"]["onderweg"]*stuk
        print("stuk", stuk, "vooruit", vooruit, "B")
        t0=time.time(); stil=0; laatst=0; o=0; gaten=0
        while not st["klaar"] and not st["fout"]:
            n0=st["n"]
            while o<len(data) and o-st["ontv"]<vooruit and not st["gat"]:
                await c.write_gatt_char(OTA, struct.pack("<I",o)+data[o:o+stuk], response=False); o+=stuk
            if st["gat"]:
                st["gat"]=False; o=st["ontv"]; gaten+=1; continue
            # Alleen wachten als er tijdens het sturen geen melding kwam
            if st["n"]==n0:
                ev.clear()
                try: await asyncio.wait_for(ev.wait(),3)
                except asyncio.TimeoutError: pass
            if st["n"]==n0:
                stil+=1; o=st["ontv"]
                if stil>5: print("boot antwoordt niet"); return
            else: stil=0
            if time.time()-laatst>5:
                laatst=time.time(); s_=time.time()-t0
                print(f"{100*st['ontv']/len(data):5.1f} %  {st['ontv']/1024/s_:5.1f} KB/s  gaten {gaten}", flush=True)
        print("klaar" if st["klaar"] else f"fout: {st['fout']}", f"{time.time()-t0:.0f} s")
asyncio.run(main())
