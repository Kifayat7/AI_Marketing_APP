"""Social accounts, AI parsing, posts, scheduling and publishing (platform calls are mocked: nothing is really posted)."""
import os, tempfile, types, unittest
from datetime import timedelta
from unittest import mock

os.environ.setdefault("MARKETING_HUB_DB", os.path.join(tempfile.mkdtemp(), "test_social.db"))
os.environ["DEV_MODE"] = "true"
os.environ["LOGIN_OTP"] = "false"      # the OTP login step is tested separately
os.environ["DATABASE_URL"] = ""
os.environ["SMTP_HOST"] = ""

import config                                                        # noqa: E402
from database import init_db, session_scope                          # noqa: E402
from models import Post, SocialToken                                 # noqa: E402
from utils import authentication as auth                             # noqa: E402
from utils.crypto import encrypt, decrypt                            # noqa: E402
from utils.helpers import utcnow                                     # noqa: E402
from services import (email_service, payment_service as pay, client_service as cs, social_service as soc,
                      media_service as med, publishing_service as pub, subscription_service as subs,
                      content_service as ai)                         # noqa: E402


class FakeState(dict):
    __getattr__ = dict.get
    def __setattr__(self, k, v): self[k] = v


auth.st = types.SimpleNamespace(session_state=FakeState())
init_db()
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100


class Up:
    def __init__(self, name="proof.png", data=PNG): self.name, self._d, self.size = name, data, len(data)
    def getvalue(self): return self._d


def _token(email):
    return [m for m in email_service.OUTBOX if m["to"] == email and m["link"]][-1]["link"].split("=", 1)[1]


def owner():
    ok, _ = auth.login(config.OWNER_EMAIL, "Secret123")
    if not ok:
        auth.register("Kifayat", "Owner Co", config.OWNER_EMAIL, "+92 316 3495636", "Secret123", "Secret123")
        auth.verify_email(_token(config.OWNER_EMAIL))
        auth.login(config.OWNER_EMAIL, "Secret123")
    return dict(auth.st.session_state.user)


def active_agency(email, name):
    ok, msg = auth.register(name, "Biz " + name, email, "+92 300 1234567", "Secret123", "Secret123")
    assert ok, msg
    assert auth.verify_email(_token(email))[0]
    assert auth.login(email, "Secret123")[0]
    user = dict(auth.st.session_state.user)
    assert pay.submit_payment(user, subs.list_plans()[0].id, "JazzCash", "REF-" + name, Up())[0]
    pid = [p for p in pay.all_payments(OWNER, "pending") if p["email"] == email][0]["id"]
    assert pay.approve(OWNER, pid)[0]
    return user


OWNER = {}


class SocialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        OWNER.update(owner())
        cls.a = active_agency("soc_a@example.com", "SocA")
        cls.b = active_agency("soc_b@example.com", "SocB")
        cs.create_client(cls.a, {"business_name": "A Client", "description": "Test", "target_audience": "everyone"})
        cs.create_client(cls.b, {"business_name": "B Client"})
        cls.ca = cs.list_clients(cls.a)[0].id
        cls.cb = cs.list_clients(cls.b)[0].id

    def test_1_token_encryption(self):
        self.assertEqual(decrypt(encrypt("secret-token")), "secret-token")
        self.assertNotIn("secret-token", encrypt("secret-token"))

    def test_2_account_connect_stores_encrypted_token(self):
        ok, _ = soc.add_account(self.a, self.ca, "Facebook", "My Page", "PAGE1", "tok123")
        self.assertTrue(ok)
        acc = [x for x in soc.list_accounts(self.a, self.ca) if x["platform"] == "Facebook"][0]
        self.assertEqual(soc.token_for(acc["id"]), "tok123")
        with session_scope() as s:
            raw = s.query(SocialToken).filter_by(account_id=acc["id"]).one().token_encrypted
        self.assertNotIn("tok123", raw)
        self.assertEqual(soc.list_accounts(self.b), [])                       # other agency sees nothing

    def test_3_validate_post_rules(self):
        self.assertTrue(pub.validate_post("Instagram", "hi", "", None, ""))                      # needs public URL
        self.assertFalse(pub.validate_post("Instagram", "hi", "", None, "https://x.com/a.jpg"))
        self.assertTrue(pub.validate_post("Instagram", "hi", "", None, "https://x.com/a.png"))   # PNG not allowed
        self.assertTrue(pub.validate_post("Facebook", "x" * 70000, "", None, ""))
        self.assertTrue(pub.validate_post("LinkedIn", "hi", "", {"kind": "video"}, ""))

    def test_4_publish_success_and_failure_are_honest(self):
        soc.add_account(self.a, self.ca, "Facebook", "Pub Page", "PAGE2", "tok")
        acc = [x for x in soc.list_accounts(self.a, self.ca) if x["name"] == "Pub Page"][0]
        ok, msg, ids = pub.create_posts(self.a, self.ca, [("Facebook", acc["id"])], {"default": "Hello world"}, hashtags="#hi")
        self.assertTrue(ok)
        with mock.patch("integrations.facebook_service.publish", return_value=(False, "Invalid OAuth access token")):
            ok, msg = pub.publish_post(ids[0], self.a)
        self.assertFalse(ok)
        row = pub.list_posts(self.a, status="failed")[0]
        self.assertIn("Invalid OAuth", row["error"])                           # real error kept, NOT shown as success
        with mock.patch("integrations.facebook_service.publish", return_value=(True, "123_456")):
            ok, msg = pub.retry(self.a, ids[0])
        self.assertTrue(ok)
        self.assertEqual(pub.list_posts(self.a, status="published")[0]["external_id"], "123_456")

    def test_5_scheduling_and_scheduler(self):
        soc.add_account(self.a, self.ca, "Facebook", "Sched Page", "PAGE3", "tok")
        acc = [x for x in soc.list_accounts(self.a, self.ca) if x["name"] == "Sched Page"][0]
        _, _, ids = pub.create_posts(self.a, self.ca, [("Facebook", acc["id"])], {"default": "Later"})
        self.assertFalse(pub.schedule_post(self.a, ids[0], utcnow() - timedelta(hours=1))[0])      # past time refused
        self.assertTrue(pub.schedule_post(self.a, ids[0], utcnow() + timedelta(minutes=5))[0])
        with session_scope() as s:                                                                  # pretend time has come
            s.get(Post, ids[0]).scheduled_at = utcnow() - timedelta(minutes=1)
        with mock.patch("integrations.facebook_service.publish", return_value=(True, "9_9")):
            res = pub.publish_due()
        self.assertTrue(any(r[0] == ids[0] and r[1] for r in res))
        self.assertEqual([p for p in pub.list_posts(self.a) if p["id"] == ids[0]][0]["status"], "published")

    def test_6_expired_token_fails_cleanly(self):
        soc.add_account(self.a, self.ca, "Facebook", "Old Page", "PAGE4", "tok", expires_at=utcnow() - timedelta(days=1))
        acc = [x for x in soc.list_accounts(self.a, self.ca) if x["name"] == "Old Page"][0]
        self.assertEqual(acc["status"], "expired")
        _, _, ids = pub.create_posts(self.a, self.ca, [("Facebook", acc["id"])], {"default": "x"})
        with mock.patch("integrations.facebook_service.publish", return_value=(True, "1")) as m:
            ok, msg = pub.publish_post(ids[0], self.a)
        self.assertFalse(ok); m.assert_not_called()

    def test_7_demo_account_is_labelled_and_never_sent(self):
        soc.add_demo_account(self.a, self.ca, "LinkedIn")
        acc = [x for x in soc.list_accounts(self.a, self.ca) if x["demo"]][0]
        _, _, ids = pub.create_posts(self.a, self.ca, [("LinkedIn", acc["id"])], {"default": "demo"})
        with mock.patch("integrations.linkedin_service.publish") as m:
            ok, _ = pub.publish_post(ids[0], self.a)
        self.assertTrue(ok); m.assert_not_called()
        self.assertTrue([p for p in pub.list_posts(self.a) if p["id"] == ids[0]][0]["demo"])

    def test_8_other_agency_cannot_touch_posts_media_accounts(self):
        _, _, ids = pub.create_posts(self.a, self.ca, [("Facebook", None)], {"default": "private A post"})
        self.assertEqual(pub.list_posts(self.b), [])
        self.assertFalse(pub.delete_post(self.b, ids[0])[0])
        self.assertFalse(pub.publish_post(ids[0], self.b)[0])
        self.assertFalse(pub.create_posts(self.b, self.ca, [("Facebook", None)], {"default": "x"})[0])   # A's client
        self.assertTrue(med.upload(self.a, self.ca, Up("pic.png"), "F", "d")[0])
        mid = med.list_media(self.a, self.ca)[0]["id"]
        self.assertIsNone(med.get_file(self.b, mid))
        self.assertFalse(med.delete(self.b, mid)[0])

    def test_9_media_validation(self):
        self.assertFalse(med.upload(self.a, self.ca, Up("evil.png", b"MZ" + b"0" * 50))[0])
        self.assertFalse(med.upload(self.a, self.ca, Up("a.exe", PNG))[0])

    def test_10_roles_content_creator_cannot_publish(self):
        ok, msg = auth.create_user(self.a, "Creator", "creator_a@example.com", "Secret123", "Content Creator")
        self.assertTrue(ok, msg)
        auth.login("creator_a@example.com", "Secret123")
        cc = dict(auth.st.session_state.user)
        self.assertTrue(pub.create_posts(cc, self.ca, [("Facebook", None)], {"default": "draft by creator"})[0])
        _, _, ids = pub.create_posts(cc, self.ca, [("Facebook", None)], {"default": "x"})
        with self.assertRaises(PermissionError):
            pub.publish_post(ids[0], cc)
        with self.assertRaises(PermissionError):
            pub.schedule_post(cc, ids[0], utcnow() + timedelta(hours=1))

    def test_11_inactive_subscription_blocks_everything(self):
        c = auth.register("Nopay", "NP", "nopay@example.com", "+92 300 1234567", "Secret123", "Secret123")
        auth.verify_email(_token("nopay@example.com")); auth.login("nopay@example.com", "Secret123")
        u = dict(auth.st.session_state.user)
        with self.assertRaises(PermissionError):
            pub.create_posts(u, 1, [("Facebook", None)], {"default": "x"})

    def test_12_ai_output_parsing(self):
        r = ai.parse("HEADLINE: Big sale\nCAPTION: Come visit us today!\nHASHTAGS: #sale #eid\nCTA: Call now\nSTRATEGY: Post at 8 PM.")
        self.assertEqual((r["headline"], r["cta"]), ("Big sale", "Call now"))
        self.assertIn("visit", r["caption"])
        self.assertEqual(ai.parse("just text")["caption"], "just text")


if __name__ == "__main__":
    unittest.main()
