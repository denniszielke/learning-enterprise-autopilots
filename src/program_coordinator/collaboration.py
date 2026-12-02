"""Explicit collaboration requests; no outbound backend or approval impersonation."""

from dataclasses import dataclass
import re

from .foundry import AgentError


COLLABORATION_GRANTS = frozenset({
    "teams_read", "email_read", "teams_draft", "email_draft",
    "teams_send", "email_send",
})
OPERATIONS = frozenset({"read", "draft", "reply", "proactive_send", "delegated_send"})


def _text(value, maximum):
    return (isinstance(value, str) and bool(value.strip()) and len(value) <= maximum
            and not any(ord(c) < 32 and c not in "\n\t" for c in value))


@dataclass(frozen=True)
class CollaborationCommand:
    channel: str
    operation: str
    destination_type: str = "none"
    destination: str | None = None
    team_id: str | None = None
    subject: str | None = None
    body: str | None = None

    def validate(self):
        if (not isinstance(self.channel, str) or self.channel not in {"teams", "email"}
                or not isinstance(self.operation, str) or self.operation not in OPERATIONS
                or not isinstance(self.destination_type, str)):
            raise AgentError("collaboration_command_invalid")
        if self.operation == "read":
            if (self.destination_type != "none" or any(v is not None for v in (
                    self.destination, self.team_id, self.subject, self.body))):
                raise AgentError("collaboration_command_invalid")
            return
        if not _text(self.body, 12000):
            raise AgentError("collaboration_content_invalid")
        if self.channel == "email":
            if (self.destination_type != "mailbox" or not isinstance(self.destination, str)
                    or len(self.destination) > 254
                    or not re.fullmatch(
                        r"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+"
                        r"[A-Za-z]{2,}",
                                        self.destination)
                    or not _text(self.subject, 200)
                    or "\n" in self.subject or "\r" in self.subject
                    or self.team_id is not None):
                raise AgentError("collaboration_recipient_invalid")
        else:
            if (self.destination_type not in {"chat", "channel"}
                    or not isinstance(self.destination, str)
                    or not re.fullmatch(r"[A-Za-z0-9:@._-]{1,256}", self.destination)
                    or self.subject is not None
                    or (self.destination_type == "chat" and self.team_id is not None)
                    or (self.destination_type == "channel"
                        and (not isinstance(self.team_id, str) or not re.fullmatch(
                            r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",
                            self.team_id)))):
                raise AgentError("collaboration_recipient_invalid")

    @property
    def grant(self):
        action = self.operation if self.operation in {"read", "draft"} else "send"
        return f"{self.channel}_{action}"

    def arguments(self):
        return {"channel": self.channel, "operation": self.operation,
                "destination_type": self.destination_type, "destination": self.destination,
                "team_id": self.team_id, "subject": self.subject, "body": self.body}

    def function(self):
        return {
            "type": "function", "name": "collaboration_message", "strict": True,
            "description": "Return this exact caller-requested draft. Never deliver or create mail.",
            "parameters": {"type": "object", "properties": {
                key: {"type": "string" if value is not None else ["string", "null"],
                      "enum": [value]} for key, value in self.arguments().items()
            }, "required": list(self.arguments()), "additionalProperties": False},
        }

    def execute(self, arguments, *, requester, owner, instance, grants):
        self.validate()
        if requester != owner or self.grant not in grants:
            raise AgentError("collaboration_policy_denied")
        if arguments != self.arguments():
            raise AgentError("collaboration_command_mismatch")
        if self.operation != "draft":
            # CLI identity assertions and MCP read approvals are NOT trusted send approvals.
            # No adapter/import/token acquisition/network call may precede this gate.
            raise AgentError("collaboration_trusted_approval_unavailable")
        return {"status": "draft_only", "delivered": False, "requester": requester,
                "owner": owner, "instance": instance, "identity_mode": "operator_assertion",
                "content_type": "text", **self.arguments()}


def validate_configuration(value):
    if (not isinstance(value, dict) or set(value) != {"host", "outbound"}
            or not isinstance(value["host"], str)
            or value["host"] not in {"disabled", "m365_agents"}
            or type(value["outbound"]) is not bool):
        raise AgentError("collaboration_configuration_invalid")
    if value["outbound"]:
        raise AgentError("collaboration_trusted_approval_unavailable")


def capability_status():
    return {"draft": "caller_only", "read": "delegated_work_iq_opt_in",
            "inbound_activity": "source_implemented_admission_gated",
            "inbound_chat": "acknowledgement_typing_final_original_context",
            "outbound": "blocked_trusted_approval_auth_and_sdk",
            "sdk_compatibility": "unverified", "live_messaging_verified": False}
