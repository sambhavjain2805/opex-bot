# Quick Start Guide

## Install Dependencies

```bash
pip3 install --user -r requirements.txt
```

Or install individually:
```bash
pip3 install --user streamlit pandas requests python-dateutil openai
```

## Run Streamlit UI

### Option 1: Using Python module (Recommended)

```bash
python3 -m streamlit run app.py
```

### Option 2: Using helper script

```bash
./run_streamlit.sh
```

### Option 3: If streamlit is in PATH

```bash
streamlit run app.py
```

## Access the UI

After running, open your browser to:
```
http://localhost:8501
```

## Troubleshooting

### "command not found: streamlit"

Use the Python module instead:
```bash
python3 -m streamlit run app.py
```

### Port already in use

Streamlit will automatically try the next port (8502, 8503, etc.)

### Dependencies missing

```bash
pip3 install --user streamlit pandas requests python-dateutil openai
```

## Command Line Alternative

If you prefer command line:

```bash
# Set API key (optional)
export OPENAI_API_KEY="your-key"

# Run agent
python3 standalone_agent.py --query "show me overall success rate"
```


