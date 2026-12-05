import pytest

from vozisla import textools
from vozisla.config import Config
from vozisla.history import History
from vozisla.winutil import parse_hotkey, pretty_hotkey


def test_clean_fillers_quita_sonidos_y_muletillas_con_coma():
    text = "Eh, este, e, quiero decir que mmm el sistema funciona. ehm o sea, ya está."
    assert textools.clean_fillers(text) == "Quiero decir que el sistema funciona. Ya está."


def test_clean_fillers_respeta_palabras_reales():
    text = "Ahora este libro es bueno y el umbral sube."
    assert textools.clean_fillers(text) == text


def test_tidy_mayusculas_y_espacios():
    assert textools.tidy("hola  mundo .  ¿qué tal ?bien") == "Hola mundo. ¿Qué tal? Bien"


def test_srt_y_vtt():
    segs = [{"start": 0, "end": 1.5, "text": "Hola"}, {"start": 3661.25, "end": 3662, "text": "Adiós"}]
    srt = textools.to_srt(segs)
    assert "1\n00:00:00,000 --> 00:00:01,500\nHola" in srt
    assert "2\n01:01:01,250 --> 01:01:02,000\nAdiós" in srt
    assert textools.to_vtt(segs).startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.500")


def test_stats_y_duracion():
    assert textools.stats("uno dos tres")["words"] == 3
    assert textools.format_duration(75) == "1:15"
    assert textools.format_duration(3725) == "1:02:05"


def test_history_crud_y_busqueda():
    h = History(":memory:")
    a = h.add({"source": "mic", "text": "reunión de equipo", "segments": [{"start": 0, "end": 1, "text": "x"}]})
    h.add({"source": "file", "title": "clase.mp4", "text": "otra cosa"})
    assert [i["id"] for i in h.list("reunión")] == [a]
    assert len(h.list("clase")) == 1
    h.update_text(a, "nuevo")
    assert h.get(a)["text"] == "nuevo" and h.get(a)["segments"][0]["text"] == "x"
    h.delete(a)
    assert h.get(a) is None


def test_parse_hotkey():
    assert parse_hotkey("ctrl+alt+space") == (0x0003, 0x20)
    assert parse_hotkey("Win+Shift+D") == (0x000C, ord("D"))
    assert parse_hotkey("f9") == (0, 0x78)
    for bad in ("ctrl+alt", "a", "ctrl+a+b", "ctrl+foo"):
        with pytest.raises(ValueError):
            parse_hotkey(bad)
    assert pretty_hotkey("ctrl+alt+space") == "Ctrl+Alt+Espacio"


def test_config_ida_y_vuelta(tmp_path):
    path = tmp_path / "c.json"
    Config(model="small", language="", auto_paste=False).save(path)
    cfg = Config.load(path)
    assert (cfg.model, cfg.language, cfg.auto_paste) == ("small", "", False)
    path.write_text('{"model": "tiny", "desconocida": 1}', encoding="utf-8")
    assert Config.load(path).model == "tiny"


def test_sanitize_for_paste_una_linea_sin_controles():
    raw = "rm -rf x\n\r echo‮ hola\x07\t mundo​"
    assert textools.sanitize_for_paste(raw) == "rm -rf x echo hola mundo"


def test_plan_segun_hardware():
    from vozisla.hardware import Hardware, plan

    gpu = plan(Hardware(gpu_name="RTX", vram_gb=16, ram_gb=32, threads=16))
    assert (gpu.model, gpu.device, gpu.compute_type, gpu.beam_size) == ("large-v3-turbo", "cuda", "float16", 5)
    assert plan(Hardware(gpu_name="GTX", vram_gb=4, ram_gb=16, threads=8)).compute_type == "int8_float16"
    assert plan(Hardware(gpu_name="MX", vram_gb=2, ram_gb=8, threads=8)).model == "small"
    assert plan(Hardware(ram_gb=16, threads=12)).model == "small"
    modesto = plan(Hardware(ram_gb=4, threads=4))
    assert (modesto.model, modesto.device, modesto.compute_type, modesto.beam_size) == ("base", "cpu", "int8", 1)
    viejo = plan(Hardware(ram_gb=3, threads=2))
    assert viejo.model == "tiny" and viejo.preview_interval_ms >= 6000
    # Elección manual respetada, ajustes según el equipo
    assert plan(Hardware(ram_gb=3, threads=2), "small").model == "small"


def test_config_migra_modelo_por_defecto_de_0_1(tmp_path):
    path = tmp_path / "c.json"
    path.write_text('{"model": "large-v3-turbo"}', encoding="utf-8")
    assert Config.load(path).model == "auto"
    path.write_text('{"model": "large-v3-turbo", "config_version": 2}', encoding="utf-8")
    assert Config.load(path).model == "large-v3-turbo"  # elección explícita en 0.2+ se respeta
