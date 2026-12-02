"""Retired synthetic fixture/policy harness, confined to regression tests.

The runnable coordinator uses agent.FoundryDigitalWorkerAgent and live Responses.
This module is not a model runtime, host, or production source adapter.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from types import MappingProxyType
from uuid import UUID, uuid4

from src.program_coordinator.memory import (
    FoundryMemory, MemoryError, MemorySettings, PREFERENCE_VALUES,
)


MODES = frozenset({"on_behalf_of_user", "agent_identity"})
TOOLS = frozenset({"synthetic_work", "private_memory"})
OPERATIONS = frozenset({"read", "remember", "recall", "forget"})
PREFERENCES = PREFERENCE_VALUES
CLASSIFICATIONS = frozenset({"public", "internal", "confidential", "restricted"})
BLOCKERS = MappingProxyType({
    "dependency": "An unresolved dependency blocks the program.",
    "schedule": "An unresolved schedule risk blocks the program.",
    "none": "No blocker reported.",
})


class PolicyDenied(Exception):
    """Contains only a fixed policy reason, never caller data."""


class ConfigurationError(Exception):
    """Invalid trusted configuration or synthetic fixture."""


@dataclass(frozen=True)
class Instance:
    owner: str
    agent: str


@dataclass(frozen=True)
class Envelope:
    execution_mode: str
    tool: str
    operation: str
    resource_scope: str
    correlation_id: str


def envelope(mode, tool, operation, resource):
    return Envelope(mode, tool, operation, resource, str(uuid4()))


def _fields(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ConfigurationError("invalid_schema")


def _identifier(value):
    if (not isinstance(value, str) or not value or len(value) > 64
            or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in value)):
        raise ConfigurationError("invalid_identifier")
    return value


def _correlation(value):
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except (ValueError, AttributeError):
        return False


def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ConfigurationError("invalid_json") from None


class Runtime:
    """One local operator-controlled registry, policy, and remote private memory.

    Requester strings model authentication only; they are NOT production proof
    of identity. The caller never supplies owner or agent memory scope.
    """

    def __init__(self, config, records, *, memory=None):
        _fields(config, {"program", "tool_budget", "instances", "user_grants",
                         "agent_grants", "scenario_grants", "private_memory"})
        self.program = _identifier(config["program"])
        budget = config["tool_budget"]
        if type(budget) is not int or not 1 <= budget <= 100:
            raise ConfigurationError("invalid_budget")
        self.tool_budget = budget
        registry = {}
        if not isinstance(config["instances"], dict) or not config["instances"]:
            raise ConfigurationError("invalid_registry")
        for name, entry in config["instances"].items():
            _fields(entry, {"owner", "agent"})
            registry[_identifier(name)] = Instance(
                _identifier(entry["owner"]), _identifier(entry["agent"]))
        self.instances = MappingProxyType(registry)
        owners = {entry.owner for entry in registry.values()}
        agents = {entry.agent for entry in registry.values()}
        self.user_grants = self._grants(config["user_grants"], owners)
        self.agent_grants = self._grants(config["agent_grants"], agents)
        scenario = config["scenario_grants"]
        if not isinstance(scenario, list):
            raise ConfigurationError("invalid_grants")
        self.scenario_grants = frozenset(_identifier(item) for item in scenario)
        self.records = self._records(records)
        source_ids = {record["id"] for record in self.records}
        all_grants = self.scenario_grants.union(
            *self.user_grants.values(), *self.agent_grants.values())
        if not all_grants <= source_ids:
            raise ConfigurationError("unknown_grant")
        settings = MemorySettings.parse(config["private_memory"])
        self._memory = memory if memory is not None else FoundryMemory.from_settings(settings)
        self._closed = False
        self._traces = []

    @classmethod
    def from_files(cls, config_path, data_path, *, memory=None):
        return cls(_load(config_path), _load(data_path), memory=memory)

    @staticmethod
    def _grants(raw, identities):
        if not isinstance(raw, dict) or set(raw) != identities:
            raise ConfigurationError("invalid_grants")
        result = {}
        for identity, values in raw.items():
            if not isinstance(values, list):
                raise ConfigurationError("invalid_grants")
            result[identity] = frozenset(_identifier(value) for value in values)
        return MappingProxyType(result)

    @staticmethod
    def _records(raw):
        _fields(raw, {"records"})
        if not isinstance(raw["records"], list):
            raise ConfigurationError("invalid_records")
        seen = set()
        records = []
        for item in raw["records"]:
            _fields(item, {"id", "source", "ref", "source_plane", "retrieved_at",
                           "classification", "blocker_code", "status", "severity",
                           "accountable_owner", "text"})
            if not all(isinstance(value, str) for value in item.values()):
                raise ConfigurationError("invalid_record")
            record_id = _identifier(item["id"])
            if record_id in seen:
                raise ConfigurationError("duplicate_source")
            seen.add(record_id)
            if (item["source"] != "synthetic-program-fixture"
                    or item["ref"] != f"synthetic://{record_id}"
                    or item["source_plane"] != "synthetic_work"
                    or item["classification"] not in CLASSIFICATIONS
                    or item["blocker_code"] not in BLOCKERS
                    or item["status"] not in {"open", "resolved"}
                    or item["severity"] not in {"low", "high"}
                    or not isinstance(item["text"], str)):
                raise ConfigurationError("invalid_record")
            _identifier(item["accountable_owner"])
            try:
                timestamp = datetime.fromisoformat(item["retrieved_at"])
                if (timestamp.tzinfo is None
                        or timestamp.utcoffset() != timezone.utc.utcoffset(timestamp)):
                    raise ValueError
            except (ValueError, TypeError):
                raise ConfigurationError("invalid_provenance_time") from None
            records.append(MappingProxyType(dict(item)))
        return tuple(records)

    def open_session(self, requester, instance):
        if not isinstance(requester, str) or not isinstance(instance, str):
            raise PolicyDenied("unknown_identity")
        registered = self.instances.get(instance)
        if registered is None:
            raise PolicyDenied("unknown_identity")
        if registered.owner != requester:
            raise PolicyDenied("owner_mismatch")
        return Session(self, requester, instance)

    @property
    def traces(self):
        return tuple(dict(trace) for trace in self._traces)

    def _trace(self, request, outcome, reason):
        valid = isinstance(request, Envelope)
        self._traces.append({
            "correlation_id": (request.correlation_id if valid and
                               _correlation(request.correlation_id) else str(uuid4())),
            "event": "tool_decision",
            "mode": (request.execution_mode if valid and
                     isinstance(request.execution_mode, str) and
                     request.execution_mode in MODES else "unknown"),
            "tool": (request.tool if valid and isinstance(request.tool, str)
                     and request.tool in TOOLS else "unknown"),
            "operation": (request.operation if valid and
                          isinstance(request.operation, str) and
                          request.operation in OPERATIONS else "unknown"),
            "outcome": outcome,
            "reason": reason,
        })

    def close(self):
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class Session:
    def __init__(self, runtime, requester, instance):
        self._runtime = runtime
        self._requester = requester
        self._instance = instance
        self._used = 0

    @property
    def tool_calls(self):
        return self._used

    def execute(self, request, *, key=None, value=None, explicit=False):
        runtime = self._runtime
        try:
            registered = runtime.instances.get(self._instance)
            if registered is None or registered.owner != self._requester:
                raise PolicyDenied("owner_mismatch")
            if self._used >= runtime.tool_budget:
                raise PolicyDenied("budget_exhausted")
            self._used += 1
            if not isinstance(request, Envelope):
                raise PolicyDenied("invalid_envelope")
            if not _correlation(request.correlation_id):
                raise PolicyDenied("invalid_correlation")
            if not isinstance(request.execution_mode, str) or request.execution_mode not in MODES:
                raise PolicyDenied("unknown_mode")
            if not isinstance(request.tool, str) or request.tool not in TOOLS:
                raise PolicyDenied("unknown_tool")
            if not isinstance(request.operation, str) or request.operation not in OPERATIONS:
                raise PolicyDenied("prohibited_operation")
            if request.tool == "synthetic_work":
                if request.execution_mode != "on_behalf_of_user" or request.operation != "read":
                    raise PolicyDenied("tool_policy")
                if request.resource_scope != runtime.program:
                    raise PolicyDenied("unknown_resource")
                if key is not None or value is not None or explicit is not False:
                    raise PolicyDenied("invalid_parameters")
                allowed = (runtime.user_grants[registered.owner]
                           & runtime.agent_grants[registered.agent]
                           & runtime.scenario_grants)
                result = tuple(record for record in runtime.records if record["id"] in allowed)
            else:
                if request.execution_mode != "agent_identity" or request.operation == "read":
                    raise PolicyDenied("tool_policy")
                if request.resource_scope != "owner_preferences":
                    raise PolicyDenied("unknown_resource")
                if explicit is not True:
                    raise PolicyDenied("owner_confirmation_required")
                if not isinstance(key, str) or key not in PREFERENCES:
                    raise PolicyDenied("invalid_preference")
                if request.operation == "remember":
                    if not isinstance(value, str) or value not in PREFERENCES[key]:
                        raise PolicyDenied("invalid_preference")
                elif value is not None:
                    raise PolicyDenied("invalid_parameters")
                if runtime._closed:
                    raise MemoryError("memory_runtime_closed")
                result = runtime._memory.execute(request.operation, registered.owner,
                                                 self._instance, key, value)
        except PolicyDenied as error:
            runtime._trace(request, "denied", error.args[0])
            raise
        except MemoryError as error:
            runtime._trace(request, "failed", error.args[0])
            raise
        runtime._trace(request, "allowed", "policy_satisfied")
        return result

    def briefing(self):
        request = envelope("on_behalf_of_user", "synthetic_work", "read",
                           self._runtime.program)
        try:
            records = self.execute(request)
        except PolicyDenied as error:
            return {"status": "blocked", "reason": error.args[0], "findings": [],
                    "available_sources": [], "tool_calls": self.tool_calls,
                    "correlation_id": request.correlation_id}
        findings = []
        for record in sorted(records, key=lambda record: record["id"]):
            if record["blocker_code"] == "none" or record["status"] != "open":
                continue
            findings.append({
                "summary": BLOCKERS[record["blocker_code"]],
                "severity": record["severity"],
                "accountable_owner": record["accountable_owner"],
                "citation": {field: record[field] for field in (
                    "source", "ref", "source_plane", "retrieved_at", "classification")},
            })
        return {"status": "complete", "findings": findings,
                "available_sources": sorted(record["id"] for record in records),
                "tool_calls": self.tool_calls, "correlation_id": request.correlation_id,
                "limitations": ["Synthetic structured evidence only; no external actions.",
                                "Only authorized sources are represented; absence is not proof."]}
