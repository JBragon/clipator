"""Passos de instalação que rodam igual em Windows, Mac e Linux.

O install.sh e o install.ps1 cuidam do que é do sistema (uv, FFmpeg, Deno,
Node.js) e chamam estes comandos para o resto:

  clipator preparar          baixa o modelo de transcrição, o de rosto e o Chrome do HyperFrames
  clipator mcp registrar     registra o MCP no Claude Code, no Codex e no OpenCode
  clipator desinstalar       desfaz tudo isso, sem tocar no workspace
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable

Log = Callable[[str], None]
SECAO_CODEX = "[mcp_servers.clipator]"


def executavel_clipator() -> str:
    """Caminho absoluto do `clipator` em uso (o MCP precisa dele, não do PATH do terminal)."""
    achado = shutil.which("clipator")
    if achado:
        return achado
    arg0 = Path(sys.argv[0])
    if arg0.name.startswith("clipator") and arg0.exists():
        return str(arg0.resolve())
    return "clipator"


# ---- preparar ---------------------------------------------------------------
def preparar(log: Log = print, whisper: bool = True, rosto: bool = True, navegador: bool = True,
             modelo: str = "auto", dispositivo: str = "auto", stickers: bool = True) -> list[str]:
    """Baixa o que o motor precisa para funcionar offline. Devolve os erros (vazio = tudo certo)."""
    erros: list[str] = []
    if stickers:
        from . import stickers as _stk

        log("Baixando os stickers do editor (Fluent Emoji, MIT)…")
        try:
            r = _stk.instalar(lambda f, m: None)
            erros += r["erros"]
            log(f"Stickers: {r['instalados']} de {r['total']} prontos em {r['pasta']}.")
        except Exception as exc:  # noqa: BLE001
            erros.append(f"stickers: {exc}")
    if whisper:
        from .transcribe import escolher_modelo

        modelo, dispositivo, _ = escolher_modelo(modelo, dispositivo)
        log(f"Baixando o modelo de transcrição '{modelo}' ({dispositivo})…")
        try:
            from faster_whisper import download_model

            download_model(modelo)  # mesmo cache que o WhisperModel usa na transcrição
        except Exception as exc:
            erros.append(f"modelo de transcrição: {exc}")
    if rosto:
        log("Baixando o modelo de detecção de rosto…")
        try:
            from .reframe import detector

            if detector().nome not in ("yunet", "mediapipe"):
                erros.append("detecção de rosto: YuNet e MediaPipe indisponíveis (o reenquadramento usa o OpenCV ou o centro)")
        except Exception as exc:
            erros.append(f"detecção de rosto: {exc}")
    if navegador:
        from . import hyperframes

        cmd = hyperframes.comando()
        if cmd:
            log("Preparando o Chrome do HyperFrames…")
            try:
                r = subprocess.run([*cmd, "browser", "ensure"], capture_output=True, text=True, timeout=900,
                                   env=hyperframes._env())
                if r.returncode != 0:
                    erros.append("Chrome do HyperFrames: " + (r.stderr or r.stdout).strip()[-300:])
            except Exception as exc:
                erros.append(f"Chrome do HyperFrames: {exc}")
        else:
            log("HyperFrames não instalado: os estilos animados vão usar a legenda simples.")
    return erros


# ---- MCP no Claude Code, no Codex e no OpenCode ------------------------------
def _config_codex() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml"


def _toml_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _sem_secao_codex(texto: str) -> str:
    """Tira a seção [mcp_servers.clipator] (e subtabelas dela) de um config.toml."""
    out, dentro = [], False
    for linha in texto.splitlines(keepends=True):
        cab = re.match(r"^\s*\[\s*([^\]]+?)\s*\]\s*$", linha)
        if cab:
            nome = cab.group(1).replace('"', "")
            dentro = nome == "mcp_servers.clipator" or nome.startswith("mcp_servers.clipator.")
        if not dentro:
            out.append(linha)
    return "".join(out)


def _args_mcp(workspace: str | None) -> list[str]:
    return ["-w", str(Path(workspace).expanduser().resolve()), "mcp"] if workspace else ["mcp"]


def registrar_codex(clipator: str | None = None, workspace: str | None = None) -> Path:
    cfg = _config_codex()
    cfg.parent.mkdir(parents=True, exist_ok=True)
    texto = cfg.read_text(encoding="utf-8") if cfg.exists() else ""
    texto = _sem_secao_codex(texto).rstrip()
    args = ", ".join(_toml_str(a) for a in _args_mcp(workspace))
    bloco = f"{SECAO_CODEX}\ncommand = {_toml_str(clipator or executavel_clipator())}\nargs = [{args}]\n"
    cfg.write_text((texto + "\n\n" if texto else "") + bloco, encoding="utf-8")
    return cfg


def remover_codex() -> bool:
    cfg = _config_codex()
    if not cfg.exists():
        return False
    antes = cfg.read_text(encoding="utf-8")
    depois = _sem_secao_codex(antes)
    if depois != antes:
        cfg.write_text(depois.rstrip() + "\n", encoding="utf-8")
        return True
    return False


def _claude() -> str | None:
    return shutil.which(os.environ.get("CLIPATOR_CLAUDE", "claude"))


def registrar_claude(clipator: str | None = None, workspace: str | None = None) -> bool:
    claude = _claude()
    if not claude:
        return False
    subprocess.run([claude, "mcp", "remove", "-s", "user", "clipator"], capture_output=True, text=True, timeout=60)
    r = subprocess.run([claude, "mcp", "add", "-s", "user", "clipator", "--", clipator or executavel_clipator(),
                        *_args_mcp(workspace)],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or "claude mcp add falhou")
    return True


def remover_claude() -> bool:
    claude = _claude()
    if not claude:
        return False
    r = subprocess.run([claude, "mcp", "remove", "-s", "user", "clipator"], capture_output=True, text=True, timeout=60)
    return r.returncode == 0


def _opencode() -> str | None:
    return shutil.which(os.environ.get("CLIPATOR_OPENCODE", "opencode"))


def _config_opencode() -> Path:
    """Arquivo global do OpenCode: OPENCODE_CONFIG_DIR já é a pasta; XDG_CONFIG_HOME ganha /opencode."""
    if os.environ.get("OPENCODE_CONFIG_DIR"):
        base = Path(os.environ["OPENCODE_CONFIG_DIR"]).expanduser()
    elif os.environ.get("XDG_CONFIG_HOME"):
        base = Path(os.environ["XDG_CONFIG_HOME"]).expanduser() / "opencode"
    else:
        base = Path.home() / ".config" / "opencode"
    for nome in ("opencode.json", "opencode.jsonc", ".opencode/opencode.json", ".opencode/opencode.jsonc"):
        candidato = base / nome
        if candidato.is_file():
            return candidato
    return base / "opencode.json"


def registrar_opencode(clipator: str | None = None, workspace: str | None = None) -> Path | None:
    exe = _opencode()
    if not exe:
        return None
    cmd = [exe, "mcp", "add", "--global", "clipator", "--", clipator or executavel_clipator(), *_args_mcp(workspace)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or "opencode mcp add falhou")
    return _config_opencode()


def _estado_json(texto: str, pos: int) -> tuple[int, bool]:
    """Profundidade antes de pos e se pos está fora de string/comentário (JSONC)."""
    nivel = 0
    i = 0
    while i < pos:
        c = texto[i]
        if c == '"':
            i += 1
            while i < len(texto):
                if texto[i] == "\\":
                    i += 2
                    continue
                if texto[i] == '"':
                    i += 1
                    break
                i += 1
            if i > pos:
                return nivel, False
            continue
        if texto.startswith("//", i):
            salto = texto.find("\n", i)
            fim = len(texto) if salto < 0 else salto + 1
            if pos < fim:
                return nivel, False
            i = fim
            continue
        if texto.startswith("/*", i):
            salto = texto.find("*/", i + 2)
            fim = len(texto) if salto < 0 else salto + 2
            if pos < fim:
                return nivel, False
            i = fim
            continue
        if c in "{[":
            nivel += 1
        elif c in "}]":
            nivel -= 1
        i += 1
    return nivel, True


def _fecha_objeto(texto: str, abertura: int, limite: int) -> int | None:
    """Posição depois do `}` que fecha o objeto aberto em abertura."""
    nivel = 0
    i = abertura
    while i < limite:
        c = texto[i]
        if c == '"':
            i += 1
            while i < limite:
                if texto[i] == "\\":
                    i += 2
                    continue
                if texto[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        if texto.startswith("//", i):
            salto = texto.find("\n", i, limite)
            i = limite if salto < 0 else salto + 1
            continue
        if texto.startswith("/*", i):
            salto = texto.find("*/", i + 2, limite)
            i = limite if salto < 0 else salto + 2
            continue
        if c == "{":
            nivel += 1
        elif c == "}":
            nivel -= 1
            if nivel == 0:
                return i + 1
        i += 1
    return None


def _objeto_jsonc(texto: str, chave: str, pai: tuple[int, int, int] | None = None) -> tuple[int, int, int] | None:
    """Acha filho direto: (início da chave, `{`, depois do `}`). Ignora strings e comentários."""
    if pai:
        inicio, fim = pai[1] + 1, pai[2] - 1
        esperado = _estado_json(texto, pai[1])[0] + 1
    else:
        inicio, fim = 0, len(texto)
        esperado = _estado_json(texto, 0)[0] + 1
    padrao = re.compile(r'"' + re.escape(chave) + r'"\s*:\s*\{')
    for m in padrao.finditer(texto, inicio, fim):
        nivel, seguro = _estado_json(texto, m.start())
        if not seguro or nivel != esperado:
            continue
        abertura = texto.index("{", m.end() - 1)
        fechamento = _fecha_objeto(texto, abertura, fim)
        if fechamento is not None:
            return m.start(), abertura, fechamento
    return None


# O OpenCode 2.x grava os servidores em `mcp.servers.<nome>` (`opencode mcp add`, conferido no
# código da v2.4.2); o 1.x usava `mcp.<nome>`. Os dois caminhos são conferidos e limpos.
_CAMINHOS_MCP_OPENCODE: tuple[tuple[str, ...], ...] = (("mcp",), ("mcp", "servers"))


def _pai_jsonc(texto: str, caminho: tuple[str, ...]) -> tuple[int, int, int] | None:
    pai: tuple[int, int, int] | None = None
    for parte in caminho:
        pai = _objeto_jsonc(texto, parte, pai)
        if pai is None:
            return None
    return pai


def mcp_opencode_registrado() -> bool:
    cfg = _config_opencode()
    if not cfg.is_file():
        return False
    texto = cfg.read_text(encoding="utf-8", errors="replace")
    for caminho in _CAMINHOS_MCP_OPENCODE:
        pai = _pai_jsonc(texto, caminho)
        if pai and _objeto_jsonc(texto, "clipator", pai):
            return True
    return False


def _remover_chave_jsonc(texto: str, chave: str, caminho: tuple[str, ...] = ()) -> str:
    """Tira uma entrada `{ ... }` de um caminho de JSON/JSONC, mantendo o resto do texto."""
    pai: tuple[int, int, int] | None = None
    for parte in caminho:
        pai = _objeto_jsonc(texto, parte, pai)
        if pai is None:
            return texto
    alvo = _objeto_jsonc(texto, chave, pai)
    if alvo is None:
        return texto
    ini, _, fim = alvo
    antes, depois = texto[:ini], texto[fim:]
    r = antes.rstrip()
    if r.endswith(","):
        corte = len(r) - 1
        antes = antes[:corte] + antes[corte + 1:]
    espacos = len(depois) - len(depois.lstrip())
    if depois.lstrip().startswith(","):
        depois = depois[:espacos] + depois[espacos + 1:]
    return antes + depois


def remover_opencode() -> bool:
    cfg = _config_opencode()
    if not cfg.is_file():
        return False
    antes = cfg.read_text(encoding="utf-8", errors="replace")
    depois = antes
    for caminho in _CAMINHOS_MCP_OPENCODE:
        depois = _remover_chave_jsonc(depois, "clipator", caminho)
    if depois == antes:
        return False
    cfg.with_name(cfg.name + ".bak-clipator").write_text(antes, encoding="utf-8")
    cfg.write_text(depois.rstrip() + "\n", encoding="utf-8")
    return True


def registrar_mcp(log: Log = print, workspace: str | None = None) -> list[str]:
    erros = []
    exe = executavel_clipator()
    try:
        if registrar_claude(exe, workspace):
            log("MCP registrado no Claude Code (escopo do usuário).")
        else:
            log("Claude Code não encontrado: pulei o registro nele.")
    except Exception as exc:
        erros.append(f"Claude Code: {exc}")
    if shutil.which(os.environ.get("CLIPATOR_CODEX", "codex")) or _config_codex().parent.exists():
        try:
            log(f"MCP registrado no Codex em {registrar_codex(exe, workspace)}.")
        except Exception as exc:
            erros.append(f"Codex: {exc}")
    else:
        log("Codex não encontrado: pulei o registro nele.")
    if _opencode():
        try:
            cfg = registrar_opencode(exe, workspace)
            log(f"MCP registrado no OpenCode em {cfg}.")
        except Exception as exc:
            erros.append(f"OpenCode: {exc}")
    else:
        log("OpenCode não encontrado: pulei o registro nele.")
    return erros


def remover_mcp(log: Log = print) -> None:
    if remover_claude():
        log("MCP removido do Claude Code.")
    if remover_codex():
        log("MCP removido do Codex.")
    if remover_opencode():
        log("MCP removido do OpenCode.")


# ---- desinstalar --------------------------------------------------------------
def desinstalar(log: Log = print, apagar_modelos: bool = False) -> None:
    """Remove registros e componentes do Clipator. O workspace (vídeos, canais, clips) fica."""
    remover_mcp(log)
    base = Path.home() / ".clipator"
    alvos = [base / "hyperframes", base / "node"]
    if apagar_modelos:
        alvos.append(base / "modelos")
    for p in alvos:
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
            log(f"Removido: {p}")
    log("Para tirar o próprio comando: uv tool uninstall clipator")
    log("Seu workspace e as skills em ~/.clipator/skills ficaram onde estavam.")
