#!/usr/bin/env python3
"""
OpenMind MCP Server — Voice/remote control for OpenMind knowledge workspace.

Gives Claude.ai full access to add, search, ask, and navigate OpenMind.
Includes remote browser control: focus on nodes, switch views.

Usage:
  python om-mcp-server.py

Port: 8254
Tunnel: om.fahrenheitrequited.dev
"""

import os
import json
import httpx
import base64
from typing import Optional, List
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel

# === Config ===

PORT = int(os.environ.get("OM_MCP_PORT", "8254"))
OM_API = os.environ.get("OM_API", "http://127.0.0.1:8250")
MCP_TOKEN = os.environ.get('OM_MCP_TOKEN', 'emc2ymmv')

mcp = FastMCP("openmind", transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

# === HTTP helper ===

async def om(method: str, path: str, **kwargs) -> dict:
    """Make request to OpenMind API."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.request(method, f"{OM_API}{path}", **kwargs)
        resp.raise_for_status()
        return resp.json()

# === Input Models ===

class AddInput(BaseModel):
    content: str
    label: Optional[str] = None
    node_type: Optional[str] = None
    url: Optional[str] = None
    due_date: Optional[str] = None

class SearchInput(BaseModel):
    query: str
    limit: int = 10
    node_type: Optional[str] = None

class AskInput(BaseModel):
    question: str

class NavigateInput(BaseModel):
    query: Optional[str] = None
    node_id: Optional[str] = None

class AddImageInput(BaseModel):
    image_base64: str
    filename: Optional[str] = "image.jpg"
    content: Optional[str] = ""
    label: Optional[str] = ""

class GetNodeInput(BaseModel):
    node_id: str

class EditNodeInput(BaseModel):
    node_id: str
    label: Optional[str] = None
    content: Optional[str] = None
    node_type: Optional[str] = None
    status: Optional[str] = None

class DeleteNodeInput(BaseModel):
    node_id: str

class NLInput(BaseModel):
    text: str

class SwitchViewInput(BaseModel):
    view: str  # stream, focus, triage, map

# === Tools ===

@mcp.tool()
async def add_node(params: AddInput) -> str:
    """Add a new node to OpenMind. Supports note, idea, url, paper, project, task, appointment types.
    Content is required. Label, type, URL, and due_date are optional (auto-detected via LLM if omitted)."""
    data = {"content": params.content, "use_llm": True}
    if params.label: data["label"] = params.label
    if params.node_type: data["node_type"] = params.node_type
    if params.url: data["url"] = params.url
    if params.due_date: data["due_date"] = params.due_date
    result = await om("POST", "/api/add", json=data)
    return json.dumps(result, indent=2)

@mcp.tool()
async def natural_language(params: NLInput) -> str:
    """Send natural language to OpenMind. It auto-detects intent: add, search, digest, link.
    Use this when the user says something conversational like 'save this idea about X' or 'find my notes on Y'."""
    result = await om("POST", "/api/nl", json={"text": params.text})
    return json.dumps(result, indent=2)

@mcp.tool()
async def search(params: SearchInput) -> str:
    """Search OpenMind knowledge base by semantic similarity + full-text. Returns matching nodes with scores."""
    query_params = {"q": params.query, "limit": params.limit}
    if params.node_type: query_params["type"] = params.node_type
    result = await om("GET", "/api/search", params=query_params)
    return json.dumps(result, indent=2)

@mcp.tool()
async def ask(params: AskInput) -> str:
    """Ask a question to the OpenMind knowledge base. Returns a synthesized answer with source citations."""
    result = await om("POST", "/api/ask", json={"question": params.question})
    return json.dumps(result, indent=2)

@mcp.tool()
async def get_node(params: GetNodeInput) -> str:
    """Get full details of a specific node by ID, including its connections."""
    result = await om("GET", f"/api/node/{params.node_id}")
    return json.dumps(result, indent=2)

@mcp.tool()
async def edit_node(params: EditNodeInput) -> str:
    """Edit an existing node. Can update label, content, type, and status."""
    data = {}
    if params.label is not None: data["label"] = params.label
    if params.content is not None: data["content"] = params.content
    if params.node_type is not None: data["node_type"] = params.node_type
    if params.status is not None: data["status"] = params.status
    if not data:
        return json.dumps({"error": "No fields to update"})
    result = await om("PATCH", f"/api/node/{params.node_id}", json=data)
    return json.dumps(result, indent=2)

@mcp.tool()
async def delete_node(params: DeleteNodeInput) -> str:
    """Delete a node from OpenMind."""
    result = await om("DELETE", f"/api/node/{params.node_id}")
    return json.dumps(result, indent=2)

@mcp.tool()
async def add_image(params: AddImageInput) -> str:
    """Add an image node to OpenMind. Provide base64-encoded image data.
    The server will auto-caption it with GPT-4o Vision and run OCR."""
    image_bytes = base64.b64decode(params.image_base64)
    files = {"file": (params.filename, image_bytes, "image/jpeg")}
    data = {}
    if params.content: data["content"] = params.content
    if params.label: data["label"] = params.label
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(f"{OM_API}/api/add-image", files=files, data=data)
        resp.raise_for_status()
        return json.dumps(resp.json(), indent=2)

@mcp.tool()
async def stats() -> str:
    """Get OpenMind stats: node counts, edge counts, type distribution."""
    result = await om("GET", "/api/stats")
    return json.dumps(result, indent=2)

@mcp.tool()
async def recent_nodes() -> str:
    """Get the 20 most recent nodes from the inbox."""
    result = await om("GET", "/api/inbox")
    return json.dumps(result, indent=2)

@mcp.tool()
async def focus_on(params: NavigateInput) -> str:
    """Remote control: make the OpenMind browser fly to a node in Focus view.
    Provide either a search query (finds best match) or a specific node_id.
    The desktop browser will animate to that node in real-time."""
    data = {"action": "navigate"}
    if params.query: data["query"] = params.query
    if params.node_id: data["node_id"] = params.node_id
    result = await om("POST", "/api/remote-command", json=data)
    return json.dumps(result, indent=2)

@mcp.tool()
async def switch_view(params: SwitchViewInput) -> str:
    """Remote control: switch the OpenMind browser to a different view (stream, focus, triage, map)."""
    result = await om("POST", "/api/remote-command", json={"action": "switch_view", "view": params.view})
    return json.dumps(result, indent=2)

@mcp.tool()
async def digest() -> str:
    """Generate today's daily digest — a summary of recent activity."""
    result = await om("POST", "/api/digest")
    return json.dumps(result, indent=2)

# === Server Startup ===

class HostRewriteMiddleware:
    """Rewrite Host header + check bearer token for MCP access."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            if MCP_TOKEN:
                from urllib.parse import parse_qs
                qs = parse_qs(scope.get("query_string", b"").decode())
                token_param = qs.get("token", [None])[0]
                auth_header = None
                for k, v in scope.get("headers", []):
                    if k == b"authorization":
                        auth_header = v.decode()
                        break
                bearer = auth_header.replace("Bearer ", "") if auth_header and auth_header.startswith("Bearer ") else None
                if token_param != MCP_TOKEN and bearer != MCP_TOKEN:
                    response_body = b'{"error": "unauthorized"}'
                    await send({"type": "http.response.start", "status": 401,
                                "headers": [[b"content-type", b"application/json"]]})
                    await send({"type": "http.response.body", "body": response_body})
                    return
            headers = []
            for k, v in scope.get("headers", []):
                if k == b"host":
                    headers.append((k, b"localhost"))
                else:
                    headers.append((k, v))
            scope["headers"] = headers
        await self.app(scope, receive, send)

if __name__ == "__main__":
    import uvicorn
    app = HostRewriteMiddleware(mcp.streamable_http_app())
    print(f"OpenMind MCP server on port {PORT}")
    uvicorn.run(app, host="127.0.0.1", port=PORT)
