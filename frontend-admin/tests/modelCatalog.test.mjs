import assert from 'node:assert/strict'
import test from 'node:test'
import { modelCatalog } from '../src/modelCatalog.ts'

const blank = { id: 'empty', status: 'NOT_INSTALLED', artifactsReady: false, detail: 'Thiếu file manifest.json' }

test('models without artifacts stay out of the card grid and default missing manifests stay quiet', () => {
  const available = { id: 'ready', status: 'AVAILABLE', artifactsReady: true, detail: null }
  const active = { ...available, id: 'active', status: 'ACTIVE' }
  const runtimeError = { ...available, id: 'runtime-error', status: 'ERROR', detail: 'Không nạp được mô hình' }
  const incomplete = { ...blank, id: 'incomplete', detail: 'Thiếu file model.onnx' }
  const tokenizer = { ...blank, id: 'tokenizer', detail: 'Thiếu dữ liệu vocabulary/tokenizer' }
  const invalid = { ...blank, id: 'invalid', status: 'ERROR', detail: 'Artifact không hợp lệ' }
  const installing = { ...blank, id: 'loading', status: 'LOADING' }

  assert.deepEqual(modelCatalog([blank, available, active, runtimeError, incomplete, tokenizer, invalid, installing]), {
    cards: [available, active, runtimeError],
    diagnostics: [incomplete, tokenizer, invalid, installing],
  })
  assert.deepEqual(modelCatalog([blank, { ...blank, detail: null }]), { cards: [], diagnostics: [] })
})
