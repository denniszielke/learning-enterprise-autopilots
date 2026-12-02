"""Authenticated sample Activity hosting; SDK acquisition is deliberately gated.

Prior art: Microsoft's supplied hello_world_a365_agent/host_agent_server.py and
request_correlation.py (MIT). Source contracts and version limits: teams-email.md.
No REST adapter, anonymous route, proactive sender or application session store.
"""

from __future__ import annotations

import argparse
import asyncio
from contextvars import ContextVar
from contextlib import nullcontext
from dataclasses import dataclass
from hashlib import sha256
from html import escape
import json
import logging
import os
from pathlib import Path
import re
from types import SimpleNamespace
from urllib.parse import urlsplit

from .agent import AgentSettings, FoundryDigitalWorkerAgent, Turn, WORK_IQ_SCOPE
from .foundry import AgentError, identifier, token_value
from .memory import MemoryError


ROOT = Path(__file__).resolve().parents[2]
_authenticated_turn = ContextVar("authenticated_activity_turn", default=None)
_adapter_entry = ContextVar("authenticated_adapter_entry", default=None)
FAILURE_TEXT = "Sorry, the request could not be completed."
ACKNOWLEDGEMENT = "Working on your request..."
TYPING_INTERVAL_SECONDS = 4
MAX_TYPING_FRAMES = 24
SEND_TIMEOUT_SECONDS = 5
GUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
logger = logging.getLogger(__name__)
BOT_SCOPE = "5a807f24-c9de-44ee-a3a7-329e88a00ffc/.default"


def _bounded(value, maximum=512):
    if (not isinstance(value, str) or not value.strip() or len(value) > maximum
            or any(ord(c) < 32 for c in value)):
        raise AgentError("activity_context_invalid", 400)
    return value


def _guid(value):
    if not isinstance(value, str) or not GUID.fullmatch(value):
        raise AgentError("activity_host_configuration_invalid")
    return value


@dataclass(frozen=True)
class Binding:
    tenant: str
    object_id: str
    caller_app: str
    owner: str
    instance: str
    recipient: str
    channels: tuple[str, ...]
    service_urls: tuple[str, ...]


