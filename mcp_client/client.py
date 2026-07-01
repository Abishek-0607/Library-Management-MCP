"""
Book Library MCP Client
=======================
Demonstrates how an LLM client (or any consumer) connects to the
Book MCP Server and invokes tools over the MCP protocol.

This simulates exactly what Claude does internally when you connect
an MCP server — it lists available tools and calls them by name.

Usage:
    python mcp_client/client.py
"""

import asyncio
import logging
import os
import sys

from mcp.client.sse import sse_client
from mcp.client.session import ClientSession
from mcp.types import CallToolResult

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("mcp_client")

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:9000")


# ─── Helper to extract text from tool result ───────────────────────────────────

def get_text_result(result: CallToolResult) -> str:
    """Extract text content from the MCP response envelope."""
    if result.isError:
        return f"Error executing tool: {result.content}"
    return "\n".join(block.text for block in result.content if block.type == "text")


# ─── Demo Scenarios ───────────────────────────────────────────────────────────

async def demo_list_tools(session: ClientSession) -> None:
    """Show all tools the MCP server advertises."""
    print("\n" + "=" * 60)
    print("📋  AVAILABLE MCP TOOLS")
    print("=" * 60)
    result = await session.list_tools()
    tools = result.tools
    for tool in tools:
        print(f"\n🔧 {tool.name}")
        print(f"   {tool.description[:120] if tool.description else 'No description'}")
    print(f"\nTotal: {len(tools)} tools\n")


async def demo_list_books(session: ClientSession) -> None:
    """List all available books."""
    print("\n" + "=" * 60)
    print("📚  LISTING ALL BOOKS (first 5)")
    print("=" * 60)
    result = await session.call_tool("book_list", {
        "params": {
            "limit": 5,
            "offset": 0,
            "response_format": "markdown",
        }
    })
    print(get_text_result(result))


async def demo_search_books(session: ClientSession) -> None:
    """Search for books by keyword."""
    query = "python"
    print("\n" + "=" * 60)
    print(f"🔍  SEARCHING FOR: '{query}'")
    print("=" * 60)
    result = await session.call_tool("book_search", {
        "params": {
            "query": query,
            "limit": 10,
            "response_format": "markdown",
        }
    })
    print(get_text_result(result))


async def demo_create_book(session: ClientSession) -> int | None:
    """Create a new book and return its ID."""
    print("\n" + "=" * 60)
    print("➕  CREATING A NEW BOOK")
    print("=" * 60)
    result = await session.call_tool("book_create", {
        "params": {
            "title": "Fluent Python",
            "author": "Luciano Ramalho",
            "isbn": "978-1491946008",
            "genre": "Technology",
            "published_year": 2022,
        }
    })
    print(get_text_result(result))

    # Extract the ID from the JSON response for use in later demos
    result_json = await session.call_tool("book_search", {
        "params": {
            "query": "Fluent Python",
            "limit": 1,
            "response_format": "json",
        }
    })
    import json
    try:
        data = json.loads(get_text_result(result_json))
        items = data.get("items", [])
        return items[0]["id"] if items else None
    except Exception as e:
        print(f"Failed to parse ID: {e}")
        return None


async def demo_get_book(session: ClientSession, book_id: int) -> None:
    """Fetch a single book by ID."""
    print("\n" + "=" * 60)
    print(f"📖  FETCHING BOOK ID={book_id}")
    print("=" * 60)
    result = await session.call_tool("book_get", {
        "params": {
            "book_id": book_id,
            "response_format": "markdown",
        }
    })
    print(get_text_result(result))


async def demo_update_book(session: ClientSession, book_id: int) -> None:
    """Update the availability of a book."""
    print("\n" + "=" * 60)
    print(f"✏️   UPDATING BOOK ID={book_id} → marking as borrowed")
    print("=" * 60)
    result = await session.call_tool("book_update", {
        "params": {
            "book_id": book_id,
            "available": False,
        }
    })
    print(get_text_result(result))


async def demo_error_handling(session: ClientSession) -> None:
    """Show how errors are surfaced cleanly to the client."""
    print("\n" + "=" * 60)
    print("❌  ERROR HANDLING DEMO (fetching non-existent book ID=9999)")
    print("=" * 60)
    result = await session.call_tool("book_get", {
        "params": {
            "book_id": 9999
        }
    })
    print(get_text_result(result))


async def demo_filter_by_genre(session: ClientSession) -> None:
    """Filter books by genre."""
    genre = "Technology"
    print("\n" + "=" * 60)
    print(f"🏷️   FILTERING BY GENRE: '{genre}'")
    print("=" * 60)
    result = await session.call_tool("book_list", {
        "params": {
            "genre": genre,
            "limit": 10,
            "response_format": "markdown",
        }
    })
    print(get_text_result(result))


async def demo_delete_book(session: ClientSession, book_id: int) -> None:
    """Delete a book."""
    print("\n" + "=" * 60)
    print(f"🗑️   DELETING BOOK ID={book_id}")
    print("=" * 60)
    result = await session.call_tool("book_delete", {
        "params": {
            "book_id": book_id
        }
    })
    print(get_text_result(result))


# ─── Main Runner ──────────────────────────────────────────────────────────────

async def main():
    print("\n" + "🚀 " * 20)
    print("   BOOK LIBRARY MCP CLIENT DEMO")
    print("🚀 " * 20)
    
    sse_url = f"{MCP_SERVER_URL.rstrip('/')}/sse"
    print(f"\nConnecting to MCP Server at: {sse_url}\n")

    try:
        async with sse_client(sse_url) as (read, write):
            async with ClientSession(read, write) as session:
                # Initialize the connection
                await session.initialize()
                logger.info("MCP handshake successful")

                # Run all demo scenarios in sequence
                await demo_list_tools(session)
                await demo_list_books(session)
                await demo_filter_by_genre(session)
                await demo_search_books(session)

                # Create → Get → Update → Delete lifecycle
                new_book_id = await demo_create_book(session)
                if new_book_id:
                    await demo_get_book(session, new_book_id)
                    await demo_update_book(session, new_book_id)
                    await demo_delete_book(session, new_book_id)

                # Error handling
                await demo_error_handling(session)

        print("\n" + "✅ " * 20)
        print("   ALL DEMO SCENARIOS COMPLETE")
        print("✅ " * 20 + "\n")
        
    except Exception as e:
        print(f"\n❌ Failed to run MCP client demo: {e}")
        print("   Make sure both the API and MCP server containers are running and healthy.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
