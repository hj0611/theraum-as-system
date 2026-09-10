"""manager_update 의 담당자 확인/지정 단계 테스트.

담당자 마스터 명단(staff_members)이 비어 있을 때는 이름을 자유입력으로 받아
"담당자 확인" 단계를 진행할 수 있어야 하고, 명단이 있으면 종전처럼 명단에
있는 이름만 허용해야 한다(회귀 방지).

실행:  python3 -m unittest tests/test_manager_update_assignee.py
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


class AssigneeStepTest(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        app.DB_PATH = self.db_path
        app.init_db()
        self.client = app.app.test_client()
        with self.client.session_transaction() as s:
            s["is_manager"] = True
            s["is_head_manager"] = False
            s["_csrf_token"] = CSRF

    def tearDown(self):
        os.unlink(self.db_path)

    # --- helpers -----------------------------------------------------------
    def _make_request(self, status="접수완료", checked_by=None):
        conn = app.get_db()
        rid = 500001
        conn.execute(
            """INSERT INTO requests
               (id, complex_name, dong, ho, customer_name, phone, category,
                description, photos, status, manager_checked, checked_by, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (rid, "테스트단지", "101", "1001", "홍고객", "01012345678",
             '["기타"]', "설명", "[]", status, 0, checked_by, app.now_iso()),
        )
        conn.commit()
        conn.close()
        return rid

    def _add_staff(self, name):
        conn = app.get_db()
        conn.execute(
            "INSERT INTO staff_members (name, active, created_at) VALUES (?, 1, ?)",
            (name, app.now_iso()),
        )
        conn.commit()
        conn.close()

    def _row(self, rid):
        conn = app.get_db()
        r = conn.execute("SELECT * FROM requests WHERE id = ?", (rid,)).fetchone()
        conn.close()
        return dict(r)

    def _post(self, rid, **form):
        form.setdefault("csrf_token", CSRF)
        return self.client.post(f"/manager/update/{rid}", data=form)

    # --- check: roster empty -> free text --------------------------------
    def test_check_free_text_when_roster_empty(self):
        rid = self._make_request()
        self._post(rid, action="check", checked_by="김담당")
        row = self._row(rid)
        self.assertEqual(row["checked_by"], "김담당")
        self.assertEqual(row["manager_checked"], 1)
        self.assertEqual(row["status"], "담당자확인")
        self.assertTrue(row["confirmed_at"])

    def test_check_rejects_blank(self):
        rid = self._make_request()
        self._post(rid, action="check", checked_by="   ")
        row = self._row(rid)
        self.assertIsNone(row["checked_by"])
        self.assertEqual(row["status"], "접수완료")

    def test_check_rejects_missing_field(self):
        rid = self._make_request()
        self._post(rid, action="check")
        self.assertEqual(self._row(rid)["status"], "접수완료")

    def test_check_rejects_too_long(self):
        rid = self._make_request()
        self._post(rid, action="check", checked_by="가" * 21)
        row = self._row(rid)
        self.assertIsNone(row["checked_by"])
        self.assertEqual(row["status"], "접수완료")

    def test_check_accepts_20_chars(self):
        rid = self._make_request()
        self._post(rid, action="check", checked_by="가" * 20)
        self.assertEqual(self._row(rid)["checked_by"], "가" * 20)

    def test_check_strips_control_chars(self):
        rid = self._make_request()
        self._post(rid, action="check", checked_by="김\x00담\x07당 \x1f")
        self.assertEqual(self._row(rid)["checked_by"], "김담당")

    # --- check: roster present -> strict (regression) --------------------
    def test_check_strict_when_roster_present(self):
        self._add_staff("등록된담당")
        rid = self._make_request()
        self._post(rid, action="check", checked_by="명단에없음")
        self.assertEqual(self._row(rid)["status"], "접수완료")

        self._post(rid, action="check", checked_by="등록된담당")
        row = self._row(rid)
        self.assertEqual(row["checked_by"], "등록된담당")
        self.assertEqual(row["status"], "담당자확인")

    # --- assign: same rules --------------------------------------------
    def test_assign_free_text_when_roster_empty(self):
        rid = self._make_request(status="일정편성완료", checked_by=None)
        self._post(rid, action="assign", checked_by="박담당")
        row = self._row(rid)
        self.assertEqual(row["checked_by"], "박담당")
        self.assertEqual(row["status"], "일정편성완료")  # 상태는 그대로

    def test_assign_rejects_blank_when_roster_empty(self):
        rid = self._make_request(status="일정편성완료", checked_by=None)
        self._post(rid, action="assign", checked_by="")
        self.assertIsNone(self._row(rid)["checked_by"])

    def test_assign_strict_when_roster_present(self):
        self._add_staff("등록된담당")
        rid = self._make_request(status="일정편성완료", checked_by=None)
        self._post(rid, action="assign", checked_by="아무개")
        self.assertIsNone(self._row(rid)["checked_by"])


if __name__ == "__main__":
    unittest.main()
