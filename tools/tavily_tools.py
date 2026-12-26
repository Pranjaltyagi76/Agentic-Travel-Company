from tavily import (
    TavilyClient
)

from config.settings import (
    TAVILY_API_KEY
)

from tools.base_tool import (
    BaseTool
)

from tools.tool_response import (
    ToolResponse
)


class TavilyTool(

    BaseTool

):

    def __init__(

        self

    ):

        self.client = TavilyClient(

            api_key=TAVILY_API_KEY

        )

    def run(

        self,

        query,

        **kwargs

    ):

        try:

            result = self.client.search(

                query=query,

                search_depth="advanced",

                max_results=5

            )

            return ToolResponse(

                success=True,

                tool_name="Tavily",

                source="Tavily",

                data=result

            )

        except Exception as e:

            return ToolResponse(

                success=False,

                tool_name="Tavily",

                source="Tavily",

                error=str(e)

            )

def search_context(data, max_chars=900):
    """Reduce a Tavily response to the text an LLM prompt needs.

    The raw response carries scores, ids and long page extracts. Four agents
    put search results in prompts at the same moment, and Groq's free tier
    allows only 8,000 tokens a minute per model.
    """
    results = (data or {}).get("results", []) if isinstance(data, dict) else []
    return "\n\n".join(
        f"{r.get('title', '')}\n{(r.get('content') or '')[:max_chars]}"
        for r in results
    )
