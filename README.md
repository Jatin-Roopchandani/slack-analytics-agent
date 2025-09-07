# Slack Analytics Agent

This agent connects to a Slack workspace, fetches data from a specified channel, and provides AI-powered insights.

## CLI Interface

To run the agent, you need to provide a Slack channel ID and an optional query.

**Prerequisites:**

1.  **Slack Bot Token:** You need a Slack bot token with the `conversations:history` scope. The bot must be a member of the channel you want to analyze.
2.  **Environment Variable:** Set the `SLACK_BOT_TOKEN` environment variable with your bot token.

**Usage:**

```bash
export SLACK_BOT_TOKEN="your-slack-bot-token"
python main.py --channel_id <your-channel-id> --query "<your-query>"
```

**Arguments:**

*   `--channel_id`: (Required) The ID of the Slack channel to analyze.
*   `--query`: (Optional) A natural language query about the channel's activity, sentiment, or topics. If not provided, the agent will return a summary of the analysis.

## Agent Behavior

The agent performs the following steps:

1.  **Fetch Messages:** It fetches the last 100 messages from the specified Slack channel using the Slack API.
2.  **Analyze Data:** It analyzes the fetched messages to extract the following information:
    *   **User Activity:** The number of messages sent by each user.
    *   **Sentiment:** The overall sentiment of the channel (positive, negative, neutral).
    *   **Trending Topics:** The most frequently discussed topics in the channel.
3.  **Answer Query:** If a query is provided, the agent answers it based on the analysis. Otherwise, it returns the analysis summary.