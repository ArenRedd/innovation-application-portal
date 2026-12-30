from types import SimpleNamespace
from unittest.mock import Mock

from app.config import settings
from app.services.detector import DesklibDetectorService
from app.services import notifications


def test_webhook_registration_uses_secret_and_callback_url(monkeypatch):
    monkeypatch.setattr(settings, "telegram_bot_token", "test-token")
    monkeypatch.setattr(settings, "telegram_webhook_secret", "test-secret")
    monkeypatch.setattr(settings, "app_base_url", "https://example.test")
    post = Mock(return_value=Mock(json=lambda: {"ok": True}))
    monkeypatch.setattr(notifications.httpx, "post", post)
    notifications.register_telegram_webhook()
    args, kwargs = post.call_args
    assert args[0].endswith("/setWebhook")
    assert kwargs["json"]["url"] == "https://example.test/api/telegram/webhook"
    assert kwargs["json"]["secret_token"] == "test-secret"
    assert "callback_query" in kwargs["json"]["allowed_updates"]


def test_onnx_score_uses_ai_output_index_and_stable_softmax():
    import numpy as np
    d = DesklibDetectorService()
    d.onnx_tokenizer = Mock()
    enc = SimpleNamespace(ids=[1, 2], attention_mask=[1, 1], overflowing=[])
    d.onnx_tokenizer.encode.return_value = enc
    d.onnx_session = Mock()
    d.onnx_session.run.return_value = [np.array([[0.0, 2.0]])]
    assert d.is_loaded
    assert 0.88 < d._score_chunk_ratio("test") < 0.89
