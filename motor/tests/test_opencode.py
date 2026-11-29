"""OpenCode no adaptador, na edição interativa e no registro do MCP. Sem internet."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from clipator import edicao_ia, instalacao
from clipator.ai import adapter
from clipator.ai import adapter as modulo_adapter
from clipator.ai.adapter import ErroIA, ErroLoginIA, OpenCodeCLI, adaptador, adaptador_com_reserva, detectar_agentes, logado_na_cli


def test_run_json_soma_eventos_de_texto(monkeypatch):
    chamada: dict = {}
    eventos: list[tuple[str, str]] = []
    linhas = [
        {"type": "reasoning", "part": {"text": "pensando"}},
        {"type": "text", "part": {"text": '{"nota":'}},
        {"type": "text", "part": {"text": "7}"}},
        {"type": "step_finish", "part": {"reason": "stop"}},
    ]

    def falso(cmd, entrada, timeout, cancelar, ao_linha, cwd=None, nome=""):
        chamada.update(cmd=cmd, entrada=entrada, timeout=timeout, nome=nome)
        for linha in linhas:
            ao_linha(json.dumps(linha))
        return ""

    monkeypatch.setattr(modulo_adapter, "_rodar_linhas", falso)
    resp = OpenCodeCLI(timeout=12).run_json("pergunta", {"type": "object"}, ao_evento=lambda *e: eventos.append(e))

    assert resp == {"nota": 7}
    assert chamada["cmd"] == ["opencode", "run", "--format", "json"]
    assert chamada["timeout"] == 12 and chamada["nome"] == "opencode"
    assert "pergunta" in chamada["entrada"] and "schema" in chamada["entrada"]
    assert ("texto", '{"nota":') in eventos and ("texto", "7}") in eventos
    assert ("pensando", "pensando") in eventos


def test_run_json_erro_e_login(monkeypatch):
    def com_erro(mensagem):
        def falso(cmd, entrada, timeout, cancelar, ao_linha, cwd=None, nome=""):
            ao_linha(json.dumps({"type": "error", "error": {"message": mensagem}}))
            return ""
        return falso

    monkeypatch.setattr(modulo_adapter, "_rodar_linhas", com_erro("deu ruim"))
    with pytest.raises(ErroIA, match="deu ruim"):
        OpenCodeCLI().run_json("oi", {})

    monkeypatch.setattr(modulo_adapter, "_rodar_linhas", com_erro("Authentication required"))
    with pytest.raises(ErroLoginIA, match="opencode auth login"):
        OpenCodeCLI().run_json("oi", {})


def test_run_json_sem_texto(monkeypatch):
    monkeypatch.setattr(modulo_adapter, "_rodar_linhas", lambda *a, **k: "")
    with pytest.raises(ErroIA, match="não devolveu texto JSON"):
        OpenCodeCLI().run_json("oi", {})


def test_login_opencode(monkeypatch):
    monkeypatch.setattr(adapter, "_binario", lambda nome: "opencode")

    def falso(cmd, **kw):
        return SimpleNamespace(returncode=0, stdout=json.dumps([{"connections": [{"id": "x"}]}]), stderr="")

    monkeypatch.setattr(adapter.subprocess, "run", falso)
    assert logado_na_cli("opencode") is True

    def vazio(cmd, **kw):
        return SimpleNamespace(returncode=0, stdout="[]", stderr="")

    monkeypatch.setattr(adapter.subprocess, "run", vazio)
    # sem conta de provedor: pode estar só nos modelos grátis, então não vira "não logado"
    assert logado_na_cli("opencode") is None

    def quebrado(cmd, **kw):
        return SimpleNamespace(returncode=1, stdout="", stderr="erro")

    monkeypatch.setattr(adapter.subprocess, "run", quebrado)
    assert logado_na_cli("opencode") is None


def test_detectar_agentes_inclui_opencode(monkeypatch):
    monkeypatch.setattr(adapter, "_binario", lambda nome: f"/bin/{nome}")
    monkeypatch.setattr(adapter, "_versao", lambda cmd: "1.0")
    monkeypatch.setattr(adapter, "logado_na_cli", lambda nome: True)
    info = detectar_agentes()
    assert set(info) == {"claude", "codex", "opencode"}
    assert info["opencode"] == {"instalado": True, "caminho": "/bin/opencode", "versao": "1.0", "logado": True}


def test_adaptador_e_reserva(monkeypatch):
    monkeypatch.setenv("CLIPATOR_OPENCODE", "opencode-custom")
    assert isinstance(adaptador("opencode"), OpenCodeCLI)
    assert adaptador("opencode").binario == "opencode-custom"
    reserva = adaptador_com_reserva("claude")
    assert reserva._reservas == ["codex", "opencode"]  # noqa: SLF001 - teste da lista de reservas


def test_comando_interativo_opencode():
    frase = "Leia o arquivo edicoes/20260101/pedido.md e siga o que ele pede. Comece me mostrando o plano."
    assert edicao_ia.comando("opencode", "abrir", frase, "opencode") == ["opencode", "--prompt", frase]
    assert edicao_ia.comando("opencode", "continuar", frase, "opencode") == ["opencode", "--continue", "--prompt", frase]
    assert "opencode" in edicao_ia.AGENTES and edicao_ia.NOMES["opencode"] == "OpenCode"


def test_registrar_mcp_no_opencode(monkeypatch):
    chamadas: list[list[str]] = []
    monkeypatch.setattr(instalacao, "_opencode", lambda: "opencode")

    def falso(cmd, **kw):
        chamadas.append(cmd)
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(instalacao.subprocess, "run", falso)
    cfg = instalacao.registrar_opencode("/bin/clipator", workspace="/ws")
    assert cfg is not None
    esperado = ["opencode", "mcp", "add", "--global", "clipator", "--", "/bin/clipator", *instalacao._args_mcp("/ws")]
    assert chamadas == [esperado]


@pytest.mark.parametrize("relativo", ["opencode.json", ".opencode/opencode.jsonc"])
def test_mcp_opencode_registrado_e_removido(tmp_path, monkeypatch, relativo):
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(tmp_path))
    cfg = tmp_path.joinpath(*relativo.split("/"))
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({
        "model": "teste/modelo",
        "clipator": {"nao": "é servidor MCP"},
        "mcp": {
            "tools": {"clipator": {"descricao": "outro clipator"}},
            "servers": {
                "outro": {"type": "local", "command": ["outro"]},
                "clipator": {"type": "local", "command": ["clipator", "-w", "/ws", "mcp"]},
            },
        },
    }, indent=2), encoding="utf-8")

    assert instalacao._config_opencode() == cfg  # noqa: SLF001 - teste do caminho
    assert instalacao.mcp_opencode_registrado() is True
    assert instalacao.remover_opencode() is True
    dados = json.loads(cfg.read_text(encoding="utf-8"))
    assert dados["model"] == "teste/modelo"
    assert dados["clipator"] == {"nao": "é servidor MCP"}
    assert dados["mcp"]["tools"]["clipator"] == {"descricao": "outro clipator"}
    assert "clipator" not in dados["mcp"]["servers"]
    assert dados["mcp"]["servers"]["outro"]["command"] == ["outro"]
    assert instalacao.mcp_opencode_registrado() is False
    assert instalacao.remover_opencode() is False


def test_mcp_opencode_no_formato_documentado(tmp_path, monkeypatch):
    """Formato da documentação do OpenCode: o servidor fica direto em `mcp`, sem `servers`."""
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(tmp_path))
    cfg = tmp_path / "opencode.jsonc"
    original = (
        '{\n'
        '  "$schema": "https://opencode.ai/config.json",\n'
        '  // servidores do usuário\n'
        '  "mcp": {\n'
        '    "outro": { "type": "local", "command": ["outro"] },\n'
        '    "clipator": { "type": "local", "command": ["clipator", "-w", "/ws", "mcp"], "enabled": true }\n'
        '  }\n'
        '}\n'
    )
    cfg.write_text(original, encoding="utf-8")
    assert instalacao.mcp_opencode_registrado() is True
    assert instalacao.remover_opencode() is True
    texto = cfg.read_text(encoding="utf-8")
    assert "// servidores do usuário" in texto and '"outro"' in texto and '"clipator"' not in texto
    assert (tmp_path / "opencode.jsonc.bak-clipator").read_text(encoding="utf-8") == original
    assert instalacao.mcp_opencode_registrado() is False
    assert instalacao.remover_opencode() is False


def test_remocao_jsonc_nao_toca_comentario_ou_string():
    original = (
        '{\n'
        '  // "clipator": { "command": ["falso"] },\n'
        '  "dica": "mcp.servers.clipator",\n'
        '  "mcp": { "servers": { "clipator": { "command": ["real"] } } }\n'
        '}\n'
    )
    limpo = instalacao._remover_chave_jsonc(original, "clipator", ("mcp", "servers"))  # noqa: SLF001 - teste do parser
    assert '// "clipator"' in limpo
    assert '"dica": "mcp.servers.clipator"' in limpo
    assert '"clipator": { "command": ["real"] }' not in limpo
