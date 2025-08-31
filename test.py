
from langgraph_logic import MentorState,structured_output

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
        f"'{messages[-1]}'"
    )
    response = structured_output.invoke(prompt).dict()

    return state_merger(response, state)


state: MentorState = {
        "name": "Ali",
        "email": "ali@example.com",
        "age": "22",
        "location": "Pakistan",
        "educationLevel": "BS CS",
        "currentRole": "Student",
        "careerGoal": "AI Engineer",
        "industryInterests": ["AI"],
        "skillLevel": "Beginner",
        "toolsKnown": ["Python"],
        "certifications": [],
        "preferredLearningStyle": "Visual",
        "learningResources": [],
        "topicsLearned": [],
        "pastProjects": [],
        "workExperience": "",
        "productivityTools": [],
        "weakAreas": [],
        "challengesFaced": [],
        "motivationLevel": "High",
        "languagesSpoken": ["English"],
        "additionalNotes": "",
        "messages": [{"role": "user", "content": "I just learned LangChain today!"}]
    }

    
result = state_updater(state=state)
print (result )
    
    
    
    
