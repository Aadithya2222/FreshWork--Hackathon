import os
import sys
import json

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server import MCPServer

def main():
    print("Testing MCP Server tool registration...")
    try:
        server = MCPServer()
        tools = server.list_tools()
        print(f"Registered {len(tools)} tools successfully:")
        for t in tools:
            print(f"- {t['name']}: {t['description']}")
        
        # Test call one tool: search_knowledge
        print("\nTesting calling search_knowledge tool via MCP...")
        res = server.call_tool("search_knowledge", {"query": "VPN"})
        print("MCP search_knowledge Output:")
        print(json.dumps(res, indent=2))
        
        print("\nAll MCP server tests passed!")
    except Exception as e:
        print(f"Error testing MCP server: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
