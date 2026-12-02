# Volume Source Magnetics — Open-Source MCP Server & Public Engineering API

Give Claude Desktop, Cursor, Windsurf, Cline, ChatGPT Custom GPTs, or any MCP-compatible engineering AI direct, zero-hallucination parametric access to **1,447 verified magnetic components** from **Volume Source Electronics** ([www.volumesz.com.cn](https://www.volumesz.com.cn)), **812 verified competitor cross-references**, a **DC/DC Buck & Boost inductor sizing calculator**, and our **20-Part Designer Sample Kit**.

- **Zero-install Remote MCP (Streamable HTTP)**: `https://www.volumesz.com.cn/mcp`
- **Public REST API & OpenAPI 3.1 Schema**: `https://www.volumesz.com.cn/api/magnetics/openapi.json`
- **Private Local AI Magnetics Engineer (Web)**: `https://www.volumesz.com.cn/ai/`
- **100% offline stdio mode**: Pure Python 3.9+ stdlib (`server.py` + `catalog_bundle.json`), zero external dependencies, no API keys needed
- **100% live PDF datasheets**: Every part links directly to its verified HTTPS datasheet & product page

## Glama MCP Server Listing

[![volumesource/volumesource-magnetics-mcp MCP server](https://glama.ai/mcp/servers/volumesource/volumesource-magnetics-mcp/badges/score.svg)](https://glama.ai/mcp/servers/volumesource/volumesource-magnetics-mcp)

View this server on [Glama MCP Servers](https://glama.ai/mcp/servers/volumesource/volumesource-magnetics-mcp) to:
- browse the server's tools and check its quality score
- test the server online using [MCP Inspector](https://glama.ai/mcp/inspector)

## Tools Included
1. `search_inductors` — Filter 1,447 parts by inductance (µH), impedance (Ω), Irms, Isat, max DCR (mΩ), L×W×H size (mm), family, or series (`VEPD`, `VENR`, `VERH`, `VE`, `VETKS`, `VETG`, `VECB`, `VECW`, `VEFH`, `VEFW`)
2. `find_competitor_alternatives` — Cross-reference Sumida, Sunlord, Bourns, Coilcraft, TDK, and Würth Elektronik part numbers (812 verified comparisons)
3. `get_part_details` — Full verified parameters, PDF datasheet URL, and product page link
4. `calculate_dcdc_inductor` — Compute Buck/Boost inductance, ripple, Irms, and Ipeak + recommended catalog parts with headroom
5. `get_designer_sample_kit` — List all 20 parts in our bench evaluation kit + direct factory RFQ contact

## Option 1: Zero-Install Remote MCP (Streamable HTTP)
Connect any MCP client that supports remote HTTP servers directly to:

```json
{
  "mcpServers": {
    "volumesource-magnetics": {
      "url": "https://www.volumesz.com.cn/mcp"
    }
  }
}
```

## Option 2: 1-Line Install via PyPI / `uvx` (Claude Desktop / Cursor)
Install with `pip install volumesource-magnetics-mcp` or run directly with `uvx`:

```json
{
  "mcpServers": {
    "volumesource-magnetics": {
      "command": "uvx",
      "args": ["volumesource-magnetics-mcp"]
    }
  }
}
```

Or run locally from source (`server.py` with zero external dependencies):

```json
{
  "mcpServers": {
    "volumesource-magnetics": {
      "command": "python3",
      "args": ["/absolute/path/to/volumesource-magnetics-mcp/server.py"]
    }
  }
}
```

## Option 3: REST API & ChatGPT Custom GPT Actions
- OpenAPI 3.1 schema: `https://www.volumesz.com.cn/api/magnetics/openapi.json`
- Example DC/DC Buck sizing: `GET https://www.volumesz.com.cn/api/magnetics/calculate-dcdc?topology=buck&vin_v=24&vout_v=5&iout_a=3&fsw_khz=500`
- Example cross-reference: `GET https://www.volumesz.com.cn/api/magnetics/cross-reference?part=SWPA4018S100MT`

## Factory Direct Samples & Custom Magnetics
- Private Local AI Magnetics Engineer: https://www.volumesz.com.cn/ai/
- Instant Web BOM Matcher: https://www.volumesz.com.cn/products/bom.html
- Email: `yhp@volumesz.com.cn`
- WhatsApp (Hong Kong Office): `+852 5958 5052`
