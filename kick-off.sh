#!/bin/bash
# Open Mind MCP server kick-off
source ~/claude/env.sh

pkill -f om-mcp-server.py 2>/dev/null; sleep 1

nohup /home/jfischer/miniconda3/bin/python3 -u /home/jfischer/claude/open-mind-mcp/om-mcp-server.py \
  >> /home/jfischer/claude/open-mind-mcp/om-mcp.log 2>&1 &
disown $!
echo "om-mcp launched (PID $!)"

sleep 5
ss -tlnp | grep 8254 && echo "om-mcp running on 8254" || echo "FAILED to start om-mcp"
