import anyio
from mcp import Client


async def main():
    async with Client("http://localhost:8000/mcp") as client:
        tools = await client.list_tools()
        print("Available tools:", [t.name for t in tools.tools])

        resources = await client.list_resources()
        print("Available resources:", [r.uri for r in resources.resources])

        result = await client.call_tool("get_weather", {"city": "Mumbai"})
        print("Tool result:", result)


anyio.run(main)