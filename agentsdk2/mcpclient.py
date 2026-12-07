import asyncio
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from dotenv import load_dotenv
import os
from fastmcp.client.transports import StreamableHttpTransport

load_dotenv()


llm = ChatOpenAI(model="gpt-5.4-mini")


async def main():
    transport = StreamableHttpTransport(
        url="https://api.githubcopilot.com/mcp/readonly",
        headers={
            "Authorization": f"Bearer {os.getenv('GITHUB_TOKEN')}"
        }
    )
    async with MCPAdapter(transport) as client:
        tools = await client.list_tools()
        
        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt="Use GitHub tools to answer queries."
        )
        
        result = await agent.ainvoke({
            "messages": [
                {
                    "role": "user",
                    "content": "Find the top 5 React repositories on GitHub"
                }
            ]
        })
        
        print(result["messages"][-1].content)
        

asyncio.run(main())