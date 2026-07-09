from datetime import datetime


def send_agent_message(
    state,
    sender,
    receiver,
    content
):

    messages = state.get(
        "agent_messages",
        []
    )

    messages.append(
        {
            "timestamp": datetime.now().strftime(
                "%H:%M:%S"
            ),
            "sender": sender,
            "receiver": receiver,
            "content": content
        }
    )

    return messages

def get_messages_for_agent(
    state,
    agent_name
):

    return [

        message

        for message

        in state.get(
            "agent_messages",
            []
        )

        if message["receiver"]
        == agent_name
    ]