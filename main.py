
# import argparse
# import asyncio
# import os

# from agent import SlackAnalyticsAgent
# from common import run_agent_with_common_setup, raise_if_env_absent

# app_name = "slack_analytics_app"

# async def main():
#     # Validate required environment variables
#     raise_if_env_absent(["SLACK_BOT_TOKEN"])

#     # Parse command line arguments
#     parser = argparse.ArgumentParser(description="Slack Analytics Agent")
#     parser.add_argument("--channel_id", type=str, required=True, help="Slack channel ID to analyze")
#     parser.add_argument("--query", type=str, help="Optional: A specific query to ask about the channel")
#     args = parser.parse_args()

#     # Prepare session state
#     session_state = {
#         "slack_token": os.environ["SLACK_BOT_TOKEN"],
#         "channel_id": args.channel_id,
#         "query": args.query,
#     }

#     # Run the agent with common setup
#     await run_agent_with_common_setup(
#         app_name=app_name,
#         agent_class=SlackAnalyticsAgent,
#         agent_name="slack_analytics_agent",
#         session_state=session_state,
#     )

# def run():
#     asyncio.run(main())

# if __name__ == "__main__":
#     run()

from app import app, raise_if_env_absent

if __name__ == "__main__":
    raise_if_env_absent(["SLACK_BOT_TOKEN"])
    app.run(debug=True)
