#!/usr/bin/env python3
"""Volume Source Electronics — Open-Source Magnetics MCP Server (zero external dependencies).

Gives AI engineering assistants (Claude Desktop, Cursor, Windsurf, Cline, Antigravity)
direct, verified parametric search across 1,447 inductors/chokes/beads/transformers,
812 verified competitor cross-references, a Buck/Boost inductor calculator, and the
20-part Volume Source Designer Sample Kit.

Usage:
  python3 server.py

Strictly grounded in published catalog specifications. No invented ratings or certifications.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any

BASE_URL = "https://www.volumesz.com.cn"
BUNDLE_PATH = Path(__file__).resolve().parent / "catalog_bundle.json"

DISCLAIMER = (
    "Engineering Notice: Values are taken from published manufacturer datasheets for initial "
    "parametric screening only. Test conditions and current definitions differ across brands, "
    "so similar specifications are not a guarantee of drop-in compatibility—confirm with a "
    "Volume Source Electronics approval specification and on-board validation. "
    "Sumida, Sunlord, Bourns, Coilcraft, TDK, and Würth Elektronik are trademarks of their "
    "respective owners; Volume Source Electronics is not affiliated with them."
)

SAMPLE_KIT = [
    ("VEPD0402-1R0M", "VEPD Molded", "1.0 uH ±20%, Irms 4.5A, Isat 7.0A, DCR 27mΩ, 4.1x4.6x2.0mm", "Compact 5V/12V POL buck"),
    ("VEPD0603-2R2M", "VEPD Molded", "2.2 uH ±20%, Irms 8.5A, Isat 14.0A, DCR 20mΩ, 6.6x7.3x3.0mm", "High-current 12V->3.3V/5V buck"),
    ("VEPD0603-4R7M", "VEPD Molded", "4.7 uH ±20%, Irms 5.5A, Isat 9.0A, DCR 40mΩ, 6.6x7.3x3.0mm", "12V/24V industrial buck"),
    ("VEPD1040-2R2M", "VEPD Molded", "2.2 uH ±20%, Irms 14.0A, Isat 16.0A, DCR 7.5mΩ, 10.1x11.6x4.0mm", "High-current VRM / DC-DC"),
    ("VEPD1265-4R7M", "VEPD Molded", "4.7 uH ±20%, Irms 17.0A, Isat 24.0A, DCR 7.2mΩ, 12.6x13.8x6.5mm", "24V/48V high-power ESS/buck-boost"),
    ("VENR4018-4R7M", "VENR Semi-Shielded", "4.7 uH ±20%, Irms 1.2A, Isat 1.7A, DCR 117mΩ, 4.0x4.0x1.8mm", "Low-profile IoT / aux DC-DC"),
    ("VENR5040-100M", "VENR Semi-Shielded", "10 uH ±20%, Irms 2.1A, Isat 2.35A, DCR 83mΩ, 5.0x5.0x4.0mm", "General 12V/24V buck"),
    ("VENR6045-220M", "VENR Semi-Shielded", "22 uH ±20%, Irms 1.8A, Isat 2.05A, DCR 116mΩ, 6.0x6.0x4.5mm", "24V PLC / industrial / LED"),
    ("VENR8040-470M", "VENR Semi-Shielded", "47 uH ±20%, Irms 1.55A, Isat 1.75A, DCR 177mΩ, 8.0x8.0x4.2mm", "High step-down / SEPIC / boost"),
    ("VERH73-100M", "VERH Shielded Drum", "10 uH ±20%, Irms 2.1A, Isat 2.1A, DCR 72mΩ, 7.3x7.3x3.4mm", "EMI-sensitive analog/MCU buck"),
    ("VERH124-220M", "VERH Shielded Drum", "22 uH ±20%, Irms 2.8A, Isat 3.55A, DCR 66mΩ, 12.5x12.5x4.5mm", "24V-48V low-stray-field PSU"),
    ("VERH127-470M", "VERH Shielded Drum", "47 uH ±20%, Irms 2.75A, Isat 3.7A, DCR 100mΩ, 12.5x12.5x8.0mm", "Higher-energy industrial PSU"),
    ("VETKS080-125A-100K-V", "VETKS Toroid", "10 uH ±10%, Irms 15.0A, DCR 5mΩ, 25x13x13mm", "High-current MPPT / charger"),
    ("VETKS068-125A-680M-V-10A", "VETKS Toroid", "68 uH ±20%, Irms 10.0A, DCR 42mΩ, 21.5x11.5x10mm", "10A PFC / boost choke"),
    ("VETG2P12.7X7.9X6.3-102U-VD", "VETG CMC", "1.0 mH, Irms 3.0A, DCR 25mΩ, 18x15.5x10mm", "3A AC/DC EMI filter"),
    ("VETG2P20X10X10-502U-V", "VETG CMC", "5.0 mH, Irms 5.0A, DCR 40mΩ, 24x11.5x10mm", "5A SMPS EMI choke"),
    ("VETG2P18X10X8-102U-V", "VETG CMC", "1.0 mH, Irms 10.0A, DCR 15mΩ, 22x12.5x10mm", "10A EV charger / inverter EMI"),
    ("VECB0603-101R-D", "VECB Bead 0603", "100 Ω @100MHz, Irms 3.0A, DCR 40mΩ, 1.6x0.8x0.8mm", "3A power-rail HF noise"),
    ("VECB0805-181R-D", "VECB Bead 0805", "180 Ω @100MHz, Irms 2.5A, DCR 50mΩ, 2.0x1.25x0.85mm", "Analog/digital supply filter"),
    ("VECB0805-601R-D", "VECB Bead 0805", "600 Ω @100MHz, Irms 2.0A, DCR 100mΩ, 2.0x1.25x0.85mm", "High-impedance EMI bead"),
]


def _norm(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def _parse_lwh(sz: str) -> tuple[float | None, float | None, float | None]:
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", sz or "")]
    if len(nums) >= 3:
        return nums[0], nums[1], nums[2]
    if len(nums) == 2:
        return nums[0], nums[1], None
    return None, None, None


class Catalog:
    def __init__(self) -> None:
        raw = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
        self.parts: list[dict[str, Any]] = []
        self.by_norm: dict[str, dict[str, Any]] = {}
        for row in raw["parts"]:
            L, W, H = _parse_lwh(row[11])
            item = {
                "mpn": row[0],
                "series": row[2],
                "family": row[3],
                "type": row[4],
                "inductance_uh": row[5],
                "tolerance_pct": row[6],
                "dcr_max_ohm": row[7],
                "dcr_max_mohm": round(row[7] * 1000, 3) if row[7] is not None else None,
                "irms_a": row[8],
                "isat_a": row[9],
                "impedance_ohm": row[10],
                "size_mm": row[11],
                "length_mm": L,
                "width_mm": W,
                "height_mm": H,
                "product_url": f"{BASE_URL}/products/parts/{row[1]}.html",
                "datasheet_pdf_url": f"{BASE_URL}/docs/{row[12]}" if row[12] else "",
            }
            self.parts.append(item)
            self.by_norm[_norm(row[0])] = item

        self.xrefs: list[dict[str, Any]] = []
        for xr in raw["xref"]:
            ours = self.parts[xr[3]]
            self.xrefs.append({
                "competitor_part": xr[0],
                "competitor_norm": _norm(xr[0]),
                "competitor_brand": xr[1],
                "competitor_series": xr[2],
                "grade": xr[4],
                "ours": ours,
            })

    def search_inductors(self, args: dict[str, Any]) -> dict[str, Any]:
        q = _norm(args.get("query") or "")
        fam = (args.get("family") or "").strip().lower()
        ser = (args.get("series") or "").strip().upper()
        l_target = args.get("inductance_uh")
        l_tol = float(args.get("inductance_window_pct") or 20.0)
        z_target = args.get("impedance_ohm")
        min_irms = args.get("min_irms_a")
        min_isat = args.get("min_isat_a")
        max_dcr_mohm = args.get("max_dcr_mohm")
        max_len = args.get("max_length_mm")
        max_wid = args.get("max_width_mm")
        max_hgt = args.get("max_height_mm")
        limit = max(1, min(int(args.get("limit") or 10), 30))

        hits = []
        for p in self.parts:
            if q and q not in _norm(p["mpn"]) and q not in _norm(p["series"]) and q not in _norm(p["type"]):
                continue
            if fam and p["family"].lower() != fam:
                continue
            if ser and not p["series"].upper().startswith(ser):
                continue
            if l_target is not None:
                if p["inductance_uh"] is None:
                    continue
                if abs(p["inductance_uh"] - float(l_target)) / max(float(l_target), 1e-6) > (l_tol / 100.0):
                    continue
            if z_target is not None:
                if p["impedance_ohm"] is None:
                    continue
                if abs(p["impedance_ohm"] - float(z_target)) / max(float(z_target), 1.0) > 0.25:
                    continue
            if min_irms is not None and (p["irms_a"] is None or p["irms_a"] < float(min_irms)):
                continue
            if min_isat is not None and (p["isat_a"] is None or p["isat_a"] < float(min_isat)):
                continue
            if max_dcr_mohm is not None and (p["dcr_max_mohm"] is None or p["dcr_max_mohm"] > float(max_dcr_mohm)):
                continue
            if max_len is not None and (p["length_mm"] is None or p["length_mm"] > float(max_len)):
                continue
            if max_wid is not None and (p["width_mm"] is None or p["width_mm"] > float(max_wid)):
                continue
            if max_hgt is not None and (p["height_mm"] is None or p["height_mm"] > float(max_hgt)):
                continue
            hits.append(p)

        hits.sort(key=lambda x: (
            abs(x["inductance_uh"] - float(l_target)) if (l_target is not None and x["inductance_uh"] is not None) else 0.0,
            x["dcr_max_mohm"] if x["dcr_max_mohm"] is not None else 1e9,
            (x["length_mm"] or 99) * (x["width_mm"] or 99),
        ))
        return {
            "total_matches": len(hits),
            "returned": len(hits[:limit]),
            "manufacturer": "Volume Source Electronics (Shenzhen Volume Source Electronics Co., Ltd.)",
            "rfq_contact": {"email": "yhp@volumesz.com.cn", "whatsapp": "+852 5958 5052", "bom_matcher": f"{BASE_URL}/products/bom.html"},
            "results": hits[:limit],
        }

    def find_competitor_alternatives(self, args: dict[str, Any]) -> dict[str, Any]:
        raw_q = str(args.get("competitor_part") or "").strip()
        qn = _norm(raw_q)
        brand = (args.get("brand") or "").strip().lower()
        limit = max(1, min(int(args.get("limit") or 10), 25))
        if not qn:
            return {"error": "competitor_part is required"}

        exact, partial = [], []
        for xr in self.xrefs:
            if brand and brand not in xr["competitor_brand"].lower():
                continue
            if xr["competitor_norm"] == qn:
                exact.append(xr)
            elif qn in xr["competitor_norm"] or xr["competitor_norm"] in qn or qn in _norm(xr["competitor_series"]):
                partial.append(xr)

        matches = (exact + partial)[:limit]
        return {
            "query": raw_q,
            "match_count": len(matches),
            "disclaimer": DISCLAIMER,
            "matches": [
                {
                    "competitor_brand": m["competitor_brand"],
                    "competitor_part": m["competitor_part"],
                    "competitor_series": m["competitor_series"],
                    "screening_grade": m["grade"],
                    "volume_source_alternative": m["ours"],
                }
                for m in matches
            ],
            "next_step": f"Request formal approval specification & free engineering samples via yhp@volumesz.com.cn or {BASE_URL}/contact.html",
        }

    def get_part_details(self, args: dict[str, Any]) -> dict[str, Any]:
        mpn = str(args.get("mpn") or "").strip()
        p = self.by_norm.get(_norm(mpn))
        if not p:
            return {"found": False, "mpn": mpn, "hint": "Try search_inductors with a partial query or series prefix (e.g. VEPD, VENR, VERH, VETKS, VETG, VECB)."}
        xrefs = [
            {"brand": x["competitor_brand"], "part": x["competitor_part"], "grade": x["grade"]}
            for x in self.xrefs if x["ours"]["mpn"] == p["mpn"]
        ]
        return {
            "found": True,
            "part": p,
            "quality_scope": "ISO 9001:2015 processes; RoHS, REACH, and halogen-free declarations available on request. Standard catalog parts are not claimed as AEC-Q200 or IATF 16949 qualified.",
            "comparable_competitor_parts": xrefs[:10],
            "rfq_contact": {"email": "yhp@volumesz.com.cn", "whatsapp": "+852 5958 5052", "url": f"{BASE_URL}/contact.html?about={p['mpn']}"},
        }

    def calculate_dcdc_inductor(self, args: dict[str, Any]) -> dict[str, Any]:
        topo = str(args.get("topology") or "buck").strip().lower()
        vin = float(args["vin_v"])
        vout = float(args["vout_v"])
        iout = float(args["iout_a"])
        fsw_khz = float(args.get("fsw_khz") or 500.0)
        ripple = float(args.get("ripple_ratio") or 0.30)
        fsw_hz = fsw_khz * 1000.0

        if topo == "boost":
            if vout <= vin:
                return {"error": "For boost topology, vout_v must be greater than vin_v"}
            duty = 1.0 - (vin / vout)
            iin = iout / max(1.0 - duty, 0.05)
            delta_i = max(iin * ripple, 0.05)
            l_h = (vin * duty) / (fsw_hz * delta_i)
            i_avg = iin
        else:
            topo = "buck"
            if vin <= vout:
                return {"error": "For buck topology, vin_v must be greater than vout_v"}
            duty = vout / vin
            delta_i = max(iout * ripple, 0.05)
            l_h = ((vin - vout) * duty) / (fsw_hz * delta_i)
            i_avg = iout

        l_uh = round(l_h * 1e6, 3)
        i_peak = round(i_avg + delta_i / 2.0, 3)
        i_rms = round(math.sqrt(i_avg ** 2 + (delta_i ** 2) / 12.0), 3)

        # Recommend verified power inductors with >=1.15x Isat headroom & >=1.05x Irms headroom
        # Mini-REDEXPERT enrichment: DC copper loss (mW), saturation/RMS headroom (%), PCB footprint area (mm^2)
        candidates = []
        for p in self.parts:
            if p["family"] != "power_inductor" or p["inductance_uh"] is None:
                continue
            if not (l_uh * 0.75 <= p["inductance_uh"] <= l_uh * 1.8):
                continue
            if p["irms_a"] is None or p["irms_a"] < i_rms * 1.05:
                continue
            if p["isat_a"] is not None and p["isat_a"] < i_peak * 1.15:
                continue
            enriched = dict(p)
            dc_loss_mw = (
                round((i_rms ** 2) * p["dcr_max_ohm"] * 1000.0, 1)
                if p.get("dcr_max_ohm") is not None
                else None
            )
            isat_margin = (
                round(((p["isat_a"] / i_peak) - 1.0) * 100.0, 1)
                if p.get("isat_a") is not None and i_peak > 0
                else None
            )
            irms_margin = (
                round(((p["irms_a"] / i_rms) - 1.0) * 100.0, 1)
                if p.get("irms_a") is not None and i_rms > 0
                else None
            )
            area_mm2 = (
                round(p["length_mm"] * p["width_mm"], 1)
                if p.get("length_mm") and p.get("width_mm")
                else None
            )
            enriched["dc_copper_loss_mw"] = dc_loss_mw
            enriched["isat_headroom_pct"] = isat_margin
            enriched["irms_headroom_pct"] = irms_margin
            enriched["footprint_area_mm2"] = area_mm2
            enriched["badges"] = []
            candidates.append(enriched)
        candidates.sort(key=lambda x: (
            abs(x["inductance_uh"] - l_uh) / max(l_uh, 0.1),
            x["dc_copper_loss_mw"] if x["dc_copper_loss_mw"] is not None else 1e9,
        ))
        top = candidates[:8]
        losses = [c["dc_copper_loss_mw"] for c in top if c["dc_copper_loss_mw"] is not None]
        areas = [c["footprint_area_mm2"] for c in top if c["footprint_area_mm2"] is not None]
        margins = [c["isat_headroom_pct"] for c in top if c["isat_headroom_pct"] is not None]
        min_loss = min(losses) if losses else None
        min_area = min(areas) if areas else None
        max_margin = max(margins) if margins else None
        for c in top:
            if min_loss is not None and c["dc_copper_loss_mw"] == min_loss:
                c["badges"].append("Lowest DC Loss")
            if min_area is not None and c["footprint_area_mm2"] == min_area:
                c["badges"].append("Smallest Footprint")
            if max_margin is not None and c["isat_headroom_pct"] == max_margin:
                c["badges"].append("Highest Isat Margin")
        return {
            "topology": topo,
            "inputs": {"vin_v": vin, "vout_v": vout, "iout_a": iout, "fsw_khz": fsw_khz, "ripple_ratio": ripple},
            "calculated": {
                "duty_cycle": round(duty, 4),
                "recommended_min_inductance_uh": l_uh,
                "ripple_current_a": round(delta_i, 3),
                "inductor_rms_current_a": i_rms,
                "inductor_peak_current_a": i_peak,
            },
            "recommended_volume_source_parts": top,
            "note": "DC copper loss is Irms^2 * DCR_max (nominal at 25C). Verify AC core loss, DC bias curve, and thermal rise on your PCB with the official approval specification.",
        }

    def get_designer_sample_kit(self, _args: dict[str, Any]) -> dict[str, Any]:
        items = []
        for mpn, fam, spec, use in SAMPLE_KIT:
            p = self.by_norm.get(_norm(mpn))
            items.append({
                "mpn": mpn,
                "family": fam,
                "summary": spec,
                "typical_use": use,
                "product_url": p["product_url"] if p else f"{BASE_URL}/products/",
                "datasheet_pdf_url": p["datasheet_pdf_url"] if p else "",
            })
        return {
            "kit_name": "Volume Source Electronics 20-Part Designer Sample Kit",
            "part_count": len(items),
            "how_to_request": {
                "email": "yhp@volumesz.com.cn",
                "whatsapp": "+852 5958 5052",
                "sample_kit_page": f"{BASE_URL}/sample-kit/",
                "web_form": f"{BASE_URL}/sample-kit/",
            },
            "parts": items,
        }


TOOLS = [
    {
        "name": "search_inductors",
        "description": "Search Volume Source Electronics' 1,447 published magnetic components (molded power inductors VEPD, SMD inductors VENR/VERH/VE, high-current toroids VETKS, common-mode chokes VETG, ferrite beads VECB, RF chip inductors VECW/VEFH/VEFW) by inductance, impedance, current, DCR, and package size.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional MPN, series prefix (e.g. VEPD0603), or type keyword"},
                "family": {"type": "string", "enum": ["power_inductor", "rf_inductor", "signal_inductor", "common_mode_choke", "emi_choke", "bead", "transformer", "coil"]},
                "series": {"type": "string", "description": "Series prefix, e.g. VEPD, VENR, VERH, VETKS, VETG, VECB, VECW"},
                "inductance_uh": {"type": "number", "description": "Target inductance in microhenries (µH)"},
                "inductance_window_pct": {"type": "number", "description": "Match tolerance window in % (default 20)"},
                "impedance_ohm": {"type": "number", "description": "Target impedance in ohms (for ferrite beads / chokes)"},
                "min_irms_a": {"type": "number", "description": "Minimum rated RMS current in Amps"},
                "min_isat_a": {"type": "number", "description": "Minimum saturation current in Amps"},
                "max_dcr_mohm": {"type": "number", "description": "Maximum DC resistance in milliohms"},
                "max_length_mm": {"type": "number"},
                "max_width_mm": {"type": "number"},
                "max_height_mm": {"type": "number"},
                "limit": {"type": "integer", "description": "Max results (default 10, max 30)"},
            },
        },
    },
    {
        "name": "find_competitor_alternatives",
        "description": "Look up verified Volume Source Electronics parametric cross-references for Sumida, Sunlord, Bourns, Coilcraft, TDK, and Würth Elektronik inductors (812 verified comparisons).",
        "inputSchema": {
            "type": "object",
            "required": ["competitor_part"],
            "properties": {
                "competitor_part": {"type": "string", "description": "Competitor part number or series (e.g. SWPA4018S100MT, CDRH124NP-3R9MC, SRP4020)"},
                "brand": {"type": "string", "description": "Optional brand filter (Bourns, Sumida, Sunlord, Coilcraft, TDK, Würth)"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_part_details",
        "description": "Get full verified electrical/mechanical specs, live PDF datasheet URL, product page URL, and comparable competitor parts for a Volume Source Electronics MPN.",
        "inputSchema": {
            "type": "object",
            "required": ["mpn"],
            "properties": {"mpn": {"type": "string"}},
        },
    },
    {
        "name": "calculate_dcdc_inductor",
        "description": "Calculate recommended inductance, ripple current, Irms, and Ipeak for a DC/DC Buck or Boost converter and return verified Volume Source Electronics power inductor candidates with headroom.",
        "inputSchema": {
            "type": "object",
            "required": ["vin_v", "vout_v", "iout_a"],
            "properties": {
                "topology": {"type": "string", "enum": ["buck", "boost"], "default": "buck"},
                "vin_v": {"type": "number", "description": "Input voltage in Volts"},
                "vout_v": {"type": "number", "description": "Output voltage in Volts"},
                "iout_a": {"type": "number", "description": "Output load current in Amps"},
                "fsw_khz": {"type": "number", "description": "Switching frequency in kHz (default 500)"},
                "ripple_ratio": {"type": "number", "description": "Inductor ripple current ratio (default 0.30)"},
            },
        },
    },
    {
        "name": "get_designer_sample_kit",
        "description": "Return the 20-part Volume Source Electronics Designer Sample Kit BOM (VEPD, VENR, VERH, VETKS, VETG, VECB) and how to request samples directly from the factory.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _read_message() -> tuple[dict[str, Any] | None, str]:
    """Read either newline-delimited JSON-RPC or Content-Length framed JSON-RPC from stdin."""
    buf = sys.stdin.buffer
    first = buf.readline()
    if not first:
        return None, "ndjson"
    if first.lower().startswith(b"content-length:"):
        length = int(first.decode("ascii").split(":", 1)[1].strip())
        while True:
            hdr = buf.readline()
            if not hdr or hdr in (b"\r\n", b"\n"):
                break
        body = buf.read(length)
        return json.loads(body.decode("utf-8")), "lsp"
    line = first.decode("utf-8").strip()
    while not line:
        nxt = buf.readline()
        if not nxt:
            return None, "ndjson"
        line = nxt.decode("utf-8").strip()
    return json.loads(line), "ndjson"


def _write_message(payload: dict[str, Any], framing: str) -> None:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    out = sys.stdout.buffer
    if framing == "lsp":
        out.write(f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw)
    else:
        out.write(raw + b"\n")
    out.flush()


def main() -> None:
    cat = Catalog()
    dispatch = {
        "search_inductors": cat.search_inductors,
        "find_competitor_alternatives": cat.find_competitor_alternatives,
        "get_part_details": cat.get_part_details,
        "calculate_dcdc_inductor": cat.calculate_dcdc_inductor,
        "get_designer_sample_kit": cat.get_designer_sample_kit,
    }
    while True:
        msg, framing = _read_message()
        if msg is None:
            break
        mid = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params") or {}

        if method == "initialize":
            _write_message({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "volumesource-magnetics-mcp", "version": "1.2.0"},
                },
            }, framing)
        elif method == "notifications/initialized":
            continue
        elif method == "ping":
            _write_message({"jsonrpc": "2.0", "id": mid, "result": {}}, framing)
        elif method == "tools/list":
            _write_message({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}, framing)
        elif method == "tools/call":
            tname = params.get("name")
            targs = params.get("arguments") or {}
            fn = dispatch.get(tname)
            if not fn:
                _write_message({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown tool: {tname}"}}, framing)
                continue
            try:
                res = fn(targs)
                _write_message({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]},
                }, framing)
            except Exception as exc:
                _write_message({
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]},
                }, framing)
        elif mid is not None:
            _write_message({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}, framing)


if __name__ == "__main__":
    main()
