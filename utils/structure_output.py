from collections.abc import AsyncGenerator

from google.adk.agents import LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from pydantic import BaseModel

from utils.model import GEMINI_2_5_PRO


def structure_output(
    *, input_key: str, schema: BaseModel, output_key: str, ctx: InvocationContext
) -> AsyncGenerator[Event, None]:
    """
    Structure raw output using a separate LLM call with schema validation.
    This prevents JSON validation errors by using a two-step process:
    1. First LLM generates raw output
    2. Second LLM structures it according to the schema
    """
    name = f"structure_output_{input_key}_{output_key}"
    get_structured_output = LlmAgent(
    name=name,
    model=GEMINI_2_5_PRO,
    instruction=f"""
        Take the following raw JSON and restructure it according to the schema.
        Ensure output matches exactly the schema, no extra fields.

        {{{{{input_key}}}}}
    """,
    output_key=output_key,
    output_schema=schema,
    )

    ctx.branch = name
    return get_structured_output.run_async(ctx)
