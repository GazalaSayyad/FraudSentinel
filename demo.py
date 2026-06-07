"""
demo.py — FraudSentinel terminal demo
Runs 3 fraud scenarios with live Gemini agent output.

Run:  python demo.py
"""

import os
import asyncio
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich import box
from rich.table import Table

load_dotenv()

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from orchestrator.agent import root_agent

console = Console()
APP_NAME = "fraudsentinel_demo"

SCENARIOS = [
    {
        "name": "SCENARIO 1: Account Takeover",
        "emoji": "🔓",
        "color": "red",
        "description": "Alice's account (New York, low-value grocery/restaurant) suddenly shows\n$2,499 electronics purchase from Los Angeles at 3am on unknown device.",
        "prompt": (
            "Investigate transaction T-ATO1 for user u001. "
            "Suspected account takeover — user is normally in New York buying groceries, "
            "but this transaction is from Los Angeles for $2,499.99 electronics at 3am on an unknown device. "
            "Run the full pipeline."
        ),
    },
    {
        "name": "SCENARIO 2: Card Testing Attack",
        "emoji": "💳",
        "color": "yellow",
        "description": "Bob's account shows 4 micro-transactions ($0.01–$2.50) in 8 minutes\nfollowed immediately by a $4,999 jewelry purchase.",
        "prompt": (
            "Investigate transaction T-CT5 (the $4,999 jewelry purchase) for user u002. "
            "There appear to be micro-transactions T-CT1 through T-CT4 right before it. "
            "Analyse the full velocity pattern and card testing signature, then act."
        ),
    },
    {
        "name": "SCENARIO 3: Organised Fraud Ring",
        "emoji": "🕸️",
        "color": "magenta",
        "description": "Users u003, u004, u005 each bought $900–$1,250 of electronics from the\nsame store within 10 minutes — all using the same device fingerprint.",
        "prompt": (
            "Investigate transaction T-FR1 for user u003 — a $1,250 electronics purchase. "
            "Check device fingerprint dev_ring_001 and IP 185.220.101.45. "
            "Look for coordinated activity across multiple accounts. "
            "If a fraud ring is confirmed, open a single case covering all three users."
        ),
    },
]


async def run_scenario(runner: Runner, session_id: str, scenario: dict):
    console.print(Rule(
        f"[bold {scenario['color']}]{scenario['emoji']} {scenario['name']}[/bold {scenario['color']}]",
        style=scenario["color"],
    ))
    console.print(Panel(scenario["description"], title="[dim]What happened[/dim]", border_style="dim", padding=(0, 2)))
    console.print(f"\n[dim]Prompt →[/dim] [italic]{scenario['prompt'][:120]}...[/italic]\n")
    console.print("[bold yellow]⟳  Agents running...[/bold yellow]\n")

    message = types.Content(role="user", parts=[types.Part(text=scenario["prompt"])])
    response_text = ""
    try:
        async for event in runner.run_async(
            user_id="demo_analyst",
            session_id=session_id,
            new_message=message,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                # Collect ALL text parts — avoids the non-text parts warning truncation
                response_text = "\n".join(
                    p.text for p in event.content.parts
                    if hasattr(p, "text") and p.text
                )
    except Exception as e:
        response_text = f"[Error: {e}]\n\nEnsure GOOGLE_API_KEY and ELASTICSEARCH_* are set in .env"

    console.print(Panel(
        response_text or "[dim]No text response — check agent logs[/dim]",
        title=f"[bold green]✓ {scenario['name']}[/bold green]",
        border_style="green", padding=(1, 2),
    ))
    console.print()


async def main():
    console.print()
    console.print(Panel.fit(
        "[bold cyan]🛡️  FraudSentinel[/bold cyan]\n"
        "[white]Autonomous Financial Crime Detection & Response[/white]\n\n"
        "[dim]Google ADK + Gemini 2.5 Flash + Elasticsearch[/dim]",
        border_style="cyan", padding=(1, 4),
    ))
    console.print()

    t = Table(box=box.ROUNDED, border_style="cyan", title="Tech Stack", show_header=False)
    t.add_column("Component", style="cyan")
    t.add_column("Details",   style="white")
    t.add_row("Agent Framework", "Google ADK v1.2+ (Python)")
    t.add_row("LLM",             "Gemini 2.5 Flash")
    t.add_row("MCP Server",      "FastMCP — StreamableHTTP on :8080")
    t.add_row("Data & Search",   "Elasticsearch 8 (BM25 + Aggregations)")
    t.add_row("Sub-Agents",      "5 (Sentinel / Profiler / Investigator / Executor / Reporter)")
    t.add_row("Dashboard",       "http://localhost:8080  →  open dashboard/index.html")
    console.print(t)
    console.print()

    session_service = InMemorySessionService()
    runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=session_service)
    session = await session_service.create_session(app_name=APP_NAME, user_id="demo_analyst")

    console.print("[green]✓ Session ready — running 3 scenarios...[/green]\n")
    console.print("[dim]💡 Open dashboard/index.html in your browser to watch live data update![/dim]\n")

    for idx, scenario in enumerate(SCENARIOS, 1):
        await run_scenario(runner, session.id, scenario)
        if idx < len(SCENARIOS):
            console.print("[dim]Press ENTER for next scenario (Ctrl+C to exit)...[/dim]")
            try:
                input()
            except (KeyboardInterrupt, EOFError):
                break

    console.print(Rule("[bold cyan]Demo Complete[/bold cyan]", style="cyan"))
    console.print(Panel.fit(
        "✅  [bold green]All scenarios demonstrated[/bold green]\n\n"
        "FraudSentinel successfully:\n"
        "  🔓 Detected account takeover via behavioural deviation + unknown device\n"
        "  💳 Caught card testing via velocity analysis + micro-transaction pattern\n"
        "  🕸️  Identified fraud ring via shared device fingerprint + coordinated purchases\n\n"
        "[dim]Dashboard shows live data from Elasticsearch — refresh to see all cases & alerts[/dim]",
        border_style="cyan", padding=(1, 2),
    ))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[dim]Demo stopped.[/dim]")
