#!/bin/bash
# Run Streamlit UI

echo "🚀 Starting Streamlit UI..."
echo "📊 Metric Agent will be available at http://localhost:8501"
echo ""

# Use python3 -m streamlit in case streamlit command is not in PATH
python3 -m streamlit run app.py

