from __future__ import annotations

import argparse
from typing import Callable

from .agent import ScreenContextAgent
from .memory import MemoryRecord


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="screen-agent",
        description="Local AI screen context agent: capture, remember, search, summarize, and answer.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    capture_once = subparsers.add_parser("capture-once", help="Capture and remember one screen frame.")
    capture_once.add_argument("--monitor", type=int, default=1)
    capture_once.add_argument("--delay", type=float, default=0.0, help="Seconds to wait before capture.")
    capture_once.set_defaults(handler=handle_capture_once)

    capture = subparsers.add_parser("capture", help="Continuously capture screen context.")
    capture.add_argument("--interval", type=float, default=5.0)
    capture.add_argument("--monitor", type=int, default=1)
    capture.set_defaults(handler=handle_capture)

    search = subparsers.add_parser("search", help="Search remembered screen context.")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=8)
    search.set_defaults(handler=handle_search)

    summarize = subparsers.add_parser("summarize", help="Summarize recent screen context.")
    summarize.add_argument("--minutes", type=int, default=30)
    summarize.set_defaults(handler=handle_summarize)

    timeline = subparsers.add_parser("timeline", help="Show app-aware recent context timeline.")
    timeline.add_argument("--minutes", type=int, default=60)
    timeline.add_argument("--limit", type=int, default=20)
    timeline.set_defaults(handler=handle_timeline)

    latest = subparsers.add_parser("latest", help="Show the latest captured memory and screenshot path.")
    latest.set_defaults(handler=handle_latest)

    ask = subparsers.add_parser("ask", help="Ask a question about remembered screen context.")
    ask.add_argument("question")
    ask.add_argument("--limit", type=int, default=8)
    ask.add_argument("--delay", type=float, default=0.0, help="Seconds to wait before capturing current screen.")
    ask.add_argument(
        "--no-capture",
        action="store_true",
        help="Answer from existing memory without capturing the current screen first.",
    )
    ask.set_defaults(handler=handle_ask)

    code = subparsers.add_parser("code", help="Coding assistant mode for VSCode/terminal context.")
    code.add_argument("--question", default=None, help="Ask a targeted coding question.")
    code.add_argument("--minutes", type=int, default=60)
    code.add_argument("--delay", type=float, default=0.0, help="Seconds to wait before capturing current coding screen.")
    code.add_argument(
        "--no-capture",
        action="store_true",
        help="Use existing coding memory without capturing the current screen first.",
    )
    code.set_defaults(handler=handle_code)

    meeting = subparsers.add_parser("meeting", help="Meeting mode for Zoom/Meet/Teams context.")
    meeting.add_argument("--minutes", type=int, default=90)
    meeting.set_defaults(handler=handle_meeting)

    voice = subparsers.add_parser("voice", help="Listen to a voice question and answer from memory.")
    voice.add_argument("--minutes", type=int, default=20)
    voice.set_defaults(handler=handle_voice)

    workflow = subparsers.add_parser("workflow", help="Find the context needed for an autonomous workflow.")
    workflow.add_argument("goal")
    workflow.add_argument("--limit", type=int, default=8)
    workflow.set_defaults(handler=handle_workflow)

    args = parser.parse_args()
    handler: Callable[[argparse.Namespace], None] = args.handler
    handler(args)


def handle_capture_once(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    result = agent.capture_once(monitor=args.monitor, delay=args.delay)
    print(result.message)


def handle_capture(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(f"Capturing monitor {args.monitor} every {args.interval} seconds. Press Ctrl+C to stop.")
    try:
        agent.capture_loop(interval=args.interval, monitor=args.monitor)
    except KeyboardInterrupt:
        print("\nCapture stopped.")


def handle_search(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print_records(agent.search(args.query, limit=args.limit))


def handle_summarize(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(agent.summarize_recent(minutes=args.minutes))


def handle_timeline(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(agent.timeline(minutes=args.minutes, limit=args.limit))


def handle_latest(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(agent.latest())


def handle_ask(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(
        agent.ask(
            args.question,
            limit=args.limit,
            capture_current=not args.no_capture,
            delay=args.delay,
        )
    )


def handle_code(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(
        agent.code_mode(
            question=args.question,
            minutes=args.minutes,
            capture_current=not args.no_capture,
            delay=args.delay,
        )
    )


def handle_meeting(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(agent.meeting_mode(minutes=args.minutes))


def handle_voice(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(agent.voice_mode(minutes=args.minutes))


def handle_workflow(args: argparse.Namespace) -> None:
    agent = ScreenContextAgent()
    print(agent.workflow(args.goal, limit=args.limit))


def print_records(records: list[MemoryRecord]) -> None:
    if not records:
        print("No matching memories found.")
        return
    for record in records:
        snippet = " ".join(record.visible_text.split())[:260]
        print(f"#{record.id} | score={record.score:.3f} | {record.timestamp}")
        print(f"App: {record.app_name}")
        print(f"Mode: {record.mode} | Change: {record.change_type}")
        print(f"Window: {record.window_title}")
        if snippet:
            print(f"Text: {snippet}")
        print(f"Screenshot: {record.screenshot_path}")
        print()


if __name__ == "__main__":
    main()
