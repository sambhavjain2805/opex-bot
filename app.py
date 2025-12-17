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
import asyncio
from datetime import datetime, timedelta

# Custom CSS for beautiful UI
st.markdown("""
<style>
    /* Main styling */
    .main {
        padding: 2rem 1rem;
    }
    
    /* Header styling */
    .main-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 15px;
        color: white;
        margin-bottom: 2rem;
        box-shadow: 0 10px 30px rgba(0,0,0,0.1);
    }
    
    .main-header h1 {
        color: white;
        margin: 0;
        font-size: 2.5rem;
        font-weight: 700;
    }
    
    .main-header p {
        color: rgba(255,255,255,0.9);
        margin: 0.5rem 0 0 0;
        font-size: 1.1rem;
    }
    
    /* Metric cards */
    .metric-card {
        background: white;
        padding: 1.5rem;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        border-left: 4px solid #667eea;
        transition: transform 0.2s;
    }
    
    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 12px rgba(0,0,0,0.15);
    }
    
    /* Status badges */
    .status-success {
        background: #10b981;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-size: 0.9rem;
        font-weight: 600;
        display: inline-block;
    }
    
    .status-warning {
        background: #f59e0b;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-size: 0.9rem;
        font-weight: 600;
        display: inline-block;
    }
    
    .status-error {
        background: #ef4444;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-size: 0.9rem;
        font-weight: 600;
        display: inline-block;
    }
    
    /* Button styling */
    .stButton > button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 2rem;
        font-weight: 600;
        transition: all 0.3s;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 12px rgba(0,0,0,0.2);
    }
    
    /* Progress bar styling */
    .progress-container {
        background: white;
        padding: 1.5rem;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        margin: 1rem 0;
    }
    
    /* Info boxes */
    .info-box {
        background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
        padding: 1.5rem;
        border-radius: 12px;
        border-left: 4px solid #0ea5e9;
        margin: 1rem 0;
    }
    
    /* Table styling */
    .dataframe {
        border-radius: 12px;
        overflow: hidden;
    }
    
    /* Sidebar styling */
    .css-1d391kg {
        background: #f8fafc;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# Page config
st.set_page_config(
    page_title="Metric Agent | Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Beautiful Header
st.markdown("""
<div class="main-header">
    <h1>📊 Metric Agent</h1>
    <p>Intelligent metric analysis with direct MCP integration • Real-time data • Beautiful insights</p>
</div>
""", unsafe_allow_html=True)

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
    st.markdown("### ⚙️ Configuration")
    
    # API Key input (optional - only for Analyser tab LLM understanding)
    api_key = st.text_input(
        "🔑 OpenAI API Key (Optional)",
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
    st.markdown("### 🔗 MCP Configuration")
    mcp_server_url, datasource_uid, auth_token = get_mcp_config()
    st.markdown(f"**Server:** `{mcp_server_url.split('//')[-1] if '//' in mcp_server_url else mcp_server_url}`")
    st.markdown(f"**Datasource:** `{datasource_uid}`")
    
    st.divider()
    
    # Loaded metrics info
    agent = get_agent()
    st.metric("📈 Loaded Metrics", len(agent.metrics))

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
tab1, tab2 = st.tabs(["🔍 Analyser", "📊 Opex Report Generator"])

# Tab 1: Analyser
with tab1:
    st.markdown("### 💬 Ask About Metrics")
    st.markdown("Query your metrics using natural language. The AI understands your intent and fetches real-time data.")
    
    # Flow Selector
    flow_type_analyser = st.radio(
        "Select Flow Type",
        ["Recurring", "Non-Recurring"],
        help="Recurring = Autopay product, Non-Recurring = Onetime product",
        horizontal=True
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
            st.warning("⚠️ Please enter a query")
        else:
            # Get agent with API key
            agent = StandaloneAgent(llm_api_key=st.session_state.get('api_key'))
            
            # Show progress
            with st.spinner("🤖 Processing query and fetching data..."):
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
                st.markdown("### 📈 Metrics Overview")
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
                st.error("❌ No results found")

# Example queries
st.divider()
st.markdown("### 💡 Example Queries")

examples = [
    "Show me overall init success rate",
    "What's the gateway-wise initial SR?",
    "Get overall auto success rate for last 24 hours",
    "Show me initial collect success rate"
]

cols = st.columns(2)
for idx, example in enumerate(examples):
    with cols[idx % 2]:
        if st.button(f"📝 {example}", key=f"example_{example}", use_container_width=True):
            st.session_state['query_input'] = example
            st.rerun()

# Tab 2: Opex Report Generator
with tab2:
    st.markdown("### 📊 Operational Expense (Opex) Report Generator")
    st.markdown("Generate comprehensive reports with real-time metric data. Metrics are fetched in parallel for maximum speed.")
    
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
    
    # Concurrent requests setting
    max_concurrent = st.slider(
        "⚡ Max Concurrent Requests",
        min_value=5,
        max_value=20,
        value=10,
        help="Higher values = faster but more load on MCP server"
    )
    
    # Generate button
    if st.button("📊 Generate CSV Report", type="primary", use_container_width=True):
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_date, end_date = date_range
            
            # Get Opex Report Agent
            try:
                opex_agent = get_opex_agent()
                
                if not opex_agent.metrics:
                    st.error("❌ No metrics found in mapping file")
                else:
                    # Progress tracking
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    # Progress callback
                    def update_progress(current, total):
                        progress = current / total
                        progress_bar.progress(progress)
                        status_text.markdown(f"**📊 Fetching metrics:** {current}/{total} ({int(progress * 100)}%)")
                    
                    # Generate report using agent with async parallel fetching
                    with st.spinner(f"🚀 Fetching real data for {len(opex_agent.metrics)} metrics in parallel..."):
                        # Run async function
                        report_data = asyncio.run(
                            opex_agent.generate_report_async(
                                start_date,
                                end_date,
                                flow_type,
                                max_concurrent=max_concurrent,
                                progress_callback=update_progress
                            )
                        )
                    
                    # Complete progress
                    progress_bar.progress(1.0)
                    status_text.markdown(f"**✅ Complete:** {len(opex_agent.metrics)}/{len(opex_agent.metrics)} (100%)")
                    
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
                import traceback
                st.code(traceback.format_exc())
        else:
            st.warning("⚠️ Please select both start and end dates")
    
    # Output Section
    if st.session_state.get('opex_report_generated', False):
        st.divider()
        st.markdown("### 📋 Report Preview")
        
        report_df = st.session_state.get('opex_report')
        if report_df is not None:
            # Show summary stats with beautiful cards
            total_metrics = len(report_df)
            metrics_with_data = len(report_df[report_df['Value'] != 'N/A'])
            metrics_missing = total_metrics - metrics_with_data
            success_rate = (metrics_with_data / total_metrics * 100) if total_metrics > 0 else 0
            
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("📊 Total Metrics", total_metrics)
            with col2:
                st.metric("✅ With Data", metrics_with_data, delta=f"{success_rate:.1f}%")
            with col3:
                st.metric("⚠️ Missing Data", metrics_missing)
            with col4:
                st.metric("📅 Date Range", f"{(date_range[1] - date_range[0]).days} days" if isinstance(date_range, tuple) else "N/A")
            
            # Display preview (first few rows)
            st.markdown("#### 📄 Report Data")
            st.dataframe(
                report_df.head(20),
                use_container_width=True,
                hide_index=True
            )
            
            if len(report_df) > 20:
                st.info(f"ℹ️ Showing first 20 rows of {len(report_df)} total metrics")
            
            # Show errors if any
            errors = st.session_state.get('opex_report_errors', [])
            if errors:
                with st.expander(f"⚠️ Metrics that could not be fetched ({len(errors)})", expanded=False):
                    for error in errors:
                        st.markdown(f"• `{error}`")
                    st.info("💡 These metrics may not have mappings in metric_query_mapping.json or the queries may have failed.")
            
            # Download button
            csv_data = report_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Opex Report (CSV)",
                data=csv_data,
                file_name=f"opex_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True,
                type="primary"
            )

# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: #666; padding: 2rem 0;'>
    <p style='margin: 0; font-size: 0.9rem;'>
        <strong>🚀 Powered by LLM + MCP Direct Integration</strong><br>
        <small>No AI Assistant Dependency • Real-time Data • Parallel Processing</small>
    </p>
</div>
""", unsafe_allow_html=True)
