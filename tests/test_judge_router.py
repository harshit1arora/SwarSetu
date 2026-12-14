import os
import unittest
from unittest.mock import patch
import requests
from backend import judge_router


class ProviderFallback(unittest.TestCase):
    @patch.dict(os.environ,{"SWARSETU_ROUTER":"followup"})
    @patch("backend.assistant_tools.completion")
    def test_model_cannot_choose_target_or_write(self, model):
        for name,args in [("block_card","{}"),("repeat_read",'{"cif":"other"}')]:
            model.return_value={"tool_calls":[{"function":{"name":name,"arguments":args}}]}
            self.assertIsNone(judge_router.followup("one more time","fd","en"))
        model.return_value={"tool_calls":[{"function":{"name":"repeat_read","arguments":"{}"}}]}
        self.assertEqual(judge_router.followup("one more time","fd","en"),"fd")
        model.reset_mock()
        for text in ("pin 1234","repeat 5544","block that card"):
            self.assertIsNone(judge_router.followup(text,"fd","en"))
        model.assert_not_called()

    @patch.dict(
        os.environ,
        dict(
            SWARSETU_ROUTER="claude", ANTHROPIC_API_KEY="test", ANTHROPIC_MODEL="test"
        ),
    )
    @patch("backend.judge_router.requests.post")
    def test_closed_router(self, post):
        def result(topic, **args):
            return dict(
                content=[
                    dict(
                        type="tool_use",
                        name="lookup_topic",
                        input=dict(topic=topic, **args),
                    )
                ]
            )

        for body, expected in [
            (result("loan"), "loan"),
            (result("block_card"), None),
            (result("loan", customer="someone"), None),
            ({"content": []}, None),
        ]:
            post.return_value.json.return_value = body
            self.assertEqual(
                judge_router.route("when is my instalment payable"), expected
            )
        post.side_effect = requests.Timeout()
        self.assertIsNone(judge_router.route("check my available funds"))
        post.reset_mock()
        self.assertIsNone(judge_router.route("my PIN is 1234"))
        post.assert_not_called()
