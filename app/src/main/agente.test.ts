import { test } from 'node:test'
import assert from 'node:assert/strict'
import { AGENTES, argumentos, nomeAgente } from './agentes.ts'
import { METODO_PERMISSAO_ACP, respostaPermissaoAcp } from './acp.ts'

test('OpenCode abre e continua com as flags do comando raiz', () => {
  assert.deepEqual(argumentos('opencode', 'abrir', 'leia pedido.md'), ['--prompt', 'leia pedido.md'])
  assert.deepEqual(argumentos('opencode', 'continuar', 'leia pedido.md'), ['--continue', '--prompt', 'leia pedido.md'])
})

test('Claude e Codex mantêm os comandos atuais', () => {
  assert.deepEqual(argumentos('claude', 'abrir', 'pedido'), ['pedido'])
  assert.deepEqual(argumentos('claude', 'continuar', 'pedido'), ['--continue', 'pedido'])
  assert.deepEqual(argumentos('codex', 'abrir', 'pedido'), ['pedido'])
  assert.deepEqual(argumentos('codex', 'continuar', 'pedido'), ['resume', '--last', 'pedido'])
})

test('a lista e os nomes incluem OpenCode', () => {
  assert.deepEqual([...AGENTES], ['claude', 'codex', 'opencode'])
  assert.equal(nomeAgente('opencode'), 'OpenCode')
})

test('permissão ACP usa o método e o formato da especificação', () => {
  assert.equal(METODO_PERMISSAO_ACP, 'session/request_permission')
  const opcoes = [
    { optionId: 'allow-once', name: 'Allow once', kind: 'allow_once' },
    { optionId: 'allow-always', name: 'Allow always', kind: 'allow_always' },
    { optionId: 'reject-once', name: 'Reject', kind: 'reject_once' }
  ]
  assert.deepEqual(respostaPermissaoAcp(opcoes, 'sim'), { outcome: { outcome: 'selected', optionId: 'allow-once' } })
  assert.deepEqual(respostaPermissaoAcp(opcoes, 'sempre'), { outcome: { outcome: 'selected', optionId: 'allow-always' } })
  assert.deepEqual(respostaPermissaoAcp(opcoes, 'nao'), { outcome: { outcome: 'selected', optionId: 'reject-once' } })
  assert.deepEqual(respostaPermissaoAcp([], 'sim'), { outcome: { outcome: 'cancelled' } })
})
