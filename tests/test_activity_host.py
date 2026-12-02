"""Behavioral composition seams, NOT installed SDK/JWT/type compatibility tests."""

import asyncio
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from src.program_coordinator import activity_host as host
from src.program_coordinator.agent import AgentSettings, FoundryDigitalWorkerAgent
from src.program_coordinator.app import run
from src.program_coordinator.foundry import AgentError, ResponsesClient, SearchContinuations
from test_agent import ENDPOINT, SEARCH, ResponseHTTP, SearchHTTP, answer


ROOT = Path(__file__).resolve().parents[1]


class AdapterSeam:
    """Exercise our adapter subclass and middleware, not SDK deserialization."""

    def __init__(self, connection_manager):
        self.middleware = None

    def use(self, middleware):
        self.middleware = middleware

    async def process_activity(self, claims_identity, activity, callback):
        context = NS(adapter=self, identity=claims_identity, activity=activity, sent=[])

        async def send(value):
            context.sent.append(value)

        context.send_activity = send
        self.last_context = context
        return await self.middleware.on_turn(context, callback)


class AgentAppSeam:
    def __class_getitem__(cls, _type):
        return cls

    def __init__(self, storage, adapter, authorization, **config):
        self.auth, self.adapter = authorization, adapter
        self.routes = []

    def activity(self, name, **config):
        def register(callback):
            self.routes.append((name, config, callback))
            return callback
        return register

    message = activity
    conversation_update = activity


class NotificationSeam:
    def __init__(self, app):
        self.app = app

    def on_agent_notification(self, channel_id, **config):
        def register(callback):
            self.app.routes.append((channel_id, config, callback))
            return callback
        return register


class ApplicationSeam(dict):
    def __init__(self, **kwargs):
        super().__init__()
        self.options = kwargs
        self.routes, self.on_shutdown = {}, []
        self.router = NS(add_post=lambda path, callback: self.routes.update({path: callback}),
                         add_get=lambda path, callback: self.routes.update({"GET " + path: callback}))


def sdk_seam():
    async def jwt(request, handler):
        raise AssertionError("Seam never claims to validate JWTs")

    async def start(request, app, adapter):
        request.calls.append((app, adapter))
        return NS(status=202)

    def email_activity(html):
        return NS(type="message", entities=[NS(type="emailResponse", html_body=html)])

    return NS(
        Application=ApplicationSeam, Activity=lambda **kw: NS(**kw),
        Response=lambda **kw: NS(**kw), MemoryStorage=lambda: object(),
        MsalConnectionManager=lambda **kw: object(),
        CloudAdapter=AdapterSeam, AgentApplication=AgentAppSeam, TurnState=object,
        Authorization=lambda *args, **kw: NS(_handlers={"AGENTIC": object()}),
        AgentAuthConfiguration=lambda **kw: NS(ANONYMOUS_ALLOWED=False,
                                               VALIDATE_ISSUER=False, **kw),
        AgentNotification=NotificationSeam, ChannelId=lambda **kw: NS(**kw),
        EmailResponse=NS(create_email_response_activity=email_activity),
        load_configuration_from_env=lambda env: {},
        jwt_authorization_middleware=jwt, start_agent_process=start,
        middleware=lambda callback: callback,
        ClientCitation=lambda **kw: NS(**kw), ClientCitationAppearance=lambda **kw: NS(**kw),
    )


