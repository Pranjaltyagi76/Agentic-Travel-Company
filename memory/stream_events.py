def create_event(
    event_type,
    agent,
    content
):

    return {
        "event_type": event_type,
        "agent": agent,
        "content": content
    }