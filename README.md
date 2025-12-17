# Metric Agent - Standalone with Streamlit UI

**Independent agent with direct MCP calls + Beautiful Streamlit UI**

## Overview

This agent:
- ✅ **Works independently** - No AI assistant dependency
- ✅ **Direct MCP calls** - Tries multiple methods to communicate with MCP server
- ✅ **Streamlit UI** - Beautiful, interactive web interface
- ✅ **LLM integration** - Understands natural language queries

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run Streamlit UI (Recommended)

**Use Python module (works even if streamlit command not in PATH):**
```bash
python3 -m streamlit run app.py
```

Or use the helper script:
```bash
./run_streamlit.sh
```

**Note:** If you get "command not found: streamlit", use `python3 -m streamlit` instead.

Then open your browser to `http://localhost:8501`

### 3. Or Use Command Line

```bash
# Set API key (optional, for LLM understanding)
export OPENAI_API_KEY="your-key"

# Run agent
python standalone_agent.py --query "show me overall success rate"
```

## Streamlit UI Features

- 💬 **Natural language queries** - Just type your question
- 📊 **Interactive results** - Beautiful tables and metrics cards
- ⚙️ **Configuration sidebar** - Time range, API key settings
- 💡 **Example queries** - Click to try
- 📈 **Visual metrics** - Dataframes and metric cards
- 🔄 **Real-time updates** - See results instantly

## Architecture

```
User (Streamlit UI / CLI)
    ↓
Standalone Agent
    ↓
MCP Direct Client
    ↓ (Tries multiple methods)
MCP Server
    ↓
Results
```

**No AI assistant dependency!** Everything works independently.

## Files

- `app.py` - **Streamlit UI** (run with `streamlit run app.py`)
- `standalone_agent.py` - Standalone agent (no AI assistant needed)
- `mcp_direct_client.py` - Direct MCP client (tries multiple methods)
- `metric_query_mapping.json` - Your metrics
- `mcpDetails.json` - MCP server config
- `run_streamlit.sh` - Helper script to run UI

## MCP Direct Calls

The agent tries multiple methods to communicate with MCP server:

1. **HTTP POST** to various endpoints (`/call`, `/mcp/call`, `/api/mcp/call`, etc.)
2. **HTTP GET** with query parameters
3. **SSE endpoint** with POST (if supported)

```python
from mcp_direct_client import MCPDirectClient

client = MCPDirectClient()
result = client.query_prometheus(
    datasource_uid="6ZssswRnk",
    expr="your_promql_query",
    start_time="now-1h",
    end_time="now"
)
```

**Note**: If direct calls fail, it may be because:
- MCP server requires authentication
- MCP server uses a different protocol
- MCP server needs specific headers

The agent will show helpful error messages.

## Streamlit UI Usage

1. **Start the app:**
   ```bash
   streamlit run app.py
   ```

2. **Enter your query:**
   - "Show me overall success rate"
   - "What's the gateway-wise initial SR?"
   - "Get auto success rate for last 24 hours"

3. **View results:**
   - Interactive tables
   - Metric cards
   - Query details

4. **Configure:**
   - Set OpenAI API key in sidebar (optional)
   - Select time range preset
   - View loaded metrics count

## Configuration

### MCP Server

Edit `mcpDetails.json`:
```json
{
    "mcpServers": {
        "grafana": {
            "type": "sse",
            "url": "https://grafana-mcp.razorpay.com/sse"
        }
    }
}
```

### OpenAI API Key (Optional)

For LLM understanding, set in Streamlit UI sidebar or:
```bash
export OPENAI_API_KEY="your-key"
```

## Troubleshooting

### MCP Connection Issues

If direct MCP calls fail:
1. Check MCP server is accessible
2. Verify URL in `mcpDetails.json`
3. Check if server requires authentication
4. Review MCP server documentation for correct endpoint

The agent tries multiple endpoints automatically and shows which ones were tried.

### Streamlit Issues

- Ensure Streamlit is installed: `pip install streamlit`
- Check port 8501 is available
- View logs in terminal

## Why Independent?

**Previous approach:**
- Agent → AI assistant → MCP tools
- Dependent on AI assistant

**New approach:**
- Agent → MCP Direct Client → MCP Server
- **Fully independent!**

The agent tries multiple methods to call MCP directly. If your MCP server requires authentication or uses a different protocol, you may need to configure it in `mcp_direct_client.py`.

## Summary

✅ **Standalone** - No AI assistant dependency  
✅ **Direct MCP calls** - Tries multiple methods  
✅ **Streamlit UI** - Beautiful, interactive interface  
✅ **LLM integration** - Natural language understanding  
✅ **Production ready** - Works independently!

Run `streamlit run app.py` and enjoy your metric agent!
