import unittest
from tests import test_judge
from backend import meaning, relay
from unittest.mock import patch
import os, sqlite3


class Expanded(unittest.TestCase):
    setUp=test_judge.JudgeJourney.setUp
    api=test_judge.JudgeJourney.api

    def test_resume_read_only(self):
        cid=self.api("start",lang="en")["call"]
        self.api("turn",call=cid,text="Digital balance")
        self.assertEqual(self.api("start",lang="en",resume=cid)["resumed"],"balance")
        self.api("turn",call=cid,text="turn off ATM Digital")
        self.assertNotIn("resumed",self.api("start",lang="en",resume=cid))

    def test_separate(self):
        cid=self.api("start",lang="en")["call"]
        def turn(q):
            return self.api("turn",call=cid,text=q)
        first=turn("Turn off both ATM and POS on Digital")
        self.assertEqual(first["proposal"]["operation"],"atm off")
        self.assertEqual(first["nextSetting"],"pos off")
        self.assertEqual(turn("yes")["intent"],"approval")
        session=self.api("wallet-open",call=cid)["session"]
        wallet=self.api("wallet",session=session)
        self.assertEqual(wallet["operation"],"atm off")
        self.api("approve",session=session,op=wallet["op"],card="4101")
        second=turn("Switch off POS on card 4101")
        self.assertEqual(second["proposal"]["operation"],"pos off")
        self.assertEqual(turn("yes")["intent"],"approval")
        another=self.api("wallet",session=session)
        self.assertNotEqual(wallet["op"],another["op"])
        self.assertEqual(another["operation"],"pos off")
        self.api("approve",session=session,op=another["op"],card="4101")


class Guards(unittest.TestCase):
    def test_wrong_figures(self):
        self.assertFalse(meaning.verified_figures("₹5000",dict(balance=500)))
        self.assertFalse(meaning.verified_figures("2027-05-02",dict(due="2027-05-01")))
        self.assertFalse(meaning.verified_figures("9.85%",dict(rate=9.8)))

    @patch.dict(os.environ,COTURN_SECRET="x"*40,TURN_URLS="turns:relay.example:5349")
    def test_claimed_ice(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        relay.schema(db)
        db.executescript("CREATE TABLE calls(id,live); CREATE TABLE cases(call_id,stage);"
                         "INSERT INTO calls VALUES(1,1); INSERT INTO cases VALUES(1,'Open');")
        def fetch():
            return relay.signal(db,1,{"signal":"ice"},False)["iceServers"][0]
        with self.assertRaises(ValueError):
            fetch()
        db.execute("UPDATE cases SET stage='Claimed'")
        first=fetch()
        self.assertEqual(first["urls"],["turns:relay.example:5349"])
        self.assertNotEqual(first["credential"],fetch()["credential"])
        self.assertNotIn(os.environ["COTURN_SECRET"],str(first))
