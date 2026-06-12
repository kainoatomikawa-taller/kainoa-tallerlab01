import asyncio
import json

import db
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

# Reusable enum value lists, kept in one place so the schemas stay consistent.
PRIORITIES = ["low", "medium", "high", "critical"]
STATUSES = ["todo", "in_progress", "done"]

# The named server instance everything attaches to.
app = Server("project-manager")


@app.list_tools()
async def list_tools() -> list[Tool]:
    """Return the menu of tools Claude can call.

    Claude calls this on connect to discover what's available. Each Tool
    describes its name, when to use it (description), and what arguments it
    accepts (inputSchema). The MCP SDK validates incoming calls against these
    schemas before our handlers ever run.
    """
    return [
        Tool(
            name="create_task",
            description=(
                "Create a new project task. Use this when the user wants to "
                "add a to-do item or track a new piece of work. Requires a "
                "title and a priority level."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Short name of the task.",
                    },
                    "description": {
                        "type": "string",
                        "description": "Optional longer details about the task.",
                    },
                    "priority": {
                        "type": "string",
                        "enum": PRIORITIES,
                        "description": "How urgent/important the task is.",
                    },
                },
                "required": ["title", "priority"],
            },
        ),
        Tool(
            name="list_tasks",
            description=(
                "List existing tasks, optionally filtered by status and/or "
                "priority. Use this when the user wants to see, review, or "
                "find tasks. With no filters it returns all tasks."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "enum": STATUSES,
                        "description": "Only return tasks with this status.",
                    },
                    "priority": {
                        "type": "string",
                        "enum": PRIORITIES,
                        "description": "Only return tasks with this priority.",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="update_task",
            description=(
                "Update the status of an existing task by its ID. Use this "
                "when the user wants to mark a task as started, finished, or "
                "moved back to the to-do list."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {
                        "type": "integer",
                        "description": "The ID of the task to update.",
                    },
                    "status": {
                        "type": "string",
                        "enum": STATUSES,
                        "description": "The new status for the task.",
                    },
                },
                "required": ["id", "status"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Route incoming tool calls to the correct db function.

    Required args use arguments["key"] — the schema guarantees they're present.
    Optional args use arguments.get("key") — they may be absent.
    Results are serialized to JSON text so Claude can read them.
    """
    if name == "create_task":
        result = await db.create_task(
            arguments["title"],
            arguments.get("description", ""),
            arguments["priority"],
        )
    elif name == "list_tasks":
        result = await db.list_tasks(
            arguments.get("status"),
            arguments.get("priority"),
        )
    elif name == "update_task":
        result = await db.update_task(arguments["id"], arguments["status"])
    else:
        raise ValueError(f"Unknown tool: {name}")

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def main() -> None:
    """Initialize the database then start the server on stdio."""
    await db.init_db()
    async with stdio_server() as (read, write):
        await app.run(read, write, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
