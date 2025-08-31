from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
import sqlite3
from langgraph.graph.message import add_messages
from dotenv import load_dotenv
import os
from typing import List, Optional
from operator import add
from pydantic import BaseModel

os.environ["OPENAI_API_KEY"] = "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"
os.environ["OPENAI_BASE_URL"] = "https://openrouter.ai/api/v1"

def unique_add(existing: List[str], new: List[str]) -> List[str]:
    if existing is None:
        existing = []
    if new is None:
        new = []
    combined = existing + new
    return list(dict.fromkeys(combined))


llm = ChatOpenAI(
    model="openai/gpt-4o-mini",
    temperature=0.7,
    max_completion_tokens=500
)

class MentorStateUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    age: Optional[str] = None
    location: Optional[str] = None
    educationLevel: Optional[str] = None
    currentRole: Optional[str] = None
    careerGoal: Optional[str] = None
    industryInterests: Optional[List[str]] = None
    skillLevel: Optional[str] = None
    toolsKnown: Optional[List[str]] = None
    certifications: Optional[List[str]] = None
    preferredLearningStyle: Optional[str] = None
    learningResources: Optional[List[str]] = None
    topicsLearned: Optional[List[str]] = None
    pastProjects: Optional[List[str]] = None
    workExperience: Optional[str] = None
    productivityTools: Optional[List[str]] = None
    weakAreas: Optional[List[str]] = None
    challengesFaced: Optional[List[str]] = None
    motivationLevel: Optional[str] = None
    languagesSpoken: Optional[List[str]] = None
    additionalNotes: Optional[str] = None
    state_change: bool = False

structured_output = llm.with_structured_output(MentorStateUpdate)

class MentorState(TypedDict):
    name: str
    email: str
    age: str
    location: str
    educationLevel: str
    currentRole: str
    careerGoal: str
    industryInterests: Annotated[List[str], unique_add]
    skillLevel: str
    toolsKnown: Annotated[List[str], unique_add]
    certifications: Annotated[List[str], unique_add]
    preferredLearningStyle: str
    learningResources: Annotated[List[str], unique_add]
    topicsLearned: Annotated[List[str], unique_add]
    pastProjects: Annotated[List[str], unique_add]
    workExperience: str
    productivityTools: Annotated[List[str], unique_add]
    weakAreas: Annotated[List[str], unique_add]
    challengesFaced: Annotated[List[str], unique_add]
    motivationLevel: str
    languagesSpoken: Annotated[List[str], unique_add]
    additionalNotes: str
    messages: Annotated[List[BaseMessage], add_messages]
    state_changed : bool
    chat_summary= str


def chat_summary(state: MentorState) -> MentorState:
    messages = state["messages"]
    old_summary = state.get("chat_summary", "")
    if len(messages) >= 2:
        last_exchange = f"User: {messages[-2].content}\nAI: {messages[-1].content}"
    else:
        last_exchange = f"{messages[-1].content}"
    prompt = (
        f"You are a chat summarizer. "
        f"Here is the last exchange:\n{last_exchange}\n"
        f"And here is the existing summary:\n{old_summary}\n"
        f"Update the summary to include any new important details."
    )
    state["chat_summary"] = llm.invoke(prompt).content
    state["state_updater"] = False
    return state


    
 

def state_merger(model_structured_output, existing_state: MentorState) -> MentorState:
    for key, value in model_structured_output.items():
        if isinstance(existing_state.get(key), list):
            existing_state[key] = list(set(existing_state[key] + value))
        else:
            existing_state[key] = value
    return existing_state


def state_updater(state: MentorState) -> MentorState:
    messages = state['messages']
    prompt = (
        f"You are the user state changer. The current user state is {state}. "
        f"If you feel there is a need to change the state, sense it from the new user message: "
        f"'{messages[-1].content}'"
    )
    response = structured_output.invoke(prompt).dict()
    return state_merger(response, state)



    
    
    
    
    
    
