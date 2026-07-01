import inspect
try:
    from mcp.server.fastmcp import FastMCP
    print("Init:", inspect.signature(FastMCP.__init__))
    print("Run:", inspect.signature(FastMCP.run))
except Exception as e:
    print("Error:", e)
