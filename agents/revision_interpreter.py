import re

from config.llm import (
    llm_light as llm
)

from config.json_parser import (
    parse_llm_json
)


def interpret_revision(

    comments

):

    prompt = f"""
You are an AI Revision Interpreter.

Convert the user's revision request into JSON.

Return ONLY valid JSON.

Schema

{{
    "days": null,
    "budget": null,
    "destination": null,
    "reduce_budget": false,
    "hotel_preference": null,
    "transport_preference": null,
    "travel_style": null
}}

User Request

{comments}
"""

    try:

        response = llm.invoke(

            prompt

        )

        content = response.content

        result = parse_llm_json(

            content

        )

        if result is not None:

            return result

    except:

        pass

    return rule_based_revision(

        comments

    )


def rule_based_revision(

    comments

):

    revision = {

        "days":
        None,

        "budget":
        None,

        "destination":
        None,

        "reduce_budget":
        False,

        "hotel_preference":
        None,

        "transport_preference":
        None,

        "travel_style":
        None

    }

    day_match = re.search(

        r"(\d+)\s*day",

        comments.lower()

    )

    if day_match:

        revision["days"] = int(

            day_match.group(1)

        )

    if (

        "save more money"

        in

        comments.lower()

    ):

        revision["reduce_budget"] = True

    if (

        "cheaper hotel"

        in

        comments.lower()

    ):

        revision["hotel_preference"] = "budget"

    return revision

