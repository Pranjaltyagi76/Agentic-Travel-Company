import re
from datetime import date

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
    "main_town": null,
    "reduce_budget": false,
    "hotel_preference": null,
    "transport_preference": null,
    "travel_style": null,
    "depart_date": null,
    "travelers": null,
    "passport": null
}}

Rules
- Leave everything the user did not ask to change as null.
- "main_town", only with a new destination, is the town or city there where
  most travellers stay, such as Denpasar for Bali.
- "depart_date" is the new leaving date as YYYY-MM-DD. Today is
  {date.today().isoformat()}.
- "travelers" is the new total number of people.
- "passport" is the country that issued the travellers' passports.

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

