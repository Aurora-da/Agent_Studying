import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.agents import create_agent
from langgraph_supervisor import create_supervisor

load_dotenv()

def book_hotel(hotel_name: str):
    """Book a hotel"""
    return f"Successfully booked a stay at {hotel_name}."

def book_flight(from_airport: str, to_airport: str):
    """Book a flight"""
    return f"Successfully booked a flight from {from_airport} to {to_airport}."

model = init_chat_model(
    "deepseek:deepseek-flash",
    model_kwargs={
        "thinking": {"type": "disabled"}
    }
)

flight_assistance = create_agent(
    model=model,
    tools=[book_flight],
    system_prompt="You are a flight booking assistance",
    name="flight_assistance",
)

hotel_assistance = create_agent(
    model=model,
    tools=[book_hotel],
    system_prompt="You are a hotel booking assistance",
    name="hotel_assistance",
)

supervisor = create_supervisor(
    agents=[flight_assistance, hotel_assistance],
    model=model,
    prompt="""
        You manage a hotel booking assistant and a
        flight booking assistant. Assign work to them.
    """
).compile()

if __name__ == "__main__":
    for chunk in supervisor.stream(
        {
            "messages":[
                {
                    "role": "user",
                    "content": "book a flight from BOS to JFK and a stay at McKittrick Hotel"
                }
            ]
        }
    ):
        print(chunk)
        print()