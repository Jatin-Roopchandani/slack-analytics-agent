from flask import Flask, render_template, request, Response, stream_with_context, redirect, url_for
from common import get_logs, run_agent_for_web, add_log
from agent import SlackAnalyticsAgent
import asyncio
import logging
from common import raise_if_env_absent
import os
from threading import Thread

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

@app.route("/stream_logs")
def stream_logs():
    def generate_logs():
        while True:
            logs = get_logs()
            for log in logs:
                yield f"data: {log}\n\n"
            # Add a small delay to prevent busy-waiting
            import time
            time.sleep(0.5)

    return Response(stream_with_context(generate_logs()), mimetype="text/event-stream")

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/run_analysis", methods=["POST"])
def run_analysis():
    slack_token = os.environ.get("SLACK_BOT_TOKEN")
    channel_id = request.form["channel_id"]
    query = request.form["query"]

    session_state = {
        "slack_token": slack_token,
        "channel_id": channel_id,
        "query": query,
    }

    def run_agent_in_thread():
        asyncio.run(
            run_agent_for_web(
                app_name="slack_analytics_app",
                agent_class=SlackAnalyticsAgent,
                agent_name="slack_analytics_agent",
                session_state=session_state
            )
        )

    thread = Thread(target=run_agent_in_thread)
    thread.start()

    return redirect(url_for("results"))

@app.route("/results")
def results():
    return render_template("index.html")

if __name__ == "__main__":
    raise_if_env_absent(["SLACK_BOT_TOKEN"])
    app.run(debug=True)
