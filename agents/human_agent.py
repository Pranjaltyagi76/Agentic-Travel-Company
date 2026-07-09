from memory.activity_logger import (
    log_activity
)

from memory.message_board import (
    send_agent_message
)

from memory.stream_events import (
    create_event
)


def human_agent(state):

    comments = state.get(
        "human_comments",
        ""
    )

    revision_tasks = []

    lower_comment = comments.lower()

    if (

        "budget" in lower_comment

        or

        "money" in lower_comment

        or

        "cheap" in lower_comment

    ):

        revision_tasks.append(
            {
                "agent":
                "Budget Agent",

                "task":
                "Reduce trip cost"
            }
        )

    if (

        "hotel" in lower_comment

    ):

        revision_tasks.append(
            {
                "agent":
                "Hotel Agent",

                "task":
                "Find cheaper hotels"
            }
        )

    if (

        "flight" in lower_comment

    ):

        revision_tasks.append(
            {
                "agent":
                "Flight Agent",

                "task":
                "Find cheaper flights"
            }
        )

    activities = log_activity(
        state,
        "Human Agent",
        "Created revision requests"
    )

    messages = send_agent_message(
        state,
        "Human Agent",
        "Company",
        comments
    )

    events = [

        create_event(
            "human_revision",
            "Human Agent",
            "Revision requested"
        )
    ]

    return {

        "revision_tasks":
        revision_tasks,

        "activity_log":
        activities,

        "agent_messages":
        messages,

        "events":
        events,

        "active_agent":
        "Human Agent"
    }
