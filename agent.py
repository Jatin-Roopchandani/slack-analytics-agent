
import sys
from collections.abc import AsyncGenerator

if sys.version_info >= (3, 12):
    from typing import override
else:
    def override(func):
        return func

from google.adk.agents import Agent, LlmAgent, BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from pydantic import BaseModel
from typing import List, Optional, Dict, ClassVar
from utils.model import GEMINI_2_5_FLASH
from tools.api_request_tool import ApiRequestTools
from utils.structure_output import structure_output
import re
import os
import json
from common import add_log

class Message(BaseModel):
    """A single message in a Slack channel."""
    model_config = {"extra": "forbid"}
    user: str
    text: str
    ts: str
    reactions: Optional[Dict[str, int]] = None  # e.g. {"thumbsup": 3, "heart": 2}

class UserActivity(BaseModel):
    """Activity of a single user."""
    model_config = {"extra": "forbid"}
    user: str
    message_count: int
    activity_by_week: Optional[Dict[str, int]] = None  # {"2025-W35": 12, "2025-W36": 18}

class SentimentBreakdown(BaseModel):
    """Sentiment counts for a given period or overall."""
    model_config = {"extra": "forbid"}
    positive: int
    negative: int
    neutral: int

class SentimentTrends(BaseModel):
    """Sentiment aggregated over time."""
    model_config = {"extra": "forbid"}
    overall: SentimentBreakdown
    by_week: Optional[Dict[str, SentimentBreakdown]] = None
    by_month: Optional[Dict[str, SentimentBreakdown]] = None

class EngagementInsight(BaseModel):
    """Engagement metrics for messages and users."""
    model_config = {"extra": "forbid"}
    most_reacted_messages: List[str]
    ignored_questions: List[str]

class TopicInsight(BaseModel):
    """Trending topics and their context."""
    model_config = {"extra": "forbid"}
    topics: List[str]
    frequency: Dict[str, int]  # {"bug": 12, "release": 7}

class ProgressInsight(BaseModel):
    """Signals of project progress."""
    model_config = {"extra": "forbid"}
    milestones: List[str]
    blockers: List[str]
    overall_summary: str

class AnalysisResult(BaseModel):
    model_config = {"extra": "forbid"}
    users: List[UserActivity]
    sentiment: SentimentTrends
    trending_topics: TopicInsight
    engagement: EngagementInsight
    user_insights: List[str]
    progress: Optional[ProgressInsight] = None


