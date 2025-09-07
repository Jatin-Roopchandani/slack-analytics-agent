import logging
import os
import subprocess
from pathlib import Path
from typing import Optional
import json

from google.adk.runners import InMemoryRunner
from google.genai import types



def raise_if_env_absent(required_api_keys: list[str]):
    """
    Check for required environment variables.

    Args:
        required_api_keys: List of required environment variable names (e.g., ['ANTHROPIC_API_KEY', 'GOOGLE_API_KEY'])
    """
    errors = []

    for api_key in required_api_keys:
        if os.environ.get(api_key, None) is None:
            errors.append(f"❌ {api_key} is not set")

    if len(errors) > 0:
        raise ValueError("The following checks failed:\n" + "\n".join(errors))


async def run_agent_for_web(
    app_name: str, agent_class, agent_name: str, session_state: dict, user_id: str = "web_user"
):
    """
    Common setup for running an agent with InMemoryRunner for web interface.

    Args:
        app_name: Name of the application
        agent_class: The agent class to instantiate
        agent_name: Name for the agent instance
        session_state: State dictionary to initialize the session with
        user_id: User ID for the session
    """
    logging.basicConfig(level=logging.INFO)
    runner = InMemoryRunner(
        app_name=app_name,
        agent=agent_class(name=agent_name),
    )

    session = await runner.session_service.create_session(app_name=app_name, user_id=user_id, state=session_state)

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text="Follow the system instruction.")]),
    ):
        add_log(f"Agent Event: {event.model_dump_json(exclude_unset=True, exclude_defaults=True, exclude_none=True)}")
    
    final_session = await runner.session_service.get_session(app_name=app_name, user_id=user_id, session_id=session.id)
    
    if "query_answer" in final_session.state:
        add_log(f"FINAL_RESULT: {json.dumps(final_session.state['query_answer'])}")
    elif "analysis_result" in final_session.state:
        add_log(f"FINAL_RESULT: {json.dumps(str(final_session.state['analysis_result']))}")
    else:
        add_log("FINAL_RESULT: Error: Could not find the final response.")

from collections import deque

log_queue = deque()

def add_log(message):
    log_queue.append(message)

def get_logs():
    logs = []
    while log_queue:
        logs.append(log_queue.popleft())
    return logs
