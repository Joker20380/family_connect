#!/usr/bin/env python3
"""Private, single-owner Even Custom Agent adapter for Codex app-server."""

import argparse
import asyncio
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import signal
import time


VERSION = "1.0.1"
ACTIVE = {"accepted", "running", "waiting", "stopping"}
LABELS = {"accepted": "принята", "running": "выполняется", "waiting": "ожидает ответа",
          "completed": "завершено", "error": "ошибка", "interrupted": "прервано",
          "unknown": "результат неизвестен", "stopping": "прерывание запрошено"}
HOME = Path.home()
CONFIG = HOME / ".config/even-codex/config.json"
STATE = HOME / ".local/state/even-codex"
INSTRUCTIONS = """Это выделенная личная сессия Even G2 для проекта Family Connect.
Не управляй соседним MicroTrader, другими сессиями Codex или самим мостом Even.
Соблюдай AGENTS.md и действующую политику разрешений; не начинай следующую задачу
из PLAN автоматически. Не выводи секреты, auth.json или токены подключения.
Ответы только по-русски: проект, действие, результат, следующий шаг. Итог до 600
символов, подробности сохраняй в штатной истории Codex. Не обещай уведомлений на очки.
Для вопросов используй штатный request_user_input, когда доступен. Разрешение
пользователя никогда не подразумевается из обычного «продолжай».
"""


def atomic_json(path, value):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        os.chmod(temporary, 0o600)
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
    descriptor = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def short(text, limit=650):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 35] + "… Полный журнал — на ноутбуке."


