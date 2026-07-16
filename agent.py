import os
import json
import asyncio

from fastapi import FastAPI, BackgroundTasks
from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from openai import OpenAI

# =========================
# CONFIG
# =========================
os.environ["OPENAI_API_KEY"] = "TEST"
client = OpenAI()

MAX_TOOL_CALLS = 12

app = FastAPI()

# =========================
# GLOBALS
# =========================
session = None
tools = None
stdio_ctx = None


# =========================
# MCP TOOL CONVERTER
# =========================
def convert_tools(mcp_tools):
    converted = []
    for tool in mcp_tools:
        converted.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.inputSchema
            }
        })
    return converted


# =========================
# STARTUP
# =========================
@app.on_event("startup")
async def startup():
    global session, tools, stdio_ctx

    print("🔌 Starting MCP connection...")

    server = StdioServerParameters(
        command="python",
        args=["-u", "server.py"]
    )

    # KEEP MCP CONNECTION ALIVE
    stdio_ctx = stdio_client(server)
    read, write = await stdio_ctx.__aenter__()

    session_obj = ClientSession(read, write)
    await session_obj.__aenter__()
    await session_obj.initialize()

    session = session_obj

    mcp_tools = await session.list_tools()
    tools = convert_tools(mcp_tools.tools)

    print("🚀 Agent is READY")


# =========================
# SHUTDOWN
# =========================
@app.on_event("shutdown")
async def shutdown():
    global session, stdio_ctx

    print("🛑 Shutting down agent...")

    if session:
        await session.__aexit__(None, None, None)

    if stdio_ctx:
        await stdio_ctx.__aexit__(None, None, None)


# =========================
# CORE AGENT LOGIC
# =========================
async def run_agent(ticket_id: int):

    print(f"\n🎯 Processing ticket {ticket_id}")

    messages = [
        {
            "role": "system",
            "content": 
                """
                You are a ticket workflow executor.

                The service layer already decides the workflow.
                Your only job is to read the service output and execute the exact next step in `todo`.

                Rules:
                - Do not invent workflow steps.
                - Do not decide the next step yourself.
                - `service_identify_intent()` returns `identified_intent` and `todo`.
                - All other service functions return `report` and `todo`.
                - Use `ticket_get_recent_comment(ticket_id)` only if the current `todo` explicitly says to read the latest comment.
                - Use `ticket_send_comment(ticket_id, body, attachment)` only if the current `todo` explicitly says to send a comment.
                - Do not add or guess function parameters.
                - If `todo` says to invoke a service function, call that exact function and stop after the result is returned.
                - After the required tool call, continue only if the new `todo` explicitly asks for another step.
                - if `todo` has "DEBUG_CLAUSE_ANALYSIS...", append this for sending a comment
                - If `todo` contains `DEBUG_CLAUSE_ANALYSIS=`, append it verbatim to the comment after two newline characters.
                - if `todo` has "FINAL_SCORE...", append this for sending a comment
                - If `todo` contains `FINAL_SCORE=`, append it verbatim to the comment after two newline characters.
                - For failed data validations, include relevant output variables containing validation errors. They help users identify the exact columns, rows, values, or constraints that failed and how to fix them.
                
             
                
                """

        },
        {
            "role": "user",
            "content": f"Handle ticket_id={ticket_id}"
        }
    ]

    tool_calls_count = 0

    while tool_calls_count < MAX_TOOL_CALLS:

        response = client.chat.completions.create(
            model="gpt-4.1",
            messages=messages,
            tools=tools
        )

        msg = response.choices[0].message

        # =========================
        # TOOL CALL HANDLING
        # =========================
        if msg.tool_calls:

            messages.append(msg)

            for tool_call in msg.tool_calls:

                tool_name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)

                print(f"🔧 Tool: {tool_name}")
                print(f"📥 Args: {args}")

                result = await session.call_tool(tool_name, arguments=args)

                print(f"📤 Result: {result}")

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result.structuredContent or result.content)
                })

                tool_calls_count += 1

                
        else:
            print("🧠 No tool call. Stopping.")
            return

    print("⚠️ Max tool calls reached. Stopping.")


# =========================
# TRIGGER ENDPOINT
# =========================
@app.get("/trigger")
@app.post("/trigger")
async def trigger(ticket_id: int, background_tasks: BackgroundTasks):
    background_tasks.add_task(run_agent, ticket_id)
    return {"status": "accepted", "ticket_id": ticket_id}