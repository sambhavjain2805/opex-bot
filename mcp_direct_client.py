"""
MCP Direct Client - Connects to MCP server via SSE and executes queries.

This client provides a clean interface to:
1. Connect to MCP server via SSE
2. Execute Prometheus queries
3. Extract and format results
"""

import json
from typing import Dict, Any, Optional, List
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.types import CallToolResult


class MCPDirectClient:
    """
    Direct MCP client that connects via SSE and executes queries.
    
    Usage:
        client = MCPDirectClient("https://grafana-mcp.razorpay.com/sse")
        result = await client.query_prometheus(
            datasource_uid="6ZssswRnk",
            expr="up",
            start_time="now-2h",
            end_time="now",
            query_type="range",
            step_seconds=60
        )
    """
    
    def __init__(self, server_url: str, auth_token: Optional[str] = None):
        self.server_url = server_url
        self.headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}
    
    async def query_prometheus(
        self,
        datasource_uid: str,
        expr: str,
        start_time: str,
        end_time: str = "now",
        query_type: str = "range",
        step_seconds: int = 60
    ) -> Dict[str, Any]:
        """
        Query Prometheus via MCP.
        
        Args:
            datasource_uid: Grafana datasource UID
            expr: PromQL expression
            start_time: Start time (e.g., "now-2h" or RFC3339)
            end_time: End time (default: "now")
            query_type: "instant" or "range"
            step_seconds: Step size in seconds (for range queries)
        
        Returns:
            Dict with query results or error
        """
        try:
            # Connect and get session
            async with sse_client(self.server_url, headers=self.headers) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    
                    # Find query_prometheus tool
                    tools_result = await session.list_tools()
                    query_tool_name = None
                    for tool in tools_result.tools:
                        if tool.name == "query_prometheus":
                            query_tool_name = tool.name
                            break
                    
                    if not query_tool_name:
                        return {"error": "query_prometheus tool not found"}
                    
                    # Prepare query
                    query_params = {
                        "datasourceUid": datasource_uid,
                        "expr": expr,
                        "startTime": start_time,
                        "endTime": end_time,
                        "queryType": query_type
                    }
                    
                    if query_type == "range":
                        query_params["stepSeconds"] = step_seconds
                    
                    # Execute query
                    result: CallToolResult = await session.call_tool(
                        query_tool_name,
                        query_params
                    )
                    
                    # Extract result
                    if result.content and len(result.content) > 0:
                        if hasattr(result.content[0], "text"):
                            try:
                                return json.loads(result.content[0].text)
                            except json.JSONDecodeError:
                                return {"error": f"Invalid JSON response: {result.content[0].text[:200]}"}
                    
                    return {"error": "No content in result"}
                    
        except Exception as e:
            return {"error": f"Query failed: {str(e)}"}
    
    @staticmethod
    def extract_value(result: Dict[str, Any]) -> Optional[float]:
        """
        Extract a single numeric value from Prometheus query result.
        
        For range queries, returns the average of all values.
        For instant queries, returns the single value.
        
        Args:
            result: Result from query_prometheus
        
        Returns:
            Numeric value or None
        """
        if "error" in result:
            return None
        
        if not isinstance(result, list) or len(result) == 0:
            return None
        
        try:
            # Get first time series
            first_series = result[0]
            
            if "values" in first_series:
                # Range query - calculate average
                values = first_series["values"]
                if len(values) == 0:
                    return None
                
                numeric_values = []
                for value_pair in values:
                    if isinstance(value_pair, list) and len(value_pair) >= 2:
                        try:
                            numeric_values.append(float(value_pair[1]))
                        except (ValueError, TypeError):
                            continue
                
                if numeric_values:
                    return sum(numeric_values) / len(numeric_values)
            
            elif "value" in first_series:
                # Instant query - single value
                value_pair = first_series["value"]
                if isinstance(value_pair, list) and len(value_pair) >= 2:
                    try:
                        return float(value_pair[1])
                    except (ValueError, TypeError):
                        pass
            
        except (KeyError, IndexError, TypeError) as e:
            return None
        
        return None
    
    @staticmethod
    def extract_all_series(result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract all time series from Prometheus query result.
        
        Returns a list of series with their labels and values.
        """
        if "error" in result or not isinstance(result, list):
            return []
        
        series_list = []
        for series in result:
            series_data = {
                "metric": series.get("metric", {}),
                "values": series.get("values", []),
                "value": series.get("value", None)
            }
            series_list.append(series_data)
        
        return series_list