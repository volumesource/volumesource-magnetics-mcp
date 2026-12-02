# Volume Source Magnetics — Open-Source MCP Server

Give Claude Desktop, Cursor, Windsurf, Cline, or any MCP-compatible engineering AI direct, zero-hallucination parametric access to **1,447 verified magnetic components** from **Volume Source Electronics** ([www.volumesz.com.cn](https://www.volumesz.com.cn)), **812 verified competitor cross-references**, a **DC/DC Buck & Boost inductor sizing calculator**, and our **20-Part Designer Sample Kit**.

- **Zero dependencies**: Pure Python 3.9+ stdlib (`server.py` + `catalog_bundle.json`)
- **100% offline & fast**: Runs locally via stdio in milliseconds; no API keys needed
- **100% live PDF datasheets**: Every part includes verified direct HTTPS PDF & product links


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

## Quick Setup (Claude Desktop / Cursor)
Add to `claude_desktop_config.json` or `.cursor/mcp.json`:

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

## Factory Direct Samples & Custom Magnetics
- Instant Web BOM Matcher: https://www.volumesz.com.cn/products/bom.html
- Email: `yhp@volumesz.com.cn`
- WhatsApp (Hong Kong Office): `+852 5958 5052`
