import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from integrations.even_codex.bridge import Bridge, HTTP, RPC, Store


class FakeRPC:
    def __init__(self):
        self.sent = []
        self.calls = []

    def send(self, message):
        self.sent.append(message)

    async def call(self, method, params, timeout=60):
        self.calls.append((method, params))
        if method == "turn/start":
            return {"turn": {"id": "turn-test"}}
        return {}


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.project = str(Path(self.directory.name).resolve())
        self.store = Store(Path(self.directory.name), self.project, "private-connection-test-token")
        self.bridge = Bridge({"project": self.project}, self.store)
        self.bridge.rpc = FakeRPC()
        self.bridge.ready = True
        self.bridge.problem = ""
        self.store.data["thread_id"] = "dedicated-thread"

    async def asyncTearDown(self):
        if self.bridge.workers:
            await asyncio.gather(*self.bridge.workers)
        self.store.lock.close()
        self.directory.cleanup()

    async def accept(self, text="Безопасная задача", key=None):
        answer = await self.bridge.command(text, key)
        await asyncio.sleep(0)
        return answer

    def complete(self, status="completed"):
        self.bridge.event({"method": "turn/completed", "params": {
            "threadId": "dedicated-thread", "turn": {"id": "turn-test", "status": status}}})

    def question(self, method="item/tool/requestUserInput", **params):
        self.bridge.event({"id": 71, "method": method, "params": {
            "threadId": "dedicated-thread", "turnId": "turn-test", **params}})

    async def test_accept_and_background_execution(self):
        answer = await self.accept()
        self.assertIn("Задача 1 принята", answer)
        self.assertEqual(self.bridge.job["status"], "running")
        self.assertEqual(self.bridge.rpc.calls[0][1]["threadId"], "dedicated-thread")

    async def test_parallel_tasks_do_not_create_two_executors(self):
        await asyncio.gather(self.bridge.command("first"), self.bridge.command("second"))
        await asyncio.sleep(0)
        self.assertEqual(len(self.store.data["jobs"]), 1)
        self.assertEqual(len(self.bridge.rpc.calls), 1)

    async def test_status_while_busy(self):
        await self.accept()
        self.assertIn("выполняется", await self.bridge.command("статус"))
        self.assertEqual(len(self.bridge.rpc.calls), 1)

    async def test_slow_status_and_busy_admission_are_explicit(self):
        await self.accept()
        self.bridge.job["created"] -= 120
        answer = await self.bridge.command("Новая задача")
        self.assertIn("Прошло 120 с", answer)
        self.assertIn("останови текущую задачу", answer)
        self.assertIn("в очередь не добавлено", answer)
        self.assertEqual(len(self.store.data["jobs"]), 1)

    async def test_natural_control_aliases_bypass_active_job(self):
        await self.accept()
        for phrase in ("Покажи мне статус.", "Статус задачи?", "Что с задачей?", "  Покажи   мне результат… "):
            answer = await self.bridge.command(phrase)
            self.assertIn("Задача 1", answer)
            self.assertNotIn("Новое выполнение", answer)
        self.assertEqual(len(self.bridge.rpc.calls), 1)

    async def test_agent_identity_does_not_start_or_repeat_work(self):
        self.store.data["runtime"] = {"model": "actual-model"}
        answer = await self.bridge.command("На каком агенте ты сейчас работаешь?")
        self.assertIn("actual-model", answer)
        self.assertEqual(self.bridge.rpc.calls, [])
        await self.accept()
        self.question(command="printf SAFE", method="item/commandExecution/requestApproval")
        answer = await self.bridge.command("Кто ты?")
        self.assertIn("Запрос 1", answer)
        self.assertEqual(len(self.bridge.rpc.calls), 1)
        self.assertEqual(self.bridge.rpc.sent, [])

    async def test_scoped_model_catalog_keeps_policy_and_transport(self):
        self.bridge.config.update(codex="codex", model="test-model", model_catalog_json="/private/catalog.json")
        rpc = RPC(self.bridge)
        process = unittest.mock.Mock()
        process.stdout.readline = AsyncMock(return_value=b"")
        process.stderr.readline = AsyncMock(return_value=b"")
        with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock, return_value=process) as launch:
            with patch.object(rpc, "call", new_callable=AsyncMock), patch.object(rpc, "send"):
                await rpc.start()
            await asyncio.gather(rpc.reader, rpc.stderr_reader)
        arguments = launch.call_args.args
        self.assertIn('model_catalog_json="/private/catalog.json"', arguments)
        self.assertIn('approval_policy="on-request"', arguments)
        self.assertIn('sandbox_mode="workspace-write"', arguments)
        self.assertEqual(arguments[-3:], ("app-server", "--listen", "stdio://"))

    async def test_idempotency_survives_restart(self):
        await self.accept(key="delivery-1")
        self.complete()
        self.store.lock.close()
        self.store = Store(Path(self.directory.name), self.project, "test-token")
        self.bridge.store = self.store
        answer = await self.bridge.command("Безопасная задача", "delivery-1")
        self.assertIn("повтор не запущен", answer)
        self.assertEqual(len(self.store.data["jobs"]), 1)

    async def test_request_id_collision_refused(self):
        await self.accept(key="delivery-1")
        self.complete()
        self.assertIn("другого текста", await self.bridge.command("different", "delivery-1"))

    async def test_text_fallback_window(self):
        await self.accept()
        self.complete()
        self.assertIn("повтор не запущен", await self.bridge.command("Безопасная задача"))
        for receipt in self.store.data["receipts"].values():
            receipt["time"] -= 181
        self.assertIn("Задача 2 принята", await self.bridge.command("Безопасная задача"))

    async def test_unknown_after_loss_not_replayed(self):
        await self.accept()
        self.bridge.lost()
        self.bridge.ready = True
        self.assertEqual(self.bridge.job["status"], "unknown")
        self.assertIn("заблокировано", await self.bridge.command("продолжай"))
        self.assertEqual(len(self.bridge.rpc.calls), 1)

    async def test_active_on_disk_becomes_unknown(self):
        await self.accept()
        self.store.lock.close()
        self.store = Store(Path(self.directory.name), self.project, "test-token")
        self.bridge.store = self.store
        self.assertEqual(self.bridge.job["status"], "unknown")

    async def test_unknown_does_not_hide_loss_behind_commentary(self):
        await self.accept()
        self.bridge.job["result"] = "Сейчас выполню команду"
        self.bridge.lost()
        status = self.bridge.status(result=True)
        self.assertIn("Связь с Codex потеряна", status)
        self.assertNotIn("Сейчас выполню", status)

    async def test_single_owner_lock(self):
        with self.assertRaises(BlockingIOError):
            Store(Path(self.directory.name), self.project, "test-token")

    async def test_approval_is_specific_and_not_session_wide(self):
        await self.accept()
        self.question("item/commandExecution/requestApproval", command="printf SAFE")
        self.assertIn("Запрос 1", self.bridge.status())
        self.assertIn("неактуален", await self.bridge.command("разрешаю 99"))
        self.assertEqual(self.bridge.rpc.sent, [])
        self.assertIn("Запрос 1", await self.bridge.command("продолжай"))
        await self.bridge.command("разрешаю 1")
        self.assertEqual(self.bridge.rpc.sent[-1], {"id": 71, "result": {"decision": "accept"}})
        await self.bridge.command("разрешаю 1")
        self.assertEqual(len(self.bridge.rpc.sent), 1)

    async def test_question_bypasses_busy_task(self):
        await self.accept()
        self.question(questions=[{"id": "choice", "question": "Какой цвет?", "options": []}])
        self.assertIn("ожидает ответа", self.bridge.status())
        await self.bridge.command("ответ 1: синий")
        self.assertEqual(self.bridge.rpc.sent[-1]["result"], {"answers": {"choice": {"answers": ["синий"]}}})
        self.bridge.event({"method": "serverRequest/resolved", "params": {
            "threadId": "dedicated-thread", "requestId": 71}})
        self.assertEqual(self.bridge.job["status"], "running")
        self.assertIn("неактуален", await self.bridge.command("ответ 1: красный"))

    async def test_multiple_questions_need_exact_keys(self):
        await self.accept()
        self.question(questions=[{"id": "color", "question": "Цвет?"}, {"id": "size", "question": "Размер?"}])
        await self.bridge.command("ответ 1: blue")
        self.assertEqual(self.bridge.rpc.sent, [])
        await self.bridge.command("ответ 1: color=blue; size=large")
        self.assertEqual(set(self.bridge.rpc.sent[-1]["result"]["answers"]), {"color", "size"})

    async def test_permission_denial_and_turn_scope(self):
        await self.accept()
        self.question("item/permissions/requestApproval", permissions={"network": {"enabled": True}})
        await self.bridge.command("отклоняю 1")
        self.assertEqual(self.bridge.rpc.sent[-1]["result"], {"permissions": {}, "scope": "turn"})

    async def test_file_approval_describes_affected_paths(self):
        await self.accept()
        self.bridge.event({"method": "item/started", "params": {"threadId": "dedicated-thread",
            "turnId": "turn-test", "item": {"id": "patch-test", "type": "fileChange",
                                            "changes": [{"path": "/project/example.py"}]}}})
        self.question("item/fileChange/requestApproval", itemId="patch-test", grantRoot="/project")
        self.assertIn("/project/example.py", self.bridge.status())
        await self.bridge.command("отклоняю 1")
        self.assertEqual(self.bridge.rpc.sent[-1]["result"], {"decision": "decline"})

    async def test_unsupported_request_is_explicit_wait(self):
        await self.accept()
        self.question("future/unsupported")
        self.assertIn("future/unsupported", self.bridge.status())
        self.assertIn("ожидает ответа", self.bridge.status())
        await self.bridge.command("разрешаю 1")
        self.assertEqual(self.bridge.rpc.sent, [])

    async def test_stale_turn_request_rejected(self):
        await self.accept()
        self.question("item/fileChange/requestApproval", turnId="old-turn")
        self.assertEqual(self.bridge.requests, {})
        self.assertIn("error", self.bridge.rpc.sent[-1])

    async def test_stop_confirms_only_terminal_event(self):
        await self.accept()
        task = asyncio.create_task(self.bridge.command("останови текущую задачу"))
        await asyncio.sleep(0)
        self.assertEqual(self.bridge.job["status"], "stopping")
        self.assertNotIn("прервано", self.bridge.status())
        self.complete("interrupted")
        self.assertIn("прервано", await task)
        self.assertEqual(self.bridge.rpc.calls[-1][0], "turn/interrupt")

    async def test_stop_before_dispatch(self):
        await self.bridge.command("first")
        answer = await self.bridge.command("останови")
        await asyncio.sleep(0)
        self.assertIn("прервано", answer)
        self.assertEqual(self.bridge.rpc.calls, [])

    async def test_continue_reuses_thread(self):
        await self.accept()
        self.complete()
        await self.accept("продолжай")
        self.assertEqual(len(self.bridge.rpc.calls), 2)
        self.assertTrue(all(params["threadId"] == "dedicated-thread" for _, params in self.bridge.rpc.calls))

    async def test_results_and_failures(self):
        await self.accept()
        self.bridge.event({"method": "item/completed", "params": {"threadId": "dedicated-thread",
            "turnId": "turn-test", "item": {"type": "agentMessage", "text": "Готово"}}})
        self.complete()
        self.assertIn("Готово", await self.bridge.command("покажи результат"))
        await self.accept("new")
        self.complete("failed")
        self.assertIn("ошибка", self.bridge.status())

    async def test_log_redaction(self):
        self.store.log("test", {"text": "private-connection-test-token", "access_token": "secret"})
        log = self.store.log_path.read_text()
        self.assertNotIn("private-connection-test-token", log)
        self.assertNotIn('"secret"', log)

    async def test_unknown_startup_request_visible_without_job(self):
        self.bridge.event({"id": "auth-1", "method": "account/chatgptAuthTokens/refresh", "params": {}})
        self.assertIn("Ожидает ответа", self.bridge.status())
        self.assertIn("account/chatgptAuthTokens/refresh", self.bridge.status())

    async def test_mcp_form_response(self):
        await self.accept()
        self.question("mcpServer/elicitation/request", mode="form", message="Выберите цвет")
        await self.bridge.command('ответ 1: {"color":"blue"}')
        self.assertEqual(self.bridge.rpc.sent[-1]["result"], {"action": "accept", "content": {"color": "blue"}})

    async def test_resume_uses_only_saved_thread(self):
        class ResumeRPC(FakeRPC):
            async def start(inner):
                pass

            async def call(inner, method, params, timeout=60):
                inner.calls.append((method, params))
                if method == "thread/read":
                    return {"thread": {"cwd": self.project, "status": {"type": "idle"}}}
                return {"thread": {"id": "dedicated-thread"}, "cwd": self.project}

        self.bridge.rpc = ResumeRPC()
        await self.bridge.start()
        self.assertEqual(self.bridge.rpc.calls[-1], ("thread/resume", {"threadId": "dedicated-thread"}))
        self.assertNotIn("thread/start", [method for method, _ in self.bridge.rpc.calls])

    async def test_resume_refuses_active_foreign_owner(self):
        class ActiveRPC(FakeRPC):
            async def start(inner):
                pass

            async def call(inner, method, params, timeout=60):
                inner.calls.append((method, params))
                return {"thread": {"cwd": self.project, "status": {"type": "active"}}}

        self.bridge.rpc = ActiveRPC()
        with self.assertRaisesRegex(RuntimeError, "ownership takeover"):
            await self.bridge.start()
        self.assertEqual(len(self.bridge.rpc.calls), 1)

    async def test_resume_refuses_project_mismatch(self):
        self.store.lock.close()
        with self.assertRaisesRegex(RuntimeError, "project mismatch"):
            Store(Path(self.directory.name), "/another-project", "test-token")

    async def test_http_contract_and_auth(self):
        server = await asyncio.start_server(HTTP(self.bridge, "test-token").handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        async def request(method, route, token="test-token", body=None):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            payload = json.dumps(body).encode() if body is not None else b""
            writer.write((f"{method} {route} HTTP/1.1\r\nAuthorization: Bearer {token}\r\n"
                          f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\n"
                          "x-openclaw-agent-id: main\r\n\r\n").encode() + payload)
            await writer.drain()
            response = await reader.read()
            writer.close()
            await writer.wait_closed()
            head, raw = response.split(b"\r\n\r\n")
            return head.decode(), json.loads(raw)
        try:
            for route, method in (("/v1/models", "GET"), ("/v1/chat/completions", "POST")):
                head, _ = await request(method, route, "wrong")
                self.assertIn("401", head)
            head, body = await request("GET", "/v1/models")
            self.assertIn("200", head)
            self.assertEqual(body["data"][0]["id"], "openclaw")
            head, body = await request("POST", "/v1/chat/completions", body={"model": "openclaw",
                "stream": True, "messages": [{"role": "user", "content": "статус"}]})
            self.assertIn("application/json", head)
            self.assertNotIn("text/event-stream", head)
            self.assertTrue(body["choices"][0]["message"]["content"])
            head, _ = await request("POST", "/v1/chat/completions", body={"messages": []})
            self.assertIn("400", head)
        finally:
            server.close()
            await server.wait_closed()


if __name__ == "__main__":
    unittest.main()
