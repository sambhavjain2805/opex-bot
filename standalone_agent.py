#!/usr/bin/env python3
"""
Standalone Agent - Works independently, no AI assistant dependency!

This agent:
1. Uses LLM to understand queries
2. Directly calls MCP tools (no AI assistant needed)
3. Processes and returns results
"""

import os
import json
import asyncio
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from mcp_direct_client import MCPDirectClient


class StandaloneAgent:
    """
    Standalone agent that works independently.
    No dependency on AI assistant - directly calls MCP tools!
    """
    
    def __init__(
        self,
        mapping_file: str = "metric_query_mapping.json",
        datasource_uid: str = "6ZssswRnk",
        mcp_server_url: str = "https://grafana-mcp.razorpay.com/sse",
        llm_api_key: Optional[str] = None
    ):
        self.mapping_file = mapping_file
        self.datasource_uid = datasource_uid
        self.mcp_client = MCPDirectClient(mcp_server_url)
        self.llm_api_key = llm_api_key or os.getenv("OPENAI_API_KEY")
        self.metrics: Dict[str, Dict] = {}
        self.load_metrics()
    
    def load_metrics(self):
        """Load metrics from mapping file."""
        if not os.path.exists(self.mapping_file):
            print(f"⚠️  Mapping file not found: {self.mapping_file}")
            return
        
        with open(self.mapping_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for product_name, products in data.get("products", {}).items():
            if isinstance(products, list):
                for metric in products:
                    name = metric.get("name", "")
                    if name:
                        self.metrics[name] = {
                            "query": metric.get("query", ""),
                            "category": metric.get("category", ""),
                            "sub_category": metric.get("sub_category", "")
                        }
            elif isinstance(products, dict):
                for metric_list in products.values():
                    if isinstance(metric_list, list):
                        for metric in metric_list:
                            name = metric.get("name", "")
                            if name:
                                self.metrics[name] = {
                                    "query": metric.get("query", ""),
                                    "category": metric.get("category", ""),
                                    "sub_category": metric.get("sub_category", "")
                                }
        
        print(f"✓ Loaded {len(self.metrics)} metrics")
    
    def understand_query(self, user_query: str) -> Dict[str, Any]:
        """Use LLM to understand query and select metrics."""
        if not self.llm_api_key:
            # Fallback: simple keyword matching
            return self._simple_matching(user_query)
        
        # Organize metrics by type for better understanding
        overall_metrics = []
        gateway_metrics = []
        
        for name, data in self.metrics.items():
            if "Gateway" in name or "gateway" in data.get("sub_category", "").lower():
                gateway_metrics.append(f"- {name}: {data['category']} / {data['sub_category']}")
            else:
                overall_metrics.append(f"- {name}: {data['category']} / {data['sub_category']}")
        
        metrics_list = "\n".join(overall_metrics + gateway_metrics)
        
        # Organize metrics by category for better filtering
        metrics_by_category = {
            "Success Rate": [],
            "Volume": [],
            "Throughput": [],
            "Performance": []
        }
        
        for name, data in self.metrics.items():
            category = data.get("category", "")
            if category in metrics_by_category:
                if "Gateway" in name or "gateway" in data.get("sub_category", "").lower():
                    metrics_by_category[category].append(f"- {name}: {data['category']} / {data['sub_category']}")
                else:
                    metrics_by_category[category].append(f"- {name}: {data['category']} / {data['sub_category']}")
        
        prompt = f"""You are a metric analysis assistant. Analyze the user query and identify:

1. **Metric Category** (CRITICAL - only select metrics from ONE category):
   - "SR", "success rate", "success" → ONLY Success Rate metrics
   - "volume", "count", "mandate created", "mandate confirmed", "late auth" → ONLY Volume metrics
   - "RPS", "TPS", "throughput" → ONLY Throughput metrics
   - "latency", "P99", "performance" → ONLY Performance metrics
   - If category is unclear, default to Success Rate for "SR" queries

2. **Metric Type**: 
   - If query mentions "gateway", "gateway-wise", or a specific gateway name (like "upi_rzpapb"), use GATEWAY-WISE metrics
   - If query mentions "overall" or no gateway, use OVERALL metrics
   - Match the transaction type: "init", "initial", "auto", "collect", "intent"

3. **Time Range**: Extract from phrases like "last 1hr", "last 2 hours", "last 24 hours", etc.

4. **Gateway Name**: If a specific gateway is mentioned (e.g., "upi_rzpapb"), extract it

User query: "{user_query}"

Available metrics by category:
SUCCESS RATE METRICS:
{chr(10).join(metrics_by_category.get("Success Rate", []))}

VOLUME METRICS:
{chr(10).join(metrics_by_category.get("Volume", []))}

THROUGHPUT METRICS:
{chr(10).join(metrics_by_category.get("Throughput", []))}

PERFORMANCE METRICS:
{chr(10).join(metrics_by_category.get("Performance", []))}

CRITICAL RULES:
- **CATEGORY FILTERING**: If query mentions "SR" or "success rate", ONLY return Success Rate metrics. DO NOT return Volume, Throughput, or Performance metrics.
- **CATEGORY FILTERING**: If query mentions "volume", "count", "mandate", or "late auth", ONLY return Volume metrics.
- **CATEGORY FILTERING**: If query mentions "RPS" or "TPS", ONLY return Throughput metrics.
- **CATEGORY FILTERING**: If query mentions "latency" or "P99", ONLY return Performance metrics.
- "gateway" or specific gateway name → use Gateway-wise metrics
- "overall" or no gateway mention → use Overall metrics
- "auto" → match Auto SR metrics (if Success Rate category)
- "init" or "initial" → match Init/Initial metrics
- "collect" → match Collect metrics
- "intent" → match Intent metrics

Respond in JSON format:
{{
    "metrics": ["exact_metric_name_from_list"],
    "time_range": {{"type": "hours", "value": 1}},
    "gateway": "gateway_name_or_null"
}}

Example for "show me auto SR for upi_rzpapb gateway":
{{
    "metrics": ["Gateway-Wise Auto SR"],
    "time_range": {{"type": "hours", "value": 1}},
    "gateway": "upi_rzpapb"
}}

Example for "show me mandate confirmed for upi_rzpapb":
{{
    "metrics": ["Mandate Confirmed Gateway-Wise"],
    "time_range": {{"type": "hours", "value": 1}},
    "gateway": "upi_rzpapb"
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
                            "content": "You are a precise metric analysis assistant. Always select the EXACT metric name from the provided list. Pay close attention to gateway vs overall metrics."
                        },
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,  # Lower temperature for more consistent results
                    "response_format": {"type": "json_object"}  # Force JSON response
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
                    
                    result = json.loads(content)
                    
                    # Validate metrics exist
                    validated_metrics = []
                    for metric in result.get("metrics", []):
                        if metric in self.metrics:
                            validated_metrics.append(metric)
                        else:
                            # Try fuzzy matching
                            for name in self.metrics.keys():
                                if metric.lower() in name.lower() or name.lower() in metric.lower():
                                    validated_metrics.append(name)
                                    break
                    
                    if not validated_metrics:
                        # Fallback to simple matching
                        return self._simple_matching(user_query)
                    
                    result["metrics"] = validated_metrics
                    return result
                except json.JSONDecodeError as e:
                    print(f"⚠️  JSON parse error: {e}")
                    return self._simple_matching(user_query)
        
        except Exception as e:
            print(f"⚠️  LLM error: {e}")
        
        return self._simple_matching(user_query)
    
    def _simple_matching(self, query: str) -> Dict[str, Any]:
        """Simple keyword matching fallback with gateway detection and category filtering."""
        query_lower = query.lower()
        selected = []
        gateway = None
        
        # Extract time range
        time_hours = 1
        if "1hr" in query_lower or "1 hour" in query_lower:
            time_hours = 1
        elif "2hr" in query_lower or "2 hour" in query_lower:
            time_hours = 2
        elif "6hr" in query_lower or "6 hour" in query_lower:
            time_hours = 6
        elif "24hr" in query_lower or "24 hour" in query_lower or "1 day" in query_lower:
            time_hours = 24
        elif "7 day" in query_lower or "week" in query_lower:
            time_hours = 168
        
        # Detect category from query (CRITICAL for filtering)
        target_category = None
        if "sr" in query_lower or "success rate" in query_lower or "success" in query_lower:
            target_category = "Success Rate"
        elif "volume" in query_lower or "count" in query_lower or "mandate" in query_lower or "late auth" in query_lower:
            target_category = "Volume"
        elif "rps" in query_lower or "tps" in query_lower or "throughput" in query_lower:
            target_category = "Throughput"
        elif "latency" in query_lower or "p99" in query_lower or "performance" in query_lower:
            target_category = "Performance"
        
        # Detect gateway mention
        has_gateway = "gateway" in query_lower or "gateway-wise" in query_lower
        
        # Try to extract gateway name (common patterns)
        # Look for patterns like "upi_rzpapb gateway" or "gateway upi_rzpapb"
        import re
        # Match gateway names that typically have underscores or are alphanumeric with underscores
        gateway_patterns = [
            r'(\w+_\w+)\s+gateway',  # "upi_rzpapb gateway"
            r'gateway\s+(\w+_\w+)',  # "gateway upi_rzpapb"
            r'for\s+(\w+_\w+)\s+gateway',  # "for upi_rzpapb gateway"
            r'gateway\s+(\w+_\w+)',  # "gateway upi_rzpapb"
        ]
        
        gateway = None
        for pattern in gateway_patterns:
            gateway_match = re.search(pattern, query_lower)
            if gateway_match:
                potential_gateway = gateway_match.group(1)
                # Filter out common words that aren't gateway names
                if potential_gateway and potential_gateway not in ['the', 'a', 'an', 'for', 'is', 'are', 'was', 'were']:
                    gateway = potential_gateway
                    break
        
        # Match metrics based on keywords
        for name, data in self.metrics.items():
            name_lower = name.lower()
            sub_cat_lower = data.get("sub_category", "").lower()
            category = data.get("category", "")
            
            # CRITICAL: Filter by category first
            if target_category and category != target_category:
                continue  # Skip metrics that don't match the target category
            
            # Check if gateway metric is needed
            if has_gateway or gateway:
                if "gateway" not in name_lower and "gateway" not in sub_cat_lower:
                    continue  # Skip overall metrics if gateway is mentioned
            else:
                if "gateway" in name_lower or "gateway" in sub_cat_lower:
                    continue  # Skip gateway metrics if no gateway mentioned
            
            # Match transaction type
            if "auto" in query_lower and "auto" in name_lower:
                selected.append(name)
            elif ("init" in query_lower or "initial" in query_lower) and ("init" in name_lower or "initial" in name_lower):
                if "collect" in query_lower and "collect" in name_lower:
                    selected.append(name)
                elif "intent" in query_lower and "intent" in name_lower:
                    selected.append(name)
                elif "collect" not in query_lower and "intent" not in query_lower:
                    # General init query
                    if "collect" not in name_lower and "intent" not in name_lower:
                        selected.append(name)
            elif "collect" in query_lower and "collect" in name_lower:
                selected.append(name)
            elif "intent" in query_lower and "intent" in name_lower:
                selected.append(name)
            elif "mandate" in query_lower and "mandate" in name_lower:
                selected.append(name)
            elif "late auth" in query_lower and "late auth" in name_lower:
                selected.append(name)
        
        # If no matches, try broader matching (but still respect category)
        if not selected:
            for name, data in self.metrics.items():
                if target_category and data.get("category", "") != target_category:
                    continue
                if any(word in query_lower for word in name.lower().split()):
                    selected.append(name)
        
        return {
            "metrics": selected[:3] if selected else list(self.metrics.keys())[:1],
            "time_range": {"type": "hours", "value": time_hours},
            "gateway": gateway
        }
    
    def _extract_gateway_value(self, result: Dict[str, Any], gateway_name: str, is_increase_query: bool = False, is_volume_query: bool = False) -> Optional[float]:
        """
        Extract value for a specific gateway from gateway-wise query result.
        
        Args:
            result: Prometheus query result (list of time series)
            gateway_name: Gateway name to filter (e.g., "upi_rzpapb")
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
                # Extract values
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
                        # For volume queries with increase(): sum all values (total count)
                        # For volume queries with irate(): use average (instantaneous rate)
                        # For all other queries, use mean/average
                        if is_volume_query:
                            if is_increase_query:
                                # For increase() queries, sum all values to get total count
                                return sum(numeric_values)
                            else:
                                # For irate() queries, use average
                                return sum(numeric_values) / len(numeric_values)
                        else:
                            return sum(numeric_values) / len(numeric_values)
        
        return None
    
    async def process_query(self, user_query: str) -> Dict[str, Any]:
        """
        Process query: understand, execute MCP tools directly, return results.
        NO AI ASSISTANT DEPENDENCY!
        """
        print(f"\n📝 Query: {user_query}")
        print("="*70)
        
        # Step 1: Understand query
        print("\n🤖 Understanding query...")
        llm_result = self.understand_query(user_query)
        selected_metrics = llm_result.get("metrics", [])
        time_range = llm_result.get("time_range", {"type": "hours", "value": 1})
        gateway_filter = llm_result.get("gateway")
        
        print(f"✓ Selected: {selected_metrics}")
        if gateway_filter:
            print(f"✓ Gateway filter: {gateway_filter}")
        print(f"✓ Time range: {time_range['value']} {time_range['type']}")
        
        # Step 2: Calculate time range
        if time_range["type"] == "hours":
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=time_range["value"])
        else:
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=1)
        
        # Use relative time format for better compatibility
        start_time_str = f"now-{time_range['value']}h" if time_range["type"] == "hours" else "now-1h"
        end_time_str = "now"
        step_seconds = 60
        
        # Step 3: Execute MCP tools DIRECTLY (no AI assistant!)
        print(f"\n🔗 Executing MCP tools directly...")
        results = []
        
        for metric_name in selected_metrics:
            if metric_name not in self.metrics:
                continue
            
            metric_data = self.metrics[metric_name]
            print(f"  [{metric_name}]...", end=" ", flush=True)
            
            try:
                # DIRECT MCP CALL - no AI assistant needed!
                mcp_result = await self.mcp_client.query_prometheus(
                    datasource_uid=self.datasource_uid,
                    expr=metric_data["query"],
                    start_time=start_time_str,
                    end_time=end_time_str,
                    query_type="range",
                    step_seconds=step_seconds
                )
                
                if "error" in mcp_result:
                    error_msg = mcp_result.get('error', 'Unknown error')
                    print(f"❌ {error_msg}")
                    value = None
                else:
                    # Determine query type and category
                    promql_query = metric_data["query"]
                    is_increase_query = "increase" in promql_query.lower()
                    is_volume_query = metric_data.get("category", "").lower() == "volume"
                    category = metric_data.get("category", "")
                    
                    # Check if this is a gateway-wise metric and we have a gateway filter
                    if gateway_filter and ("Gateway" in metric_name or "gateway" in metric_data.get("sub_category", "").lower()):
                        # Extract value for specific gateway
                        gateway_value = self._extract_gateway_value(mcp_result, gateway_filter, is_increase_query, is_volume_query)
                        if gateway_value is not None:
                            value = gateway_value
                            # Format based on category
                            if category == "Success Rate":
                                print(f"✅ {value:.2f}% (gateway: {gateway_filter})")
                            elif category == "Volume":
                                print(f"✅ {int(value)} (gateway: {gateway_filter})")
                            elif category == "Throughput":
                                print(f"✅ {value:.2f} rec/s (gateway: {gateway_filter})")
                            else:
                                print(f"✅ {value:.2f} (gateway: {gateway_filter})")
                        else:
                            print(f"⚠️  No data for gateway: {gateway_filter}")
                            value = None
                    else:
                        # Overall metric or no gateway filter
                        # For volume queries with increase(), need to sum all values
                        if is_volume_query and is_increase_query:
                            # Extract and sum all values for volume increase queries
                            if isinstance(mcp_result, list) and len(mcp_result) > 0:
                                all_values = []
                                for series in mcp_result:
                                    if "values" in series:
                                        for value_pair in series["values"]:
                                            if isinstance(value_pair, list) and len(value_pair) >= 2:
                                                try:
                                                    all_values.append(float(value_pair[1]))
                                                except (ValueError, TypeError):
                                                    continue
                                if all_values:
                                    value = sum(all_values)
                                else:
                                    value = MCPDirectClient.extract_value(mcp_result)
                            else:
                                value = MCPDirectClient.extract_value(mcp_result)
                        else:
                            value = MCPDirectClient.extract_value(mcp_result)
                        
                        if value is not None:
                            # Format based on category
                            if category == "Success Rate":
                                print(f"✅ {value:.2f}%")
                            elif category == "Volume":
                                print(f"✅ {int(value)}")
                            elif category == "Throughput":
                                print(f"✅ {value:.2f} rec/s")
                            else:
                                print(f"✅ {value:.2f}")
                        else:
                            print("⚠️  No data")
                            value = None
                
                # Format value based on category
                category = metric_data.get("category", "")
                if value is not None:
                    if category == "Success Rate":
                        formatted = f"{value:.2f}%"
                    elif category == "Volume":
                        formatted = str(int(value))
                    elif category == "Throughput":
                        formatted = f"{value:.2f} rec/s"
                    else:
                        formatted = f"{value:.2f}"
                else:
                    formatted = "N/A"
                
                results.append({
                    "metric_name": metric_name,
                    "category": metric_data["category"],
                    "sub_category": metric_data["sub_category"],
                    "value": value,
                    "formatted": formatted,
                    "gateway": gateway_filter if gateway_filter else None,
                    "raw_result": mcp_result  # Include raw result for debugging
                })
                
            except Exception as e:
                print(f"❌ Error: {e}")
                import traceback
                traceback.print_exc()
                results.append({
                    "metric_name": metric_name,
                    "category": metric_data["category"],
                    "sub_category": metric_data["sub_category"],
                    "value": None,
                    "formatted": "N/A",
                    "error": str(e)
                })
        
        return {
            "query": user_query,
            "results": results,
            "time_range": {"start": start_time_str, "end": end_time_str}
        }
    
    def process_query_sync(self, user_query: str) -> Dict[str, Any]:
        """
        Synchronous wrapper for process_query.
        Use this when calling from synchronous code (e.g., Streamlit).
        """
        return asyncio.run(self.process_query(user_query))


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Standalone Agent")
    parser.add_argument("--query", type=str, required=True, help="User query")
    parser.add_argument("--api-key", type=str, help="OpenAI API key")
    
    args = parser.parse_args()
    
    agent = StandaloneAgent(llm_api_key=args.api_key)
    result = asyncio.run(agent.process_query(args.query))
    
    print("\n" + "="*70)
    print("Results:")
    print("="*70)
    for r in result["results"]:
        print(f"  {r['metric_name']}: {r['formatted']}")
    print("="*70)

