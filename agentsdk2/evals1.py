from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_openai import ChatOpenAI
from langgraph.graph.message import add_messages
from dotenv import load_dotenv
from pydantic import Field, BaseModel

load_dotenv()

dataset = [
    {
        "question": "Explain the role of carbon in biological life, and suggest another element that could serve a similar role and why.",
        "criteria": "Mentions carbon's four bonds and stable chains. Suggests an alternative such as silicon and states its limitations.",
    },
    {
        "question": "Why does ice float on water?",
        "criteria": "Says ice is less dense than water because hydrogen bonds form an open lattice.",
    },
    {
        "question": "What is 17 * 24?",
        "criteria": "Gives exactly 408.",
    },
]

class Messages(TypedDict):
    messages: Annotated[list, add_messages]


class StructuredJudgeLLMoutput(BaseModel):
    score: float = Field(ge=1, le=10, description="Score between 1 and 10")
    reasoning: str = Field(description="Reasoning for the score")


llm = ChatOpenAI(model_name="gpt-5.5-2026-04-23", temperature=0.7, max_tokens=5000)

judge_llm = ChatOpenAI(model_name="gpt-5.4-mini", temperature=0, max_tokens=10000)

def ChatWithAi(messages: Messages):
    result = llm.invoke(messages["messages"])
    return { 
        "messages": result,
    }

graph = StateGraph(Messages)

graph.add_node("chat", ChatWithAi)

graph.add_edge(START, "chat")
graph.add_edge("chat", END) 

def JudgeLLM(question: str, answer: str, criteria: str):
    judge_messages = [
        {"role": "system", "content": (
            "You are an impartial grader. Score the ANSWER from 1 to 10 based on the CRITERIA. "
            "Return a score and short reasoning."
        )},
        {"role": "user", "content": f"QUESTION:\n{question}\n\nCRITERIA:\n{criteria}\n\nANSWER:\n{answer}"},
    ]
    return judge_llm.with_structured_output(StructuredJudgeLLMoutput).invoke(judge_messages)


workflow = graph.compile()


scores = []

for case in dataset:
    response = workflow.invoke({
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": case["question"]},
        ]
    })
    answer = response["messages"][-1].content
    result = JudgeLLM(case["question"], answer, case["criteria"])
    scores.append(result.score)
    print(f"{result.score} | {case['question'][:50]} | {result.reasoning}")    

average = sum(scores) / len(scores)
pass_rate = sum(s >= 7 for s in scores) / len(scores)
print(f"\nAverage: {average:.2f}  Pass rate: {pass_rate:.0%}")