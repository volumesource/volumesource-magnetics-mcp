#!/usr/bin/env python3
"""Volume Source Electronics — Public Read-Only Magnetics REST API & Remote Streamable-HTTP MCP Server.

Zero external dependencies (Python stdlib only). Reuses the exact deterministic 1,447-part
catalog, 812 verified competitor cross-references, and Buck/Boost inductor sizing math from
server.py — consumes ZERO GPU / Ollama / Dify capacity while handling high public concurrency.

Endpoints (mounted behind Caddy at https://www.volumesz.com.cn):
  POST /mcp                          Stateless MCP Streamable-HTTP JSON-RPC 2.0 endpoint
  GET  /mcp                          Human/crawler discovery metadata for the Remote MCP server
  GET  /api/magnetics/health         Health & catalog counts
  GET  /api/magnetics/openapi.json   OpenAPI 3.1.0 schema (for ChatGPT Custom GPT Actions, etc.)
  GET/POST /api/magnetics/search
  GET/POST /api/magnetics/cross-reference
  GET      /api/magnetics/part/<mpn>
  GET/POST /api/magnetics/calculate-dcdc
  GET      /api/magnetics/sample-kit

Binds to 127.0.0.1:8096 only. Includes per-IP token-bucket rate limiting and 32 KB body cap.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    from volumesource_magnetics_mcp.server import BASE_URL, DISCLAIMER, TOOLS, Catalog
except ImportError:
    from server import BASE_URL, DISCLAIMER, TOOLS, Catalog  # noqa: E402

VERSION = "1.2.0"
MAX_BODY_BYTES = 32 * 1024
RATE_LIMIT_PER_MIN = 60
RATE_BURST = 20

CAT = Catalog()
DISPATCH = {
    "search_inductors": CAT.search_inductors,
    "find_competitor_alternatives": CAT.find_competitor_alternatives,
    "get_part_details": CAT.get_part_details,
    "calculate_dcdc_inductor": CAT.calculate_dcdc_inductor,
    "get_designer_sample_kit": CAT.get_designer_sample_kit,
}


class RateLimiter:
    def __init__(self, rate_per_min: int = RATE_LIMIT_PER_MIN, burst: int = RATE_BURST) -> None:
        self.rate = rate_per_min / 60.0
        self.burst = float(burst)
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[float, float]] = {}
        self._last_gc = time.monotonic()

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            if now - self._last_gc > 300:
                cutoff = now - 600
                self._buckets = {k: v for k, v in self._buckets.items() if v[1] > cutoff}
                self._last_gc = now
            tokens, last = self._buckets.get(key, (self.burst, now))
            tokens = min(self.burst, tokens + (now - last) * self.rate)
            if tokens >= 1.0:
                self._buckets[key] = (tokens - 1.0, now)
                return True, 0
            wait_s = max(1, int((1.0 - tokens) / self.rate) + 1)
            self._buckets[key] = (tokens, now)
            return False, wait_s


LIMITER = RateLimiter()


def build_openapi_spec() -> dict[str, Any]:
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Volume Source Electronics — Magnetics Engineering API",
            "version": VERSION,
            "description": (
                "Deterministic parametric search across 1,447 published magnetic components "
                "(power inductors, molded inductors, high-current toroids, common-mode chokes, "
                "ferrite beads, RF chip inductors), 812 competitor cross-references (Bourns, "
                "Sumida, Sunlord, Coilcraft, TDK, Würth Elektronik), and DC/DC Buck/Boost "
                "inductor sizing. Factory direct since 2004 (Shenzhen/Anhui factory, Hong Kong "
                "export office). Every part links directly to its live PDF datasheet. "
                + DISCLAIMER
            ),
            "contact": {
                "name": "Volume Source Electronics Engineering & Export",
                "url": f"{BASE_URL}/ai/",
                "email": "yhp@volumesz.com.cn",
            },
        },
        "servers": [{"url": BASE_URL, "description": "Production Read-Only API"}],
        "paths": {
            "/api/magnetics/search": {
                "get": {
                    "operationId": "searchInductors",
                    "summary": "Search 1,447 Volume Source inductors, chokes, and ferrite beads",
                    "parameters": [
                        {"name": "query", "in": "query", "schema": {"type": "string"}, "description": "MPN prefix or series (e.g. VEPD0603, VETKS, VETG)"},
                        {"name": "family", "in": "query", "schema": {"type": "string"}, "description": "Optional family filter (molded, shielded, semi-shielded, toroidal, cmc, bead, rf, transformer)"},
                        {"name": "series", "in": "query", "schema": {"type": "string"}, "description": "Series code (VEPD, VENR, VERH, VE, VETKS, VETG, VECB, VECW)"},
                        {"name": "inductance_uh", "in": "query", "schema": {"type": "number"}, "description": "Target inductance in microhenries (uH)"},
                        {"name": "inductance_window_pct", "in": "query", "schema": {"type": "number", "default": 20}},
                        {"name": "impedance_ohm", "in": "query", "schema": {"type": "number"}, "description": "Target impedance in ohms at 100 MHz (for ferrite beads)"},
                        {"name": "min_irms_a", "in": "query", "schema": {"type": "number"}, "description": "Minimum rated RMS current (A)"},
                        {"name": "min_isat_a", "in": "query", "schema": {"type": "number"}, "description": "Minimum saturation current (A)"},
                        {"name": "max_dcr_mohm", "in": "query", "schema": {"type": "number"}, "description": "Maximum DC resistance (mOhm)"},
                        {"name": "max_length_mm", "in": "query", "schema": {"type": "number"}},
                        {"name": "max_width_mm", "in": "query", "schema": {"type": "number"}},
                        {"name": "max_height_mm", "in": "query", "schema": {"type": "number"}},
                        {"name": "limit", "in": "query", "schema": {"type": "integer", "default": 10, "maximum": 30}},
                    ],
                    "responses": {"200": {"description": "Matching Volume Source parts with live PDF datasheet URLs"}},
                }
            },
            "/api/magnetics/cross-reference": {
                "get": {
                    "operationId": "findCompetitorAlternatives",
                    "summary": "Find parametric cross-references for Bourns, Sumida, Sunlord, Coilcraft, TDK, or Würth parts",
                    "parameters": [
                        {"name": "part", "in": "query", "required": True, "schema": {"type": "string"}, "description": "Competitor part number or series (e.g. SWPA4018S100MT, CDRH124NP-3R9MC, SRN6045)"},
                        {"name": "brand", "in": "query", "schema": {"type": "string"}, "description": "Optional brand filter"},
                        {"name": "limit", "in": "query", "schema": {"type": "integer", "default": 10, "maximum": 30}},
                    ],
                    "responses": {"200": {"description": "Side-by-side comparable Volume Source parts (for initial screening)"}},
                }
            },
            "/api/magnetics/part/{mpn}": {
                "get": {
                    "operationId": "getPartDetails",
                    "summary": "Get full electrical/mechanical specifications and PDF datasheet URL for a Volume Source MPN",
                    "parameters": [
                        {"name": "mpn", "in": "path", "required": True, "schema": {"type": "string"}, "description": "Volume Source MPN (e.g. VEPD0603-4R7M, VENR4018-100M)"},
                    ],
                    "responses": {"200": {"description": "Full part specifications and live PDF datasheet URL"}},
                }
            },
            "/api/magnetics/calculate-dcdc": {
                "get": {
                    "operationId": "calculateDcdcInductor",
                    "summary": "Calculate Buck/Boost DC-DC inductor target L, ripple current, Ipeak and recommend verified Volume Source parts",
                    "parameters": [
                        {"name": "topology", "in": "query", "schema": {"type": "string", "enum": ["buck", "boost"], "default": "buck"}},
                        {"name": "vin_v", "in": "query", "required": True, "schema": {"type": "number"}, "description": "Input voltage (V)"},
                        {"name": "vout_v", "in": "query", "required": True, "schema": {"type": "number"}, "description": "Output voltage (V)"},
                        {"name": "iout_a", "in": "query", "required": True, "schema": {"type": "number"}, "description": "Output current (A)"},
                        {"name": "fsw_khz", "in": "query", "schema": {"type": "number", "default": 500}, "description": "Switching frequency (kHz)"},
                        {"name": "ripple_ratio", "in": "query", "schema": {"type": "number", "default": 0.3}, "description": "Ripple ratio (default 0.30)"},
                    ],
                    "responses": {"200": {"description": "Deterministic DC/DC sizing math and matching Volume Source candidates"}},
                }
            },
            "/api/magnetics/sample-kit": {
                "get": {
                    "operationId": "getDesignerSampleKit",
                    "summary": "Get the 20-part Volume Source Electronics Designer Sample Kit BOM and direct sample request details",
                    "responses": {"200": {"description": "20-part Designer Sample Kit list and HK/factory contact info"}},
                }
            },
        },
    }


OPENAPI_SPEC = build_openapi_spec()


def _parse_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _parse_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _query_to_dict(qs: str) -> dict[str, str]:
    parsed = parse_qs(qs, keep_blank_values=False)
    return {k: v[0] for k, v in parsed.items() if v}


def _handle_mcp_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    mid = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if method == "initialize":
        req_ver = params.get("protocolVersion") or "2025-03-26"
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": req_ver if req_ver in ("2024-11-05", "2025-03-26", "2025-06-18") else "2025-03-26",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "volumesource-magnetics-mcp",
                    "version": VERSION,
                },
                "instructions": (
                    "Volume Source Electronics (since 2004) deterministic magnetics catalog & DC/DC sizing server. "
                    "Use these tools for verified electrical specs, PDF datasheet links, competitor cross-references, "
                    "and Buck/Boost inductor sizing. Always preserve the engineering screening disclaimer."
                ),
            },
        }
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tname = params.get("name")
        targs = params.get("arguments") or {}
        fn = DISPATCH.get(tname)
        if not fn:
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "error": {"code": -32601, "message": f"Unknown tool: {tname}"},
            }
        try:
            res = fn(targs)
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]},
            }
    if mid is not None:
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    return None


class MagneticsHandler(BaseHTTPRequestHandler):
    server_version = "VolumeSourceMagneticsAPI/" + VERSION
    sys_version = ""

    def log_message(self, fmt: str, *args: Any) -> None:
        # Compact structured single-line stderr log without leaking client full IP
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        sys.stderr.write(f"[{ts}] {self.command} {self.path} -> {fmt % args}\n")

    def _client_key(self) -> str:
        ip = (
            self.headers.get("Cf-Connecting-Ip")
            or (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            or self.client_address[0]
        )
        return ip or "unknown"

    def _send_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version, Authorization",
        )
        self.send_header("Access-Control-Expose-Headers", "Mcp-Session-Id")
        self.send_header("X-Content-Type-Options", "nosniff")

    def _send_json(self, code: int, payload: Any, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self._send_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _check_rate(self) -> bool:
        ok, retry = LIMITER.allow(self._client_key())
        if not ok:
            self._send_json(
                429,
                {"error": "rate_limit_exceeded", "retry_after_seconds": retry},
                {"Retry-After": str(retry)},
            )
            return False
        return True

    def _read_json_body(self) -> tuple[Any | None, str | None]:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            return {}, None
        try:
            length = int(raw_len)
        except ValueError:
            return None, "invalid Content-Length"
        if length < 0 or length > MAX_BODY_BYTES:
            return None, f"body too large (max {MAX_BODY_BYTES} bytes)"
        if length == 0:
            return {}, None
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8")), None
        except Exception as exc:
            return None, f"invalid JSON: {exc}"

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._send_cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if not self._check_rate():
            return
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        q = _query_to_dict(parsed.query)

        if path == "/mcp":
            self._send_json(
                200,
                {
                    "name": "volumesource-magnetics-mcp",
                    "version": VERSION,
                    "provider": "Volume Source Electronics (since 2004)",
                    "transport": "streamable-http",
                    "endpoint": f"{BASE_URL}/mcp",
                    "openapi_url": f"{BASE_URL}/api/magnetics/openapi.json",
                    "ai_engineer_page": f"{BASE_URL}/ai/",
                    "bom_matcher_url": f"{BASE_URL}/products/bom.html",
                    "github_repo": "https://github.com/volumesource/volumesource-magnetics-mcp",
                    "catalog_parts": len(CAT.parts),
                    "competitor_cross_references": len(CAT.xrefs),
                    "tools": [t["name"] for t in TOOLS],
                    "usage": "Send MCP JSON-RPC 2.0 POST requests (initialize, tools/list, tools/call) to https://www.volumesz.com.cn/mcp",
                },
            )
            return

        if path == "/api/magnetics/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "service": "volumesource-magnetics-api",
                    "version": VERSION,
                    "catalog_parts": len(CAT.parts),
                    "cross_references": len(CAT.xrefs),
                    "mcp_endpoint": f"{BASE_URL}/mcp",
                    "openapi": f"{BASE_URL}/api/magnetics/openapi.json",
                },
            )
            return

        if path == "/api/magnetics/openapi.json":
            self._send_json(200, OPENAPI_SPEC, {"Cache-Control": "public, max-age=3600"})
            return

        if path == "/api/magnetics/search":
            args = {
                "query": q.get("query"),
                "family": q.get("family"),
                "series": q.get("series"),
                "inductance_uh": _parse_float(q.get("inductance_uh")),
                "inductance_window_pct": _parse_float(q.get("inductance_window_pct")),
                "impedance_ohm": _parse_float(q.get("impedance_ohm")),
                "min_irms_a": _parse_float(q.get("min_irms_a")),
                "min_isat_a": _parse_float(q.get("min_isat_a")),
                "max_dcr_mohm": _parse_float(q.get("max_dcr_mohm")),
                "max_length_mm": _parse_float(q.get("max_length_mm")),
                "max_width_mm": _parse_float(q.get("max_width_mm")),
                "max_height_mm": _parse_float(q.get("max_height_mm")),
                "limit": _parse_int(q.get("limit")) or 10,
            }
            self._send_json(200, CAT.search_inductors(args))
            return

        if path == "/api/magnetics/cross-reference":
            part = q.get("part") or q.get("competitor_part") or ""
            if not part.strip():
                self._send_json(400, {"error": "missing required query parameter: part"})
                return
            self._send_json(
                200,
                CAT.find_competitor_alternatives(
                    {
                        "competitor_part": part,
                        "brand": q.get("brand"),
                        "limit": _parse_int(q.get("limit")) or 10,
                    }
                ),
            )
            return

        if path.startswith("/api/magnetics/part/"):
            mpn = unquote(path[len("/api/magnetics/part/"):]).strip()
            if not mpn:
                self._send_json(400, {"error": "missing mpn"})
                return
            res = CAT.get_part_details({"mpn": mpn})
            code = 200 if res.get("found") else 404
            self._send_json(code, res)
            return

        if path == "/api/magnetics/calculate-dcdc":
            vin = _parse_float(q.get("vin_v"))
            vout = _parse_float(q.get("vout_v"))
            iout = _parse_float(q.get("iout_a"))
            if vin is None or vout is None or iout is None:
                self._send_json(
                    400,
                    {"error": "vin_v, vout_v, and iout_a are required positive numbers"},
                )
                return
            res = CAT.calculate_dcdc_inductor(
                {
                    "topology": q.get("topology") or "buck",
                    "vin_v": vin,
                    "vout_v": vout,
                    "iout_a": iout,
                    "fsw_khz": _parse_float(q.get("fsw_khz")) or 500.0,
                    "ripple_ratio": _parse_float(q.get("ripple_ratio")) or 0.30,
                }
            )
            self._send_json(200 if "error" not in res else 400, res)
            return

        if path == "/api/magnetics/sample-kit":
            self._send_json(200, CAT.get_designer_sample_kit({}))
            return

        self._send_json(404, {"error": "not_found", "docs": f"{BASE_URL}/api/magnetics/openapi.json"})

    def do_POST(self) -> None:  # noqa: N802
        if not self._check_rate():
            return
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        body, err = self._read_json_body()
        if err:
            self._send_json(400, {"error": err})
            return

        if path == "/mcp":
            if isinstance(body, list):
                replies = []
                for item in body:
                    if isinstance(item, dict):
                        r = _handle_mcp_message(item)
                        if r is not None:
                            replies.append(r)
                if not replies:
                    self.send_response(202)
                    self._send_cors()
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self._send_json(200, replies)
                return
            if not isinstance(body, dict):
                self._send_json(
                    400,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}},
                )
                return
            reply = _handle_mcp_message(body)
            if reply is None:
                self.send_response(202)
                self._send_cors()
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._send_json(200, reply)
            return

        if not isinstance(body, dict):
            self._send_json(400, {"error": "JSON object required"})
            return

        if path == "/api/magnetics/search":
            self._send_json(200, CAT.search_inductors(body))
            return
        if path == "/api/magnetics/cross-reference":
            if "part" in body and "competitor_part" not in body:
                body["competitor_part"] = body["part"]
            if not str(body.get("competitor_part") or "").strip():
                self._send_json(400, {"error": "missing competitor_part"})
                return
            self._send_json(200, CAT.find_competitor_alternatives(body))
            return
        if path == "/api/magnetics/calculate-dcdc":
            res = CAT.calculate_dcdc_inductor(body)
            self._send_json(200 if "error" not in res else 400, res)
            return

        self._send_json(404, {"error": "not_found"})


def main() -> None:
    ap = argparse.ArgumentParser(description="Volume Source Magnetics Read-Only REST API + Remote MCP Server")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8096)
    args = ap.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), MagneticsHandler)
    sys.stderr.write(
        f"Volume Source Magnetics API + Remote MCP v{VERSION} listening on http://{args.host}:{args.port} "
        f"({len(CAT.parts)} parts, {len(CAT.xrefs)} cross-references)\n"
    )
    httpd.serve_forever()


if __name__ == "__main__":
    main()
