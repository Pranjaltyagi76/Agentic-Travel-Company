import json
import re


def parse_llm_json(content):

    if not content:
        return None

    content = content.strip()

    content = re.sub(
        r"^```json",
        "",
        content,
        flags=re.IGNORECASE
    )

    content = re.sub(
        r"^```",
        "",
        content
    )

    content = re.sub(
        r"```$",
        "",
        content
    )

    content = content.strip()

    try:
        return json.loads(content)

    except Exception:
        return None


def invoke_llm_json(llm, prompt, retries=1):
    """Invoke `llm` and parse JSON, re-prompting on malformed output.

    On the first failure it appends a stern "JSON only" reminder and retries.
    `llm` is passed in (not imported) so callers keep their own patchable
    module-level llm reference. Returns the parsed object or None.
    """
    reminder = (
        "\n\nIMPORTANT: Your previous reply was not valid JSON. "
        "Return ONLY valid JSON. No prose, no markdown, no code fences."
    )

    for attempt in range(retries + 1):

        try:
            response = llm.invoke(
                prompt if attempt == 0 else prompt + reminder
            )
            parsed = parse_llm_json(response.content)
            if parsed is not None:
                return parsed
        except Exception:
            pass

    return None