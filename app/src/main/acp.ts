// Regras puras do Agent Client Protocol usadas pela conversa com o OpenCode.
// Separadas de chat.ts para os testes Node não precisarem carregar o processo filho.

export type DecisaoAcp = 'sim' | 'nao' | 'sempre'

export const METODO_PERMISSAO_ACP = 'session/request_permission'

export type RespostaPermissaoAcp = {
  outcome: { outcome: 'selected'; optionId: string } | { outcome: 'cancelled' }
}

export function respostaPermissaoAcp(opcoes: Record<string, any>[], d: DecisaoAcp): RespostaPermissaoAcp {
  const escolher = (tipos: string[]): string => {
    const op = opcoes.find((o) => tipos.includes(String(o?.kind ?? '')))
      ?? opcoes.find((o) => tipos.some((k) => String(o?.optionId ?? o?.name ?? '').includes(k.replace('_', '-'))))
    return String(op?.optionId ?? '')
  }
  const optionId = d === 'nao' ? escolher(['reject_once', 'reject_always'])
    : d === 'sempre' ? escolher(['allow_always'])
      : escolher(['allow_once'])
  return { outcome: optionId ? { outcome: 'selected', optionId } : { outcome: 'cancelled' } }
}
