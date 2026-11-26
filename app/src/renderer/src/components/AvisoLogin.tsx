import { useState } from 'react'
import type { Api, Job } from '../api'
import { useT } from '../i18n'
import { AGENTES_IA, NOMES_AGENTES_CURTOS, type AgenteIA } from '../ponte'

const NOMES: Record<string, string> = NOMES_AGENTES_CURTOS

// Job parado porque a IA perdeu o login: entrar de novo (e o job segue por ela) ou usar a outra IA.
export function AvisoLogin({ api, job }: { api: Api; job: Job }): React.JSX.Element | null {
  const t = useT()
  const [msg, setMsg] = useState('')
  if (!job.aguardando?.startsWith('login_')) return null
  const ia = job.aguardando.slice('login_'.length) as AgenteIA
  const outra = AGENTES_IA.find((a) => a !== ia) ?? 'claude'

  const entrar = async (): Promise<void> => {
    try {
      await api.post(`/api/agentes/${ia}/login`)
      setMsg(ia === 'opencode' ? t.loginOpenCodeDica : t.loginAberto(NOMES[ia] ?? ia))
    } catch (e) {
      const erro = e instanceof Error ? e.message : String(e)
      setMsg(ia === 'opencode' ? `${t.loginOpenCodeDica} ${erro}` : erro)
    }
  }

  return (
    <div className="aviso-login" onClick={(e) => e.stopPropagation()}>
      <span>{t.aguardandoLogin(NOMES[ia] ?? ia)}</span>
      <div className="linha">
        <button className="primario" onClick={() => void entrar()}>{t.entrarNo(NOMES[ia] ?? ia)}</button>
        <button onClick={() => void api.post(`/api/jobs/${job.id}/usar-outra-ia`)}>{t.usarOutraIa(NOMES[outra])}</button>
      </div>
      {msg && <span className="dica">{msg}</span>}
    </div>
  )
}
