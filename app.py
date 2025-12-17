#!/usr/bin/env python3
"""
Streamlit UI for Metric Agent

Beautiful, interactive UI for the standalone agent.
"""

import streamlit as st
from standalone_agent import StandaloneAgent
from opex_report_agent import OpexReportAgent
import pandas as pd
import os
from datetime import datetime, timedelta


# Page config
st.set_page_config(
    page_title="Metric Agent",
    page_icon="📊",
    layout="wide"
)

# Title
st.title("📊 Metric Agent")
st.markdown("**Intelligent metric analysis with direct MCP integration**")

# Get MCP client configuration from environment or defaults
def get_mcp_config():
    """Get MCP server configuration from environment or defaults."""
    mcp_server_url = os.getenv("MCP_SERVER_URL", "https://grafana-mcp.razorpay.com/sse")
    datasource_uid = os.getenv("DATASOURCE_UID", "6ZssswRnk")
    auth_token = os.getenv("MCP_AUTH_TOKEN", None)
    return mcp_server_url, datasource_uid, auth_token

# Initialize agent
@st.cache_resource
def get_agent():
    """Get cached agent instance."""
    return StandaloneAgent()

# Sidebar
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # API Key input (optional - only for Analyser tab LLM understanding)
    api_key = st.text_input(
        "OpenAI API Key (Optional)",
        type="password",
        value=os.getenv("OPENAI_API_KEY", ""),
        help="Optional: Only needed for natural language queries in Analyser tab. Data fetching uses MCP directly."
    )
    
    if api_key:
        st.session_state['api_key'] = api_key
    elif os.getenv("OPENAI_API_KEY"):
        st.session_state['api_key'] = os.getenv("OPENAI_API_KEY")
    
    st.divider()
    
    # MCP Configuration (read-only, from env)
    st.subheader("MCP Configuration")
    mcp_server_url, datasource_uid, auth_token = get_mcp_config()
    st.text(f"Server: {mcp_server_url.split('//')[-1] if '//' in mcp_server_url else mcp_server_url}")
    st.text(f"Datasource: {datasource_uid}")
    
    st.divider()
    
    # Loaded metrics info
    agent = get_agent()
    st.metric("Loaded Metrics", len(agent.metrics))

# Initialize Opex Report Agent (not cached since API key may change)
def get_opex_agent():
    """Get Opex Report Agent instance."""
    mcp_server_url, datasource_uid, auth_token = get_mcp_config()
    llm_api_key = st.session_state.get('api_key') or os.getenv("OPENAI_API_KEY")
    return OpexReportAgent(
        datasource_uid=datasource_uid,
        mcp_server_url=mcp_server_url,
        auth_token=auth_token,
        llm_api_key=llm_api_key
    )

# Main tabs
tab1, tab2 = st.tabs(["Analyser", "Opex Report Generator"])

# Tab 1: Analyser
with tab1:
    st.header("💬 Ask About Metrics")
    
    # Flow Selector
    flow_type_analyser = st.radio(
        "Select Flow Type",
        ["Recurring", "Non-Recurring"],
        help="Recurring = Autopay product, Non-Recurring = Onetime product"
    )
    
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
            result = agent.process_query_sync(user_query)
        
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
                        "metrics_found": len(result["results"]),
                        "flow_type": flow_type_analyser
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

# Tab 2: Opex Report Generator
with tab2:
    st.subheader("Operational Expense (Opex) Report")
    
    # Input Section
    col1, col2 = st.columns(2)
    
    with col1:
        flow_type = st.selectbox(
            "Flow Type",
            ["Recurring", "Non-Recurring"],
            help="Recurring = Autopay product, Non-Recurring = Onetime product"
        )
    
    with col2:
        # Date range selector
        date_range = st.date_input(
            "Select Date Range",
            value=(datetime.now() - timedelta(days=7), datetime.now()),
            min_value=datetime.now() - timedelta(days=365),
            max_value=datetime.now()
        )
    
    # Generate button
    if st.button("📊 Generate CSV Report", type="primary", use_container_width=True):
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_date, end_date = date_range
            
            # Get Opex Report Agent
            try:
                opex_agent = get_opex_agent()
                
                if not opex_agent.metrics:
                    st.error("No metrics found in mapping file")
                else:
                    # Generate report using agent
                    with st.spinner(f"Fetching real data for {len(opex_agent.metrics)} metrics..."):
                        report_data = opex_agent.generate_report(
                            start_date,
                            end_date,
                            flow_type
                        )
                    
                    # Convert to DataFrame
                    report_df = pd.DataFrame(report_data)
                    
                    # Track errors
                    errors = [row["Metric Name"] for row in report_data if row["Value"] == "N/A"]
                    if errors:
                        st.session_state['opex_report_errors'] = errors
                    
                    # Store in session state for download
                    st.session_state['opex_report'] = report_df
                    st.session_state['opex_report_generated'] = True
                    
                    # Show success with error count if any
                    if errors:
                        st.warning(f"⚠️ Report generated with {len(report_df)} metrics. {len(errors)} metrics could not be fetched: {', '.join(errors[:5])}{'...' if len(errors) > 5 else ''}")
                    else:
                        st.success(f"✅ Report generated successfully with {len(report_df)} metrics!")
                        
            except Exception as e:
                st.error(f"❌ Could not generate report: {e}. Please check your MCP configuration.")
        else:
            st.warning("Please select both start and end dates")
    
    # Output Section
    if st.session_state.get('opex_report_generated', False):
        st.divider()
        st.subheader("📋 Report Preview")
        
        report_df = st.session_state.get('opex_report')
        if report_df is not None:
            # Show summary stats
            total_metrics = len(report_df)
            metrics_with_data = len(report_df[report_df['Value'] != 'N/A'])
            metrics_missing = total_metrics - metrics_with_data
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Metrics", total_metrics)
            with col2:
                st.metric("With Data", metrics_with_data)
            with col3:
                st.metric("Missing Data", metrics_missing)
            
            # Display preview (first few rows)
            st.dataframe(
                report_df.head(20),
                use_container_width=True,
                hide_index=True
            )
            
            if len(report_df) > 20:
                st.info(f"Showing first 20 rows of {len(report_df)} total metrics")
            
            # Show errors if any
            errors = st.session_state.get('opex_report_errors', [])
            if errors:
                with st.expander(f"⚠️ Metrics that could not be fetched ({len(errors)})"):
                    for error in errors:
                        st.text(f"• {error}")
                    st.info("These metrics may not have mappings in metric_query_mapping.json or the queries may have failed.")
            
            # Download button
            csv_data = report_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Opex Report",
                data=csv_data,
                file_name=f"opex_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True
            )

# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: #666;'>
    <small>Powered by LLM + MCP Direct Integration | No AI Assistant Dependency</small>
</div>
""", unsafe_allow_html=True)


