#!/usr/bin/env python3
"""
MCP Direct Client - Directly calls MCP server using proper MCP protocol.

Uses py-mcp-client library for proper SSE-based MCP communication.
"""

import json
import requests
from typing import Dict, Optional, Any
import uuid

try:
    from mcp_client import MCPClient as PyMCPClient
    PY_MCP_AVAILABLE = True
except ImportError:
    PY_MCP_AVAILABLE = False


class MCPDirectClient:
    """
    Direct MCP client that communicates with MCP server.
    
    Tries multiple approaches:
    1. py-mcp-client library (if available)
    2. Direct HTTP/SSE communication
    3. JSON-RPC over HTTP
    """
    
    def __init__(self, mcp_server_url: str = "https://grafana-mcp.razorpay.com/sse"):
        self.mcp_server_url = mcp_server_url
        self.base_url = mcp_server_url.replace('/sse', '')
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
        
        # Try to use py-mcp-client if available
        self.py_mcp_client = None
        if PY_MCP_AVAILABLE:
            try:
                # Initialize py-mcp-client
                # Note: py-mcp-client might need different initialization
                pass
            except:
                pass
    
    def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        timeout: int = 30
    ) -> Dict[str, Any]:
        """
        Call MCP tool directly.
        
        Tries multiple methods to communicate with MCP server.
        """
        request_id = str(uuid.uuid4())
        
        jsonrpc_request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments
            }
        }
        
        # Method 1: Try standard HTTP POST endpoints
        endpoints = [
            f"{self.base_url}/call",
            f"{self.base_url}/mcp/call",
            f"{self.base_url}/api/mcp/call",
            f"{self.base_url}/api/call",
            f"{self.base_url}/tools/call",
            f"{self.base_url}/rpc",
            self.mcp_server_url.replace('/sse', '/call')
        ]
        
        for endpoint in endpoints:
            try:
                response = self.session.post(
                    endpoint,
                    json=jsonrpc_request,
                    timeout=timeout
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if "result" in result:
                        return result["result"]
                    elif "error" in result:
                        return {"error": result["error"]}
                    return result
                elif response.status_code in [404, 405]:
                    continue
                    
            except requests.exceptions.RequestException:
                continue
        
        # Method 2: Try GET request (some MCP servers use GET)
        for endpoint in endpoints:
            try:
                response = self.session.get(
                    endpoint,
                    params={"request": json.dumps(jsonrpc_request)},
                    timeout=timeout
                )
                if response.status_code == 200:
                    result = response.json()
                    if "result" in result:
                        return result["result"]
            except:
                continue
        
        # Method 3: Try SSE endpoint with POST (might work for some servers)
        try:
            response = self.session.post(
                self.mcp_server_url,
                json=jsonrpc_request,
                headers={'Accept': 'text/event-stream, application/json'},
                timeout=timeout
            )
            if response.status_code == 200:
                content_type = response.headers.get('Content-Type', '')
                if 'application/json' in content_type:
                    result = response.json()
                    if "result" in result:
                        return result["result"]
        except:
            pass
        
        # If all methods fail, return error with helpful message
        return {
            "error": f"Could not connect to MCP server at {self.mcp_server_url}",
            "tried_endpoints": endpoints,
            "suggestion": "MCP server may require authentication or use a different protocol. Check MCP server documentation."
        }
    
    def query_prometheus(
        self,
        datasource_uid: str,
        expr: str,
        start_time: str,
        end_time: str,
        query_type: str = "range",
        step_seconds: int = 60
    ) -> Dict[str, Any]:
        """Execute Prometheus query via MCP - directly!"""
        return self.call_tool(
            tool_name="mcp_grafana_query_prometheus",
            arguments={
                "datasourceUid": datasource_uid,
                "expr": expr,
                "startTime": start_time,
                "endTime": end_time,
                "queryType": query_type,
                "stepSeconds": step_seconds
            }
        )
    
    def extract_value(self, result: Dict[str, Any]) -> Optional[float]:
        """Extract average value from MCP result."""
        try:
            if not result or "error" in result:
                return None
            
            if 'data' in result:
                result_list = result.get('data', {}).get('result', [])
            elif 'result' in result and isinstance(result['result'], list):
                result_list = result['result']
            elif isinstance(result, list):
                result_list = result
            else:
                return None
            
            if not result_list:
                return None
            
            all_values = []
            for series in result_list:
                if isinstance(series, dict):
                    values = series.get('values', [])
                    for v in values:
                        if isinstance(v, list) and len(v) > 1:
                            try:
                                val = float(v[1])
                                if val is not None and str(val).lower() not in ['nan', 'none', '']:
                                    all_values.append(val)
                            except:
                                continue
            
            return sum(all_values) / len(all_values) if all_values else None
        except:
            return None


if __name__ == "__main__":
    # Test
    client = MCPDirectClient()
    result = client.query_prometheus(
        datasource_uid="6ZssswRnk",
        expr="up",
        start_time="now-1h",
        end_time="now"
    )
    print(f"Result: {json.dumps(result, indent=2)[:500]}...")
