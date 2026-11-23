
import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.tools import tool
from langchain.agents import create_agent

# Load Gemini API key
load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    raise RuntimeError(
        "GOOGLE_API_KEY is missing from .env"
    )

# 1. Initialize Gemini
llm = ChatGoogleGenerativeAI(
    model="gemini-3.6-flash",
    google_api_key=api_key,
    temperature=0.3
)

# 2. Define approved enterprise tool
@tool
def get_ticket_status(ticket_id: str) -> str:
    """Look up the status of a support ticket by ID."""

    tickets = {
        "TKT-101": "Open - Assigned to IT Support",
        "TKT-102": "In Progress - Database Team",
        "TKT-103": "Resolved - Network Team"
    }

    return tickets.get(
        ticket_id,
        "Ticket not found"
    )

# 3. Agent instructions
SYSTEM_PROMPT = """
You are AgentOps Cloud, an enterprise AI agent.

Your responsibilities:
- Answer enterprise-related questions.
- Use the get_ticket_status tool for ticket queries.
- Never invent ticket statuses.
- Explain results clearly.
- Never claim actions you did not perform.
"""

# 4. Create the agent
agent = create_agent(
    model=llm,
    tools=[get_ticket_status],
    system_prompt=SYSTEM_PROMPT
)

# 5. Run the agent
async def run_enterprise_agent(message: str) -> str:

    result = await agent.ainvoke(
        {
            "messages": [
                {"role": "user", "content": message}
            ]
        }
    )

    final_message = result["messages"][-1]

    return final_message.text