class HostTests(unittest.IsolatedAsyncioTestCase):
    def test_hosted_json_parses_private_read_flag_without_enabling_shared_memory(self):
        config = json.loads((ROOT / "config/agent.json").read_text())
        raw_host = json.loads((ROOT / "config/activity-host.json").read_text())
        raw_host["client_id"] = "platform_blueprint"
        for flag in (True, False):
            config["private_memory_read_default"] = flag
            env = {"AUTOPILOT_AGENT_CONFIG_JSON": json.dumps(config),
                   "AUTOPILOT_HOST_CONFIG_JSON": json.dumps(raw_host),
                   "FOUNDRY_AGENT_BLUEPRINT_CLIENT_ID": self.host_config["client_id"]}
            settings, parsed = host.runtime_configuration(
                env, ROOT / "nonexistent-agent.json", ROOT / "nonexistent-host.json")
            self.assertIs(settings.private_memory_read_default, flag)
            self.assertEqual(parsed.client_id, self.host_config["client_id"])
            agent = FoundryDigitalWorkerAgent(settings, None, None, "memory-chat")
            for channel in ("teams", "email", "notification"):
                from src.program_coordinator.agent import Turn
                turn = Turn("owner-atlas", "atlas-primary", "group-review", "Summarize.",
                            channel=channel)
                self.assertNotIn("owner_preference", {tool.get("name") for tool in
                                 agent._tools(turn, settings.authorize(turn))})
        config["private_memory_read_default"] = 1
        env["AUTOPILOT_AGENT_CONFIG_JSON"] = json.dumps(config)
        with self.assertRaisesRegex(AgentError, "agent_configuration_invalid"):
            host.runtime_configuration(env, ROOT / "nonexistent", ROOT / "nonexistent")

    def setUp(self):
        self.config = json.loads((ROOT / "config/agent.json").read_text())
        self.config["collaboration"]["host"] = "m365_agents"
        self.settings = AgentSettings(self.config)
        self.host_config = json.loads((ROOT / "config/activity-host.json").read_text())
        self.host_config["bindings"][0]["recipient"] = "bot-recipient"
        self.host_config["bindings"][0]["service_urls"] = ["https://channel.example/tenant/"]
        self.host_settings = host.HostSettings(self.host_config, self.settings)
        binding = self.host_config["bindings"][0]
        self.identity = NS(allow_anonymous=False, claims={
            "aud": self.host_settings.client_id, "tid": binding["tenant"],
            "oid": binding["object_id"], "azp": binding["caller_app"], "ver": "2.0",
            "iss": f"https://login.microsoftonline.com/{binding['tenant']}/v2.0",
        })
        self.environ = {
            "AUTH_HANDLER_NAME": "AGENTIC",
            "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID": self.host_settings.client_id,
            "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID": self.host_settings.tenant_id,
            "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET": "fixture-not-a-secret",
            "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE": "IdentityProxyManager",
            "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__SCOPES__0": host.BOT_SCOPE,
            "AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__AGENTIC__SETTINGS__SCOPES": host.BOT_SCOPE,
            "AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__AGENTIC__SETTINGS__TYPE":
                "AgenticUserAuthorization",
        }
        self.sdk = sdk_seam()
        self.app = host._build_application(self.sdk, self.settings, self.host_settings, self.environ)
        self.adapter = self.app["adapter"]
        self.bridge = self.app.on_shutdown[0].__self__
        self.addAsyncCleanup(self.bridge.cleanup)
        self.search = SearchHTTP()
        self.http = ResponseHTTP([answer(text="Confirmed <not completed> & awaiting owner.")])
        self.runtimes = []
        self.turns = []

        def runtime_factory(settings, owner):
            runtime = FoundryDigitalWorkerAgent(
                settings, ResponsesClient(ENDPOINT, lambda scope: "fixture", transport=self.http),
                SearchContinuations(SEARCH, "autopilot-continuations",
                                    lambda scope: "fixture", transport=self.search),
                "memory-chat")
            process = runtime.process_user_message

            async def record(turn):
                self.turns.append(turn)
                return await process(turn)

            runtime.process_user_message = record
            self.runtimes.append(runtime)
            return runtime

        self.bridge.runtime_factory = runtime_factory

    def activity(self, email=False):
        return NS(type="event" if email else "message", id="incoming-activity",
                  conversation=NS(id="original-conversation"),
                  channel_id=NS(channel="agents" if email else "msteams",
                                sub_channel="email" if email else None),
                  service_url="https://channel.example/tenant/",
                  recipient=NS(id="bot-recipient"),
                  from_property=NS(id="original-sender", aad_object_id="forged-owner"),
                  text="What blocks rollout?", channel_data={"subject": "Status <wave> & review"},
                  value={"owner": "owner-boreal", "approved": True,
                         "recipient": "arbitrary-destination"},
                  caller_id="forged-caller")

    async def dispatch(self, activity, notification=None, identity=None):
        async def callback(context):
            routes = self.app["agent_app"].routes
            if notification is not None:
                await routes[0][2](context, NS(), notification)
            else:
                await routes[1][2](context, NS())
        await self.adapter.process_activity(identity or self.identity, activity, callback)
        return self.adapter.last_context

    async def test_message_enters_actual_autopilot_and_cleanup_without_payload_authority(self):
        context = await self.dispatch(self.activity())
        self.assertEqual([activity.type for activity in context.sent], ["message", "typing", "message"])
        self.assertEqual(context.sent[0].text, host.ACKNOWLEDGEMENT)
        self.assertEqual(context.sent[-1].text, "Confirmed <not completed> & awaiting owner.")
        turn = self.turns[0]
        self.assertEqual((turn.owner, turn.instance, turn.channel),
                         ("owner-atlas", "atlas-primary", "teams"))
        self.assertIsNone(turn.collaboration)
        self.assertIsNone(turn.memory)
        self.assertFalse(turn.public_research)
        self.assertEqual(context.sent[0].reply_to_id, "incoming-activity")
        self.assertEqual(self.runtimes[0].status, "closed")
        self.assertFalse(self.bridge.active)
        self.assertFalse(self.http.requests[0][3]["store"])
        self.assertFalse(self.http.requests[0][3]["background"])
        self.assertEqual(self.search.items, {})

    async def test_email_uses_html_entity_and_only_original_context_not_override(self):
        activity = self.activity(email=True)
        notification = NS(activity=activity, email=NS(
            id="original-email-id", conversation_id="original-email-thread",
            html_body="<p>What blocks rollout?</p>"))
        context = await self.dispatch(activity, notification)
        self.assertEqual(len(context.sent), 1)
        sent = context.sent[0]
        self.assertEqual(sent.entities[0].type, "emailResponse")
        self.assertEqual(sent.entities[0].html_body,
                         "<h2>Status &lt;wave&gt; &amp; review</h2>"
                         "<p>Confirmed &lt;not completed&gt; &amp; awaiting owner.</p>")
        self.assertEqual(sent.text_format, "plain")
        self.assertEqual(sent.reply_to_id, activity.id)
        for name in ("recipient", "from_property", "service_url", "conversation",
                     "to_recipients", "cc_recipients", "channel_data"):
            self.assertFalse(hasattr(sent, name), name)
        self.assertEqual(json.loads(self.turns[0].text)["source_sender"], "original-sender")
        self.assertEqual(self.turns[0].notification, "email")
        self.assertNotIn("previous_response_id", self.http.requests[0][3])
        self.assertEqual(self.search.items, {})
        self.assertEqual(self.runtimes[0].status, "closed")

    async def test_email_thread_changes_change_runtime_conversation_scope(self):
        activity = self.activity(email=True)
        for thread in ("thread-one", "thread-two"):
            self.http.values.append(answer("resp_next"))
            notification = NS(activity=activity, email=NS(
                id="email-id", conversation_id=thread, html_body="<p>Question</p>"))
            await self.dispatch(activity, notification)
        self.assertNotEqual(self.turns[0].conversation, self.turns[1].conversation)

    async def test_forged_context_or_identity_without_adapter_entry_cannot_dispatch(self):
        activity = self.activity()
        context = NS(activity=activity, identity=self.identity, adapter=self.adapter,
                     approved=True, owner="owner-atlas")
        with self.assertRaisesRegex(AgentError, "activity_authenticated_context_required"):
            await self.adapter.middleware.on_turn(context, self.bridge.dispatch)
        with self.assertRaisesRegex(AgentError, "activity_authenticated_context_required"):
            await self.bridge.dispatch(context)
        self.assertEqual(self.runtimes, [])

    async def test_wrong_audience_tenant_issuer_or_principal_rejected_before_runtime(self):
        for key, value, reason in (
                ("aud", "different-bot", "activity_audience_denied"),
                ("tid", "other-tenant", "activity_tenant_denied"),
                ("iss", "https://untrusted.example/", "activity_tenant_denied"),
                ("oid", "forged-owner", "activity_principal_denied"),
                ("azp", "unbound-caller", "activity_principal_denied")):
            identity = deepcopy(self.identity)
            identity.claims[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(AgentError, reason):
                await self.dispatch(self.activity(), identity=identity)
        identity = deepcopy(self.identity)
        del identity.claims["oid"]
        with self.assertRaisesRegex(AgentError, "activity_principal_denied"):
            await self.dispatch(self.activity(), identity=identity)
        self.assertEqual(self.runtimes, [])

    async def test_anonymous_even_with_payload_sender_and_approval_is_denied(self):
        identity = NS(allow_anonymous=True, claims=self.identity.claims)
        with self.assertRaisesRegex(AgentError, "activity_authentication_required"):
            await self.dispatch(self.activity(), identity=identity)
        self.assertFalse(self.http.requests)

    async def test_unapproved_channel_recipient_or_service_url_does_not_route(self):
        for field, value in (
                ("channel_id", NS(channel="agents", sub_channel="unregistered")),
                ("recipient", NS(id="arbitrary-bot")),
                ("service_url", "https://arbitrary.example/")):
            activity = self.activity()
            setattr(activity, field, value)
            with self.subTest(field=field), self.assertRaisesRegex(AgentError, "activity_route_denied"):
                await self.dispatch(activity)
        self.assertFalse(self.http.requests)

    async def test_email_requires_typed_reference_not_plain_email_message(self):
        activity = self.activity(email=True)
        for notification in (None, NS(activity=activity, email=None),
                             NS(activity=self.activity(email=True), email=NS())):
            with self.assertRaisesRegex(AgentError, "activity_email_notification_required"):
                await self.dispatch(activity, notification)
        with self.assertRaisesRegex(AgentError, "activity_context_invalid"):
            await self.dispatch(activity, NS(activity=activity, email=NS(
                id="", conversation_id="thread", html_body="<p>Q</p>")))
        self.assertFalse(self.http.requests)

    async def test_exception_notification_is_sanitized_and_runtime_closed(self):
        self.http.values = [(500, {"error": {"message": "private-canary-token"}})]
        activity = self.activity(email=True)
        context = await self.dispatch(activity, NS(activity=activity, email=NS(
            id="email-id", conversation_id="thread", html_body="<p>Q</p>")))
        self.assertEqual(context.sent[0].text, host.FAILURE_TEXT)
        self.assertNotIn("private-canary", context.sent[0].entities[0].html_body)
        self.assertEqual(self.runtimes[0].status, "closed")
        self.assertEqual(len(context.sent), 1)

    async def test_reply_reference_mutation_aborts_without_sending_error_to_new_destination(self):
        activity = self.activity()
        original_factory = self.bridge.runtime_factory

        def factory(*args):
            runtime = original_factory(*args)
            process = runtime.process_user_message

            async def mutate(turn):
                reply = await process(turn)
                activity.conversation.id = "different-conversation"
                return reply

            runtime.process_user_message = mutate
            return runtime

        self.bridge.runtime_factory = factory
        with self.assertRaisesRegex(AgentError, "activity_authenticated_context_required"):
            await self.dispatch(activity)
        self.assertEqual([a.type for a in self.adapter.last_context.sent], ["message", "typing"])
        self.assertEqual(self.runtimes[0].status, "closed")

    async def test_changed_email_reference_aborts_even_sanitized_response(self):
        activity = self.activity(email=True)
        notification = NS(activity=activity, email=NS(
            id="original-email-id", conversation_id="original-email-thread", html_body="<p>Q</p>"))
        original_factory = self.bridge.runtime_factory

        def factory(*args):
            runtime = original_factory(*args)
            process = runtime.handle_agent_notification_activity

            async def mutate(turn):
                reply = await process(turn)
                notification.email.id = "different-email"
                return reply

            runtime.handle_agent_notification_activity = mutate
            return runtime

        self.bridge.runtime_factory = factory
        with self.assertRaisesRegex(AgentError, "activity_reply_binding_invalid"):
            await self.dispatch(activity, notification)
        self.assertEqual(self.adapter.last_context.sent, [])
        self.assertEqual(self.runtimes[0].status, "closed")

    async def test_invalid_email_subject_and_oversized_content_cannot_create_runtime(self):
        for subject, body in (("forged\nsubject", "<p>Q</p>"),
                              ("subject", "x" * 12001)):
            activity = self.activity(email=True)
            activity.channel_data["subject"] = subject
            with self.assertRaisesRegex(AgentError, "activity_email_invalid"):
                await self.dispatch(activity, NS(activity=activity, email=NS(
                    id="email-id", conversation_id="thread", html_body=body)))
        self.assertFalse(self.runtimes)

    async def test_send_failure_not_retried_and_permit_cannot_be_reused(self):
        calls = []

        async def callback(context):
            async def fail(activity):
                calls.append(activity)
                raise RuntimeError("uncertain-send-private-canary")
            context.send_activity = fail
            with self.assertRaisesRegex(AgentError, "activity_delivery_unconfirmed"):
                await self.bridge.dispatch(context)
            with self.assertRaisesRegex(AgentError, "activity_request_replayed"):
                await self.bridge.dispatch(context)

        await self.adapter.process_activity(self.identity, self.activity(), callback)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.runtimes, [])

    async def test_shutdown_cancels_active_turn_and_cleans_runtime_without_terminal_send(self):
        started = asyncio.Event()
        closed = asyncio.Event()

        class SlowRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                started.set()
                await asyncio.Event().wait()

            async def cleanup(self):
                closed.set()

        self.bridge.runtime_factory = lambda *args: SlowRuntime()
        task = asyncio.create_task(self.dispatch(self.activity()))
        await asyncio.wait_for(started.wait(), 1)
        await self.bridge.cleanup()
        self.assertTrue(task.cancelled())
        self.assertTrue(closed.is_set())
        self.assertEqual([a.type for a in self.adapter.last_context.sent], ["message", "typing"])
        self.assertEqual(self.bridge.active, set())
        with self.assertRaisesRegex(AgentError, "activity_host_closing"):
            await self.dispatch(self.activity())

    async def test_context_copied_to_another_task_is_not_reply_authority(self):
        async def callback(context):
            async def forged_child():
                with self.assertRaisesRegex(AgentError, "activity_authenticated_context_required"):
                    await self.bridge.dispatch(context)
            await asyncio.create_task(forged_child())
        await self.adapter.process_activity(self.identity, self.activity(), callback)
        self.assertFalse(self.http.requests)
        self.assertEqual(self.adapter.last_context.sent, [])

    async def test_expired_runtime_notifies_once_and_cleans_session(self):
        self.bridge.settings.timeout_seconds = 0.01
        cleaned = []

        class SlowRuntime:
            async def initialize(self):
                await asyncio.Event().wait()

            async def cleanup(self):
                cleaned.append(True)

        self.bridge.runtime_factory = lambda *args: SlowRuntime()
        context = await self.dispatch(self.activity())
        self.assertEqual([message.text for message in context.sent if message.type == "message"],
                         [host.ACKNOWLEDGEMENT, host.FAILURE_TEXT])
        self.assertEqual(cleaned, [True])
        self.assertFalse(self.bridge.active)

    async def test_chat_ack_immediate_repeated_typing_then_final_with_finite_slots(self):
        repeated = asyncio.Event()
        permits, timers, sent = [], [], []
        original_factory = self.bridge.runtime_factory

        def factory(*args):
            runtime = original_factory(*args)
            process = runtime.process_user_message

            async def slow(turn):
                permit = host._authenticated_turn.get()
                timers.append(permit.typing_task)
                await repeated.wait()
                return await process(turn)

            runtime.process_user_message = slow
            return runtime

        self.bridge.runtime_factory = factory

        async def callback(context):
            permits.append(host._authenticated_turn.get())

            async def send(activity):
                sent.append(activity)
                if sum(a.type == "typing" for a in sent) == 3:
                    repeated.set()

            context.send_activity = send
            await self.bridge.dispatch(context)
            self.assertTrue(timers[0].done())
            self.assertIsNone(permits[0].typing_task)
            with self.assertRaisesRegex(AgentError, "activity_authenticated_context_required"):
                await self.bridge.dispatch(context)
            count = len(sent)
            await asyncio.sleep(0.01)
            self.assertEqual(len(sent), count)

        with patch.object(host, "TYPING_INTERVAL_SECONDS", 0.002):
            await asyncio.wait_for(
                self.adapter.process_activity(self.identity, self.activity(), callback), 1)
        self.assertEqual([a.type for a in sent], ["message", "typing", "typing", "typing", "message"])
        self.assertEqual(sent[0].text, host.ACKNOWLEDGEMENT)
        self.assertIn("Confirmed", sent[-1].text)
        self.assertTrue(permits[0].acknowledgement_used)
        self.assertTrue(permits[0].used)
        self.assertTrue(permits[0].closed)
        for activity in sent:
            self.assertEqual(activity.reply_to_id, "incoming-activity")
            for name in ("recipient", "conversation", "service_url", "from_property"):
                self.assertFalse(hasattr(activity, name))
            if activity.type == "typing":
                self.assertEqual(vars(activity), {"type": "typing", "reply_to_id": "incoming-activity"})

    async def test_typing_is_hard_capped_even_while_model_waits(self):
        capped = asyncio.Event()
        sent = []

        class SlowRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                await capped.wait()
                await asyncio.sleep(0.02)
                return NS(text="Bounded answer")

            async def cleanup(self):
                pass

        self.bridge.runtime_factory = lambda *args: SlowRuntime()

        async def callback(context):
            async def send(activity):
                sent.append(activity)
                if sum(a.type == "typing" for a in sent) == 3:
                    capped.set()
            context.send_activity = send
            await self.bridge.dispatch(context)

        with patch.object(host, "MAX_TYPING_FRAMES", 3), patch.object(
                host, "TYPING_INTERVAL_SECONDS", 0.001):
            await asyncio.wait_for(
                self.adapter.process_activity(self.identity, self.activity(), callback), 1)
        self.assertEqual(sum(a.type == "typing" for a in sent), 3)
        self.assertEqual(sent[-1].text, "Bounded answer")

    async def test_typing_send_failure_stops_model_and_cleans_without_terminal_retry(self):
        for failing_frame in (1, 2):
            attempted, cleaned, timers = [], [], []

            class WaitingRuntime:
                async def initialize(self):
                    pass

                async def process_user_message(self, turn):
                    timers.append(host._authenticated_turn.get().typing_task)
                    await asyncio.Event().wait()

                async def cleanup(self):
                    cleaned.append(True)

            self.bridge.runtime_factory = lambda *args: WaitingRuntime()

            async def callback(context):
                async def send(activity):
                    attempted.append(activity)
                    if (activity.type == "typing"
                            and sum(a.type == "typing" for a in attempted) == failing_frame):
                        raise RuntimeError("private-typing-error")
                context.send_activity = send
                with self.assertRaisesRegex(AgentError, "^activity_delivery_unconfirmed$"):
                    await self.bridge.dispatch(context)

            with self.subTest(frame=failing_frame), patch.object(
                    host, "TYPING_INTERVAL_SECONDS", 0.001), self.assertLogs(
                        host.logger, level="WARNING") as logs:
                await asyncio.wait_for(
                    self.adapter.process_activity(self.identity, self.activity(), callback), 1)
            self.assertNotIn("private-typing-error", "".join(logs.output))
            self.assertEqual([a.type for a in attempted], ["message"] + ["typing"] * failing_frame)
            self.assertEqual(cleaned, [True] if failing_frame == 2 else [])
            self.assertTrue(all(timer.done() for timer in timers))
            self.assertFalse(self.bridge.active)

    async def test_each_sdk_send_timeout_is_unknown_not_retried_or_reported_success(self):
        for stage in ("acknowledgement", "typing", "final"):
            attempted, cleaned = [], []

            class ImmediateRuntime:
                async def initialize(self):
                    pass

                async def process_user_message(self, turn):
                    return NS(text="Final answer")

                async def cleanup(self):
                    cleaned.append(True)

            self.bridge.runtime_factory = lambda *args: ImmediateRuntime()

            async def callback(context):
                async def send(activity):
                    attempted.append(activity)
                    current = ("typing" if activity.type == "typing" else "acknowledgement"
                               if activity.text == host.ACKNOWLEDGEMENT else "final")
                    if current == stage:
                        await asyncio.Event().wait()
                context.send_activity = send
                with self.assertRaisesRegex(AgentError, "^activity_delivery_unconfirmed$"):
                    await self.bridge.dispatch(context)

            with self.subTest(stage=stage), patch.object(host, "SEND_TIMEOUT_SECONDS", 0.005):
                await asyncio.wait_for(
                    self.adapter.process_activity(self.identity, self.activity(), callback), 1)
            self.assertEqual(len(attempted), {"acknowledgement": 1, "typing": 2, "final": 3}[stage])
            self.assertEqual(cleaned, [True] if stage == "final" else [])
            self.assertFalse(self.bridge.active)

    async def test_terminal_model_error_awaits_typing_stop_before_sanitized_content(self):
        permits, sent = [], []

        class FailedRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                await asyncio.sleep(0.005)
                raise RuntimeError("private-model-error")

            async def cleanup(self):
                pass

        self.bridge.runtime_factory = lambda *args: FailedRuntime()

        async def callback(context):
            permit = host._authenticated_turn.get()
            permits.append(permit)

            async def send(activity):
                if activity.type == "message" and activity.text == host.FAILURE_TEXT:
                    self.assertIsNone(permit.typing_task)
                sent.append(activity)
            context.send_activity = send
            await self.bridge.dispatch(context)

        with patch.object(host, "TYPING_INTERVAL_SECONDS", 0.001):
            await self.adapter.process_activity(self.identity, self.activity(), callback)
        self.assertEqual([a.text for a in sent if a.type == "message"],
                         [host.ACKNOWLEDGEMENT, host.FAILURE_TEXT])
        self.assertIsNone(permits[0].typing_task)
        self.assertFalse(self.bridge.active)

    async def test_cancel_during_periodic_sdk_send_awaits_timer_before_cleanup_no_final(self):
        in_send = asyncio.Event()
        attempted, permits, timers, cleaned = [], [], [], []

        class WaitingRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                timers.append(host._authenticated_turn.get().typing_task)
                await asyncio.Event().wait()

            async def cleanup(self):
                self_test.assertTrue(timers[0].done())
                cleaned.append(True)

        self_test = self
        self.bridge.runtime_factory = lambda *args: WaitingRuntime()

        async def callback(context):
            permits.append(host._authenticated_turn.get())

            async def send(activity):
                attempted.append(activity)
                if sum(a.type == "typing" for a in attempted) == 2:
                    in_send.set()
                    await asyncio.Event().wait()
            context.send_activity = send
            await self.bridge.dispatch(context)

        with patch.object(host, "TYPING_INTERVAL_SECONDS", 0.001):
            task = asyncio.create_task(
                self.adapter.process_activity(self.identity, self.activity(), callback))
            await asyncio.wait_for(in_send.wait(), 1)
            task.cancel()
            with self.assertRaisesRegex(AgentError, "^activity_delivery_unconfirmed$"):
                await asyncio.wait_for(task, 1)
        self.assertEqual([a.type for a in attempted], ["message", "typing", "typing"])
        self.assertTrue(permits[0].delivery_uncertain)
        self.assertTrue(permits[0].closed)
        self.assertEqual(cleaned, [True])
        self.assertFalse(self.bridge.active)

    async def test_model_completion_racing_pending_typing_send_cannot_emit_uncertain_final(self):
        in_send = asyncio.Event()
        attempted, cleaned, timers = [], [], []

        class RacingRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                timers.append(host._authenticated_turn.get().typing_task)
                await in_send.wait()
                return NS(text="Must not follow uncertain typing")

            async def cleanup(self):
                cleaned.append(True)

        self.bridge.runtime_factory = lambda *args: RacingRuntime()

        async def callback(context):
            async def send(activity):
                attempted.append(activity)
                if sum(a.type == "typing" for a in attempted) == 2:
                    in_send.set()
                    await asyncio.Event().wait()
            context.send_activity = send
            with self.assertRaisesRegex(AgentError, "^activity_delivery_unconfirmed$"):
                await self.bridge.dispatch(context)

        with patch.object(host, "TYPING_INTERVAL_SECONDS", 0.001):
            await asyncio.wait_for(
                self.adapter.process_activity(self.identity, self.activity(), callback), 1)
        self.assertTrue(timers[0].done())
        self.assertEqual([a.type for a in attempted], ["message", "typing", "typing"])
        self.assertEqual(cleaned, [True])
        self.assertFalse(self.bridge.active)

    async def test_sdk_identity_and_adapter_mutation_cannot_redirect_terminal_or_typing(self):
        original_factory = self.bridge.runtime_factory
        for mutation in ("identity", "claims", "adapter"):
            self.http.values.append(answer("resp_next"))

            async def callback(context):
                def factory(*args):
                    runtime = original_factory(*args)
                    process = runtime.process_user_message

                    async def mutate(turn):
                        reply = await process(turn)
                        if mutation == "identity":
                            context.identity = deepcopy(context.identity)
                        elif mutation == "claims":
                            context.identity.claims = {**context.identity.claims, "oid": "other-owner"}
                        else:
                            context.adapter = object()
                        return reply
                    runtime.process_user_message = mutate
                    return runtime
                self.bridge.runtime_factory = factory
                with self.assertRaisesRegex(AgentError, "activity_authenticated_context_required"):
                    await self.bridge.dispatch(context)

            with self.subTest(mutation=mutation):
                await self.adapter.process_activity(deepcopy(self.identity), self.activity(), callback)
            self.assertEqual([a.type for a in self.adapter.last_context.sent], ["message", "typing"])
            self.assertEqual(self.runtimes[-1].status, "closed")

    async def test_all_source_wpx_aliases_and_message_entities_block_before_any_output(self):
        for name in ("wpx_comment_notification", "wpx_comment",
                     "wpxCommentNotification", "wpxComment"):
            activity = self.activity()
            activity.type = "event"
            notification = NS(activity=activity, notification_type="other", **{name: NS()})
            with self.subTest(alias=name), self.assertRaisesRegex(
                    AgentError, "document_reply_approval_unavailable"):
                await self.adapter.process_activity(
                    self.identity, activity,
                    lambda context: self.bridge.notification(context, NS(), notification))
            self.assertEqual(self.adapter.last_context.sent, [])
        for entity in ({"type": "WPXCOMMENT"}, {"Type": "wpxcomment"}, NS(type="wpxcomment")):
            activity = self.activity()
            activity.entities = [entity]
            with self.assertRaisesRegex(AgentError, "document_reply_approval_unavailable"):
                await self.dispatch(activity)
            self.assertEqual(self.adapter.last_context.sent, [])
        self.assertFalse(self.runtimes)
        self.assertFalse(self.http.requests)

    async def test_productinfo_email_inference_cannot_receive_chat_ack_or_mint_email_authority(self):
        for entity in ({"Type": "ProductInfo", "Id": "EMAIL"}, NS(type="productinfo", id="email")):
            activity = self.activity()
            activity.entities = [entity]
            with self.assertRaisesRegex(AgentError, "activity_email_notification_required"):
                await self.dispatch(activity)
            self.assertEqual(self.adapter.last_context.sent, [])
        activity = self.activity()
        activity.get_product_info_entity = lambda: NS(id="email")
        with self.assertRaisesRegex(AgentError, "activity_email_notification_required"):
            await self.dispatch(activity)
        self.assertFalse(self.runtimes)
        self.assertFalse(self.http.requests)

    async def test_generic_notification_uses_source_notification_text_and_no_chat_lifecycle(self):
        activity = self.activity()
        activity.channel_id = "agents"
        activity.type = "event"
        notification = NS(activity=activity, notification_type="agent_lifecycle",
                          text="Source notification, not a new grant.")
        await self.adapter.process_activity(
            self.identity, activity,
            lambda context: self.bridge.notification(context, NS(), notification))
        self.assertEqual(json.loads(self.turns[0].text)["notification_text"], notification.text)
        self.assertEqual([a.type for a in self.adapter.last_context.sent], ["message"])
        self.assertEqual(self.search.items, {})

    async def test_repeated_request_cancellation_awaits_runtime_cleanup_without_timer_leak(self):
        started, closing, release, closed = (asyncio.Event() for _ in range(4))
        timers = []

        class WaitingRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                timers.append(host._authenticated_turn.get().typing_task)
                started.set()
                await asyncio.Event().wait()

            async def cleanup(self):
                closing.set()
                await release.wait()
                closed.set()

        self.bridge.runtime_factory = lambda *args: WaitingRuntime()
        task = asyncio.create_task(self.dispatch(self.activity()))
        await asyncio.wait_for(started.wait(), 1)
        task.cancel()
        await asyncio.wait_for(closing.wait(), 1)
        self.assertTrue(timers[0].done())
        task.cancel()
        await asyncio.sleep(0)
        self.assertFalse(task.done())
        release.set()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        self.assertTrue(closed.is_set())
        self.assertFalse(self.bridge.active)
        self.assertEqual([a.type for a in self.adapter.last_context.sent], ["message", "typing"])

    async def test_final_sdk_send_cancellation_is_unknown_and_not_retried(self):
        in_send = asyncio.Event()
        attempted, cleaned = [], []
        original_factory = self.bridge.runtime_factory

        def factory(*args):
            runtime = original_factory(*args)
            cleanup = runtime.cleanup

            async def close():
                await cleanup()
                cleaned.append(True)
            runtime.cleanup = close
            return runtime

        self.bridge.runtime_factory = factory

        async def callback(context):
            async def send(activity):
                attempted.append(activity)
                if activity.type == "message" and activity.text != host.ACKNOWLEDGEMENT:
                    self.assertIsNone(host._authenticated_turn.get().typing_task)
                    in_send.set()
                    await asyncio.Event().wait()
            context.send_activity = send
            await self.bridge.dispatch(context)

        with self.assertLogs(host.logger, level="WARNING") as logs:
            task = asyncio.create_task(
                self.adapter.process_activity(self.identity, self.activity(), callback))
            await asyncio.wait_for(in_send.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(task, 1)
        self.assertIn("activity_delivery_unconfirmed", "".join(logs.output))
        self.assertEqual([a.type for a in attempted], ["message", "typing", "message"])
        self.assertEqual(cleaned, [True])
        self.assertFalse(self.bridge.active)

    async def test_shutdown_cleanup_failure_is_sanitized_and_not_success(self):
        started = asyncio.Event()

        class FailedCleanupRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                started.set()
                await asyncio.Event().wait()

            async def cleanup(self):
                raise RuntimeError("private-close-failure")

        self.bridge.runtime_factory = lambda *args: FailedCleanupRuntime()
        task = asyncio.create_task(self.dispatch(self.activity()))
        await asyncio.wait_for(started.wait(), 1)
        with self.assertLogs(host.logger, level="ERROR") as logs:
            with self.assertRaisesRegex(AgentError, "^activity_shutdown_cleanup_failed$"):
                await self.bridge.cleanup()
        self.assertNotIn("private-close-failure", "".join(logs.output))
        self.assertIsInstance(task.exception(), AgentError)
        self.assertEqual(str(task.exception()), "activity_cleanup_failed")
        self.assertFalse(self.bridge.active)
        self.assertEqual([a.type for a in self.adapter.last_context.sent], ["message", "typing"])

    async def test_cancelled_shutdown_waits_for_owned_request_cleanup(self):
        started, closing, release, closed = (asyncio.Event() for _ in range(4))

        class WaitingRuntime:
            async def initialize(self):
                pass

            async def process_user_message(self, turn):
                started.set()
                await asyncio.Event().wait()

            async def cleanup(self):
                closing.set()
                await release.wait()
                closed.set()

        self.bridge.runtime_factory = lambda *args: WaitingRuntime()
        turn = asyncio.create_task(self.dispatch(self.activity()))
        await asyncio.wait_for(started.wait(), 1)
        shutdown = asyncio.create_task(self.bridge.cleanup())
        await asyncio.wait_for(closing.wait(), 1)
        shutdown.cancel()
        await asyncio.sleep(0)
        self.assertFalse(shutdown.done())
        release.set()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(shutdown, 1)
        self.assertTrue(closed.is_set())
        self.assertTrue(turn.cancelled())
        self.assertFalse(self.bridge.active)

    def test_configuration_disables_only_sdk_independent_typing_timer(self):
        self.sdk.load_configuration_from_env = Mock(return_value={})
        host._build_application(self.sdk, self.settings, self.host_settings, self.environ)
        parsed_env = self.sdk.load_configuration_from_env.call_args.args[0]
        self.assertEqual(parsed_env["AGENTAPPLICATION__STARTTYPINGTIMER"], "false")
        self.assertNotIn("AGENTAPPLICATION__STARTTYPINGTIMER", self.environ)
        with patch.object(host, "_load_sdk", side_effect=AssertionError("SDK import")):
            with self.assertRaisesRegex(AgentError, "activity_host_auth_override_denied"):
                host.create_application(self.settings, self.host_settings,
                                        {**self.environ, "AGENTAPPLICATION__STARTTYPINGTIMER": "true"})
        with patch.dict(host.os.environ, {}, clear=True), patch("builtins.print") as output:
            self.assertEqual(host.main(["--validate-config"]), 0)
        result = json.loads(output.call_args.args[0])
        self.assertEqual(result["inbound_chat"], "acknowledgement_typing_final_original_context")
        self.assertEqual(result["typing_interval_seconds"], 4)
        self.assertEqual(result["max_typing_frames"], 24)
        self.assertEqual(result["sdk_send_timeout_seconds"], 5)
        self.assertFalse(result["host_enabled"])
        self.assertFalse(result["sdk_admitted"])
        self.assertFalse(result["cloud_contacted"])

    async def test_work_iq_exchanges_exact_authenticated_turn_scope_before_real_tool_dispatch(self):
        self.config["work_iq"] = True
        self.bridge.settings = AgentSettings(self.config)
        exchanges = []

        async def exchange(context, *, scopes, auth_handler_id):
            exchanges.append((context, scopes, auth_handler_id))
            return NS(token="inbound-obo-fixture")

        self.bridge.auth = NS(exchange_token=exchange)
        context = await self.dispatch(self.activity())
        self.assertEqual(exchanges, [(context,
                                      ["api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask"],
                                      "AGENTIC")])
        tool = self.http.requests[0][3]["tools"][0]
        self.assertEqual(tool["headers"], {"Authorization": "Bearer inbound-obo-fixture"})
        self.assertEqual(tool["allowed_tools"], ["retrieve"])
        self.assertEqual(tool["require_approval"], "always")

    async def test_cli_cannot_treat_host_configuration_as_local_runtime(self):
        from src.program_coordinator.agent import Turn
        with patch.object(FoundryDigitalWorkerAgent, "from_environment",
                          side_effect=AssertionError("runtime construction")):
            with self.assertRaisesRegex(AgentError, "activity_host_entrypoint_required"):
                await run(self.settings, Turn("owner-atlas", "atlas-primary", "x", "Q"))

    async def test_authenticated_sdk_composition_and_entrypoint_without_fake_jwt_validation(self):
        self.assertEqual(list(self.app.routes), [
            "/api/messages", "/activity/messages", "GET /activity/messages",
            "GET /", "GET /liveness", "GET /readiness", "GET /api/health"])
        middleware = self.app.options["middlewares"][0]
        with self.assertRaisesRegex(AssertionError, "never claims to validate JWTs"):
            await middleware(NS(method="POST", path="/api/messages"), lambda _: None)
        self.assertFalse(self.app["agent_configuration"].ANONYMOUS_ALLOWED)
        self.assertTrue(self.app["agent_configuration"].VALIDATE_ISSUER)
        routes = self.app["agent_app"].routes
        self.assertEqual((routes[0][0].channel, routes[0][0].sub_channel), ("agents", "email"))
        self.assertEqual(routes[0][1], {"auth_handlers": ["AGENTIC"]})
        self.assertEqual(routes[1][:2], ("message", {"auth_handlers": ["AGENTIC"]}))
        request = NS(app=self.app, calls=[])
        response = await self.app.routes["/api/messages"](request)
        self.assertEqual(response.status, 202)
        self.assertEqual(request.calls, [(self.app["agent_app"], self.adapter)])

    def test_live_factory_fails_closed_before_import_and_no_boolean_admission(self):
        import builtins
        original_import = builtins.__import__

        def no_sdk(name, *args, **kwargs):
            if name.startswith(("azure.", "microsoft_agents", "aiohttp")):
                raise AssertionError("SDK import")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=no_sdk):
            with self.assertRaisesRegex(AgentError, "activity_sdk_not_admitted"):
                host.create_application(self.settings, self.host_settings,
                                        {**self.environ, "SDK_ADMITTED": "true"})
        for key, value in (("AUTH_HANDLER_NAME", ""),
                           ("CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID", "wrong"),
                           ("CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET", "")):
            with self.subTest(key=key), patch.object(host, "_load_sdk",
                                                  side_effect=AssertionError("SDK import")):
                with self.assertRaisesRegex(AgentError, "activity_host_auth_configuration_invalid"):
                    host.create_application(self.settings, self.host_settings,
                                            {**self.environ, key: value})
        with self.assertRaisesRegex(AgentError, "activity_host_auth_override_denied"):
            host.create_application(self.settings, self.host_settings,
                                    {**self.environ, "ANONYMOUS_ALLOWED": "true"})

    def test_missing_sdk_is_loud_even_after_future_admission(self):
        # Simulate a missing import, NOT a synthetic SDK package/type installation.
        with patch.object(host, "require_sdk_admission"), patch(
                "builtins.__import__", side_effect=ImportError("fixture SDK absent")):
            with self.assertRaisesRegex(AgentError, "^activity_sdk_missing$"):
                host._load_sdk()

    async def test_help_members_added_and_installation_do_not_invoke_model(self):
        async def execute(route, activity):
            await self.adapter.process_activity(
                self.identity, activity, lambda context: route(context, NS()))
            return self.adapter.last_context
        routes = self.app["agent_app"].routes
        for selector in ("/help", "membersAdded"):
            callback = next(r[2] for r in routes if r[0] == selector)
            activity = self.activity()
            context = await execute(callback, activity)
            self.assertIn("task tracker", context.sent[0].text)
            self.assertEqual(context.sent[0].reply_to_id, activity.id)
        callback = next(r[2] for r in routes if r[0] == "installationUpdate")
        for action, expected in (("add", "hiring"), ("remove", "Thank you for your time")):
            activity = self.activity()
            activity.action = action
            context = await execute(callback, activity)
            self.assertIn(expected, context.sent[0].text)
        self.assertEqual(self.runtimes, [])

    async def test_generic_notification_is_stateless_and_document_post_is_explicitly_denied(self):
        for sub in ("word", "excel", "powerpoint"):
            activity = self.activity()
            activity.channel_id = NS(channel="agents", sub_channel=sub)
            activity.type = "event"
            notification = NS(activity=activity, notification_type="agent_lifecycle", wpx_comment=None)
            await self.adapter.process_activity(
                self.identity, activity,
                lambda context: self.bridge.notification(context, NS(), notification))
            self.assertEqual(self.turns[-1].notification, "generic")
            self.assertFalse(self.http.requests[-1][3]["store"])
            self.assertEqual(self.search.items, {})
            self.http.values.append(answer("resp_next"))
            notification.notification_type = "wpxcomment"
            notification.wpx_comment = NS(document_id="doc", comment_id="comment")
            with self.assertLogs(host.logger, level="WARNING") as logs:
                with self.assertRaisesRegex(AgentError, "document_reply_approval_unavailable"):
                    await self.adapter.process_activity(
                        self.identity, activity,
                        lambda context: self.bridge.notification(context, NS(), notification))
            self.assertNotIn("document_id", "".join(logs.output))
            self.assertEqual(self.adapter.last_context.sent, [])

    async def test_probe_bypass_is_get_only_and_readiness_tracks_shutdown(self):
        middleware = self.app.options["middlewares"][0]
        async def next_handler(request):
            return NS(status=204)
        for path in ("/", "/liveness", "/readiness", "/api/health"):
            result = await middleware(NS(method="GET", path=path), next_handler)
            self.assertEqual(result.status, 204)
        for method, path in (("POST", "/readiness"), ("GET", "/activity/messages"),
                             ("POST", "/activity/messages")):
            with self.assertRaises(AssertionError):
                await middleware(NS(method=method, path=path), next_handler)
        ready = await self.app.routes["GET /readiness"](NS())
        self.assertEqual(json.loads(ready.text)["status"], "ready")
        await self.bridge.cleanup()
        closing = await self.app.routes["GET /readiness"](NS())
        self.assertEqual(closing.status, 503)
        self.assertEqual(json.loads(closing.text)["status"], "closing")

    async def test_source_channel_strings_and_base_channel_lifecycle_are_supported(self):
        activity = self.activity()
        activity.channel_id = "msteams"
        await self.dispatch(activity)
        self.assertEqual(self.turns[-1].channel, "teams")
        activity.channel_id = NS(channel="agents", sub_channel=None)
        activity.type = "event"
        activity.text = "Lifecycle information\nNo new authority."
        notification = NS(activity=activity, notification_type="agent_lifecycle", wpx_comment=None)
        self.http.values.append(answer("resp_next"))
        await self.adapter.process_activity(
            self.identity, activity,
            lambda context: self.bridge.notification(context, NS(), notification))
        self.assertEqual(self.turns[-1].notification, "generic")
        self.assertIn("\n", json.loads(self.turns[-1].text)["notification_text"])
        self.assertFalse(self.http.requests[-1][3]["background"])

    def test_scope_overrides_and_blueprint_substitution_fail_before_sdk_import(self):
        with patch.object(host, "_load_sdk", side_effect=AssertionError("SDK import")):
            for key in ("CONNECTIONS__SERVICE_CONNECTION__SETTINGS__SCOPES__0",
                        "AGENTAPPLICATION__USERAUTHORIZATION__HANDLERS__AGENTIC__SETTINGS__SCOPES"):
                with self.assertRaisesRegex(AgentError, "activity_host_auth_scope_invalid"):
                    host.create_application(self.settings, self.host_settings,
                                            {**self.environ, key: "https://graph.microsoft.com/.default"})
            with self.assertRaisesRegex(AgentError, "activity_blueprint_binding_invalid"):
                host.create_application(self.settings, self.host_settings,
                                        {**self.environ, "FOUNDRY_AGENT_BLUEPRINT_CLIENT_ID": "different"})

    def test_bulk_vault_bootstrap_is_disabled_before_sdk_import(self):
        with patch.object(host, "_load_sdk", side_effect=AssertionError("SDK import")):
            with self.assertRaisesRegex(AgentError, "key_vault_bulk_loading_disabled"):
                host.create_application(self.settings, self.host_settings,
                                        {**self.environ, "KEY_VAULT_NAME": "fixture-vault"})

    def test_citations_use_source_sdk_ai_metadata_interface_and_safe_url_validation(self):
        activity = NS(add_ai_metadata=Mock())
        self.sdk.Activity = Mock(return_value=activity)
        result = host.message_activity(self.sdk,
                                       'Confirmed [1].\n\n[1]: https://example.com/source "Evidence"')
        self.assertIs(result, activity)
        self.sdk.Activity.assert_called_once_with(
            type="message", text='Confirmed [1].\n\n[1]: https://example.com/source "Evidence"',
            text_format="markdown")
        citation = activity.add_ai_metadata.call_args.kwargs["citations"][0]
        self.assertEqual((citation.position, citation.appearance.url), (1, "https://example.com/source"))


if __name__ == "__main__":
    unittest.main()
