"""SSE entrypoint for the Project Manager MCP server.

This is the *deployed* counterpart to server.py. Same tools, same database —
only the transport changes: stdio (local pipe) becomes SSE (over HTTP), so the
server can run on a cloud host like Railway and be reached over the network.

We import `app` from server.py so all tool definitions and handlers are reused;
none of that logic is duplicated here.
"""

import os
from contextlib import asynccontextmanager

import uvicorn
from mcp.server.sse import SseServerTransport
from starlette.applications import Starlette
from starlette.routing import Mount, Route

import db
from server import app

# Bind port: Railway injects PORT; fall back to 8000 for local testing.
PORT = int(os.environ.get("PORT", 8000))

# The SSE transport. The path here must match the mounted POST route below.
sse = SseServerTransport("/messages/")


async def handle_sse(request):
    """GET /sse — open the SSE stream and run the MCP server over it.

    Claude Code connects here first. connect_sse() yields read/write streams
    that we hand to the exact same app.run(...) used by the stdio entrypoint.
    """
    async with sse.connect_sse(
        request.scope, request.receive, request._send
    ) as (read, write):
        await app.run(read, write, app.create_initialization_options())


@asynccontextmanager
async def lifespan(app):
    """Run init_db() once on startup, before any request is served."""
    await db.init_db()
    yield


# Wire the two endpoints together with the startup hook.
starlette_app = Starlette(
    routes=[
        Route("/sse", endpoint=handle_sse),
        # handle_post_message is itself an ASGI app, so we mount it directly.
        Mount("/messages/", app=sse.handle_post_message),
    ],
    lifespan=lifespan,
)


if __name__ == "__main__":
    uvicorn.run(starlette_app, host="0.0.0.0", port=PORT)