class SlackAnalyticsAgent(BaseAgent):
    SESSION_DIR: ClassVar[str] = "sessions"

    def _get_session_id(self, ctx):
        # Use channel_id as session_id for simplicity, or customize as needed
        return ctx.session.state.get("channel_id", "default")

    def _load_session_state(self, session_id):
        path = os.path.join(self.SESSION_DIR, f"{session_id}.json")
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError as e:
                add_log(f"Error decoding JSON from session file {path}: {e}")
                return {} # Return empty state on error
        return {}

    def _save_session_state(self, session_id, state):
        os.makedirs(self.SESSION_DIR, exist_ok=True)
        path = os.path.join(self.SESSION_DIR, f"{session_id}.json")
        with open(path, "w") as f:
            json.dump(state, f)
            
    @override
    
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        slack_token = ctx.session.state.get("slack_token")
        channel_id = ctx.session.state.get("channel_id")
        query = ctx.session.state.get("query")

        session_id = self._get_session_id(ctx)
        file_state = self._load_session_state(session_id)
        previous_qas = file_state.get("previous_qas", [])

        if not slack_token or not channel_id:
            yield Event(author=self.name, content={"role": "user", "parts": [{"text": "Error: Missing slack_token or channel_id"}]})
            return

        add_log("Fetching messages from Slack...")
        # Step 1: Fetch messages from the Slack channel
        fetch_agent = LlmAgent(
            name="fetch_messages",
            model=GEMINI_2_5_FLASH,
            instruction=f"""
<objective>
    Retrieve recent Slack messages from a specific channel to support 
    downstream analysis (participation tracking, topic extraction, sentiment analysis).
  </objective>

  <task>
    - Use the <tool>api_request</tool> tool to make an HTTP GET request 
      to the Slack API endpoint:
      <url>https://slack.com/api/conversations.history</url>.
  </task>

  <requirements>
    <parameter name="channel">{channel_id}</parameter>
    <parameter name="limit">100</parameter>
    <header key="Authorization">Bearer {slack_token}</header>
    <header key="Content-Type">application/json</header>
  </requirements>

  <output>
    - For each message in the response, extract:
      <field>user_id</field>
      <field>username</field> 
      <field>text</field> 
      <field>timestamp</field>
    - Ensure the output is a structured list (e.g., JSON or table format).
  </output>

  <guidelines>
    - Exclude system or bot-generated messages unless explicitly relevant.
    - Normalize timestamps into a consistent format (ISO 8601 preferred).
    - If the API response includes pagination (has_more=true), clearly note it 
      so that additional requests can be made later.
    - Ensure sensitive data such as tokens are never logged or exposed 
      in the final output.
  </guidelines>

  <success_criteria>
    - Successfully fetches up to 100 recent messages from the given channel.
    - Returns only the required fields in a clean, structured format.
    - Provides a reliable dataset for further agents (structuring, sentiment, query handling).
  </success_criteria>
To do this, you must call the `api_request` tool with the following arguments:
- `method`: 'GET'
- `url`: f'https://slack.com/api/conversations.history?channel={channel_id}&limit=100'
- `headers`: {{"Authorization": f'Bearer {slack_token}', 'Content-Type': 'application/json'}}

""",
            tools=[*ApiRequestTools().get_tools()],
            output_key="messages_result",
        )
        ctx.branch = fetch_agent.name
        async for event in fetch_agent.run_async(ctx):
            yield event

        if "messages_result" not in ctx.session.state:
            yield Event(author=self.name, content={"role": "user", "parts": [{"text": "Error: Failed to fetch messages from Slack."}]})
            return
        add_log("Analysing data")
        # Step 2: Analyze the fetched data
        analysis_agent = LlmAgent(
            name="analyze_data",
            model=GEMINI_2_5_FLASH,
            instruction=f"""
<objective>
    Transform raw Slack messages into a structured, insightful analysis that 
    supports downstream queries such as:
    - "Who was most active this week?"
    - "What’s the sentiment trend this month?"
    - "What is the project progress?"
  </objective>

  <inputs>
    - Slack messages including: user_id, username, text, timestamp, reactions (if available).
    - Time range is implicitly defined by the fetched messages.
  </inputs>

  <tasks>
    1. <activity_analysis>
       - Count messages per user.
       - Track activity over time (daily/weekly buckets).
       - Identify top contributors.
    </activity_analysis>

    2. <sentiment_analysis>
       - Assign sentiment to each message: positive, negative, neutral.
       - Aggregate sentiment by user and by time period (daily, weekly, monthly).
       - Identify sentiment trends (improving, declining, fluctuating).
       - Highlight extreme cases (very positive, very negative).
    </sentiment_analysis>

    3. <topic_analysis>
       - Extract recurring keywords, themes, or hashtags (trending topics).
       - Group messages into topic clusters (e.g., product launch, bugs, deadlines).
       - Track how topic frequency changes over time.
    </topic_analysis>

    4. <engagement_analysis>
       - Incorporate reactions (👍, ❤️, 👎) as indicators of agreement or feedback.
       - Highlight messages with high engagement.
       - Detect unanswered or ignored questions.
    </engagement_analysis>

    5. <qualitative_insights>
       - Summarize user opinions, frustrations, and suggestions.
       - Identify concerns raised repeatedly across different users.
       - Capture indicators of progress (milestones reached, blockers discussed).
    </qualitative_insights>
  </tasks>

  <guidelines>
    - Normalize timestamps into weekly and monthly groupings for trend analysis.
    - Provide both quantitative (counts, percentages) and qualitative (insights, summaries) outputs.
    - Ensure analysis is comprehensive but structured, so the next agent can query it easily.
  </guidelines>

  <output>
    Use the following JSON schema:
    <output_json_schema>
    {AnalysisResult.model_json_schema()}
    ⚠️ Do not include any keys outside of this schema. 
    All progress-related insights must be nested inside the `progress` object only.
    Do NOT repeat them at the root level.
    </output_json_schema>
  </output>

  <data>
    {ctx.session.state["messages_result"]}
  </data>

  <success_criteria>
    - Rich, queryable analysis that answers both quantitative and qualitative questions.
    - Clear aggregation of activity, sentiment, topics, engagement, and progress signals.
    - No raw Slack data leakage — only structured insights are returned.
  </success_criteria>
""",
            output_key="analysis_result",
        )
        ctx.branch = analysis_agent.name
        async for event in analysis_agent.run_async(ctx):
            yield event
        # print("RAW ANALYSIS RESULT:", ctx.session.state.get("raw_analysis_result"))
        # raw = ctx.session.state["raw_analysis_result"]
        # if isinstance(raw, str):
        #     raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
        # ctx.session.state["raw_analysis_result"] = raw
        
        # async for event in structure_output(
        #     input_key="raw_analysis_result",
        #     schema=AnalysisResult,
        #     output_key="analysis_result",
        #     ctx=ctx
        # ):
        #     yield event

        if "analysis_result" not in ctx.session.state:
            yield Event(author=self.name, content={"role": "user", "parts": [{"text": "Error: Failed to analyze Slack data."}]})
            return

        add_log("Generating answer...")
        if query:
            query_agent = LlmAgent(
                name="answer_query",
                model=GEMINI_2_5_FLASH,
                instruction=f"""
<objective>
    Interpret the user’s natural language query and answer it based on 
    the structured Slack analysis data.
  </objective>

  <inputs>
    - Analysis Data: {ctx.session.state["analysis_result"]}
    - User Query: {query}
    - Previous Q&A: {previous_qas}
  </inputs>

  <capabilities>
    - Answer participation-related queries (e.g., "Who was most active this week?").
    - Answer sentiment-related queries (e.g., "What’s the sentiment trend this month?").
    - Answer topic-related queries (e.g., "What are the trending discussions?").
    - Answer progress-related queries (e.g., "What is the project progress?").
    - Provide summaries when exact answers cannot be found.
  </capabilities>

  <guidelines>
    - Use previous Q&A to resolve references and context in follow-up questions.
    - Always ground answers in the analysis data provided.
    - Use both quantitative (counts, percentages, trends) and qualitative (opinions, concerns, suggestions) insights.
    - If a query requires time-specific data (week, month), look for aggregated data in the analysis.
    - If analysis data is missing or insufficient, state this clearly instead of guessing.
    - Keep the answer concise, clear, and user-friendly.
  </guidelines>

  <output>
    Provide a natural language answer that directly addresses the user’s query.
    - If the query is about project progress, ensure all relevant details (milestones, blockers, overall summary) are included within the `progress` field of the JSON output.
    - If the query asks for a detailed analysis, summarize everything relevant.
    Include supporting details (numbers, names, trends, or summaries) where relevant.
  </output>

  <success_criteria>
    - Answers are accurate, grounded in provided data, and easy to understand.
    - Supports a wide variety of query types (activity, sentiment, topics, progress).
    - Never fabricates information beyond the given analysis data.
  </success_criteria>

  **IMPORTANT**:“All project progress insights (milestones, blockers, overall summary) must be nested inside the progress field in the JSON output.”
""",
                output_key="query_answer",
            )
            ctx.branch = query_agent.name
            async for event in query_agent.run_async(ctx):
                yield event
            
            if "query_answer" in ctx.session.state:
                previous_qas.append({"query": query, "answer": ctx.session.state["query_answer"]})
                # Keep only the last 10 Q&As
                previous_qas = previous_qas[-10:]
                file_state["previous_qas"] = previous_qas
                self._save_session_state(session_id, file_state)
                yield Event(author=self.name, content={"role": "user", "parts": [{"text": ctx.session.state["query_answer"]}]})
        else:
            # If no query is provided, return the analysis result
            yield Event(author=self.name, content={"role": "user", "parts": [{"text": str(ctx.session.state["analysis_result"])}]})
