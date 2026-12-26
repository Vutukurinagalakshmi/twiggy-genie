
import requests
import os
import sys
import json

MCP_URL = "https://twiggy-genie-mcp-o7se.onrender.com/mcp"
TOKEN = os.getenv("TWIGGY_TOKEN")

if not TOKEN:
    print("Token not found. Set TWIGGY_TOKEN first.")
    sys.exit(1)

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream"
}

session = requests.Session()

# Step 1: Initialize MCP
initialize_payload = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {
            "name": "Twiggy Genie Test",
            "version": "1.0.0"
        }
    }
}

response = session.post(
    MCP_URL,
    headers=headers,
    json=initialize_payload,
    timeout=60
)

print("Initialize Status:", response.status_code)

if response.status_code != 200:
    print(response.text)
    sys.exit(1)

session_id = response.headers.get("Mcp-Session-Id")

if session_id:
    headers["Mcp-Session-Id"] = session_id

print("Initialize Response:", response.text[:1500])

# Step 2: Notify initialized
notify_payload = {
    "jsonrpc": "2.0",
    "method": "notifications/initialized"
}

notify_response = session.post(
    MCP_URL,
    headers=headers,
    json=notify_payload,
    timeout=60
)

print("\nInitialized Notification Status:", notify_response.status_code)

# Step 3: List MCP tools
tools_payload = {
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/list",
    "params": {}
}

tools_response = session.post(
    MCP_URL,
    headers=headers,
    json=tools_payload,
    timeout=60
)

print("\nTools List Status:", tools_response.status_code)

if tools_response.status_code == 200:
    try:
        data = tools_response.json()

        # Handle JSON or SSE response
        if "result" not in data:
            for line in tools_response.text.splitlines():
                if line.startswith("data:"):
                    data = json.loads(line[5:].strip())
                    break

        tools = data.get("result", {}).get("tools", [])

        print("\nAvailable MCP Tools:")
        for tool in tools:
            print("✓", tool["name"])

        print(f"\nTotal Tools Found: {len(tools)}")

    except Exception as error:
        print("Could not parse tools response:", error)
        print(tools_response.text)
else:
    print(tools_response.text)
