"""Run from backend with python -m unittest discover -s tests -v."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from db import connect
from main import app


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        url = os.getenv("PB_TEST_DATABASE_URL") or "sqlite:///" + str(
            Path(cls.tmp.name) / "test.sqlite3"
        )
        cls.env = patch.dict(os.environ, {"DATABASE_URL": url, "GEMINI_API_KEY": ""})
        cls.env.start()
        cls.client = TestClient(app).__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.env.stop()
        cls.tmp.cleanup()

    def setUp(self):
        self.email = uuid4().hex + "@example.org"
        self.password = "productivity-test-123"
        r = self.client.post(
            "/api/register",
            json={
                "email": self.email,
                "password": self.password,
                "name": "Sam",
                "timezone": "Asia/Kolkata",
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        self.headers = {"Authorization": "Bearer " + r.json()["token"]}

    def call(self, method, path, data=None, expected=200):
        r = self.client.request(method, "/api/" + path, headers=self.headers, json=data)
        self.assertEqual(r.status_code, expected, r.text)
        return r.json()

    def test_authentication(self):
        self.assertEqual(self.client.get("/api/workspace").status_code, 401)
        self.call("POST", "logout")
        self.call("GET", "workspace", expected=401)
        self.assertEqual(
            self.client.post(
                "/api/login", json={"email": self.email, "password": "wrong"}
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/login", json={"email": self.email, "password": self.password}
            ).status_code,
            200,
        )

    def test_tasks_stats_and_ownership(self):
        tid = self.call("POST", "tasks", {"title": "Study networks"}, 201)["id"]
        url = "tasks/" + str(tid)
        self.call(
            "PUT",
            url,
            {"title": "Revise CSMA/CA", "deadline": "2027-01-20", "priority": "High"},
        )
        self.call("PUT", "goal", {"tasks": 1, "minutes": 25})
        for _ in range(2):
            self.call("PUT", url + "/status", {"done": True})
        stats = self.call("GET", "workspace")["stats"]
        self.assertEqual(
            (stats["completed"], stats["score"], stats["streak"]), (1, 50, 1)
        )
        self.call("PUT", url + "/status", {"done": False})
        self.assertEqual(self.call("GET", "workspace")["stats"]["score"], 0)
        # A second account cannot edit the first account's task.
        old = self.headers.copy()
        self.setUp()
        self.call("DELETE", url, expected=404)
        self.assertEqual(self.call("GET", "workspace")["tasks"], [])
        self.headers = old
        self.call("DELETE", url)
        self.assertEqual(self.call("GET", "workspace")["stats"]["total"], 0)

    def test_timer_lifecycle(self):
        self.call("POST", "timer/start", {"kind": "focus", "minutes": 1})
        t = self.call("GET", "workspace")["timer"]
        self.call("POST", "timer/pause", {"id": t["id"]})
        self.assertIsNone(self.call("GET", "workspace")["timer"]["ends"])
        self.call("POST", "timer/resume", {"id": t["id"]})
        with connect() as db:
            db.run("UPDATE timers SET ends=ends-61 WHERE id=?", (t["id"],))
        for _ in range(2):
            state = self.call("GET", "workspace")
            self.assertIsNone(state["timer"])
            self.assertEqual(state["stats"]["week"][-1]["sessions"], 1)
        self.call("POST", "timer/start", {"kind": "break", "minutes": 5})
        b = self.call("GET", "workspace")["timer"]
        self.call("POST", "timer/reset", {"id": b["id"]})
        self.assertIsNone(self.call("GET", "workspace")["timer"])

    def test_settings_and_validation(self):
        self.call(
            "PUT",
            "profile",
            {"name": "Alex", "timezone": "Europe/Paris", "theme": "dark"},
        )
        self.assertEqual(self.call("GET", "workspace")["user"]["theme"], "dark")
        self.call("PUT", "profile", {"name": "Alex", "timezone": "Bad/Zone"}, 422)
        self.call("POST", "tasks", {"title": "   "}, 422)
        self.call("POST", "timer/start", {"kind": "focus", "minutes": 0}, 422)

    def test_ai_key_and_quota_errors(self):
        self.call("POST", "chat", {"message": "Plan my day"}, 503)
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}),
            patch("coach.httpx.post", return_value=httpx.Response(429)),
        ):
            self.call("POST", "chat", {"message": "Plan my day"}, 429)
        self.assertEqual(self.call("GET", "workspace")["chat"], [])

    def test_chat_and_breakdown_contract(self):
        def result(content):
            return httpx.Response(
                200,
                request=httpx.Request("POST", "https://example.org"),
                json={"candidates": [{"content": {"parts": [{"text": content}]}}]},
            )

        step = {
            "title": "Outline the report",
            "minutes": 10,
            "priority": "High",
            "schedule": "Today at 16:00",
        }
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}),
            patch(
                "coach.httpx.post",
                side_effect=[
                    result("Write the title first."),
                    result(json.dumps({"steps": [step]})),
                ],
            ) as provider,
        ):
            self.call("POST", "chat", {"message": "Help me start"})
            self.assertIn("systemInstruction", provider.call_args.kwargs["json"])
            plan = self.call("POST", "breakdown", {"message": "Prepare a report"})
            self.call("POST", "tasks/import", plan, 201)
        state = self.call("GET", "workspace")
        self.assertEqual(len(state["chat"]), 2)
        self.assertEqual(state["tasks"][0]["schedule"], step["schedule"])
