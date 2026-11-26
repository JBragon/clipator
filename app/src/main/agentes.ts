// Definições compartilhadas das três CLIs aceitas no app. Fica sem dependência de node-pty
// para poder ser testada direto.

export type Agente = 'claude' | 'codex' | 'opencode'

export const AGENTES: readonly Agente[] = ['claude', 'codex', 'opencode']

export function nomeAgente(agente: Agente): string {
  if (agente === 'claude') return 'Claude Code'
  if (agente === 'codex') return 'Codex'
  return 'OpenCode'
}

// Claude e Codex seguem edicao_ia.comando no motor. OpenCode segue o comando raiz da CLI:
// `opencode --prompt <frase>` e `opencode --continue --prompt <frase>`. Nunca `opencode run`.
export function argumentos(agente: Agente, modo: 'abrir' | 'continuar', frase: string): string[] {
  if (agente === 'claude') return modo === 'continuar' ? ['--continue', frase] : [frase]
  if (agente === 'codex') return modo === 'continuar' ? ['resume', '--last', frase] : [frase]
  return modo === 'continuar' ? ['--continue', '--prompt', frase] : ['--prompt', frase]
}
