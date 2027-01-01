from state.trip_details import MAX_TRAVELERS, clean_date


def update_requirements(

    requirements,

    revision_request

):

    updated = requirements.copy()

    if (

        revision_request.get(

            "days"

        )

        is not None

    ):

        updated["days"] = (

            revision_request.get(

                "days"

            )

        )

    if (

        revision_request.get(

            "budget"

        )

        is not None

    ):

        updated["budget"] = (

            revision_request.get(

                "budget"

            )

        )

    if (

        revision_request.get(

            "destination"

        )

    ):

        updated["destination"] = (

            revision_request.get(

                "destination"

            )

        )

    if (

        revision_request.get(

            "hotel_preference"

        )

    ):

        updated["hotel_preference"] = (

            revision_request.get(

                "hotel_preference"

            )

        )

    if (

        revision_request.get(

            "transport_preference"

        )

    ):

        updated["transport_preference"] = (

            revision_request.get(

                "transport_preference"

            )

        )

    if (

        revision_request.get(

            "travel_style"

        )

    ):

        updated["travel_style"] = (

            revision_request.get(

                "travel_style"

            )

        )

    if revision_request.get("destination"):

        # The old destination's town would give the wrong weather.
        updated["main_town"] = str(revision_request.get("main_town") or "")

    depart_date = clean_date(revision_request.get("depart_date"))

    if depart_date:

        updated["depart_date"] = depart_date

    travelers = revision_request.get("travelers")

    if isinstance(travelers, int) and 1 <= travelers <= MAX_TRAVELERS:

        updated["travelers"] = travelers

    if revision_request.get("passport"):

        updated["passport"] = str(revision_request["passport"])

    return updated