class Store:
    def __init__(self, directory, project, token):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(directory, 0o700)
        self.lock = (directory / "owner.lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            raise
        self.path = directory / "state.json"
        self.log_path = directory / "events.jsonl"
        self.secrets = [token] if token else []
        auth = HOME / ".codex/auth.json"
        if auth.exists():
            self.collect_secrets(json.loads(auth.read_text()))
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {
            "project": project, "thread_id": None, "jobs": [], "receipts": {}, "request_counter": 0}
        if self.data["project"] != project:
            self.lock.close()
            raise RuntimeError("Stored project mismatch; refusing to rebind an existing thread")
        for job in self.data["jobs"]:
            if job["status"] in ACTIVE:
                job.update(status="unknown", detail="Процесс завершился без подтверждённого итога. Автоповтора нет.")
        self.save()

    def collect_secrets(self, value):
        if isinstance(value, dict):
            for key, child in value.items():
                if isinstance(child, str) and len(child) >= 16 and any(
                        term in key.lower() for term in ("token", "key", "secret")):
                    self.secrets.append(child)
                else:
                    self.collect_secrets(child)

    def clean(self, value):
        if isinstance(value, dict):
            return {key: "[REDACTED]" if any(term in key.lower() for term in
                    ("token", "authorization", "api_key", "password", "secret")) else self.clean(child)
                    for key, child in value.items()}
        if isinstance(value, list):
            return [self.clean(child) for child in value]
        if isinstance(value, str):
            for secret in self.secrets:
                value = value.replace(secret, "[REDACTED]")
            value = re.sub(r"(?i)Bearer\s+\S+", "Bearer [REDACTED]", value)
            value = re.sub(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", "[REDACTED]", value)
        return value

    def save(self):
        atomic_json(self.path, self.clean(self.data))

    def log(self, kind, value):
        with self.log_path.open("a", encoding="utf-8") as handle:
            os.chmod(self.log_path, 0o600)
            handle.write(json.dumps({"time": time.time(), "kind": kind, "data": self.clean(value)},
                                    ensure_ascii=False) + "\n")


class RPC:
    def __init__(self, bridge):
        self.bridge = bridge
        self.pending = {}
        self.sequence = 0
        self.proc = None
        self.closed = False

    async def start(self):
        config = self.bridge.config
        environment = {key: value for key, value in os.environ.items()
                       if not key.startswith("CODEX_")}
        overrides = []
        if config.get("model_catalog_json"):
            overrides = ["-c", "model_catalog_json=" + json.dumps(config["model_catalog_json"])]
        self.proc = await asyncio.create_subprocess_exec(
            config["codex"], "-c", 'model="' + config["model"] + '"',
            "-c", 'approval_policy="on-request"', "-c", 'sandbox_mode="workspace-write"',
            *overrides, "app-server", "--listen", "stdio://", cwd=config["project"], env=environment,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, limit=16 * 1024 * 1024)
        self.reader = asyncio.create_task(self.read())
        self.stderr_reader = asyncio.create_task(self.read_stderr())
        await self.call("initialize", {"clientInfo": {"name": "even_codex_bridge", "version": VERSION},
                                      "capabilities": {"experimentalApi": True}})
        self.send({"method": "initialized"})

    def send(self, message):
        if self.closed or not self.proc or self.proc.returncode is not None:
            raise RuntimeError("Codex process unavailable")
        self.proc.stdin.write((json.dumps(message) + "\n").encode())

    async def call(self, method, params, timeout=60):
        self.sequence += 1
        identity = self.sequence
        future = asyncio.get_running_loop().create_future()
        self.pending[identity] = future
        try:
            self.send({"id": identity, "method": method, "params": params})
            await self.proc.stdin.drain()
            return await asyncio.wait_for(future, timeout)
        finally:
            self.pending.pop(identity, None)

    async def read(self):
        try:
            while line := await self.proc.stdout.readline():
                message = json.loads(line)
                self.bridge.store.log("rpc", message)
                if "method" in message:
                    self.bridge.event(message)
                elif message.get("id") in self.pending:
                    future = self.pending[message["id"]]
                    if not future.done():
                        if "error" in message:
                            future.set_exception(RuntimeError(short(message["error"])))
                        else:
                            future.set_result(message.get("result", {}))
        except Exception as error:
            self.bridge.store.log("reader_error", str(error))
        finally:
            self.closed = True
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(RuntimeError("Codex connection lost; outcome may be unknown"))
            self.bridge.lost()

    async def read_stderr(self):
        while line := await self.proc.stderr.readline():
            self.bridge.store.log("codex_stderr", line.decode(errors="replace"))

    async def close(self):
        if self.proc and self.proc.returncode is None:
            self.proc.stdin.close()
            try:
                await asyncio.wait_for(self.proc.wait(), 10)
            except asyncio.TimeoutError:
                self.proc.terminate()
                try:
                    await asyncio.wait_for(self.proc.wait(), 5)
                except asyncio.TimeoutError:
                    self.proc.kill()
                    await self.proc.wait()
        if self.proc:
            await asyncio.gather(self.reader, self.stderr_reader)


class Bridge:
    def __init__(self, config, store):
        self.config, self.store = config, store
        self.rpc = RPC(self)
        self.requests = {}
        self.items = {}
        self.ready = False
        self.problem = "Запуск Codex"
        self.workers = set()
        self.finished = asyncio.Event()

    @property
    def job(self):
        return self.store.data["jobs"][-1] if self.store.data["jobs"] else None

    def spawn(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.workers.add(task)
        task.add_done_callback(self.workers.discard)

    async def start(self):
        await self.rpc.start()
        identity = self.store.data["thread_id"]
        if identity:
            readback = await self.rpc.call("thread/read", {"threadId": identity, "includeTurns": False})
            thread = readback["thread"]
            if Path(thread["cwd"]).resolve() != Path(self.config["project"]).resolve():
                raise RuntimeError("Codex thread project mismatch")
            if thread.get("status", {}).get("type") == "active":
                raise RuntimeError("Dedicated thread already active; refusing ownership takeover")
            response = await self.rpc.call("thread/resume", {"threadId": identity})
        else:
            response = await self.rpc.call("thread/start", {
                "cwd": self.config["project"], "model": self.config["model"],
                "approvalPolicy": "on-request", "sandbox": "workspace-write",
                "developerInstructions": INSTRUCTIONS, "ephemeral": False})
            self.store.data["thread_id"] = response["thread"]["id"]
        self.store.data["runtime"] = {key: response.get(key) for key in
                                      ("model", "modelProvider", "approvalPolicy", "sandbox", "cwd")}
        self.store.save()
        self.ready = True
        self.problem = ""

    def lost(self):
        self.ready = False
        self.problem = "Связь с Codex потеряна. Нужна проверка на ноутбуке; автоповтора нет."
        self.requests.clear()
        if self.job and self.job["status"] in ACTIVE:
            self.job.update(status="unknown", detail=self.problem)
            self.store.save()
        self.finished.set()

    def event(self, message):
        method, params = message["method"], message.get("params", {})
        if "id" in message:
            if params.get("threadId") not in (None, self.store.data["thread_id"]):
                self.rpc.send({"id": message["id"], "error": {"code": -32600, "message": "Foreign thread"}})
                return
            if params.get("turnId") and (not self.job or self.job.get("turn_id") not in (None, params["turnId"])):
                self.rpc.send({"id": message["id"], "error": {"code": -32600, "message": "Stale turn"}})
                return
            self.store.data["request_counter"] += 1
            identity = str(self.store.data["request_counter"])
            self.requests[identity] = message
            if self.job and self.job["status"] in ACTIVE:
                self.job.update(status="waiting", detail=f"Запрос {identity}: {method}")
            self.store.save()
            return
        if params.get("threadId") != self.store.data["thread_id"]:
            return
        if params.get("turnId") and self.job and self.job.get("turn_id") not in (None, params["turnId"]):
            return
        if method == "serverRequest/resolved":
            self.requests = {key: value for key, value in self.requests.items()
                             if value["id"] != params["requestId"]}
            if self.job and self.job["status"] == "waiting" and not self.requests:
                self.job.update(status="running", detail="Ответ обработан Codex")
        elif method == "turn/started" and self.job and self.job["status"] in ACTIVE:
            self.items.clear()
            self.job["turn_id"] = params["turn"]["id"]
            if self.job["status"] != "stopping":
                self.job["status"] = "running"
        elif method == "item/started":
            item = params["item"]
            self.items[item["id"]] = item
        elif method == "item/completed" and self.job:
            item = params["item"]
            if item.get("type") == "agentMessage":
                self.job["result"] = self.store.clean(item.get("text", ""))
        elif method == "turn/completed" and self.job:
            turn = params["turn"]
            if self.job.get("turn_id") not in (None, turn["id"]):
                return
            status = {"completed": "completed", "interrupted": "interrupted", "failed": "error"}.get(
                turn["status"], "unknown")
            self.job.update(status=status, turn_id=turn["id"], ended=time.time(),
                            detail=short(turn.get("error") or ""))
            self.requests.clear()
            self.finished.set()
        elif method == "thread/status/changed" and self.job and self.job["status"] in ACTIVE:
            flags = params.get("status", {}).get("activeFlags", [])
            if any(flag in flags for flag in ("waitingOnApproval", "waitingOnUserInput")):
                self.job.update(status="waiting", detail="Codex ожидает ответа: " + ", ".join(flags))
        self.store.save()

    def request_summary(self, identity, request):
        method, params = request["method"], request.get("params", {})
        if method == "item/tool/requestUserInput":
            text = "; ".join(question["id"] + ": " + question["question"] + " " +
                             ", ".join(option["label"] for option in question.get("options") or [])
                             for question in params["questions"])
            hint = f"Ответьте: ответ {identity}: текст. Для нескольких вопросов: id=текст; id=текст."
        elif method.endswith("requestApproval") or method in ("execCommandApproval", "applyPatchApproval"):
            item = self.items.get(params.get("itemId"), {})
            text = str(params.get("command") or params.get("reason") or item.get("command") or method)
            if params.get("grantRoot"):
                text += " Каталог: " + params["grantRoot"]
            paths = [change["path"] for change in item.get("changes", []) if "path" in change]
            if paths:
                text += " Файлы: " + ", ".join(paths)
            if params.get("networkApprovalContext"):
                text += " Сеть: " + json.dumps(params["networkApprovalContext"], ensure_ascii=False)
            if "permissions" in params:
                text += " " + json.dumps(params["permissions"], ensure_ascii=False)
            hint = f"Разрешаю {identity} / отклоняю {identity}. Только текущий запрос, без постоянного разрешения."
        elif method == "mcpServer/elicitation/request":
            text = str(params.get("message", method))
            hint = f"Ответ {identity}: JSON / отклоняю {identity}. URL-подтверждение — локально."
        else:
            text = method
            hint = "Этот тип требует действий на ноутбуке; можно остановить задачу."
        return f"Запрос {identity}: {short(self.store.clean(text), 400)}. {hint}"

    def status(self, result=False):
        if not self.job:
            if self.requests:
                identity = next(iter(self.requests))
                return "Family Connect. Ожидает ответа. " + self.request_summary(identity, self.requests[identity])
            return "Family Connect. " + ("Готов к задаче." if self.ready else self.problem)
        job = self.job
        text = f"Family Connect. Задача {job['id']}: {LABELS[job['status']]}."
        if self.requests:
            identity = next(iter(self.requests))
            text += " " + self.request_summary(identity, self.requests[identity])
            if len(self.requests) > 1:
                text += f" Всего запросов: {len(self.requests)}."
        elif result or job["status"] not in ACTIVE:
            if job["status"] in ("unknown", "error", "interrupted"):
                text += " " + short(job.get("detail") or "Подтверждённого успешного итога нет.")
            else:
                text += " " + short(job.get("result") or job.get("detail") or "Итогового текста пока нет.")
        elif job["status"] == "running":
            elapsed = max(0, int(time.time() - job["created"]))
            text += f" Прошло {elapsed} с. Итогового ответа пока нет."
            if job.get("detail"):
                text += " " + short(job["detail"])
            if elapsed >= 60:
                text += " Для остановки скажите «останови текущую задачу»."
        elif job.get("detail"):
            text += " " + short(job["detail"])
        if not self.ready:
            text += " " + self.problem
        return text

    def answer(self, text):
        match = re.fullmatch(r"(разрешаю|отклоняю|ответ)\s+(\d+)\s*[:—-]?\s*(.*)", text, re.I | re.S)
        if not match:
            return "Укажите актуальный номер: разрешаю 1, отклоняю 1 или ответ 1: текст."
        action, identity, answer = match.groups()
        action = action.lower()
        request = self.requests.get(identity)
        if request is None:
            return f"Family Connect. Запрос {identity} неактуален. Скажите «статус»."
        if request.get("answer_sent"):
            return f"Ответ на запрос {identity} уже отправлен; ожидаю подтверждение Codex."
        method, params = request["method"], request["params"]
        if method == "item/tool/requestUserInput" and action == "ответ" and answer.strip():
            questions = params["questions"]
            if len(questions) == 1:
                values = {questions[0]["id"]: answer}
            else:
                try:
                    values = dict(part.strip().split("=", 1) for part in answer.split(";"))
                except ValueError:
                    return "Нужны ответы id=текст; id=текст на все вопросы этого запроса."
                if set(values) != {question["id"] for question in questions} or not all(values.values()):
                    return "Нужны ответы на все идентификаторы вопросов. Скажите «статус»."
            response = {"answers": {key: {"answers": [value]} for key, value in values.items()}}
        elif method in ("item/commandExecution/requestApproval", "item/fileChange/requestApproval") and action != "ответ":
            decision = "accept" if action == "разрешаю" else "decline"
            if params.get("availableDecisions") and decision not in params["availableDecisions"]:
                return "Это решение недоступно для запроса; требуется локальное подтверждение или остановка."
            response = {"decision": decision}
        elif method in ("execCommandApproval", "applyPatchApproval") and action != "ответ":
            response = {"decision": "approved" if action == "разрешаю" else "denied"}
        elif method == "item/permissions/requestApproval" and action != "ответ":
            response = {"permissions": params["permissions"] if action == "разрешаю" else {}, "scope": "turn"}
        elif method == "mcpServer/elicitation/request":
            if action == "отклоняю":
                response = {"action": "decline"}
            elif action == "ответ" and params.get("mode") in ("form", "openai/form", "openaiForm"):
                try:
                    content = json.loads(answer)
                except ValueError:
                    return "Для этого запроса нужен JSON-объект."
                if not isinstance(content, dict):
                    return "Для этого запроса нужен JSON-объект."
                response = {"action": "accept", "content": content}
            else:
                return "Подтвердите MCP-запрос локально либо отклоните его по номеру."
        else:
            return f"Запрос {identity} ({method}) требует другого ответа или действий на ноутбуке."
        self.store.log("user_answer", {"request": identity, "method": method, "response": response})
        self.rpc.send({"id": request["id"], "result": response})
        request["answer_sent"] = True
        return f"Family Connect. Ответ на запрос {identity} отправлен Codex. Скажите «статус»."

    async def command(self, text, request_key=None):
        normalized = " ".join(text.lower().split()).rstrip(".!?…").strip()
        if normalized in ("статус", "покажи статус", "покажи мне статус", "статус задачи", "что с задачей"):
            return self.status()
        if normalized in ("покажи результат", "результат", "покажи мне результат", "результат задачи"):
            return self.status(result=True)
        if normalized in ("кто ты", "какой агент", "какая модель", "на каком агенте ты сейчас работаешь"):
            runtime = self.store.data.get("runtime", {})
            model = runtime.get("model") or self.config.get("model", "не определена")
            return f"Family Connect. Исполнитель — Codex, модель {model}. " + (
                "Выделенная постоянная сессия очков. " + self.status()
                if self.ready else self.problem)
        if normalized in ("останови текущую задачу", "останови", "стоп"):
            return await self.stop()
        if re.match(r"^(разрешаю|отклоняю|ответ)\b", normalized):
            return self.answer(text)
        if self.requests:
            return self.status()
        if self.job and self.job["status"] in ACTIVE:
            return self.status() + " Новое выполнение не запущено и в очередь не добавлено. Повторите поручение после завершения или остановки."
        if not self.ready:
            return "Family Connect. " + self.problem
        if self.job and self.job["status"] == "unknown":
            return self.status() + " Продолжение заблокировано до локальной сверки неизвестного результата."
        fingerprint = hashlib.sha256(text.strip().encode()).hexdigest()
        key = ("id:" + hashlib.sha256(request_key.encode()).hexdigest()) if request_key else "text:" + fingerprint
        receipt = self.store.data["receipts"].get(key)
        if receipt and (request_key or time.time() - receipt["time"] < 180):
            if receipt["fingerprint"] != fingerprint:
                return "Этот идентификатор уже использован для другого текста. Новая задача не запущена."
            return f"Family Connect. Задача {receipt['job_id']} уже принята; повтор не запущен. Скажите «статус»."
        if normalized == "продолжай":
            if not self.job:
                return "Family Connect. Пока нет задачи для продолжения. Дайте поручение."
            text = "Продолжи предыдущую задачу с учётом уже выполненного. Не повторяй операции с неизвестным результатом."
        identity = len(self.store.data["jobs"]) + 1
        self.store.data["jobs"].append({"id": identity, "status": "accepted", "prompt": text,
                                        "created": time.time(), "turn_id": None, "result": ""})
        self.store.data["receipts"][key] = {"job_id": identity, "time": time.time(), "fingerprint": fingerprint}
        self.store.save()
        self.finished.clear()
        self.spawn(self.run_job())
        return f"Family Connect. Задача {identity} принята. Выполняю… Результат: «статус» или «покажи результат»."

    async def run_job(self):
        job = self.job
        if job["status"] != "accepted":
            return
        job["status"] = "running"
        self.store.save()
        try:
            response = await self.rpc.call("turn/start", {"threadId": self.store.data["thread_id"],
                "input": [{"type": "text", "text": job["prompt"], "text_elements": []}]})
            job["turn_id"] = response["turn"]["id"]
            self.store.save()
            if job["status"] == "stopping":
                await self.rpc.call("turn/interrupt", {"threadId": self.store.data["thread_id"],
                                                       "turnId": job["turn_id"]})
        except Exception as error:
            if job["status"] in ACTIVE:
                job.update(status="unknown", detail=self.store.clean(short(str(error))))
                self.store.save()
                self.finished.set()

    async def stop(self):
        if not self.job or self.job["status"] not in ACTIVE:
            return self.status()
        job = self.job
        if job["status"] == "accepted":
            job.update(status="interrupted", detail="Остановлено до отправки Codex")
            self.store.save()
            return self.status()
        job["status"] = "stopping"
        self.store.save()
        if job.get("turn_id"):
            try:
                await self.rpc.call("turn/interrupt", {"threadId": self.store.data["thread_id"],
                                                       "turnId": job["turn_id"]}, timeout=3)
            except Exception as error:
                job["detail"] = "Прерывание не подтверждено: " + self.store.clean(short(str(error)))
                self.store.save()
        try:
            await asyncio.wait_for(self.finished.wait(), 2)
        except asyncio.TimeoutError:
            pass
        return self.status()


class HTTP:
    def __init__(self, bridge, token):
        self.bridge, self.token = bridge, token
        self.connections = 0

    async def handle(self, reader, writer):
        self.connections += 1
        try:
            if self.connections > 32:
                await self.reply(writer, 503, {"error": "busy"})
                return
            async with asyncio.timeout(12):
                await self.request(reader, writer)
        except (ValueError, KeyError, TypeError, UnicodeError, asyncio.IncompleteReadError,
                asyncio.LimitOverrunError, TimeoutError):
            await self.reply(writer, 400, {"error": "invalid request"})
        except (ConnectionError, BrokenPipeError):
            pass
        except Exception as error:
            self.bridge.store.log("http_error", str(error))
            await self.reply(writer, 500, {"error": "local bridge error"})
        finally:
            self.connections -= 1
            writer.close()
            try:
                await writer.wait_closed()
            except ConnectionError:
                pass

    async def request(self, reader, writer):
        head = (await reader.readuntil(b"\r\n\r\n")).decode("ascii")
        lines = head.split("\r\n")
        method, path, protocol = lines[0].split()
        headers = {}
        for line in lines[1:]:
            if not line:
                continue
            key, value = line.split(":", 1)
            key = key.strip().lower()
            if key in headers:
                raise ValueError("duplicate header")
            headers[key] = value.strip()
        authorized = hmac.compare_digest(headers.get("authorization", "").encode(),
                                         ("Bearer " + self.token).encode())
        self.bridge.store.log("http_request", {
            "route": path if path in ("/v1/models", "/v1/chat/completions") else "other",
            "authorized": authorized, "method": method if method in ("GET", "POST") else "other"})
        if not authorized:
            await self.reply(writer, 401, {"error": "unauthorized"})
            return
        if protocol not in ("HTTP/1.1", "HTTP/1.0") or "transfer-encoding" in headers:
            raise ValueError("unsupported framing")
        if method == "GET" and path == "/v1/models":
            await self.reply(writer, 200, {"object": "list", "data": [{"id": "openclaw", "object": "model",
                                                                      "owned_by": "codex"}]})
            return
        if method != "POST" or path != "/v1/chat/completions":
            await self.reply(writer, 404, {"error": "not found"})
            return
        size = int(headers.get("content-length", "0"))
        if size < 1 or size > 65536:
            raise ValueError("body size")
        if headers.get("content-type", "").split(";")[0] != "application/json":
            raise ValueError("content type")
        body = json.loads(await reader.readexactly(size))
        messages = body.get("messages")
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages")
        message = messages[-1]
        text = message.get("content")
        if message.get("role") != "user" or not isinstance(text, str) or not text.strip() or len(text) > 16000:
            raise ValueError("user content")
        identity = headers.get("idempotency-key") or headers.get("x-request-id") or body.get("request_id")
        if identity is not None and (not isinstance(identity, str) or not 1 <= len(identity) <= 200):
            raise ValueError("request id")
        self.bridge.store.log("voice_command", text.strip())
        answer = await self.bridge.command(text.strip(), identity)
        self.bridge.store.log("voice_reply", answer)
        await self.reply(writer, 200, {"id": "chatcmpl-" + secrets.token_hex(8), "object": "chat.completion",
            "created": int(time.time()), "model": "openclaw", "choices": [
                {"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}]})

    async def reply(self, writer, status, body):
        payload = json.dumps(body, ensure_ascii=False).encode()
        writer.write((f"HTTP/1.1 {status} Response\r\nContent-Type: application/json\r\n"
                      f"Content-Length: {len(payload)}\r\nCache-Control: no-store\r\n"
                      "Connection: close\r\n\r\n").encode() + payload)
        await writer.drain()


async def serve(config):
    directory = Path(config["state_dir"])
    token = (directory / "connection-token").read_text().strip()
    store = Store(directory, config["project"], token)
    bridge = Bridge(config, store)
    http = HTTP(bridge, token)
    stop = asyncio.Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(signum, stop.set)
    servers = []
    try:
        for address in config["listen"]:
            try:
                servers.append(await asyncio.start_server(http.handle, address, config["port"], limit=16384))
            except OSError as error:
                store.log("listen_error", {"address": address, "error": str(error)})
                if address == "127.0.0.1":
                    raise
        try:
            await bridge.start()
        except Exception as error:
            bridge.problem = "Запуск Codex не завершён: " + store.clean(short(str(error)))
            store.log("startup_error", str(error))
        await stop.wait()
    finally:
        for server in servers:
            server.close()
            await server.wait_closed()
        if bridge.job and bridge.job["status"] in ACTIVE:
            await bridge.stop()
        await bridge.rpc.close()
        if bridge.workers:
            await asyncio.gather(*bridge.workers, return_exceptions=True)
        store.lock.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("serve", "status", "token", "resolve-unknown"))
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--resolution")
    args = parser.parse_args()
    os.umask(0o077)
    config = json.loads(args.config.read_text())
    directory = Path(config["state_dir"])
    if args.action == "serve":
        asyncio.run(serve(config))
    elif args.action == "token":
        if not os.isatty(1):
            raise SystemExit("Token is displayed only in a local terminal, never piped to logs")
        print((directory / "connection-token").read_text().strip())
    elif args.action == "resolve-unknown":
        if not args.resolution:
            raise SystemExit("Stop the service, inspect local history, then supply --resolution with the finding")
        store = Store(directory, config["project"], "")
        if not store.data["jobs"] or store.data["jobs"][-1]["status"] != "unknown":
            raise SystemExit("No unknown task")
        store.data["jobs"][-1].update(status="error", detail="Результат сверён локально: " + args.resolution)
        store.log("manual_reconciliation", args.resolution)
        store.save()
    else:
        data = json.loads((directory / "state.json").read_text())
        print(json.dumps({"project": data["project"], "thread_id": data["thread_id"],
                          "runtime": data.get("runtime"), "last_job": data["jobs"][-1] if data["jobs"] else None},
                         ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
