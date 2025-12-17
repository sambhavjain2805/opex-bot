#!/usr/bin/env python3
"""
Streamlit UI for Metric Agent

Beautiful, interactive UI for the standalone agent.
"""

import streamlit as st
import json
from datetime import datetime, timedelta
from standalone_agent import StandaloneAgent
import pandas as pd


# Page config
st.set_page_config(
    page_title="Metric Agent",
    page_icon="📊",
    layout="wide"
)

# Title
st.title("📊 Metric Agent")
st.markdown("**Intelligent metric analysis with direct MCP integration**")

# Initialize agent
@st.cache_resource
def get_agent():
    """Get cached agent instance."""
    api_key = st.secrets.get("OPENAI_API_KEY", None) if hasattr(st, 'secrets') else None
    return StandaloneAgent(llm_api_key=api_key)

# Sidebar
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # API Key input
    api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        help="Enter your OpenAI API key for LLM understanding"
    )
    
    if api_key:
        st.session_state['api_key'] = api_key
    
    st.divider()
    
    # Time range preset
    st.subheader("⏱️ Time Range")
    time_preset = st.selectbox(
        "Preset",
        ["Last 1 hour", "Last 6 hours", "Last 24 hours", "Last 7 days", "Custom"]
    )
    
    if time_preset == "Custom":
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("Start Date")
        with col2:
            end_date = st.date_input("End Date")
    else:
        start_date = None
        end_date = None
    
    st.divider()
    
    # Loaded metrics info
    agent = get_agent()
    st.metric("Loaded Metrics", len(agent.metrics))

# Main area
st.header("💬 Ask About Metrics")

# Query input
user_query = st.text_input(
    "Enter your query",
    placeholder="e.g., 'Show me overall success rate' or 'What's the gateway-wise initial SR?'",
    key="query_input"
)

# Execute button
if st.button("🚀 Execute Query", type="primary", use_container_width=True):
    if not user_query:
        st.warning("Please enter a query")
    else:
        # Get agent with API key
        agent = StandaloneAgent(llm_api_key=st.session_state.get('api_key'))
        
        # Show progress
        with st.spinner("Processing query..."):
            result = agent.process_query(user_query)
        
        # Display results
        if result.get("results"):
            st.success(f"✅ Found {len(result['results'])} result(s)")
            
            # Results table
            df = pd.DataFrame(result["results"])
            st.dataframe(
                df[["metric_name", "category", "sub_category", "formatted"]],
                use_container_width=True,
                hide_index=True
            )
            
            # Metrics cards
            st.subheader("📈 Metrics")
            cols = st.columns(min(3, len(result["results"])))
            
            for idx, r in enumerate(result["results"]):
                with cols[idx % len(cols)]:
                    st.metric(
                        label=r["metric_name"],
                        value=r["formatted"],
                        delta=None
                    )
            
            # Time range info
            with st.expander("ℹ️ Query Details"):
                st.json({
                    "query": result["query"],
                    "time_range": result["time_range"],
                    "metrics_found": len(result["results"])
                })
        else:
            st.error("No results found")

# Example queries
st.divider()
st.subheader("💡 Example Queries")

examples = [
    "Show me overall init success rate",
    "What's the gateway-wise initial SR?",
    "Get overall auto success rate for last 24 hours",
    "Show me initial collect success rate"
]

for example in examples:
    if st.button(f"📝 {example}", key=f"example_{example}", use_container_width=True):
        st.session_state['query_input'] = example
        st.rerun()

# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: #666;'>
    <small>Powered by LLM + MCP Direct Integration | No AI Assistant Dependency</small>
</div>
""", unsafe_allow_html=True)

