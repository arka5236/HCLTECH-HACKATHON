import json
import sys
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from app.ai.embeddings import SentenceTransformerEmbedder, _to_storage_vector
from app.ai.llm import HttpLlm
from app.core.config import Settings, settings


def test_groq_environment_aliases_and_sync_database_driver():
    configured = Settings(
        _env_file=None,
        GROQ_API_KEY="test-key",
        GROQ_BASE_URL="https://api.groq.com/openai/v1",
        JWT_SECRET_KEY="test-secret",
        JWT_EXPIRE_MINUTES=480,
        DEFAULT_GST_RATE="0.18",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
    )

    assert configured.llm_api_key == "test-key"
    assert configured.llm_base_url == "https://api.groq.com/openai/v1"
    assert configured.jwt_secret == "test-secret"
    assert configured.jwt_expiry_minutes == 480
    assert configured.gst_rate == Decimal("0.18")
    assert configured.database_url == "postgresql+psycopg://user:pass@localhost:5432/db"


def test_model_vector_pads_to_existing_database_width(monkeypatch):
    monkeypatch.setattr(settings, "embedding_dim", 384)
    monkeypatch.setattr(settings, "embedding_storage_dim", 1536)

    result = _to_storage_vector([0.5] * 384)

    assert len(result) == 1536
    assert result[:384] == [0.5] * 384
    assert result[384:] == [0.0] * 1152


def test_local_sentence_transformer_uses_configured_model(monkeypatch):
    monkeypatch.setattr(settings, "embedding_dim", 384)
    monkeypatch.setattr(settings, "embedding_storage_dim", 1536)
    monkeypatch.setattr(settings, "embedding_model", "sentence-transformers/test")

    class FakeSentenceTransformer:
        def __init__(self, model_name):
            assert model_name == "sentence-transformers/test"

        def encode(self, text, *, normalize_embeddings):
            assert text == "policy question"
            assert normalize_embeddings is True
            return [0.25] * 384

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=FakeSentenceTransformer),
    )

    vector = SentenceTransformerEmbedder().embed("policy question")

    assert len(vector) == 1536
    assert vector[0] == 0.25
    assert vector[-1] == 0.0


def test_http_llm_requests_json_mode(monkeypatch):
    monkeypatch.setattr(settings, "llm_base_url", "https://provider.example/v1")
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_model", "test-model")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({
                "choices": [{"message": {"content": '{"intent":"BUYING"}'}}]
            }).encode()

    def fake_urlopen(request, timeout):
        assert request.full_url == "https://provider.example/v1/chat/completions"
        assert request.get_header("Authorization") == "Bearer test-key"
        assert timeout == settings.llm_timeout_seconds
        payload = json.loads(request.data)
        assert payload["response_format"] == {"type": "json_object"}
        return Response()

    with patch("urllib.request.urlopen", fake_urlopen):
        assert HttpLlm().complete("system", "user", want_json=True) == '{"intent":"BUYING"}'
