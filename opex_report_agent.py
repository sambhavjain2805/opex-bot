#!/usr/bin/env python3
"""
Opex Report Agent - Handles Opex report generation

This agent:
1. Loads metrics from CSV mapping file
2. Matches metrics to Prometheus queries
3. Fetches real data via MCP client
4. Generates CSV reports
"""

import os
import json
import csv
import asyncio
import re
import requests
from typing import Dict, List, Optional, Tuple, Any, Callable
from datetime import datetime
from mcp_direct_client import MCPDirectClient


class OpexReportAgent:
    """
    Agent for generating Opex reports from metric mappings.
    Fetches real data via MCP and generates CSV reports.
    """
    
    def __init__(
        self,
        csv_mapping_file: str = "Autopay meteric mapping - Sheet1.csv",
        query_mapping_file: str = "metric_query_mapping.json",
        datasource_uid: str = "6ZssswRnk",
        mcp_server_url: str = "https://grafana-mcp.razorpay.com/sse",
        auth_token: Optional[str] = None,
        llm_api_key: Optional[str] = None
    ):
        self.csv_mapping_file = csv_mapping_file
        self.query_mapping_file = query_mapping_file
        self.datasource_uid = datasource_uid
        self.mcp_client = MCPDirectClient(mcp_server_url, auth_token=auth_token)
        self.llm_api_key = llm_api_key or os.getenv("OPENAI_API_KEY")
        self.metrics: List[Dict[str, str]] = []
        self.query_mappings: Dict[str, Dict] = {}
        self.load_metrics()
        self.load_query_mappings()
    
    def load_metrics(self):
        """Load metrics from CSV mapping file."""
        if not os.path.exists(self.csv_mapping_file):
            print(f"⚠️  CSV mapping file not found: {self.csv_mapping_file}")
            return
        
        with open(self.csv_mapping_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                self.metrics.append({
                    "Metric Category": row["Metric Category"],
                    "Sub Category": row["Sub Category"],
                    "Metric Name": row["Metric Name"]
                })
        
        print(f"✓ Loaded {len(self.metrics)} metrics from CSV")
    
    def load_query_mappings(self):
        """Load query mappings from JSON file."""
        if not os.path.exists(self.query_mapping_file):
            print(f"⚠️  Query mapping file not found: {self.query_mapping_file}")
            return
        
        with open(self.query_mapping_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Extract autopay metrics
            for metric in data.get("products", {}).get("autopay", []):
                name = metric.get("name", "")
                if name:
                    self.query_mappings[name] = {
                        "query": metric.get("query", ""),
                        "category": metric.get("category", ""),
                        "sub_category": metric.get("sub_category", "")
                    }
        
        print(f"✓ Loaded {len(self.query_mappings)} query mappings")
        # Log available gateway queries for debugging
        gateway_queries = [k for k in self.query_mappings.keys() if 'gateway' in k.lower() or 'Gateway' in k]
        if gateway_queries:
            print(f"   Available Gateway queries: {gateway_queries}")
    
    def extract_gateway_from_metric(self, metric_name: str) -> Optional[str]:
        """Extract gateway name from metric name (e.g., 'upi_icici Initial SR' -> 'upi_icici')."""
        patterns = [
            r'^(upi_\w+)\s+',  # upi_icici, upi_rzpapb, etc.
            r'^(upi_\w+)_',    # upi_icici_Initial_SR
        ]
        
        for pattern in patterns:
            match = re.match(pattern, metric_name)
            if match:
                return match.group(1)
        
        return None
    
    def match_metric_to_query(self, metric_name: str, sub_category: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Match CSV metric name to JSON query mapping.
        Returns: (query_name, gateway_name) or (None, None) if not found.
        """
        print(f"🔍 [MATCH] Matching metric '{metric_name}' (sub_category: '{sub_category}')")
        
        # Direct match first
        if metric_name in self.query_mappings:
            print(f"✅ [MATCH] Direct match found: '{metric_name}'")
            return metric_name, None
        
        # Check for gateway-specific metrics
        gateway = self.extract_gateway_from_metric(metric_name)
        if gateway:
            print(f"🔍 [MATCH] Extracted gateway '{gateway}' from metric '{metric_name}'")
            
            # Try with sub_category context - check both "Gateway-Wise" and "Gateway-wise" formats
            query_candidates = []
            
            if "Initial Collect" in sub_category or "Gateway Initial Collect" in sub_category:
                if "SR" in metric_name:
                    query_candidates = ["Gateway-Wise Initial SR", "Gateway-wise Initial SR"]
                elif "TPS" in metric_name:
                    query_candidates = ["Gateway-Wise Initial Collect TPS", "Gateway-wise Initial Collect TPS"]
            elif "Initial Intent" in sub_category or "Gateway Initial Intent" in sub_category:
                if "SR" in metric_name:
                    query_candidates = ["Gateway-Wise Initial Intent SR", "Gateway-wise Initial Intent SR"]
                elif "TPS" in metric_name:
                    query_candidates = ["Gateway-Wise Initial Intent TPS", "Gateway-wise Initial Intent TPS"]
            elif "Auto" in sub_category or "Gateway Auto" in sub_category:
                if "SR" in metric_name:
                    query_candidates = ["Gateway-Wise Auto SR", "Gateway-wise Auto SR"]
                elif "TPS" in metric_name:
                    query_candidates = ["Gateway-Wise Auto TPS", "Gateway-wise Auto TPS"]
            
            # Try to find matching query (case-insensitive matching)
            for candidate in query_candidates:
                # Direct match
                if candidate in self.query_mappings:
                    print(f"✅ [MATCH] Found query '{candidate}' for metric '{metric_name}'")
                    return candidate, gateway
                
                # Case-insensitive match
                for query_name in self.query_mappings.keys():
                    if query_name.lower() == candidate.lower():
                        print(f"✅ [MATCH] Found query '{query_name}' (case-insensitive) for metric '{metric_name}'")
                        return query_name, gateway
            
            if query_candidates:
                print(f"⚠️  [MATCH] Query candidates {query_candidates} not found in mappings. Available gateway queries: {[k for k in self.query_mappings.keys() if 'gateway' in k.lower()]}")
        
        # Special handling for specific metric patterns
        if "Overall Init SR" in metric_name or metric_name == "Overall Init SR":
            return "Overall Init SR", None
        elif "Overall Auto SR" in metric_name or metric_name == "Overall Auto SR":
            return "Overall Auto SR", None
        elif "Overall Initial Collect SR" in metric_name:
            return "Overall Initial Collect SR", None
        elif "Overall Initial Intent SR" in metric_name:
            return "Overall Initial Intent SR", None
        elif "Initial RPS" in metric_name:
            return "Initial RPS", None
        elif "Auto RPS" in metric_name:
            return "Auto RPS", None
        elif "Coupled Notification SR" in metric_name:
            return "Coupled Notification SR", None
        elif "Decoupled Notification SR" in metric_name:
            return "DeCoupled Notification SR", None
        
        # Handle P99 latency metrics
        if "P99" in metric_name:
            if "Latency UPI ICICI" in sub_category:
                return "LatencyP99 UPI ICICI", None
            elif "Latency UPI RZPAPB" in sub_category:
                return "LatencyP99 UPI RZPAPB", None
            elif "Latency UPI Mindgate" in sub_category:
                return "LatencyP99 UPI MINDGATE", None
        
        # Handle Mandate Management metrics - use Gateway-Wise queries
        if "Mandate" in metric_name:
            if not gateway:
                gateway = self.extract_gateway_from_metric(metric_name)
            
            if "Mandate Created" in metric_name:
                # Mandate Created is already gateway-wise
                return "Mandate Created", gateway if gateway else None
            elif "Mandate Confirmed" in metric_name:
                # Try both formats
                if "Mandate Confirmed Gateway-Wise" in self.query_mappings:
                    return "Mandate Confirmed Gateway-Wise", gateway if gateway else None
                elif "Mandate Confirmed Gateway Wise" in self.query_mappings:
                    return "Mandate Confirmed Gateway Wise", gateway if gateway else None
            elif "Mandate Revoked" in metric_name:
                if "Mandate Revoked Gateway-Wise" in self.query_mappings:
                    return "Mandate Revoked Gateway-Wise", gateway if gateway else None
                elif "Mandate Revoked Gateway Wise" in self.query_mappings:
                    return "Mandate Revoked Gateway Wise", gateway if gateway else None
            elif "Mandate Paused" in metric_name:
                if "Mandate Paused Gateway-Wise" in self.query_mappings:
                    return "Mandate Paused Gateway-Wise", gateway if gateway else None
                elif "Mandate Paused Gateway Wise" in self.query_mappings:
                    return "Mandate Paused Gateway Wise", gateway if gateway else None
            elif "Mandate Rejected" in metric_name:
                return None, None
        
        # Handle Late Authorization metrics - use Gateway-Wise queries
        if "Late Auth" in metric_name:
            if not gateway:
                gateway = self.extract_gateway_from_metric(metric_name)
            
            if "Initial" in metric_name:
                # Try both formats
                if "Initial Late Auth Gateway-Wise" in self.query_mappings:
                    return "Initial Late Auth Gateway-Wise", gateway if gateway else None
                elif "Initial Late Auth Gateway Wise" in self.query_mappings:
                    return "Initial Late Auth Gateway Wise", gateway if gateway else None
            elif "Auto" in metric_name:
                if "Auto Late Auth Gateway-Wise" in self.query_mappings:
                    return "Auto Late Auth Gateway-Wise", gateway if gateway else None
                elif "Auto Late Auth Gateway Wise" in self.query_mappings:
                    return "Auto Late Auth Gateway Wise", gateway if gateway else None
        
        # Handle Payment Counts
        if "Initial Collect Count" in metric_name:
            return "Initial Collect Count", None
        elif "Initial Intent Count" in metric_name:
            return "Initial Intent Count", None
        elif "Auto Count" in metric_name:
            return None, None
        
        print(f"❌ [MATCH] No query mapping found for metric '{metric_name}'")
        return None, None
    
    def date_to_rfc3339(self, date: datetime) -> str:
        """Convert datetime to RFC3339 format."""
        return date.strftime("%Y-%m-%dT%H:%M:%SZ")
    
    def format_metric_value(self, value: float, metric_category: str, metric_name: str) -> str:
        """
        Format metric value based on category and type.
        
        Args:
            value: Numeric value to format
            metric_category: Metric category (Success Rate, Volume, Throughput, Performance)
            metric_name: Metric name for additional context
        
        Returns:
            Formatted value as string
        """
        if value is None:
            return "N/A"
        
        try:
            value = float(value)
        except (ValueError, TypeError):
            return "N/A"
        
        # Success Rate metrics: percentage (round to 2 decimals)
        if metric_category == "Success Rate":
            return f"{round(value, 2)}%"
        
        # Volume metrics: counts (integers, no decimals)
        elif metric_category == "Volume":
            return str(int(round(value)))
        
        # Throughput metrics: rec/s (round to 2 decimals)
        elif metric_category == "Throughput":
            return f"{round(value, 2)} rec/s"
        
        # Performance metrics: latency (round to 2 decimals)
        elif metric_category == "Performance":
            if "P99" in metric_name:
                return f"{round(value, 2)} ms"
            elif "SR" in metric_name:
                return f"{round(value, 2)}%"
            else:
                return f"{round(value, 2)}"
        
        # Default: round to 2 decimals
        else:
            return f"{round(value, 2)}"
    
    def extract_gateway_value_with_llm(self, result: Dict[str, Any], gateway_name: str, is_increase_query: bool = False, is_volume_query: bool = False) -> Optional[float]:
        """
        Use LLM to understand MCP response structure and extract gateway value.
        
        Args:
            result: Prometheus query result (list of time series)
            gateway_name: Gateway name to filter (e.g., "upi_rzpapb", "upi_icici")
            is_increase_query: Whether this is an increase query
            is_volume_query: If True, use total count (last value); if False, use mean/average
        
        Returns:
            Value for the specified gateway or None
        """
        print(f"🤖 [LLM] Extracting gateway value for '{gateway_name}' (is_increase: {is_increase_query}, is_volume: {is_volume_query})")
        
        if not self.llm_api_key:
            print("⚠️  [LLM] No LLM API key, falling back to direct extraction")
            return self.extract_gateway_value(result, gateway_name, is_increase_query, is_volume_query)
        
        if "error" in result:
            print(f"❌ [LLM] Error in result: {result.get('error')}")
            return None
            
        if not isinstance(result, list):
            print(f"❌ [LLM] Result is not a list: {type(result)}")
            return None
        
        if len(result) == 0:
            print("⚠️  [LLM] Result is empty list")
            return None
        
        print(f"📊 [LLM] Analyzing {len(result)} time series for gateway '{gateway_name}'")
        
        # Prepare result structure for LLM analysis
        # Show all series with their gateway labels and value summaries
        result_structure = []
        available_gateways = []
        
        for series in result:
            metric = series.get("metric", {})
            gateway_label = metric.get("gateway", "")
            available_gateways.append(gateway_label)
            
            if "values" in series and len(series["values"]) > 0:
                # Extract all numeric values
                numeric_values = []
                for value_pair in series["values"]:
                    if isinstance(value_pair, list) and len(value_pair) >= 2:
                        try:
                            numeric_values.append(float(value_pair[1]))
                        except (ValueError, TypeError):
                            continue
                
                if numeric_values:
                    result_structure.append({
                        "gateway": gateway_label,
                        "value_count": len(numeric_values),
                        "min_value": min(numeric_values),
                        "max_value": max(numeric_values),
                        "first_value": numeric_values[0],
                        "last_value": numeric_values[-1],
                        "average_value": sum(numeric_values) / len(numeric_values) if numeric_values else None
                    })
        
        print(f"📋 [LLM] Available gateways in result: {list(set(available_gateways))}")
        print(f"🎯 [LLM] Looking for gateway: '{gateway_name}'")
        
        # Log the full result structure for debugging
        print(f"📊 [LLM] Result structure summary: {len(result_structure)} series with data")
        for idx, rs in enumerate(result_structure[:5]):  # Log first 5
            print(f"   Series {idx}: gateway='{rs['gateway']}', avg={rs['average_value']:.2f}, last={rs['last_value']:.2f}")
        
        prompt = f"""You are analyzing Prometheus query results from Grafana MCP. 

The query returned data for multiple gateways. I need to extract the value for gateway: "{gateway_name}"

Available gateways in the result:
{json.dumps(result_structure, indent=2)}

The full result structure is a list of time series objects. Each series has:
- "metric": {{"gateway": "<gateway_name>", ...other labels...}}
- "values": [[timestamp1, value1], [timestamp2, value2], ...]

CRITICAL INSTRUCTIONS:
1. Find the series where the gateway label matches "{gateway_name}" 
   - Match case-insensitively (e.g., "upi_icici" should match "upi_icici", "UPI_ICICI", etc.)
   - Handle exact matches and partial matches
   - The gateway label is in the "metric" object under the "gateway" key
   - Look at the "gateway" field in each series's metric object
2. Once you find the matching gateway series:
   - Extract ALL values from the "values" array
   - Each value is in format [timestamp, numeric_value]
   - Extract the numeric_value (second element) from each [timestamp, value] pair
3. Calculate the final value:
   - {"For VOLUME queries with increase(): SUM all values from the values array (represents total count over the period). For VOLUME queries with irate(): Calculate MEAN/AVERAGE of all values." if is_volume_query else "For all other queries: Calculate MEAN/AVERAGE of all numeric values from the values array"}
4. Return the extracted numeric value

IMPORTANT: 
- The gateway name "{gateway_name}" should match one of the gateways in the "gateway" field
- Make sure to extract the numeric value correctly from the [timestamp, value] pairs
- {"For volume queries with increase(), SUM all values (total count); for volume queries with irate(), calculate MEAN/AVERAGE; for all other queries, calculate the MEAN/AVERAGE of all values" if is_volume_query else "Calculate the MEAN/AVERAGE of all values"}

Respond in JSON format:
{{
    "gateway_found": true/false,
    "matched_gateway": "exact gateway label from metric.gateway that matched",
    "value": <numeric_value_or_null>,
    "calculation_method": "last_value" or "average",
    "reasoning": "brief explanation: which gateway matched, how many values were processed, and how the final value was calculated"
}}

If gateway not found, return:
{{
    "gateway_found": false,
    "value": null,
    "reasoning": "explanation: list the available gateways and why '{gateway_name}' didn't match any of them"
}}"""

        try:
            response = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.llm_api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a data extraction assistant. Analyze Prometheus query results and extract specific gateway values. Always return valid JSON."
                        },
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"}
                },
                timeout=30
            )
            
            if response.status_code == 200:
                content = response.json()["choices"][0]["message"]["content"]
                try:
                    # Remove markdown code blocks if present
                    if "```json" in content:
                        content = content.split("```json")[1].split("```")[0].strip()
                    elif "```" in content:
                        content = content.split("```")[1].split("```")[0].strip()
                    
                    llm_result = json.loads(content)
                    
                    print(f"🤖 [LLM] Response: gateway_found={llm_result.get('gateway_found')}, matched_gateway={llm_result.get('matched_gateway')}, reasoning={llm_result.get('reasoning', 'N/A')}")
                    
                    if llm_result.get("gateway_found") and llm_result.get("value") is not None:
                        extracted_value = llm_result["value"]
                        method = llm_result.get('calculation_method', 'unknown')
                        matched = llm_result.get('matched_gateway', 'unknown')
                        print(f"✅ [LLM] Successfully extracted value for '{gateway_name}': {extracted_value} (matched: '{matched}', method: {method})")
                        return float(extracted_value)
                    else:
                        # LLM couldn't find it, try direct extraction as fallback
                        print(f"⚠️  [LLM] Could not find gateway '{gateway_name}' in LLM analysis. Reasoning: {llm_result.get('reasoning', 'N/A')}")
                        print(f"🔄 [LLM] Falling back to direct extraction...")
                        fallback_value = self.extract_gateway_value(result, gateway_name, is_increase_query, is_volume_query)
                        if fallback_value is not None:
                            print(f"✅ [FALLBACK] Direct extraction succeeded: {fallback_value}")
                        else:
                            print(f"❌ [FALLBACK] Direct extraction also failed for '{gateway_name}'")
                        return fallback_value
                except json.JSONDecodeError as e:
                    print(f"❌ [LLM] JSON decode error: {e}")
                    print(f"🔄 [LLM] Falling back to direct extraction...")
                    return self.extract_gateway_value(result, gateway_name, is_increase_query, is_volume_query)
        except Exception as e:
            print(f"❌ [LLM] Error in LLM gateway extraction: {e}")
            import traceback
            traceback.print_exc()
            print(f"🔄 [LLM] Falling back to direct extraction...")
            return self.extract_gateway_value(result, gateway_name, is_increase_query, is_volume_query)
        
        return None
    
    def extract_gateway_value(self, result: Dict[str, Any], gateway_name: str, is_increase_query: bool = False, is_volume_query: bool = False) -> Optional[float]:
        """
        Extract value for a specific gateway from gateway-wise query result (direct method, no LLM).
        
        Args:
            result: Prometheus query result (list of time series)
            gateway_name: Gateway name to filter (e.g., "upi_rzpapb", "upi_icici")
            is_increase_query: Whether this is an increase query
            is_volume_query: If True, for increase() queries sum all values (total count), 
                           for irate() queries use average; if False, use mean/average
        
        Returns:
            Value for the specified gateway or None
        """
        if "error" in result or not isinstance(result, list):
            return None
        
        gateway_lower = gateway_name.lower()
        
        for series in result:
            metric = series.get("metric", {})
            gateway_label = metric.get("gateway", "").lower()
            
            # Match gateway (case-insensitive, handle variations)
            if gateway_lower == gateway_label or gateway_lower in gateway_label or gateway_label in gateway_lower:
                if "values" in series:
                    values = series["values"]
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
                        # For volume queries with increase(): use last value (total count over full period)
                        # Since we modified the query to use full time range, the last value is the total count
                        # For volume queries with irate(): use average (instantaneous rate)
                        # For all other queries, use mean/average
                        if is_volume_query:
                            if is_increase_query:
                                # For increase() queries with full time range, use last value (total count)
                                # If query was modified to use full range, last value = total count
                                return numeric_values[-1]
                            else:
                                # For irate() queries, use average
                                return sum(numeric_values) / len(numeric_values)
                        else:
                            return sum(numeric_values) / len(numeric_values)
        
        return None
    
    def extract_overall_value_with_llm(self, result: List[Dict[str, Any]], is_increase_query: bool = False, is_volume_query: bool = False) -> Optional[float]:
        """
        Use LLM to understand MCP response structure and extract overall value.
        
        Args:
            result: Prometheus query result (list of time series)
            is_increase_query: Whether this is an increase query
            is_volume_query: If True, use total count (last value); if False, use mean/average
        
        Returns:
            Extracted value or None
        """
        if not self.llm_api_key or not isinstance(result, list) or len(result) == 0:
            return None
        
        # Prepare result summary for LLM
        result_summary = {
            "series_count": len(result),
            "series_info": []
        }
        
        for idx, series in enumerate(result[:5]):  # Limit to first 5 for context
            metric = series.get("metric", {})
            if "values" in series and len(series["values"]) > 0:
                numeric_values = []
                for value_pair in series["values"]:
                    if isinstance(value_pair, list) and len(value_pair) >= 2:
                        try:
                            numeric_values.append(float(value_pair[1]))
                        except (ValueError, TypeError):
                            continue
                
                if numeric_values:
                    result_summary["series_info"].append({
                        "series_index": idx,
                        "labels": dict(metric),
                        "value_count": len(numeric_values),
                        "first_value": numeric_values[0],
                        "last_value": numeric_values[-1],
                        "average": sum(numeric_values) / len(numeric_values)
                    })
        
        prompt = f"""You are analyzing Prometheus query results from Grafana MCP.

The query returned {len(result)} time series. I need to extract the overall value.

Result structure:
{json.dumps(result_summary, indent=2)}

Instructions:
1. The result is a list of time series objects
2. Each series has "metric" (labels) and "values" (array of [timestamp, value] pairs)
3. Calculate the final value:
   - {"For VOLUME queries with increase(): SUM all values from all series (total count over period). For VOLUME queries with irate(): Calculate MEAN/AVERAGE of all values." if is_volume_query else "For all other queries: Calculate MEAN/AVERAGE of all values across all series"}
4. Return the extracted numeric value

Respond in JSON format:
{{
    "value": <numeric_value_or_null>,
    "calculation_method": "last_value" or "mean",
    "reasoning": "brief explanation"
}}"""

        try:
            response = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.llm_api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a data extraction assistant. Analyze Prometheus query results and extract overall values. Always return valid JSON."
                        },
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"}
                },
                timeout=30
            )
            
            if response.status_code == 200:
                content = response.json()["choices"][0]["message"]["content"]
                try:
                    if "```json" in content:
                        content = content.split("```json")[1].split("```")[0].strip()
                    elif "```" in content:
                        content = content.split("```")[1].split("```")[0].strip()
                    
                    llm_result = json.loads(content)
                    if llm_result.get("value") is not None:
                        return float(llm_result["value"])
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            print(f"⚠️  LLM error in overall value extraction: {e}")
        
        return None
    
    async def fetch_metric_value(
        self,
        metric_name: str,
        sub_category: str,
        start_date: datetime,
        end_date: datetime
    ) -> Optional[float]:
        """
        Fetch real metric value via MCP client.
        Returns the metric value or None if not available.
        """
        print(f"\n{'='*70}")
        print(f"📊 [FETCH] Fetching metric: '{metric_name}' (sub_category: '{sub_category}')")
        print(f"📅 [FETCH] Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
        
        # Match metric to query
        query_name, gateway = self.match_metric_to_query(metric_name, sub_category)
        
        if not query_name:
            print(f"❌ [FETCH] No query mapping found for '{metric_name}'")
            return None
            
        if query_name not in self.query_mappings:
            print(f"❌ [FETCH] Query '{query_name}' not found in query mappings")
            print(f"   Available queries: {list(self.query_mappings.keys())[:10]}...")
            return None
        
        print(f"✅ [FETCH] Matched to query: '{query_name}' (gateway: {gateway if gateway else 'N/A'})")
        
        query_data = self.query_mappings[query_name]
        promql_query = query_data["query"]
        original_query = promql_query  # Keep original for reference
        
        print(f"📝 [FETCH] Original query: {promql_query[:100]}...")
        
        # Replace placeholders in queries
        promql_query = promql_query.replace('is_tpv="[[TPV]]"', 'is_tpv=~".*"')
        promql_query = promql_query.replace('is_tpv=\'[[TPV]]\'', 'is_tpv=~".*"')
        promql_query = promql_query.replace('gateway=~"[[gateway]]"', 'gateway=~".*"')
        promql_query = promql_query.replace("gateway=~'[[gateway]]'", 'gateway=~".*"')
        
        # Convert dates to RFC3339 format
        start_time_str = self.date_to_rfc3339(start_date)
        end_time_str = self.date_to_rfc3339(end_date)
        
        # Calculate time range duration for volume queries
        delta = end_date - start_date
        total_seconds = delta.total_seconds()
        total_days = total_seconds / (24 * 3600)
        
        # For volume queries with increase(), modify query to use full time range for total count
        is_increase_query = "increase" in promql_query.lower()
        is_volume_query = query_data.get("category", "").lower() == "volume"
        query_was_modified = False
        
        if is_volume_query and is_increase_query:
            # For volume queries with increase(), modify to use full time range for total count
            # This ensures we get the total count over the entire period, not per-minute increases
            import re
            # Calculate appropriate time range string (add small buffer for accuracy)
            # Add 10% buffer to ensure we capture the full period
            buffered_seconds = int(total_seconds * 1.1)
            buffered_days = buffered_seconds / (24 * 3600)
            
            if buffered_days >= 1:
                time_range_str = f"{int(buffered_days)}d"
            elif buffered_seconds >= 3600:
                time_range_str = f"{int(buffered_seconds / 3600)}h"
            elif buffered_seconds >= 60:
                time_range_str = f"{int(buffered_seconds / 60)}m"
            else:
                time_range_str = f"{int(buffered_seconds)}s"
            
            # Replace [1m], [5m], [15m], etc. with the full time range
            # This changes increase(metric[1m]) to increase(metric[7d]) for total count
            modified_query = re.sub(r'\[(\d+[smhd])\]', f'[{time_range_str}]', promql_query)
            if modified_query != promql_query:
                promql_query = modified_query
                query_was_modified = True
                print(f"📝 [FETCH] Modified volume query to use full time range [{time_range_str}] for total count")
                print(f"📝 [FETCH] Modified query: {promql_query[:150]}...")
        
        print(f"📝 [FETCH] Final query: {promql_query[:100]}...")
        print(f"⏰ [FETCH] Time range: {start_time_str} to {end_time_str}")
        
        # Calculate step size based on date range
        if total_seconds > 30 * 24 * 3600:  # > 30 days
            step_seconds = 3600
        elif total_seconds > 7 * 24 * 3600:  # > 7 days
            step_seconds = 900
        elif total_seconds > 24 * 3600:  # > 1 day
            step_seconds = 300
        else:
            step_seconds = 60
        
        print(f"🔍 [FETCH] Query type: {'increase' if is_increase_query else 'rate'}, step: {step_seconds}s, is_volume: {is_volume_query}")
        
        try:
            print(f"🚀 [FETCH] Executing MCP query...")
            # Execute query via MCP client
            mcp_result = await self.mcp_client.query_prometheus(
                datasource_uid=self.datasource_uid,
                expr=promql_query,
                start_time=start_time_str,
                end_time=end_time_str,
                query_type="range",
                step_seconds=step_seconds
            )
            
            if "error" in mcp_result:
                print(f"❌ [FETCH] MCP query error: {mcp_result.get('error')}")
                return None
            
            if isinstance(mcp_result, list):
                print(f"✅ [FETCH] MCP query returned {len(mcp_result)} time series")
            else:
                print(f"⚠️  [FETCH] MCP query returned unexpected format: {type(mcp_result)}")
                return None
            
            # Extract value based on query type and gateway
            if gateway:
                # For gateway-level metrics, we use Gateway-wise queries which return data for ALL gateways
                # Then we extract the specific gateway value from the result using LLM to understand structure
                # Examples:
                # - "upi_icici Initial SR" -> uses "Gateway-Wise Initial SR" query -> extracts "upi_icici" value
                # - "upi_rzpapb Auto SR" -> uses "Gateway-Wise Auto SR" query -> extracts "upi_rzpapb" value
                print(f"🎯 [FETCH] Extracting gateway-specific value for '{gateway}'")
                value = self.extract_gateway_value_with_llm(mcp_result, gateway, is_increase_query, is_volume_query)
                if value is not None:
                    print(f"✅ [FETCH] Successfully extracted value: {value}")
                else:
                    print(f"❌ [FETCH] Failed to extract value for gateway '{gateway}'")
                return value
            elif "P99" in metric_name and isinstance(mcp_result, list):
                # P99 metrics are count-only, treat like volume metrics
                # Special handling for UPI RZPAPB: use max latency for each flow
                # For other P99 metrics: sum all values (count-based)
                is_rzpapb = "rzpapb" in metric_name.lower() or "rzpapb" in sub_category.lower()
                
                action = None
                if "auth_init" in metric_name.lower():
                    action = "auth_init"
                elif "mandate_revoke" in metric_name.lower():
                    action = "mandate_revoke"
                elif "notify" in metric_name.lower():
                    action = "notify"
                elif "pay_init" in metric_name.lower():
                    action = "pay_init"
                elif "verify" in metric_name.lower():
                    action = "verify"
                
                if is_rzpapb:
                    # For UPI RZPAPB: use max latency for each flow/action
                    print(f"📊 [FETCH] UPI RZPAPB detected - using max latency per flow")
                    flow_max_values = {}  # Track max per flow/action
                    
                    for series in mcp_result:
                        metric_labels = series.get("metric", {})
                        # Extract flow identifier (could be action_config_file_name or action)
                        flow_id = metric_labels.get("action_config_file_name") or metric_labels.get("action") or "default"
                        
                        if "values" in series:
                            values = series["values"]
                            numeric_values = []
                            for value_pair in values:
                                if isinstance(value_pair, list) and len(value_pair) >= 2:
                                    try:
                                        numeric_values.append(float(value_pair[1]))
                                    except (ValueError, TypeError):
                                        continue
                            
                            if numeric_values:
                                # Get max value for this flow
                                flow_max = max(numeric_values)
                                if flow_id not in flow_max_values or flow_max > flow_max_values[flow_id]:
                                    flow_max_values[flow_id] = flow_max
                    
                    if flow_max_values:
                        # Sum all max values from different flows
                        value = sum(flow_max_values.values())
                        print(f"📊 [FETCH] UPI RZPAPB: Found {len(flow_max_values)} flows, max values: {flow_max_values}, total: {value}")
                        return value
                    else:
                        print(f"⚠️  [FETCH] UPI RZPAPB: No flow data found")
                        return None
                
                # For other P99 metrics: sum all values (count-based)
                if action:
                    for series in mcp_result:
                        metric_labels = series.get("metric", {})
                        if metric_labels.get("action") == action:
                            if "values" in series:
                                values = series["values"]
                                numeric_values = []
                                for value_pair in values:
                                    if isinstance(value_pair, list) and len(value_pair) >= 2:
                                        try:
                                            numeric_values.append(float(value_pair[1]))
                                        except (ValueError, TypeError):
                                            continue
                                if numeric_values:
                                    # P99 metrics are count-only: sum all values
                                    value = sum(numeric_values)
                                    return value
                
                # Fallback: collect all values from all series and sum
                all_p99_values = []
                for series in mcp_result:
                    if "values" in series:
                        values = series["values"]
                        for value_pair in values:
                            if isinstance(value_pair, list) and len(value_pair) >= 2:
                                try:
                                    all_p99_values.append(float(value_pair[1]))
                                except (ValueError, TypeError):
                                    continue
                
                if all_p99_values:
                    # P99 metrics are count-only: sum all values
                    value = sum(all_p99_values)
                    return value
                
                return None
            else:
                # Extract overall value - use LLM if available to understand structure
                if self.llm_api_key and isinstance(mcp_result, list) and len(mcp_result) > 0:
                    value = self.extract_overall_value_with_llm(mcp_result, is_increase_query, is_volume_query)
                    if value is not None:
                        return value
                
                # Fallback to direct extraction
                if isinstance(mcp_result, list) and len(mcp_result) > 0:
                    all_values = []
                    for series in mcp_result:
                        if "values" in series:
                            values = series["values"]
                            for value_pair in values:
                                if isinstance(value_pair, list) and len(value_pair) >= 2:
                                    try:
                                        all_values.append(float(value_pair[1]))
                                    except (ValueError, TypeError):
                                        continue
                    
                    if all_values:
                        # For volume queries with increase(): use last value (total count over full period)
                        # Since we modified the query to use full time range, the last value is the total count
                        # For volume queries with irate(): use average (instantaneous rate)
                        # For all other queries, use mean/average
                        if is_volume_query:
                            if is_increase_query:
                                # For increase() queries: check if query uses full time range
                                # If query contains [Xd] or [Xh] where X > 1, it was modified for full period
                                # In that case, use last value (total count over full period)
                                # Otherwise, sum all values as fallback
                                import re
                                time_range_match = re.search(r'\[(\d+)([dhms])\]', promql_query)
                                if time_range_match:
                                    range_value = int(time_range_match.group(1))
                                    range_unit = time_range_match.group(2)
                                    # If range is >= 1 day or >= 2 hours, assume it's a full period query
                                    is_full_period = (range_unit == 'd' and range_value >= 1) or \
                                                    (range_unit == 'h' and range_value >= 2) or \
                                                    (range_unit == 'm' and range_value >= 60)
                                    if is_full_period:
                                        # Query uses full time range, last value = total count
                                        value = all_values[-1]
                                        print(f"📊 [FETCH] Using last value (total count from full period query): {value}")
                                    else:
                                        # Query uses short range, sum all values
                                        value = sum(all_values)
                                        print(f"📊 [FETCH] Summing all values (short range query): {value}")
                                else:
                                    # No time range found, sum all values
                                    value = sum(all_values)
                                    print(f"📊 [FETCH] Summing all values (no range detected): {value}")
                            else:
                                # For irate() queries, use average
                                value = sum(all_values) / len(all_values)
                        else:
                            # Use mean for all non-volume queries
                            value = sum(all_values) / len(all_values)
                        return value
                
                # Fallback to MCPDirectClient extract_value
                value = MCPDirectClient.extract_value(mcp_result)
                return value
            
            return None
            
        except Exception as e:
            print(f"❌ [FETCH] Exception while fetching '{metric_name}': {e}")
            import traceback
            traceback.print_exc()
            return None
        finally:
            print(f"{'='*70}\n")
    
    async def generate_report_async(
        self,
        start_date: datetime,
        end_date: datetime,
        flow_type: str,
        max_concurrent: int = 10,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate Opex report data asynchronously with parallel fetching.
        
        Args:
            start_date: Start date for the report
            end_date: End date for the report
            flow_type: Flow type (Recurring/Non-Recurring)
            max_concurrent: Maximum number of concurrent metric fetches (default: 10)
            progress_callback: Optional callback function(current, total) for progress updates
        
        Returns:
            List of report rows
        """
        print(f"\n{'='*70}")
        print(f"📊 [REPORT] Starting parallel report generation")
        print(f"   Metrics: {len(self.metrics)}")
        print(f"   Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
        print(f"   Flow type: {flow_type}")
        print(f"   Max concurrent: {max_concurrent}")
        print(f"{'='*70}\n")
        
        # Semaphore to limit concurrent requests
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def fetch_with_semaphore(metric, idx):
            """Fetch metric value with semaphore control."""
            async with semaphore:
                metric_name = metric["Metric Name"]
                sub_category = metric["Sub Category"]
                
                print(f"[{idx}/{len(self.metrics)}] Processing: {metric_name}")
                
                # Fetch real data
                value = await self.fetch_metric_value(
                    metric_name,
                    sub_category,
                    start_date,
                    end_date
                )
                
                # Call progress callback if provided
                if progress_callback:
                    progress_callback(idx, len(self.metrics))
                
                if value is None:
                    print(f"❌ [REPORT] Failed to fetch value for '{metric_name}'\n")
                    formatted_value = "N/A"
                    return {
                        "Metric Category": metric["Metric Category"],
                        "Sub Category": sub_category,
                        "Metric Name": metric_name,
                        "Value": formatted_value,
                        "Flow Type": flow_type,
                        "Start Date": start_date.strftime("%Y-%m-%d"),
                        "End Date": end_date.strftime("%Y-%m-%d"),
                        "success": False
                    }
                else:
                    # Format value based on metric category
                    formatted_value = self.format_metric_value(
                        value,
                        metric["Metric Category"],
                        metric_name
                    )
                    print(f"✅ [REPORT] Successfully fetched value for '{metric_name}': {value} -> {formatted_value}\n")
                    return {
                        "Metric Category": metric["Metric Category"],
                        "Sub Category": sub_category,
                        "Metric Name": metric_name,
                        "Value": formatted_value,
                        "Flow Type": flow_type,
                        "Start Date": start_date.strftime("%Y-%m-%d"),
                        "End Date": end_date.strftime("%Y-%m-%d"),
                        "success": True
                    }
        
        # Create all tasks
        tasks = [
            fetch_with_semaphore(metric, idx + 1)
            for idx, metric in enumerate(self.metrics)
        ]
        
        # Execute all tasks in parallel
        print(f"🚀 [REPORT] Starting parallel execution of {len(tasks)} tasks...")
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        report_data = []
        errors = []
        success_count = 0
        
        for result in results:
            if isinstance(result, Exception):
                print(f"❌ [REPORT] Exception in task: {result}")
                errors.append("Unknown")
                report_data.append({
                    "Metric Category": "Unknown",
                    "Sub Category": "Unknown",
                    "Metric Name": "Unknown",
                    "Value": "N/A",
                    "Flow Type": flow_type,
                    "Start Date": start_date.strftime("%Y-%m-%d"),
                    "End Date": end_date.strftime("%Y-%m-%d"),
                    "success": False
                })
            else:
                report_data.append({
                    "Metric Category": result["Metric Category"],
                    "Sub Category": result["Sub Category"],
                    "Metric Name": result["Metric Name"],
                    "Value": result["Value"],
                    "Flow Type": result["Flow Type"],
                    "Start Date": result["Start Date"],
                    "End Date": result["End Date"]
                })
                if result.get("success", False):
                    success_count += 1
                else:
                    errors.append(result["Metric Name"])
        
        print(f"\n{'='*70}")
        print(f"📊 [REPORT] Parallel report generation complete")
        print(f"   ✅ Success: {success_count}/{len(self.metrics)} metrics")
        print(f"   ❌ Failed: {len(errors)}/{len(self.metrics)} metrics")
        if errors:
            print(f"   Failed metrics: {errors[:10]}{'...' if len(errors) > 10 else ''}")
        print(f"{'='*70}\n")
        
        return report_data
    
    def generate_report(
        self,
        start_date: datetime,
        end_date: datetime,
        flow_type: str,
        max_concurrent: int = 10,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate Opex report (synchronous wrapper).
        Returns list of report rows.
        """
        return asyncio.run(
            self.generate_report_async(
                start_date,
                end_date,
                flow_type,
                max_concurrent=max_concurrent,
                progress_callback=progress_callback
            )
        )
    
    def generate_csv(self, report_data: List[Dict[str, Any]], output_file: Optional[str] = None) -> str:
        """
        Generate CSV file from report data.
        Returns CSV content as string.
        """
        import pandas as pd
        
        df = pd.DataFrame(report_data)
        csv_content = df.to_csv(index=False)
        
        if output_file:
            df.to_csv(output_file, index=False)
            print(f"✓ CSV saved to {output_file}")
        
        return csv_content

