"""IA opcional: Claude Code, Codex e OpenCode, usando o login do usuário.

A IA só recebe texto e devolve JSON validado por schema. Nenhum vídeo ou áudio
sai da máquina.
"""

from .adapter import AdapterIA, ClaudeCLI, CodexCLI, ErroIA, OpenCodeCLI, adaptador, detectar_agentes

__all__ = ["AdapterIA", "ClaudeCLI", "CodexCLI", "ErroIA", "OpenCodeCLI", "adaptador", "detectar_agentes"]