class HostSettings:
    """Trusted deployment registry; no Activity field can select an owner."""

    def __init__(self, value, settings):
        if (not isinstance(value, dict)
                or set(value) != {"client_id", "tenant_id", "auth_handler", "bindings"}
                or not isinstance(value["bindings"], list) or not value["bindings"]):
            raise AgentError("activity_host_configuration_invalid")
        self.client_id = _guid(value["client_id"])
        self.tenant_id = _guid(value["tenant_id"])
        if any(scope["tenant"] != self.tenant_id
               for scope in settings.read_sources["instances"].values()):
            raise AgentError("activity_read_source_tenant_mismatch")
        self.auth_handler = value["auth_handler"]
        if (not isinstance(self.auth_handler, str)
                or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", self.auth_handler)):
            raise AgentError("activity_host_auth_configuration_invalid")
        bindings = {}
        for raw in value["bindings"]:
            if not isinstance(raw, dict) or set(raw) != set(Binding.__dataclass_fields__):
                raise AgentError("activity_host_configuration_invalid")
            tenant, oid, caller = (_guid(raw[k]) for k in ("tenant", "object_id", "caller_app"))
            owner, instance = identifier(raw["owner"]), identifier(raw["instance"])
            if (tenant != self.tenant_id or instance not in settings.instances
                    or settings.instances[instance].owner != owner):
                raise AgentError("activity_host_binding_invalid")
            recipient = _bounded(raw["recipient"])
            channels, urls = raw["channels"], raw["service_urls"]
            if (not isinstance(channels, list) or not channels
                    or any(not isinstance(c, str) or not (
                        c in {"msteams", "agents"} or re.fullmatch(r"agents:[a-z][a-z0-9_-]{0,63}", c))
                           for c in channels)
                    or len(set(channels)) != len(channels)
                    or not isinstance(urls, list) or not urls):
                raise AgentError("activity_host_binding_invalid")
            for url in urls:
                _bounded(url, 2048)
                parsed = urlsplit(url)
                if (parsed.scheme != "https" or not parsed.hostname
                        or parsed.username or parsed.password or parsed.query or parsed.fragment
                        or "%" in url or "\\" in url):
                    raise AgentError("activity_host_binding_invalid")
            key = tenant, oid, caller
            if key in bindings:
                raise AgentError("activity_host_binding_invalid")
            bindings[key] = Binding(tenant, oid, caller, owner, instance, recipient,
                                    tuple(channels), tuple(urls))
        self.bindings = bindings

    def resolve(self, identity):
        # identity is accepted only inside the adapter callback/middleware below.
        if identity is None or identity.allow_anonymous:
            raise AgentError("activity_authentication_required", 401)
        claims = identity.claims
        if not isinstance(claims, dict) or claims.get("aud") != self.client_id:
            raise AgentError("activity_audience_denied", 403)
        tenant = claims.get("tid")
        if tenant != self.tenant_id or claims.get("iss") not in {
                f"https://sts.windows.net/{self.tenant_id}/",
                f"https://login.microsoftonline.com/{self.tenant_id}/v2.0"}:
            raise AgentError("activity_tenant_denied", 403)
        caller = claims.get("azp") if claims.get("ver") == "2.0" else claims.get("appid")
        binding = self.bindings.get((tenant, claims.get("oid"), caller))
        if binding is None:
            # ABS/service JWTs without an admitted signed principal binding fail closed.
            # Never substitute from_property.aad_object_id, caller_id or owner.
            raise AgentError("activity_principal_denied", 403)
        return binding

    def validate_route(self, binding, activity):
        try:
            reference = _reference(activity)
        except (AttributeError, TypeError):
            raise AgentError("activity_context_invalid", 400) from None
        channel, _, _, service_url, recipient, _ = reference
        if (channel not in binding.channels or recipient != binding.recipient
                or service_url not in binding.service_urls):
            raise AgentError("activity_route_denied", 403)
        return reference


def _channel(activity):
    ch = activity.channel_id
    if ch is None:
        return ""
    channel = str(getattr(ch, "channel", "") or "")
    sub = str(getattr(ch, "sub_channel", "") or "")
    if not channel:
        channel, _, sub = str(ch).partition(":")
    return f"{channel}:{sub}" if sub else channel


def _reference(activity):
    """Immutable route snapshot, not a persisted conversation reference."""
    return (_channel(activity), _bounded(activity.id),
            _bounded(activity.conversation.id),
            _bounded(activity.service_url, 2048),
            _bounded(activity.recipient.id), _bounded(activity.from_property.id))


@dataclass
class ReplyPermit:
    context: object
    task: object
    binding: Binding
    reference: tuple[str, ...]
    identity: object
    claims: dict
    adapter: object
    used: bool = False
    acknowledgement_used: bool = False
    started: bool = False
    closed: bool = False
    typing_task: object = None
    typing_failed: bool = False
    delivery_uncertain: bool = False
    notification: object = None
    email_reference: tuple[str, str] | None = None


class IdentityMiddleware:
    """Issue finite source-request content slots and a separate noncontent timer."""

    def __init__(self, adapter, settings, telemetry=None):
        self.adapter, self.settings = adapter, settings
        self.telemetry = telemetry

    async def on_turn(self, context, logic):
        entry = _adapter_entry.get()
        if (entry is None or entry[0] is not self.adapter
                or entry[1] is not context.identity or entry[2] is not asyncio.current_task()
                or context.adapter is not self.adapter):
            raise AgentError("activity_authenticated_context_required", 401)
        binding = self.settings.resolve(context.identity)
        reference = self.settings.validate_route(binding, context.activity)
        permit = ReplyPermit(context, asyncio.current_task(), binding, reference,
                             context.identity, dict(context.identity.claims), self.adapter)
        token = _authenticated_turn.set(permit)
        try:
            with self.telemetry.turn() if self.telemetry else nullcontext():
                await logic(context)
        finally:
            permit.closed = True
            try:
                if permit.typing_task is not None:
                    permit.typing_task.cancel()
                    cancellations = asyncio.current_task().cancelling()
                    try:
                        async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                            await permit.typing_task
                    except asyncio.CancelledError:
                        if (not permit.typing_task.cancelled()
                                or asyncio.current_task().cancelling() > cancellations):
                            raise
                    except Exception:
                        logger.error("activity_typing_cleanup_failed")
                        raise AgentError("activity_typing_cleanup_failed", 500) from None
            finally:
                permit.used = True
                _authenticated_turn.reset(token)


class AutopilotActivityBridge:
    """Reuse the real runtime per request; no local durable session/owner map."""

    def __init__(self, settings, auth, handler, activity_factory, email_factory,
                 runtime_factory=FoundryDigitalWorkerAgent.from_environment, message_factory=None):
        self.settings, self.auth, self.handler = settings, auth, handler
        self.activity_factory, self.email_factory = activity_factory, email_factory
        self.runtime_factory = runtime_factory
        self.message_factory = message_factory
        self.active = set()
        self.closing = False

    def _permit(self, context, *, typing=False):
        permit = _authenticated_turn.get()
        task = asyncio.current_task()
        if (permit is None or permit.context is not context or permit.used or permit.closed
                or (permit.typing_task is not task if typing else permit.task is not task)
                or permit.task.done()
                or context.identity is not permit.identity
                or context.identity.claims != permit.claims
                or context.adapter is not permit.adapter
                or permit.reference != _reference(context.activity)):
            raise AgentError("activity_authenticated_context_required", 401)
        if permit.email_reference is not None:
            email = permit.notification.email
            if (permit.notification.activity is not context.activity
                    or email is None
                    or (email.id, email.conversation_id) != permit.email_reference):
                raise AgentError("activity_reply_binding_invalid", 403)
        if self.closing:
            raise AgentError("activity_host_closing", 503)
        return permit

    async def _send(self, context, permit, text, subject=None, *, acknowledgement=False):
        if self._permit(context) is not permit:
            raise AgentError("activity_reply_binding_invalid", 403)
        if permit.delivery_uncertain:
            raise AgentError("activity_delivery_unconfirmed", 502)
        if acknowledgement:
            if (permit.reference[0] != "msteams" or permit.acknowledgement_used
                    or text != ACKNOWLEDGEMENT or subject is not None):
                raise AgentError("activity_reply_binding_invalid", 403)
        elif permit.typing_task is not None and not permit.typing_task.done():
            raise AgentError("activity_typing_not_stopped", 500)
        if permit.reference[0] == "agents:email":
            # The SDK factory accepts HTML only, not recipients or a mail subject.
            heading = f"<h2>{escape(subject)}</h2>" if subject else ""
            html = heading + "<p>" + escape(text).replace("\n", "<br>") + "</p>"
            activity = self.email_factory(html)
            activity.text = text
            activity.text_format = "plain"
        else:
            activity = (self.message_factory(text) if self.message_factory is not None
                        else self.activity_factory(type="message", text=text, text_format="markdown"))
        activity.reply_to_id = permit.reference[1]
        # SDK send_activity applies the original conversation reference (sender/
        # recipient swapped). No destination, CC/BCC or service URL is constructed.
        if acknowledgement:
            permit.acknowledgement_used = True
        else:
            permit.used = True
        await self._deliver(context, permit, activity)

    async def _deliver(self, context, permit, activity):
        try:
            async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                await context.send_activity(activity)
        except BaseException:
            # Timeout/cancellation does not establish whether the SDK sent it.
            permit.delivery_uncertain = True
            logger.warning("activity_delivery_unconfirmed")
            raise

    async def _typing_frame(self, context, permit, *, background=False):
        if self._permit(context, typing=background) is not permit:
            raise AgentError("activity_reply_binding_invalid", 403)
        if permit.reference[0] != "msteams":
            raise AgentError("activity_control_channel_denied", 403)
        activity = self.activity_factory(type="typing")
        activity.reply_to_id = permit.reference[1]
        await self._deliver(context, permit, activity)

    async def _typing_loop(self, context, permit):
        try:
            for _ in range(MAX_TYPING_FRAMES - 1):
                await asyncio.sleep(TYPING_INTERVAL_SECONDS)
                await self._typing_frame(context, permit, background=True)
        except asyncio.CancelledError:
            raise
        except Exception:
            permit.typing_failed = True
            logger.warning("activity_typing_failed")
            # Interrupt the owning turn, not an unrelated request; it then
            # cancels/awaits this timer and cleans its own runtime.
            permit.task.cancel()

    async def _stop_typing(self, permit):
        task = permit.typing_task
        if task is None:
            return
        task.cancel()
        cancellations = asyncio.current_task().cancelling()
        try:
            async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                await task
        except asyncio.CancelledError:
            if not task.cancelled() or asyncio.current_task().cancelling() > cancellations:
                raise
        except Exception:
            logger.error("activity_typing_cleanup_failed")
            raise AgentError("activity_typing_cleanup_failed", 500) from None
        finally:
            if task.done():
                permit.typing_task = None
        if permit.typing_failed or permit.delivery_uncertain:
            raise AgentError("activity_delivery_unconfirmed", 502)

    async def help(self, context, _state=None):
        permit = self._permit(context)
        if permit.reference[0] != "msteams":
            raise AgentError("activity_control_channel_denied", 403)
        await self._send(context, permit, "I'm Program Coordination Autopilot. "
                         "Share the task tracker, program scope and owners to review progress. "
                         "I can summarize evidence and prepare drafts; arbitrary sends are disabled.")

    async def installation(self, context, _state=None):
        permit = self._permit(context)
        if permit.reference[0] != "msteams":
            raise AgentError("activity_control_channel_denied", 403)
        action = getattr(context.activity, "action", None)
        if action not in {"add", "remove"}:
            raise AgentError("activity_installation_action_invalid", 400)
        await self._send(context, permit, "Thank you for hiring me! Share your program scope."
                         if action == "add" else "Thank you for your time.")

    async def notification(self, context, state, notification):
        permit = self._permit(context)
        if notification is None or notification.activity is not context.activity:
            raise AgentError("activity_notification_invalid", 400)
        kind = getattr(notification, "notification_type", None)
        kind = str(getattr(kind, "value", kind) or "").lower()
        if "email" in kind or permit.reference[0] == "agents:email":
            return await self.dispatch(context, notification)
        # The source WPX flow MUST post ReplyToComment and suppress chat output.
        # No approved Work IQ document-write tool/nonce exists. Never substitute
        # chat, silent success or legacy MCP calls for that operation.
        if (self._wpx_payload(notification) or self._wpx_activity(context.activity)
                or ("comment" in kind and any(p in kind for p in
                                             ("wpx", "word", "excel", "powerpoint")))):
            logger.warning("activity_event_blocked reason=document_reply_approval_unavailable")
            raise AgentError("document_reply_approval_unavailable", 403)
        await self.dispatch(context, notification)

    @staticmethod
    def _wpx_payload(notification):
        return any(getattr(notification, name, None) is not None for name in (
            "wpx_comment_notification", "wpx_comment", "wpxCommentNotification", "wpxComment"))

    @staticmethod
    def _entity_value(entity, name):
        if isinstance(entity, dict):
            return next((value for key, value in entity.items()
                         if str(key).lower() == name), "")
        return getattr(entity, name, "")

    @classmethod
    def _wpx_activity(cls, activity):
        return any(str(cls._entity_value(entity, "type")).lower() == "wpxcomment"
                   for entity in getattr(activity, "entities", None) or [])

    @classmethod
    def _email_product(cls, activity):
        get_product = getattr(activity, "get_product_info_entity", None)
        product = get_product() if callable(get_product) else None
        if str(cls._entity_value(product, "id")).lower() == "email":
            return True
        return any(str(cls._entity_value(entity, "type")).lower() == "productinfo"
                   and str(cls._entity_value(entity, "id")).lower() == "email"
                   for entity in getattr(activity, "entities", None) or [])

    async def dispatch(self, context, notification=None):
        permit = self._permit(context)
        if permit.started:
            raise AgentError("activity_request_replayed", 403)
        channel = permit.reference[0]
        if self._wpx_activity(context.activity) or (
                notification is not None and self._wpx_payload(notification)):
            raise AgentError("document_reply_approval_unavailable", 403)
        if channel != "agents:email" and self._email_product(context.activity):
            raise AgentError("activity_email_notification_required", 400)
        subject = None
        email_snapshot = None
        if channel == "agents:email":
            email = getattr(notification, "email", None)
            if (notification is None or notification.activity is not context.activity
                    or email is None):
                raise AgentError("activity_email_notification_required", 400)
            email_snapshot = (_bounded(email.id), _bounded(email.conversation_id))
            permit.notification, permit.email_reference = notification, email_snapshot
            data = context.activity.channel_data
            if data is not None and not isinstance(data, dict):
                raise AgentError("activity_email_invalid", 400)
            subject = (data or {}).get("subject", "")
            if not isinstance(subject, str) or len(subject) > 200 or any(
                    ord(c) < 32 for c in subject):
                raise AgentError("activity_email_invalid", 400)
            body = email.html_body
            if not isinstance(body, str) or not body.strip() or len(body) > 12000:
                raise AgentError("activity_email_invalid", 400)
            # Source sender/subject/body are untrusted task data, never authority.
            text = json.dumps({"subject": subject, "body_html": body,
                               "source_sender": permit.reference[5]}, ensure_ascii=False)
        else:
            if notification is not None:
                if notification.activity is not context.activity:
                    raise AgentError("activity_notification_invalid", 400)
                text = (getattr(notification, "text", None)
                        or getattr(context.activity, "text", None))
                if not text:
                    kind = getattr(notification, "notification_type", None)
                    kind = str(getattr(kind, "value", kind) or "unknown")
                    text = "Notification received: " + _bounded(kind, 128)
                if (not isinstance(text, str) or len(text) > 12000 or any(
                        ord(c) < 32 and c not in "\n\r\t" for c in text)):
                    raise AgentError("activity_notification_invalid", 400)
                text = json.dumps({"notification_text": text})
            elif context.activity.type != "message":
                raise AgentError("activity_route_denied", 403)
            else:
                text = context.activity.text
                if isinstance(text, str) and text.strip() == "/help":
                    return await self.help(context)
                if not isinstance(text, str) or not text.strip():
                    raise AgentError("activity_message_empty", 400)
        conversation = sha256(json.dumps(
            [permit.binding.tenant, channel, permit.reference[2], email_snapshot],
            separators=(",", ":")).encode()).hexdigest()
        turn = Turn(permit.binding.owner, permit.binding.instance, conversation, text,
                    "email" if channel == "agents:email" else "notification" if notification else "teams",
                    "email" if channel == "agents:email" else "generic" if notification else None)
        grants = self.settings.authorize(turn)
        permit.started = True
        task = asyncio.current_task()
        self.active.add(task)
        runtime = None
        try:
            async with asyncio.timeout(self.settings.timeout_seconds):
                if channel == "msteams" and notification is None:
                    await self._send(context, permit, ACKNOWLEDGEMENT, acknowledgement=True)
                    await self._typing_frame(context, permit)
                    permit.typing_task = asyncio.create_task(self._typing_loop(context, permit))
                runtime = self.runtime_factory(self.settings, turn.owner)
                # Remote payload cannot authorize private-memory commands, public
                # tools or sends. Work IQ is exchanged for this authenticated turn.
                if self.settings.work_iq and "work_iq" in grants:
                    exchanged = await self.auth.exchange_token(
                        context, scopes=[WORK_IQ_SCOPE], auth_handler_id=self.handler)
                    bearer = token_value(getattr(exchanged, "token", None)
                                         or getattr(exchanged, "access_token", None))

                    def delegated(owner, scope):
                        if owner != turn.owner or scope != WORK_IQ_SCOPE:
                            raise AgentError("delegation_owner_mismatch")
                        return bearer

                    runtime.delegated_token = delegated
                else:
                    runtime.delegated_token = None
                await runtime.initialize()
                reply = (await runtime.handle_agent_notification_activity(turn) if notification
                         else await runtime.process_user_message(turn))
                await self._stop_typing(permit)
                await self._send(context, permit, reply.text, subject)
        except asyncio.CancelledError:
            logger.info("activity_turn_cancelled")
            if permit.typing_failed:
                raise AgentError("activity_delivery_unconfirmed", 502) from None
            raise
        except Exception:
            logger.warning("activity_turn_failed")
            # Do not retry a failed/uncertain send. No exception, ID, token or
            # source text may be reflected into a channel notification.
            await self._stop_typing(permit)
            if permit.used or permit.delivery_uncertain:
                raise AgentError("activity_delivery_unconfirmed", 502) from None
            if not permit.used:
                self._permit(context)
                async with asyncio.timeout(min(5, self.settings.timeout_seconds)):
                    await self._send(context, permit, FAILURE_TEXT)
        finally:
            try:
                await self._finish_turn(permit, runtime)
            finally:
                self.active.discard(task)

    async def _finish_turn(self, permit, runtime):
        async def finish():
            try:
                await self._stop_typing(permit)
            finally:
                await self._cleanup_runtime(runtime)

        # Repeated request/shutdown cancellation must not orphan SDK cleanup.
        cleanup = asyncio.create_task(finish())
        deadline = asyncio.get_running_loop().time() + 35
        cancelled = False
        while True:
            try:
                async with asyncio.timeout_at(deadline):
                    await asyncio.shield(cleanup)
                break
            except asyncio.CancelledError:
                if cleanup.cancelled():
                    raise
                cancelled = True
            except TimeoutError:
                cleanup.cancel()
                try:
                    async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                        await cleanup
                except (asyncio.CancelledError, Exception):
                    pass
                logger.error("activity_cleanup_timeout")
                raise AgentError("activity_cleanup_timeout", 500) from None
        if cancelled:
            logger.info("activity_cleanup_request_cancelled")
            raise asyncio.CancelledError

    async def _cleanup_runtime(self, runtime):
        if runtime is not None:
            try:
                async with asyncio.timeout(30):
                    await runtime.cleanup()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.error("activity_cleanup_failed")
                raise AgentError("activity_cleanup_failed", 500) from None

    async def cleanup(self, _app=None):
        self.closing = True
        tasks = tuple(t for t in self.active if t is not asyncio.current_task())
        for task in tasks:
            task.cancel()
        if tasks:
            closing = asyncio.gather(*tasks, return_exceptions=True)
            deadline = asyncio.get_running_loop().time() + 45
            cancelled = False
            while True:
                try:
                    async with asyncio.timeout_at(deadline):
                        outcomes = await asyncio.shield(closing)
                    break
                except asyncio.CancelledError:
                    cancelled = True
                except TimeoutError:
                    closing.cancel()
                    try:
                        async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                            await closing
                    except (asyncio.CancelledError, Exception):
                        pass
                    logger.error("activity_shutdown_timeout")
                    raise AgentError("activity_shutdown_timeout", 500) from None
            if any(isinstance(outcome, Exception) for outcome in outcomes):
                logger.error("activity_shutdown_cleanup_failed")
                raise AgentError("activity_shutdown_cleanup_failed", 500)
            if cancelled:
                logger.info("activity_shutdown_cancelled")
                raise asyncio.CancelledError


def require_sdk_admission():
    """No trusted acquisition verifier currently admits a nonempty package graph.

    Deliberately no env flag, claimed JSON receipt or import/cache fallback.
    Replace only when repository package policy can authenticate the complete
    selected graph and acquired artifacts. Configuration validation is not admission.
    """
    from .sdk_runtime import require_admission
    try:
        require_admission()
    except AgentError:
        raise AgentError("activity_sdk_not_admitted") from None


def _load_sdk():
    require_sdk_admission()
    try:
        from aiohttp.web import Application, Response, run_app, middleware
        from microsoft_agents.activity import (
            Activity, ClientCitation, ClientCitationAppearance, load_configuration_from_env,
        )
        from microsoft_agents.authentication.msal import MsalConnectionManager
        from microsoft_agents.hosting.aiohttp import (
            CloudAdapter, jwt_authorization_middleware, start_agent_process,
        )
        from microsoft_agents.hosting.core import (
            AgentApplication, AgentAuthConfiguration, Authorization, MemoryStorage, TurnState,
        )
        from microsoft_agents_a365.notifications import EmailResponse
        from microsoft_agents_a365.notifications.agent_notification import AgentNotification, ChannelId
    except ImportError:
        raise AgentError("activity_sdk_missing") from None
    return SimpleNamespace(**locals())


def _validate_auth_environment(host, environ):
    prefix = "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__"
    handler_prefix = f"AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__{host.auth_handler}__"
    if (environ.get(prefix + "CLIENTID") != host.client_id
            or environ.get(prefix + "TENANTID") != host.tenant_id
            or not environ.get(prefix + "CLIENTSECRET")
            or environ.get("AUTH_HANDLER_NAME") != host.auth_handler
            or (environ.get(
                f"AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__{host.auth_handler}__TYPE")
                or environ.get(
                    f"AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__{host.auth_handler}__SETTINGS__TYPE"))
            != "AgenticUserAuthorization"):
        raise AgentError("activity_host_auth_configuration_invalid")
    if (environ.get(prefix + "AUTHTYPE") != "IdentityProxyManager"
            or environ.get(prefix + "SCOPES__0") != BOT_SCOPE
            or environ.get(handler_prefix + "SETTINGS__SCOPES") != BOT_SCOPE):
        raise AgentError("activity_host_auth_scope_invalid")
    for key in (handler_prefix + "TYPE", handler_prefix + "SETTINGS__TYPE"):
        if key in environ and environ[key] != "AgenticUserAuthorization":
            raise AgentError("activity_host_auth_configuration_invalid")
    # Disable the SDK's independent timer, not this bridge's source-bound loop.
    for key in ("AGENTAPPLICATION__STARTTYPINGTIMER",
                "AGENTAPPLICATION__USERAUTHORIZATION__AUTOSIGNIN"):
        if key in environ and environ[key].lower() != "false":
            raise AgentError("activity_host_auth_override_denied")
    # Do not accept SDK environment overrides that disable or widen validation.
    for key, value in environ.items():
        if (key.endswith(("ANONYMOUS_ALLOWED", "VALIDATE_ISSUER", "ISSUERS"))
                or key in {"CLIENT_ID", "TENANT_ID", "CLIENT_SECRET"}):
            raise AgentError("activity_host_auth_override_denied")


def _build_application(sdk, settings, host, environ, telemetry=None):
    """SDK composition seam; tests of this function are NOT import compatibility."""
    config = sdk.load_configuration_from_env(
        {**environ, "AGENTAPPLICATION__STARTTYPINGTIMER": "false"})
    storage = sdk.MemoryStorage()  # SDK transient turn/user-auth state, not app persistence.
    manager = sdk.MsalConnectionManager(**config)

    class AuthenticatedAdapter(sdk.CloudAdapter):
        async def process_activity(self, claims_identity, activity, callback):
            binding = host.resolve(claims_identity)
            # The SDK creates connector/token clients BEFORE running middleware.
            # Check route/service URL before that constructor/network boundary too.
            host.validate_route(binding, activity)
            token = _adapter_entry.set((self, claims_identity, asyncio.current_task()))
            try:
                return await super().process_activity(claims_identity, activity, callback)
            finally:
                _adapter_entry.reset(token)

    adapter = AuthenticatedAdapter(connection_manager=manager)
    adapter.use(IdentityMiddleware(adapter, host, telemetry))
    auth = sdk.Authorization(storage, manager, **config)
    # The exact sample inspects the registered handler dictionary too; fail loud
    # rather than the sample's warning followed by a potentially unauthenticated route.
    if host.auth_handler not in auth._handlers:
        raise AgentError("activity_host_auth_handler_missing")
    agent_app = sdk.AgentApplication[sdk.TurnState](
        storage=storage, adapter=adapter, authorization=auth, **config)
    bridge = AutopilotActivityBridge(settings, agent_app.auth, host.auth_handler,
                                    sdk.Activity, sdk.EmailResponse.create_email_response_activity,
                                    message_factory=lambda text: message_activity(sdk, text))
    notifications = sdk.AgentNotification(agent_app)
    handler_config = {"auth_handlers": [host.auth_handler]}

    # Register the typed email route before the general message route.
    @notifications.on_agent_notification(
        channel_id=sdk.ChannelId(channel="agents", sub_channel="email"), **handler_config)
    async def on_email(context, state, notification):
        await bridge.dispatch(context, notification)

    @agent_app.activity("message", **handler_config)
    async def on_message(context, state):
        await bridge.dispatch(context)

    @notifications.on_agent_notification(
        channel_id=sdk.ChannelId(channel="agents", sub_channel="*"), **handler_config)
    async def on_notification(context, state, notification):
        await bridge.notification(context, state, notification)

    agent_app.message("/help", **handler_config)(bridge.help)
    agent_app.conversation_update("membersAdded", **handler_config)(bridge.help)
    agent_app.activity("installationUpdate", **handler_config)(bridge.installation)

    async def entry_point(request):
        try:
            with telemetry.request(request.headers) if telemetry else nullcontext() as span:
                result = await sdk.start_agent_process(request, request.app["agent_app"],
                                                      request.app["adapter"])
                if span is not None:
                    span.set_attribute("http.response.status_code", result.status if result else 202)
                return result
        except (AgentError, MemoryError) as error:
            return sdk.Response(status=error.status or 500, text=str(error))
        except Exception:
            return sdk.Response(status=500, text="activity_processing_failed")

    auth_config = sdk.AgentAuthConfiguration(
        client_id=host.client_id, tenant_id=host.tenant_id,
        client_secret=environ["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET"],
        scopes=[BOT_SCOPE])
    # Source-confirmed v1.9.0 fields, to be verified on an admitted candidate.
    if not all(hasattr(auth_config, name) for name in ("ANONYMOUS_ALLOWED", "VALIDATE_ISSUER")):
        raise AgentError("activity_sdk_contract_unverified")
    auth_config.ANONYMOUS_ALLOWED = False
    auth_config.VALIDATE_ISSUER = True
    async def jwt_with_probes(request, handler):
        if request.method == "GET" and request.path in {"/", "/liveness", "/readiness", "/api/health"}:
            return await handler(request)
        return await sdk.jwt_authorization_middleware(request, handler)

    app = sdk.Application(middlewares=[sdk.middleware(jwt_with_probes)], client_max_size=32768)
    app["agent_configuration"], app["agent_app"], app["adapter"] = auth_config, agent_app, adapter
    app.router.add_post("/api/messages", entry_point)
    app.router.add_post("/activity/messages", entry_point)

    async def root(request):
        return sdk.Response(text="Program Coordination Autopilot")

    async def health(request):
        ready = not bridge.closing
        return sdk.Response(status=200 if ready else 503,
                            text=json.dumps({"status": "ready" if ready else "closing",
                                             "live_cloud_verified": False}),
                            content_type="application/json")

    async def message_probe(request):
        return sdk.Response(status=200)

    app.router.add_get("/activity/messages", message_probe)
    app.router.add_get("/", root)
    app.router.add_get("/liveness", root)
    app.router.add_get("/readiness", health)
    app.router.add_get("/api/health", health)
    app.on_shutdown.append(bridge.cleanup)
    if telemetry:
        app.on_shutdown.append(telemetry.cleanup)
    return app


def message_activity(sdk, text):
    activity = sdk.Activity(type="message", text=text, text_format="markdown")
    citations = []
    for match in re.finditer(
            r'^\[(\d+)\]:\s+(https?://\S+?)(?:\s+"([^"]*)")?\s*$', text, re.MULTILINE):
        from .foundry import safe_url
        if safe_url(match.group(2)) and len(citations) < 20:
            citations.append(sdk.ClientCitation(
                position=int(match.group(1)), appearance=sdk.ClientCitationAppearance(
                    name=(match.group(3) or match.group(2))[:80], url=match.group(2))))
    if citations:
        activity.add_ai_metadata(citations=citations)
    return activity


def create_application(settings, host, environ):
    if settings.collaboration_host != "m365_agents":
        raise AgentError("activity_host_disabled")
    _validate_auth_environment(host, environ)
    # The sample enumerates and copies ALL vault secrets into arbitrary env keys.
    # That cannot be safely transplanted under the deployment identity boundary.
    if environ.get("KEY_VAULT_NAME") or environ.get("KeyVaultName"):
        raise AgentError("key_vault_bulk_loading_disabled")
    blueprint = environ.get("FOUNDRY_AGENT_BLUEPRINT_CLIENT_ID")
    if blueprint is not None and blueprint != host.client_id:
        raise AgentError("activity_blueprint_binding_invalid")
    sdk = _load_sdk()
    from .telemetry import configure
    return _build_application(sdk, settings, host, environ, configure(environ))


def listener(environ):
    host_addr = environ.get("HOST", "127.0.0.1")
    raw_port = environ.get("PORT", "8088")
    if (host_addr not in {"127.0.0.1", "0.0.0.0"}
            or not isinstance(raw_port, str) or not re.fullmatch(r"[0-9]{1,5}", raw_port)
            or not 1 <= int(raw_port) <= 65535):
        raise AgentError("activity_listener_invalid")
    return host_addr, int(raw_port)


def runtime_configuration(environ, agent_path, host_path):
    """Hosted JSON is injected by the control plane, not an imaginary mount.

    Only the blueprint audience is late-bound. Tenant/principal/channel grants
    remain operator-supplied trusted configuration, never Activity fields.
    """
    agent_json = environ.get("AUTOPILOT_AGENT_CONFIG_JSON")
    host_json = environ.get("AUTOPILOT_HOST_CONFIG_JSON")
    if bool(agent_json) != bool(host_json):
        raise AgentError("activity_host_configuration_invalid")
    agent = json.loads(agent_json if agent_json else agent_path.read_text(encoding="utf-8"))
    raw_host = json.loads(host_json if host_json else host_path.read_text(encoding="utf-8"))
    if host_json:
        if raw_host.get("client_id") != "platform_blueprint":
            raise AgentError("activity_blueprint_binding_invalid")
        blueprint = _guid(environ.get("FOUNDRY_AGENT_BLUEPRINT_CLIENT_ID"))
        raw_host["client_id"] = blueprint
        prefix = "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID"
        if environ.get(prefix) not in (None, blueprint):
            raise AgentError("activity_blueprint_binding_invalid")
        environ[prefix] = blueprint
    settings = AgentSettings(agent)
    return settings, HostSettings(raw_host, settings)


def load_selected_auth_secret(environ):
    """Retrieve exactly one versioned secret into process memory, never enumerate.

    External vault provisioning/secret creation/rotation is administrator-owned.
    The emitting hosted instance must have vault-scoped Secrets User access.
    """
    url = environ.get("AUTOPILOT_AUTH_SECRET_VAULT_URL")
    if not url:
        return
    name = environ.get("AUTOPILOT_AUTH_SECRET_NAME", "")
    version = environ.get("AUTOPILOT_AUTH_SECRET_VERSION", "")
    if (not re.fullmatch(r"https://[a-zA-Z0-9-]{3,24}\.vault\.azure\.net", url)
            or not re.fullmatch(r"[a-zA-Z0-9-]{1,127}", name)
            or not re.fullmatch(r"[0-9a-f]{32}", version)):
        raise AgentError("activity_auth_secret_reference_invalid")
    client_id = _guid(environ.get("FOUNDRY_AGENT_DEFAULT_INSTANCE_CLIENT_ID"))
    require_sdk_admission()
    try:
        from azure.identity import ManagedIdentityCredential
        from azure.keyvault.secrets import SecretClient
        with ManagedIdentityCredential(client_id=client_id) as credential:
            with SecretClient(vault_url=url, credential=credential, retry_total=0,
                              connection_timeout=5, read_timeout=5,
                              logging_enable=False) as client:
                value = client.get_secret(name, version).value
                if not isinstance(value, str) or not value:
                    raise AgentError("activity_auth_secret_missing")
                environ["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET"] = value
    except Exception:
        raise AgentError("activity_auth_secret_unavailable") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config/agent.json")
    parser.add_argument("--host-config", type=Path, default=ROOT / "config/activity-host.json")
    parser.add_argument("--validate-config", action="store_true")
    args = parser.parse_args(argv)
    try:
        host_addr, port = listener(os.environ)
        settings, host = runtime_configuration(os.environ, args.config, args.host_config)
        if args.validate_config:
            print(json.dumps({"status": "host_config_validated", "cloud_contacted": False,
                              "source_implemented": True, "sdk_admitted": False,
                              "inbound_chat": "acknowledgement_typing_final_original_context",
                              "typing_interval_seconds": TYPING_INTERVAL_SECONDS,
                              "max_typing_frames": MAX_TYPING_FRAMES,
                              "sdk_send_timeout_seconds": SEND_TIMEOUT_SECONDS,
                              "host_enabled": settings.collaboration_host == "m365_agents",
                              "authenticated_host_verified": False, "live_email_verified": False}))
            return 0
        load_selected_auth_secret(os.environ)
        app = create_application(settings, host, os.environ)
        from aiohttp.web import run_app
        run_app(app, host=host_addr, port=port, handle_signals=True)
        return 0
    except (AgentError, MemoryError) as error:
        print(json.dumps({"status": "blocked", "reason": str(error)}))
    except (OSError, ValueError, TypeError, AttributeError):
        print(json.dumps({"status": "blocked", "reason": "activity_host_configuration_invalid"}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
