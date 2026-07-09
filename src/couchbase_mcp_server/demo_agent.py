from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from agents import Agent, AsyncOpenAI, OpenAIChatCompletionsModel, Runner, gen_trace_id, trace
from agents import set_tracing_disabled
from agents.mcp import MCPServerStdio

from .config import load_environment, require_nebius_api_key

DEFAULT_QUESTIONS = [
    "List the top 5 hotels by the highest aggregate rating.",
    "Recommend a flight and hotel from New York to San Francisco.",
]

AGENT_INSTRUCTIONS = """
You are a practical Couchbase travel-data assistant.

Use the Couchbase MCP tools when the user asks about hotels, airports, airlines,
routes, or landmarks. The data is in the `travel-sample` bucket and primarily in
the `inventory` scope.

Couchbase hierarchy:
- Cluster -> Bucket -> Scope -> Collection -> Document.
- The relevant collections include `airport`, `airline`, `route`, `landmark`, and `hotel`.

SQL++ rules:
- The MCP server sets the query context to the configured bucket and scope.
- Use only the collection name in the FROM clause, for example FROM `hotel`.
- Wrap all identifiers in backticks, including collections, fields, scopes, and buckets.
- Prefer SELECT queries. Mutations are disabled unless the server is explicitly configured for them.
- Keep result sets compact with LIMIT.
- If a query fails, inspect scopes/collections or adjust the SQL++ rather than guessing.

When answering, summarize the useful result, mention any relevant limitations, and avoid exposing
raw JSON unless the user asks for it.
""".strip()


def build_model() -> OpenAIChatCompletionsModel:
    api_key = require_nebius_api_key()
    base_url = os.getenv("NEBIUS_BASE_URL") or os.getenv(
        "OPENAI_BASE_URL", "https://api.studio.nebius.ai/v1/"
    )
    model_name = os.getenv("NEBIUS_MODEL", "meta-llama/Meta-Llama-3.1-8B-Instruct")
    client = AsyncOpenAI(api_key=api_key, base_url=base_url)
    return OpenAIChatCompletionsModel(model=model_name, openai_client=client)


async def run_questions(questions: Sequence[str], env_file: Path) -> None:
    disable_tracing = os.getenv("OPENAI_AGENTS_DISABLE_TRACING", "true").lower() == "true"
    set_tracing_disabled(disable_tracing)

    server_args = [
        "-m",
        "couchbase_mcp_server.mcp_server",
        "--env-file",
        str(env_file),
    ]
    async with MCPServerStdio(
        name="Couchbase MCP Server",
        params={"command": sys.executable, "args": server_args},
        cache_tools_list=True,
    ) as server:
        agent = Agent(
            name="Assistant",
            instructions=AGENT_INSTRUCTIONS,
            model=build_model(),
            mcp_servers=[server],
            mcp_config={
                "convert_schemas_to_strict": True,
                "include_server_in_tool_names": True,
            },
        )

        for question in questions:
            trace_id = gen_trace_id()
            with trace("Couchbase MCP demo", trace_id=trace_id):
                result = await Runner.run(starting_agent=agent, input=question)
            print(f"\nQ: {question}\n")
            print(result.final_output)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Couchbase MCP OpenAI Agents demo.")
    parser.add_argument("questions", nargs="*", help="Questions to ask the agent.")
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to the dotenv file used by the agent and MCP server.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    env_file = Path(args.env_file).resolve()
    load_environment(env_file)
    questions = args.questions or DEFAULT_QUESTIONS
    asyncio.run(run_questions(questions, env_file))


if __name__ == "__main__":
    main()

