"""Operator CLI for the sample-adapted agent. No .env loading or provisioning."""

import argparse
import asyncio
from dataclasses import asdict
import json
import os
from pathlib import Path

from .agent import AgentSettings, FoundryDigitalWorkerAgent, MemoryCommand, Turn
from .foundry import AgentError
from .memory import MemoryError
from .collaboration import CollaborationCommand, OPERATIONS, capability_status


ROOT = Path(__file__).resolve().parents[2]


async def run(settings, turn):
    if settings.collaboration_host != "disabled":
        raise AgentError("activity_host_entrypoint_required")
    agent = FoundryDigitalWorkerAgent.from_environment(settings, turn.owner)
    try:
        await agent.initialize()
        reply = (await agent.handle_agent_notification_activity(turn) if turn.notification
                 else await agent.process_user_message(turn))
        return {"status": "completed", **asdict(reply), "traces": agent.traces,
                "delivery": "caller_only", "hosting": "local_operator"}
    finally:
        await agent.cleanup()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path,
                        help="Explicit config overrides AUTOPILOT_AGENT_CONFIG_JSON and the template.")
    parser.add_argument("--validate-config", action="store_true",
                        help="Offline schema check; never authenticates or contacts services.")
    parser.add_argument("--run", action="store_true",
                        help="Authorize billed inference/tools and stored response/continuation writes.")
    parser.add_argument("--owner", default="owner-atlas")
    parser.add_argument("--instance", default="atlas-primary")
    parser.add_argument("--conversation", default="program-review")
    parser.add_argument("--message")
    parser.add_argument("--channel", choices=("console", "teams", "email"), default="console")
    parser.add_argument("--notification", choices=("email", "word", "excel", "powerpoint"))
    parser.add_argument("--memory", choices=("remember", "recall", "forget"),
                        help="Explicitly authorize only this owner preference operation.")
    parser.add_argument("--value", choices=("compact", "detailed"))
    parser.add_argument("--public-research", action="store_true",
                        help="Isolated public-only Web IQ conversation, never private/work context.")
    parser.add_argument("--collaboration-channel", choices=("teams", "email"))
    parser.add_argument("--collaboration-operation", choices=sorted(OPERATIONS))
    parser.add_argument("--destination-type", choices=("none", "mailbox", "chat", "channel"),
                        default="none")
    parser.add_argument("--destination")
    parser.add_argument("--team-id")
    parser.add_argument("--subject")
    parser.add_argument("--body", help="Exact plain-text draft content; never sent.")
    args = parser.parse_args(argv)
    try:
        raw = (args.config.read_text(encoding="utf-8") if args.config is not None
               else os.environ.get("AUTOPILOT_AGENT_CONFIG_JSON")
               or (ROOT / "config/agent.json").read_text(encoding="utf-8"))
        settings = AgentSettings(json.loads(raw))
        if args.validate_config:
            if args.run:
                raise AgentError("agent_flags_conflict")
            print(json.dumps({"status": "config_validated", "cloud_contacted": False,
                              "collaboration": capability_status()}))
            return 0
        if not args.run:
            raise AgentError("explicit_run_required")
        if args.value and args.memory != "remember":
            raise AgentError("memory_command_invalid")
        command = MemoryCommand(args.memory, args.value) if args.memory else None
        collaboration = None
        if args.collaboration_channel or args.collaboration_operation:
            collaboration = CollaborationCommand(
                args.collaboration_channel, args.collaboration_operation, args.destination_type,
                args.destination, args.team_id, args.subject, args.body)
        elif (args.destination_type != "none" or any(v is not None for v in (
                args.destination, args.team_id, args.subject, args.body))):
            raise AgentError("collaboration_command_invalid")
        turn = Turn(args.owner, args.instance, args.conversation, args.message,
                    args.channel, args.notification, command, args.public_research, collaboration)
        settings.authorize(turn)
        print(json.dumps(asyncio.run(run(settings, turn)), indent=2))
        return 0
    except (AgentError, MemoryError) as error:
        print(json.dumps({"status": "blocked", "reason": str(error),
                          "http_status": error.status}))
    except (OSError, ValueError):
        print(json.dumps({"status": "blocked", "reason": "agent_config_unreadable"}))
    except KeyboardInterrupt:
        print(json.dumps({"status": "cancelled", "reason": "operator_cancelled"}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