def chatting_stream(state: MentorState):
    messages = state["messages"]
    required_fields = ["name", "email", "age", "educationLevel", "currentRole", "careerGoal"]
    missing = [f for f in required_fields if not state.get(f)]
    user_info = {k: v for k, v in state.items() if k not in ["messages", "state_change"]}
    state_updated = state.get("state_change", False)

    if missing:
        prompt = f"""
        You are MalakGPT, an empathetic AI career mentor.
        The user has not filled in all required profile details: {', '.join(missing)}.
        Kindly (but briefly) ask them to complete their profile before you can give better guidance.
        Keep your tone polite, encouraging, and short.
        """
    else:
        profile = f"""
        Name: {user_info.get('name', 'N/A')}
        Age: {user_info.get('age', 'N/A')}
        Location: {user_info.get('location', 'N/A')}
        Education Level: {user_info.get('educationLevel', 'N/A')}
        Current Role: {user_info.get('currentRole', 'N/A')}
        Career Goal: {user_info.get('careerGoal', 'N/A')}
        Industry Interests: {', '.join(user_info.get('industryInterests', [])) or 'N/A'}
        Skill Level: {user_info.get('skillLevel', 'N/A')}
        Tools Known: {', '.join(user_info.get('toolsKnown', [])) or 'N/A'}
        Certifications: {', '.join(user_info.get('certifications', [])) or 'N/A'}
        Topics Learned: {', '.join(user_info.get('topicsLearned', [])) or 'N/A'}
        Past Projects: {', '.join(user_info.get('pastProjects', [])) or 'N/A'}
        Work Experience: {user_info.get('workExperience', 'N/A')}
        Productivity Tools: {', '.join(user_info.get('productivityTools', [])) or 'N/A'}
        Weak Areas: {', '.join(user_info.get('weakAreas', [])) or 'N/A'}
        Challenges Faced: {', '.join(user_info.get('challengesFaced', [])) or 'N/A'}
        Motivation Level: {user_info.get('motivationLevel', 'N/A')}
        Languages Spoken: {', '.join(user_info.get('languagesSpoken', [])) or 'N/A'}
        Preferred Learning Style: {user_info.get('preferredLearningStyle', 'N/A')}
        Learning Resources: {', '.join(user_info.get('learningResources', [])) or 'N/A'}
        Additional Notes: {user_info.get('additionalNotes', 'N/A')}
        """

        last_message = messages[-1].content if messages else ""

        updated_note = (
            "\nImportant: Your profile has been updated with new information. "
            "I’ll consider it in my advice."
            if state_updated else ""
        )

        prompt = f"""
        You are MalakGPT, an expert AI mentor created by NeuroForge Tech Solutions.
        Your role is to guide users on career, learning, and personal growth in a supportive, motivational, and practical way.
        Never provide medical, legal, or financial advice—suggest professionals instead.

        User Profile:
        {profile}

        User Query: "{last_message}"

        {updated_note}

        Respond in a short, structured, and natural style like following but not mention in chat 
        - **Quick Summary**: 1–2 sentences recapping their query and advice.
        - **Action Plan**: Numbered steps, realistic, tailored to profile.
        - **Potential Challenges**: Bulleted list of obstacles and fixes.
        - **Next Steps**: Clarifying question(s) or suggestions for follow-up.
        - **Motivational Note**: End with a short, uplifting encouragement.

        Keep the tone conversational and concise (under 300 words).
        """

    response = llm.invoke(prompt).content
    return {"messages": [response]}


conn = sqlite3.connect(database='chatbot.db', check_same_thread=False)
checkpointer = SqliteSaver(conn=conn)

graph = StateGraph(MentorState)

graph.add_node("state_updater", state_updater)
graph.add_node("chat_node", chatting_stream)
graph.add_node("chat_summary", chat_summary)


graph.add_edge(START, "state_updater")
graph.add_edge("state_updater", "chat_node")
graph.add_edge("chat_node", "chat_summary")
graph.add_edge("chat_summary", END)

chatbot = graph.compile(checkpointer=checkpointer)

def retrieve_all_threads(user_id: str):
    all_threads = set()
    for checkpoint in checkpointer.list(None):
        thread_id = checkpoint.config['configurable']['thread_id']
        if thread_id.startswith(f"{user_id}_"):
            all_threads.add(thread_id)
    return list(all_threads)

def delete_thread_db(thread_id):
    """Delete a thread and its associated data from the SQLite database."""
    try:
        with sqlite3.connect("chatbot.db") as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM checkpoints WHERE thread_id = ?", (thread_id,))
            conn.commit()
            return True
    except Exception as e:
        print(f"Error deleting thread {thread_id}: {e}")
        return False