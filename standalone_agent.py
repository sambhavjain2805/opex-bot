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
        
        metrics_list = "\n".join([
            f"- {name}: {data['category']} / {data['sub_category']}"
            for name, data in self.metrics.items()
        ])
        
        prompt = f"""User asked: "{user_query}"

Available metrics:
{metrics_list}

Identify which metric(s) the user wants and the time range.
Respond in JSON:
{{
    "metrics": ["metric_name1", "metric_name2"],
    "time_range": {{"type": "hours", "value": 1}}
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
                        {"role": "system", "content": "You are a metric analysis assistant."},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.3
                },
                timeout=30
            )
            
            if response.status_code == 200:
                content = response.json()["choices"][0]["message"]["content"]
                try:
                    if "```json" in content:
                        content = content.split("```json")[1].split("```")[0].strip()
                    return json.loads(content)
                except:
                    return self._simple_matching(user_query)
        
        except:
            pass
        
        return self._simple_matching(user_query)
    
    def _simple_matching(self, query: str) -> Dict[str, Any]:
        """Simple keyword matching fallback."""
        query_lower = query.lower()
        selected = []
        
        for name in self.metrics.keys():
            if any(word in query_lower for word in name.lower().split()):
                selected.append(name)
        
        return {
            "metrics": selected[:3] if selected else list(self.metrics.keys())[:1],
            "time_range": {"type": "hours", "value": 1}
        }
    
    def process_query(self, user_query: str) -> Dict[str, Any]:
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
        
        print(f"✓ Selected: {selected_metrics}")
        
        # Step 2: Calculate time range
        if time_range["type"] == "hours":
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=time_range["value"])
        else:
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=1)
        
        start_rfc = start_time.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_rfc = end_time.strftime("%Y-%m-%dT%H:%M:%SZ")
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
                mcp_result = self.mcp_client.query_prometheus(
                    datasource_uid=self.datasource_uid,
                    expr=metric_data["query"],
                    start_time=start_rfc,
                    end_time=end_rfc,
                    query_type="range",
                    step_seconds=step_seconds
                )
                
                if "error" in mcp_result:
                    error_msg = mcp_result.get('error', 'Unknown error')
                    print(f"❌ {error_msg}")
                    # Note: MCP server may need authentication or different protocol
                    value = None
                else:
                    value = self.mcp_client.extract_value(mcp_result)
                    if value is not None:
                        print(f"✅ {value:.2f}%")
                    else:
                        print("⚠️  No data")
                        value = None
                
                results.append({
                    "metric_name": metric_name,
                    "category": metric_data["category"],
                    "sub_category": metric_data["sub_category"],
                    "value": value,
                    "formatted": f"{value:.2f}%" if value else "N/A"
                })
                
            except Exception as e:
                print(f"❌ Error: {e}")
                results.append({
                    "metric_name": metric_name,
                    "category": metric_data["category"],
                    "sub_category": metric_data["sub_category"],
                    "value": None,
                    "formatted": "N/A"
                })
        
        return {
            "query": user_query,
            "results": results,
            "time_range": {"start": start_rfc, "end": end_rfc}
        }


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Standalone Agent")
    parser.add_argument("--query", type=str, required=True, help="User query")
    parser.add_argument("--api-key", type=str, help="OpenAI API key")
    
    args = parser.parse_args()
    
    agent = StandaloneAgent(llm_api_key=args.api_key)
    result = agent.process_query(args.query)
    
    print("\n" + "="*70)
    print("Results:")
    print("="*70)
    for r in result["results"]:
        print(f"  {r['metric_name']}: {r['formatted']}")
    print("="*70)

