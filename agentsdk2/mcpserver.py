from fastmcp import FastMCP

mcp = FastMCP("Father-saab")

@mcp.tool
def add(a: int, b: int) -> int:
    return a + b

@mcp.tool
def subtract(a: int, b: int) -> int:
    return a - b


@mcp.tool
def get_weather(city: str)-> str:
    return f"the weather of the {city} is 78 degree celsius"


if __name__ == "__main__":
    mcp.run(transport="http", port=8000)