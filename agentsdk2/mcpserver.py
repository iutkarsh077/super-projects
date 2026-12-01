from mcp.server import MCPServer

mcp = MCPServer("weather-server")


@mcp.tool("get_weather")
async def get_weather(city: str):
    """Return the current weather for a city."""
    weather_data = {
        "Mumbai": {"temperature": "30°C", "condition": "Sunny"},
        "New York": {"temperature": "15°C", "condition": "Cloudy"},
        "London": {"temperature": "10°C", "condition": "Rainy"},
    }
    return weather_data.get(city, {"error": "City not found"})


@mcp.tool("meme_generator")
async def meme_generator(category: str):
    """Return a random meme from a category."""
    return f"Here's a random meme from the {category} category."


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="localhost", port=8000)