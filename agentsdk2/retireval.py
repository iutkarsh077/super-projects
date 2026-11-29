from push_data import vector_store
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.graph import START, END, StateGraph
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AnyMessage, SystemMessage
from langchain.tools import tool
from langgraph.prebuilt import tools_condition, ToolNode
import os
from pymongo import MongoClient
from langgraph.checkpoint.mongodb import MongoDBSaver
from langchain_cohere import CohereRerank

load_dotenv()

reranker = CohereRerank(model="rerank-v3.5", cohere_api_key=os.getenv("COHERE_API_KEY"))

client = MongoClient(os.getenv("MONGODB_URI"))
checkpointer = MongoDBSaver(client, db_name="checkpoints")

class AgentMessage(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


openai = ChatOpenAI(model="gpt-5.4-mini", api_key=os.getenv("OPENAI_API_KEY"))


@tool
def SearchInDocument(query: str):
    """For javascript interview question, this function help to get information from a javascript prepartion interview pdf that contains all the important question related to javascript"""
    result = vector_store.similarity_search(query, k=20)
    reranked = reranker.compress_documents(documents=result, query=query)
    # print("pairs: ", )
    return reranked


all_tools = [SearchInDocument]

llm_with_tools = openai.bind_tools(all_tools)

builder = StateGraph(AgentMessage)


def GeneralAgent(state: AgentMessage):
    messages = state["messages"]
    result = llm_with_tools.invoke(messages)
    return {"messages": [result]}


builder.add_node("generalagent", GeneralAgent)
builder.add_node("tools", ToolNode(all_tools))


builder.add_edge(START, "generalagent")
builder.add_conditional_edges("generalagent", tools_condition)
builder.add_edge("tools", "generalagent")


graph = builder.compile(checkpointer=checkpointer)

config = {"configurable": {"thread_id": "user-session-456"}}
result = graph.invoke(
    {
        "messages": [
            SystemMessage(
                content="You are a careful assistant. alwasy use tool to answer."
            ),
            HumanMessage(content="What are the eventlistener in JS?"),
        ]
    },
    config=config
)


print(result["messages"][-1].content)