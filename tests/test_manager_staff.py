"""manager_staff (/manager/staff) 담당자 관리 테스트.

완전삭제(action=delete)가 staff_members 행을 실제로 지우면서도, 이미 배정된
접수 건의 checked_by(텍스트 스냅샷)는 건드리지 않아야 한다. 또한 헤드관리자가
아니면 접근 자체가 막혀야 한다(회귀 방지).

실행:  python3 -m unittest tests/test_manager_staff.py
"""
import os
import tempfile
import unittest

os.environ.setdefault("MANAGER_PASSCODE", "test-manager-code-abc123")
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789abcdef")
os.environ.setdefault("SESSION_COOKIE_SECURE", "false")
os.environ.pop("TURSO_DATABASE_URL", None)
os.environ.pop("TURSO_AUTH_TOKEN", None)

import app  # noqa: E402

CSRF = "test-csrf-token"


class StaffManagementTest(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        app.DB_PATH = self.db_path
        app.init_db()
        self.client = app.app.test_client()

    def tearDown(self):
        os.unlink(self.db_path)

    def _login_head_manager(self):
        with self.client.session_transaction() as s:
            s["is_manager"] = True
            s["is_head_manager"] = True
            s["_csrf_token"] = CSRF

    def _login_plain_manager(self):
        with self.client.session_transaction() as s:
            s["is_manager"] = True
            s["is_head_manager"] = False
            s["_csrf_token"] = CSRF

    def _add_staff(self, name):
        conn = app.get_db()
        conn.execute(
            "INSERT INTO staff_members (name, active, created_at) VALUES (?, 1, ?)",
            (name, app.now_iso()),
        )
        conn.commit()
        cur = conn.execute("SELECT id FROM staff_members WHERE name = ?", (name,))
        staff_id = cur.fetchone()["id"]
        conn.close()
        return staff_id

    def _make_request_with_assignee(self, checked_by):
        conn = app.get_db()
        rid = 500002
        conn.execute(
            """INSERT INTO requests
               (id, complex_name, dong, ho, customer_name, phone, category,
                description, photos, status, manager_checked, checked_by, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (rid, "테스트단지", "101", "1001", "홍고객", "01012345678",
             '["기타"]', "설명", "[]", "담당자확인", 1, checked_by, app.now_iso()),
        )
        conn.commit()
        conn.close()
        return rid

    def _staff_ids(self):
        conn = app.get_db()
        rows = conn.execute("SELECT id FROM staff_members").fetchall()
        conn.close()
        return {r["id"] for r in rows}

    def _post(self, **form):
        form.setdefault("csrf_token", CSRF)
        return self.client.post("/manager/staff", data=form)

    # --- delete removes the row --------------------------------------------
    def test_delete_removes_staff_row(self):
        self._login_head_manager()
        staff_id = self._add_staff("김담당")
        self._post(action="delete", staff_id=str(staff_id))
        self.assertNotIn(staff_id, self._staff_ids())

    def test_delete_does_not_touch_past_assignment_text(self):
        self._login_head_manager()
        staff_id = self._add_staff("김담당")
        rid = self._make_request_with_assignee("김담당")
        self._post(action="delete", staff_id=str(staff_id))
        conn = app.get_db()
        row = dict(conn.execute("SELECT * FROM requests WHERE id = ?", (rid,)).fetchone())
        conn.close()
        self.assertEqual(row["checked_by"], "김담당")  # 텍스트 스냅샷이라 그대로 유지

    def test_delete_is_idempotent_on_unknown_id(self):
        self._login_head_manager()
        resp = self._post(action="delete", staff_id="999999")
        self.assertEqual(resp.status_code, 200)

    # --- gating: plain manager cannot reach this route ----------------------
    def test_plain_manager_forbidden(self):
        self._login_plain_manager()
        staff_id = self._add_staff("김담당")
        resp = self._post(action="delete", staff_id=str(staff_id))
        self.assertEqual(resp.status_code, 403)
        self.assertIn(staff_id, self._staff_ids())  # 지워지지 않았어야 함


if __name__ == "__main__":
    unittest.main()
