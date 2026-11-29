import asyncio
from agents import Runner, Agent, function_tool
from dotenv import load_dotenv


load_dotenv()


@function_tool
def history_fun_fact():
    """Return a short history fact."""
    return "Sharks are older than trees."


agent = Agent(
    name="History tutor",
    instructions="You answer history questions clearly and concisely.",
    model="gpt-5.4-mini",
    tools=[history_fun_fact]
)


async def main():
    result = await Runner.run(agent, "Tell me something surprising about ancient life on Earth")
    print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())

