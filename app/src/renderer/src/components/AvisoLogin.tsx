import { useEffect, useState } from 'react'
import type { Api, Job } from '../api'
import { useT } from '../i18n'
import { AGENTES_IA, NOMES_AGENTES_CURTOS, type AgenteIA } from '../ponte'

const NOMES: Record<string, string> = NOMES_AGENTES_CURTOS

// Job parado porque a IA perdeu o login. O motor não troca de IA sozinho: o usuário entra de novo
// (e o job segue por ela) ou escolhe aqui qual das outras IAs instaladas usar.
export function AvisoLogin({ api, job }: { api: Api; job: Job }): React.JSX.Element | null {
  const t = useT()
  const [msg, setMsg] = useState('')
  const [instaladas, setInstaladas] = useState<AgenteIA[] | null>(null)
  const esperando = job.aguardando?.startsWith('login_') ?? false
  const ia = (esperando ? job.aguardando!.slice('login_'.length) : '') as AgenteIA

  useEffect(() => {
    if (!esperando) return
    let vivo = true
    api.get<Record<string, { instalado: boolean }>>('/api/agentes').then(
      (d) => vivo && setInstaladas(AGENTES_IA.filter((a) => d[a]?.instalado)),
      () => vivo && setInstaladas([])
    )
    return () => {
      vivo = false
    }
  }, [api, esperando])

  if (!esperando) return null
  const outras = (instaladas ?? []).filter((a) => a !== ia)

  const entrar = async (): Promise<void> => {
    try {
      await api.post(`/api/agentes/${ia}/login`)
      setMsg(ia === 'opencode' ? t.loginOpenCodeDica : t.loginAberto(NOMES[ia] ?? ia))
    } catch (e) {
      const erro = e instanceof Error ? e.message : String(e)
      setMsg(ia === 'opencode' ? `${t.loginOpenCodeDica} ${erro}` : erro)
    }
  }

  const usar = async (outra: AgenteIA): Promise<void> => {
    try {
      await api.post(`/api/jobs/${job.id}/usar-outra-ia`, {}, { agente: outra })
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e))
    }
  }

  return (
    <div className="aviso-login" onClick={(e) => e.stopPropagation()}>
      <span>{t.aguardandoLogin(NOMES[ia] ?? ia)}</span>
      <div className="linha">
        <button className="primario" onClick={() => void entrar()}>{t.entrarNo(NOMES[ia] ?? ia)}</button>
        {outras.map((outra) => (
          <button key={outra} onClick={() => void usar(outra)}>{t.usarOutraIa(NOMES[outra])}</button>
        ))}
      </div>
      {instaladas !== null && outras.length === 0 && <span className="dica">{t.semOutraIa}</span>}
      {msg && <span className="dica">{msg}</span>}
    </div>
  )
}
