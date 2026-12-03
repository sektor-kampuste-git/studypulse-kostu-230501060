"""Görev bazlı yönlendirme ve sağlayıcı karşılaştırması (ağ yok)."""

import json
import sys
from pathlib import Path

import pytest
from conftest import FakeEmbedder

from studypulse.config import ConfigError, Settings
from studypulse.llm import LLMResponse
from studypulse.llm.routing import RoutingClient, parse_routes, task
from studypulse.service import StudyService

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))


class Named:
    """Adını model olarak döndüren sahte sağlayıcı; çağrıldığı görevleri kaydeder."""

    def __init__(self, name, reply):
        self.name, self.reply, self.seen = name, reply, 0

    def complete(self, messages, *, json_mode=False):
        self.seen += 1
        return LLMResponse(text=self.reply, model=self.name, input_tokens=1, output_tokens=1)


def test_parse_routes_validates_names_and_choices():
    assert parse_routes(" ozet=yedek , asistan=ANA ") == {"ozet": "yedek", "asistan": "ana"}
    assert parse_routes("") == {} and parse_routes(None) == {}
    with pytest.raises(ValueError, match="bilinmeyen görev"):
        parse_routes("ozett=yedek")
    with pytest.raises(ValueError, match="ana' ya da 'yedek"):
        parse_routes("ozet=gemini")


def test_bad_routes_stop_the_app_with_variable_name():
    env = {"LLM_BASE_URL": "https://x.example/v1", "LLM_API_KEY": "k", "LLM_MODEL": "m", "LLM_ROUTES": "sinav=hizli"}
    with pytest.raises(ConfigError, match="LLM_ROUTES"):
        Settings.from_env(env)


def test_service_tasks_go_to_their_route():
    answer = json.dumps({"answer": "Cevap metni.", "confident": True})
    fast, good = Named("hizli", answer), Named("iyi", answer)
    router = RoutingClient({"asistan": good}, default=fast)
    service = StudyService(router, FakeEmbedder())
    service.use_general()
    service.assistant("Ohm yasası nedir?")
    assert good.seen == 1 and fast.seen == 0
    with task("sinav"):
        router.complete([{"role": "user", "content": "x"}])
    assert fast.seen == 1


def test_comparison_picks_better_then_faster():
    from saglayici_karsilastir import by_task, decide

    def result(rows):
        return {"sonuclar": [{"tur": t, "gecti": g, "sure_sn": s, "token_girdi": 1, "token_cikti": 1}
                             for t, g, s in rows]}

    ana = by_task(result([("ozet_belge", True, 9.0), ("ozet_belge", False, 9.0), ("ozet_belge", False, 9.0),
                          ("sinav_belge", True, 4.0)]))
    yedek = by_task(result([("ozet_belge", True, 20.0), ("ozet_belge", True, 20.0), ("ozet_belge", True, 20.0),
                            ("sinav_belge", True, 12.0)]))
    assert decide(ana["ozet"], yedek["ozet"])[0] == "yedek"   # 3/3 vs 1/3: kalite
    assert decide(ana["sinav"], yedek["sinav"])[0] == "ana"   # denk, ana daha hızlı
