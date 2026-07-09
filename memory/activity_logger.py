from datetime import datetime


def log_activity(
    state,
    agent_name,
    activity
):

    logs = state.get(
        "activity_log",
        []
    )

    logs.append(
        {
            "time": datetime.now().strftime(
                "%H:%M:%S"
            ),
            "agent": agent_name,
            "activity": activity
        }
    )

    return logs