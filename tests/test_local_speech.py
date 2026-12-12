import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
from backend import hindi_asr
import server


class LocalSpeech(unittest.TestCase):
    def test_local_audio_access_and_limits(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(server, "DB", Path(tmp) / "db"),
            patch.dict(os.environ, {"DATABASE_URL": ""}),
        ):
            server.init()
            app = Flask(__name__)
            app.config["MAX_CONTENT_LENGTH"] = 8000
            hindi_asr.install(app)
            client = app.test_client()
            url = "/api/local-hindi-asr"
            with (
                patch.object(hindi_asr, "enabled", return_value=True),
                patch.object(
                    hindi_asr,
                    "transcribe",
                    return_value={"text": "किस्त", "confidence": 0.95},
                ) as decode,
            ):
                self.assertEqual(client.post(url, data=b"00").status_code, 403)
                with patch.object(
                    server, "account", return_value=({"name": "test"}, None)
                ):
                    for payload in (b"1", b"0" * 384002):
                        self.assertEqual(
                            client.post(
                                url,
                                data=payload,
                                content_type="application/octet-stream",
                            ).status_code,
                            400,
                        )
                    self.assertEqual(
                        client.post(
                            url,
                            data=b"00",
                            headers={"Origin": "https://unrelated.example"},
                        ).status_code,
                        403,
                    )
                    decode.assert_not_called()
                    self.assertEqual(
                        client.post(
                            url,
                            data=b"0" * 32000,
                            content_type="application/octet-stream",
                        ).json["text"],
                        "किस्त",
                    )
