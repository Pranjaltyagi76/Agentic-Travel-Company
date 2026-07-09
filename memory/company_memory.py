import json
import os


MEMORY_FILE = "memory/company_memory.json"


def load_memory():

    if not os.path.exists(
        MEMORY_FILE
    ):

        return []

    with open(
        MEMORY_FILE,
        "r"
    ) as file:

        return json.load(
            file
        )


def save_memory(
    memory
):

    with open(
        MEMORY_FILE,
        "w"
    ) as file:

        json.dump(
            memory,
            file,
            indent=4
        )

def add_trip_memory(

    destination,

    budget,

    approved,

    comments

):

    memory = load_memory()

    memory.append(

        {

            "destination":
            destination,

            "budget":
            budget,

            "approved":
            approved,

            "comments":
            comments

        }

    )

    save_memory(
        memory
    )

def get_destination_history(

    destination

):

    memory = load_memory()

    return [

        item

        for item in memory

        if

        item["destination"]
        ==
        destination

    ]