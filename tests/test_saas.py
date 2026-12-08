"""Run with:  python -m unittest discover tests -v     (temporary database, your real data is untouched)"""
import os, tempfile, types, unittest
from unittest import mock

os.environ["MARKETING_HUB_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DEV_MODE"] = "true"
os.environ["LOGIN_OTP"] = "false"      # the OTP login step is tested separately
os.environ["DATABASE_URL"] = ""
os.environ["SMTP_HOST"] = ""

import config                                                     # noqa: E402
from database import init_db                                      # noqa: E402
from utils import authentication as auth                          # noqa: E402
from utils.security import hash_password, verify_password         # noqa: E402
from services import (email_service, payment_service as pay, client_service as cs, support_service as sup,
                      subscription_service as subs, admin_service as adm)  # noqa: E402


class FakeState(dict):
    __getattr__ = dict.get
    def __setattr__(self, k, v): self[k] = v


auth.st = types.SimpleNamespace(session_state=FakeState())       # lets auth run without a browser
init_db()
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100


class Upload:
    def __init__(self, name="proof.png", data=PNG): self.name, self._d, self.size = name, data, len(data)
    def getvalue(self): return self._d


def _token(email):
    link = [m for m in email_service.OUTBOX if m["to"] == email and m["link"]][-1]["link"]
    return link.split("=", 1)[1]


def make_agency(email, name="Agency", approve=False, ref=None):
    ok, msg = auth.register(name, "Biz " + name, email, "+92 300 1234567", "Secret123", "Secret123")
    assert ok, msg
    assert auth.verify_email(_token(email))[0]
    assert auth.login(email, "Secret123")[0]
    user = dict(auth.st.session_state.user)
    if approve:
        plan = subs.list_plans()[0]
        assert pay.submit_payment(user, plan.id, "JazzCash", ref or ("REF" + name), Upload())[0]
    return user


OWNER = {}


class SaaSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        auth.register("Kifayat", "Owner Co", config.OWNER_EMAIL, "+92 316 3495636", "Secret123", "Secret123")
        auth.verify_email(_token(config.OWNER_EMAIL))
        auth.login(config.OWNER_EMAIL, "Secret123")
        OWNER.update(auth.st.session_state.user)

    def test_1_password_hashing(self):
        h = hash_password("Secret123")
        self.assertTrue(h.startswith("$2") and verify_password("Secret123", h) and not verify_password("x", h))

    def test_2_owner_is_only_super_admin(self):
        self.assertEqual(OWNER["role"], "Super Admin")
        a = make_agency("a@example.com", "A")
        self.assertEqual(a["role"], "Agency Admin")
        self.assertEqual(subs.access_state(a), "plan_needed")

    def test_3_verification_token_single_use_and_unverified_blocked(self):
        ok, _ = auth.register("U", "B", "u@example.com", "+92 300 1234567", "Secret123", "Secret123")
        u = dict(auth.st.session_state.user)
        self.assertEqual(subs.access_state(u), "email_pending")
        tok = _token("u@example.com")
        self.assertTrue(auth.verify_email(tok)[0])
        self.assertFalse(auth.verify_email(tok)[0])
        self.assertFalse(auth.verify_email("garbage")[0])

    def test_4_payment_needs_owner_approval(self):
        a = make_agency("pay@example.com", "Pay", approve=True)
        self.assertEqual(subs.access_state(a), "payment_pending")          # uploading is NOT enough
        with self.assertRaises(PermissionError):
            cs.create_client(a, {"business_name": "X"})
        pid = [p for p in pay.all_payments(OWNER, "pending") if p["email"] == "pay@example.com"][0]["id"]
        with self.assertRaises(PermissionError):
            pay.approve(a, pid)                                              # users cannot approve themselves
        self.assertTrue(pay.approve(OWNER, pid, "ok")[0])
        self.assertEqual(subs.access_state(a), "active")
        self.assertGreater(subs.summary(a)["days_left"], 28)
        self.assertTrue(cs.create_client(a, {"business_name": "Mine"})[0])

    def test_5_rejection_needs_reason(self):
        a = make_agency("rej@example.com", "Rej", approve=True)
        pid = [p for p in pay.all_payments(OWNER, "pending") if p["email"] == "rej@example.com"][0]["id"]
        self.assertFalse(pay.reject(OWNER, pid, "")[0])
        self.assertTrue(pay.reject(OWNER, pid, "Amount does not match")[0])
        self.assertEqual(subs.access_state(a), "payment_rejected")

    def test_6_agencies_cannot_see_each_other(self):
        a = make_agency("iso1@example.com", "Iso1", approve=True)
        b = make_agency("iso2@example.com", "Iso2", approve=True)
        for em in ("iso1@example.com", "iso2@example.com"):
            pid = [p for p in pay.all_payments(OWNER, "pending") if p["email"] == em][0]["id"]
            pay.approve(OWNER, pid)
        cs.create_client(a, {"business_name": "Secret A client"})
        a_client = cs.list_clients(a)[0]
        self.assertEqual(cs.list_clients(b), [])
        self.assertIsNone(cs.get_client(b, a_client.id))
        self.assertFalse(cs.update_client(b, a_client.id, {"business_name": "Hacked"})[0])
        self.assertFalse(cs.delete_client(b, a_client.id)[0])
        a_pay = pay.my_payments(a)[0]["id"]
        with self.assertRaises(PermissionError):
            pay.get_attachment(b, a_pay)
        self.assertIsNotNone(pay.get_attachment(OWNER, a_pay))

    def test_7_upload_validation(self):
        a = make_agency("up@example.com", "Up")
        plan = subs.list_plans()[0]
        self.assertFalse(pay.submit_payment(a, plan.id, "JazzCash", "REFBAD1", Upload("evil.png", b"MZ" + b"0" * 50))[0])
        self.assertFalse(pay.submit_payment(a, plan.id, "JazzCash", "REFBAD2", Upload("x.exe", PNG))[0])
        self.assertFalse(pay.submit_payment(a, plan.id, "JazzCash", "REFBAD3", None)[0])

    def test_8_support_tickets_are_private(self):
        a = make_agency("t1@example.com", "T1")
        b = make_agency("t2@example.com", "T2")
        ok, _, code = sup.create_ticket(a, "Payment problems", "Help me", "Please check my payment status")
        self.assertTrue(ok and code.startswith("TKT-"))
        tid = sup.my_tickets(a)[0]["id"]
        self.assertEqual(sup.my_tickets(b), [])
        with self.assertRaises(PermissionError):
            sup.thread(b, tid)
        self.assertTrue(sup.owner_reply(OWNER, tid, "Checking now", "In Progress")[0])
        self.assertEqual(sup.my_tickets(a)[0]["status"], "In Progress")
        with self.assertRaises(PermissionError):
            sup.all_tickets(a)

    def test_9_owner_only_actions_and_suspension(self):
        a = make_agency("sus@example.com", "Sus")
        with self.assertRaises(PermissionError):
            adm.platform_stats(a)
        self.assertTrue(adm.set_account_status(OWNER, a["id"], "suspended", "test")[0])
        self.assertEqual(subs.access_state(a), "suspended")
        self.assertTrue(adm.set_account_status(OWNER, a["id"], "active")[0])
        self.assertNotEqual(subs.access_state(a), "suspended")

    def test_91_email_code_verification(self):
        auth.register("Otp", "Biz", "otp@example.com", "+92 300 1234567", "Secret123", "Secret123")
        u = dict(auth.st.session_state.user)
        code = [m for m in email_service.OUTBOX if m["to"] == "otp@example.com" and m.get("code")][-1]["code"]
        self.assertEqual(len(code), 6)
        self.assertFalse(auth.verify_code(u, "abc")[0])
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(config.MAX_CODE_ATTEMPTS):
            self.assertFalse(auth.verify_code(u, wrong)[0])
        self.assertFalse(auth.verify_code(u, code)[0])               # locked after too many wrong tries
        self.assertTrue(auth.resend_verification(u)[0])
        new = [m for m in email_service.OUTBOX if m["to"] == "otp@example.com" and m.get("code")][-1]["code"]
        self.assertTrue(auth.verify_code(u, new)[0])
        self.assertEqual(subs.access_state(u), "plan_needed")

    def test_92_login_needs_emailed_code(self):
        make_agency("lg@example.com", "Lg")
        with mock.patch.object(config, "LOGIN_OTP", True):
            auth.st.session_state.clear()
            self.assertTrue(auth.login("lg@example.com", "Secret123")[0])
            self.assertIsNone(auth.st.session_state.get("user"))             # password alone is NOT enough
            self.assertFalse(auth.login("lg@example.com", "wrong-password")[0])
            code = [m for m in email_service.OUTBOX if m["to"] == "lg@example.com" and m.get("code")][-1]["code"]
            wrong = "000000" if code != "000000" else "111111"
            self.assertFalse(auth.verify_login_code(wrong)[0])
            self.assertTrue(auth.verify_login_code(code)[0])
            self.assertEqual(auth.st.session_state.user["email"], "lg@example.com")
            self.assertFalse(auth.verify_login_code(code)[0])                # a code works only once

    def test_93_login_code_locks_after_wrong_tries(self):
        make_agency("lg2@example.com", "Lg2")
        with mock.patch.object(config, "LOGIN_OTP", True):
            auth.st.session_state.clear()
            auth.login("lg2@example.com", "Secret123")
            code = [m for m in email_service.OUTBOX if m["to"] == "lg2@example.com" and m.get("code")][-1]["code"]
            wrong = "000000" if code != "000000" else "111111"
            for _ in range(config.MAX_CODE_ATTEMPTS):
                auth.verify_login_code(wrong)
            self.assertFalse(auth.verify_login_code(code)[0])
            self.assertIsNone(auth.st.session_state.get("user"))


if __name__ == "__main__":
    unittest.main()
