import { useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage, request } from './api'
import {
  Badge, Button, Empty, Icon, ResourceState, SectionHead, Skeleton, formatTime, useResource,
} from './ui'

const prefix = '/api/v1/admin/moderation'

type Sensitivity = {
  id: string
  name: string
  description: string
  offensiveThreshold: number
  hateThreshold: number
}

type ModModel = {
  id: string
  name: string
  repo?: string | null
  version: string | null
  status: string
  artifactsReady: boolean
  importedAt?: string | null
}

type ModelsPayload = {
  activeModelId: string | null
  activeModel: ModModel | null
  runtime?: { torchInstalled: boolean; cudaAvailable: boolean; device: string }
  sensitivity: Sensitivity
  sensitivityPresets: Sensitivity[]
  models: ModModel[]
}

type Prediction = {
  modelId: string
  modelName: string
  modelVersion: string
  label: number
  labelName: 'CLEAN' | 'OFFENSIVE' | 'HATE'
  confidence: number
  probabilities: { CLEAN: number; OFFENSIVE: number; HATE: number }
  inferenceMs: number
  sensitivity: string
}

const pct = (v: number) => `${(v * 100).toLocaleString('vi-VN', { maximumFractionDigits: 1 })}%`

const labelBadge = (name: string) => {
  if (name === 'HATE') return { text: 'Thù địch (HATE) — Sẽ tự động ẩn', tone: 'danger' }
  if (name === 'OFFENSIVE') return { text: 'Xúc phạm (OFFENSIVE) — Sẽ tự động ẩn', tone: 'danger' }
  return { text: 'An toàn (CLEAN) — Hiển thị bình thường', tone: 'positive' }
}

export default function ModerationModels() {
  const resource = useResource<ModelsPayload>(`${prefix}/models`)
  const data = resource.data

  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  // Import from Hugging Face
  const [repo, setRepo] = useState('')
  const [modelName, setModelName] = useState('')

  // Live test
  const [sampleText, setSampleText] = useState('')
  const [prediction, setPrediction] = useState<Prediction | null>(null)

  async function importFromHf(event: FormEvent) {
    event.preventDefault()
    if (busy || !repo.trim()) return
    setBusy('Đang tải mô hình từ Hugging Face về ổ đĩa (chỉ tải 1 lần)…')
    setError('')
    setNotice('')
    try {
      const added = await request<ModModel>(`${prefix}/models/import`, {
        method: 'POST',
        body: JSON.stringify({ repo: repo.trim(), name: modelName.trim() || null }),
      })
      setRepo('')
      setModelName('')
      setNotice(`Đã tải xong mô hình “${added.name}” về ổ đĩa. Bấm Áp dụng để đưa vào vận hành.`)
      resource.refresh()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  async function activateModel(modelId: string, name: string) {
    if (busy) return
    setBusy(`Đang nạp “${name}” vào bộ nhớ…`)
    setError('')
    setNotice('')
    try {
      await request(`${prefix}/models/activate`, {
        method: 'POST',
        body: JSON.stringify({ modelId }),
      })
      setPrediction(null)
      setNotice(`Đã áp dụng mô hình “${name}” vào hệ thống vận hành.`)
      resource.refresh()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  async function deleteModel(modelId: string, name: string) {
    if (busy) return
    setBusy(`Đang xóa mô hình “${name}”…`)
    setError('')
    setNotice('')
    try {
      await request(`${prefix}/models/${encodeURIComponent(modelId)}`, { method: 'DELETE' })
      setPrediction(null)
      setNotice(`Đã xóa mô hình “${name}”.`)
      resource.refresh()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  async function changeSensitivity(presetId: string) {
    if (busy) return
    setBusy('Đang cập nhật độ nhạy kiểm duyệt…')
    setError('')
    setNotice('')
    try {
      await request(`${prefix}/settings/sensitivity`, {
        method: 'POST',
        body: JSON.stringify({ sensitivity: presetId }),
      })
      setPrediction(null)
      setNotice('Đã cập nhật mức độ nhạy kiểm duyệt.')
      resource.refresh()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  async function runTest(event: FormEvent) {
    event.preventDefault()
    if (busy || !sampleText.trim()) return
    setBusy('Đang kiểm tra văn bản…')
    setError('')
    try {
      const result = await request<Prediction>(`${prefix}/predict`, {
        method: 'POST',
        body: JSON.stringify({ text: sampleText }),
      })
      setPrediction(result)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  const active = data?.activeModel ?? null

  return <>
    <div className="page-intro">
      <div>
        <h2>Mô hình kiểm duyệt nội dung (HATE / OFFENSIVE)</h2>
        <p>Nạp mô hình từ link Hugging Face (lưu sẵn trên ổ đĩa, chỉ tải 1 lần), thử kiểm tra câu và áp dụng vào hệ thống vận hành.</p>
      </div>
      <Button onClick={resource.refresh} disabled={resource.loading || Boolean(busy)}>Làm mới</Button>
    </div>

    {(busy || notice || error) && <div className={`notice-toast ${error ? 'danger-text' : ''}`}>
      <p role={error ? 'alert' : 'status'}>{busy || error || notice}</p>
      {!busy && <Button variant="ghost" icon="x" aria-label="Đóng thông báo" onClick={() => { setNotice(''); setError('') }} />}
    </div>}

    <ResourceState {...resource} label="Đang tải dịch vụ kiểm duyệt" skeleton={<div className="panel skeleton-stack">
      <Skeleton width={200} height={20} /><Skeleton width="70%" /><Skeleton height={120} />
    </div>} />

    {data && <>
      <div className="grid-2 equal">
        <section className="panel model-current">
          <SectionHead
            title="Mô hình kiểm duyệt đang hoạt động"
            action={<Badge tone={active ? 'positive' : 'danger'}>{active ? 'Đang hoạt động' : 'Chưa kích hoạt'}</Badge>}
          />
          {active ? <>
            <div className="model-heading"><span className="kpi-icon"><Icon name="shield" /></span><h3>{active.name}</h3></div>
            <p className="model-metadata">
              {active.repo && <span>Nguồn <strong>{active.repo}</strong></span>}
              {data.runtime && <span>Thiết bị <strong>{data.runtime.device}</strong></span>}
            </p>
            <div className="sensitivity-group">
              <p className="muted">Mức độ nhạy khi tự động ẩn bài/bình luận:</p>
              <div className="sensitivity-options">
                {data.sensitivityPresets.map(preset => (
                  <button key={preset.id} type="button"
                    className={`sensitivity-card ${data.sensitivity.id === preset.id ? 'active' : ''}`}
                    disabled={Boolean(busy)}
                    onClick={() => void changeSensitivity(preset.id)}>
                    <strong>{preset.name}</strong>
                    <small>{preset.description}</small>
                  </button>
                ))}
              </div>
            </div>
          </> : <Empty icon="shield" title="Chưa có mô hình nào đang chạy"
            text="Hãy dán link Hugging Face ở khung bên dưới để tải mô hình, rồi bấm Áp dụng." />}
        </section>

        <section className="panel model-predict">
          <SectionHead title="Thử kiểm tra câu bất kỳ" subtitle="Kiểm tra xem mô hình hiện tại sẽ cho hiển thị hay tự động ẩn câu này." />
          <form className="admin-model-form" onSubmit={runTest}>
            <label className="template-field">
              Nhập câu hoặc bình luận muốn thử
              <textarea rows={3} maxLength={5000} value={sampleText} disabled={!active || Boolean(busy)}
                placeholder="Ví dụ: Hôm nay trời đẹp quá! hoặc một câu có từ ngữ xúc phạm…"
                onChange={e => { setSampleText(e.target.value); setPrediction(null) }} />
            </label>
            <Button type="submit" variant="primary" disabled={!active || Boolean(busy) || !sampleText.trim()}>
              Kiểm tra ngay
            </Button>
          </form>
          {prediction && <div className="moderation-test-result">
            <div className="moderation-meta-row">
              <Badge tone={labelBadge(prediction.labelName).tone}>{labelBadge(prediction.labelName).text}</Badge>
              <small className="muted">{prediction.inferenceMs.toFixed(1)} ms</small>
            </div>
            <div className="prob-bars">
              {([
                ['An toàn (CLEAN)', prediction.probabilities.CLEAN, 'clean'],
                ['Xúc phạm (OFFENSIVE)', prediction.probabilities.OFFENSIVE, 'offensive'],
                ['Thù địch (HATE)', prediction.probabilities.HATE, 'hate'],
              ] as const).map(([label, score, cls]) => (
                <div className="prob-row" key={cls}>
                  <span>{label}</span>
                  <div className="prob-track"><i className={`prob-fill ${cls}`} style={{ width: `${Math.round(score * 100)}%` }} /></div>
                  <strong>{pct(score)}</strong>
                </div>
              ))}
            </div>
          </div>}
        </section>
      </div>

      <section className="panel">
        <SectionHead
          title="Nạp mô hình từ Hugging Face"
          subtitle="Dán link repo Hugging Face đã huấn luyện phân loại 3 nhãn (CLEAN / OFFENSIVE / HATE). Hệ thống tải về ổ đĩa 1 lần và giữ lại cho các lần chạy sau."
        />
        {data.runtime && (
          <p className="muted" style={{ marginBottom: 12, whiteSpace: 'normal' }}>
            Môi trường chạy: <strong>{data.runtime.device}</strong> · PyTorch &amp; Transformers:{' '}
            <strong>{data.runtime.torchInstalled ? 'Đã sẵn sàng' : 'Chưa cài đặt trong .venv'}</strong>
          </p>
        )}
        <form className="hf-import-form" onSubmit={importFromHf}>
          <label className="template-field">
            Link Hugging Face hoặc Repo ID
            <input type="text" required value={repo} disabled={Boolean(busy)}
              placeholder="Ví dụ: https://huggingface.co/ten-user/ten-model hoặc ten-user/ten-model"
              onChange={e => setRepo(e.target.value)} />
          </label>
          <label className="template-field">
            Tên hiển thị (không bắt buộc)
            <input type="text" maxLength={80} value={modelName} disabled={Boolean(busy)}
              placeholder="Ví dụ: ViSoBERT Kiểm duyệt v1"
              onChange={e => setModelName(e.target.value)} />
          </label>
          <Button type="submit" variant="primary" disabled={Boolean(busy) || !repo.trim()}>
            Tải &amp; Thêm mô hình
          </Button>
        </form>
      </section>

      <section className="panel">
        <SectionHead title="Danh sách mô hình đã nạp" subtitle="Các mô hình đã lưu sẵn trên ổ đĩa, sẵn sàng nạp vào RAM/VRAM để vận hành." />
        {data.models.length > 0 ? <div className="model-grid">
          {data.models.map(model => {
            const isSelected = model.status === 'ACTIVE'
            return <article className={`model-card${isSelected ? ' model-card-active' : ''}`} key={model.id}>
              <div className="model-card-header">
                <span className="kpi-icon"><Icon name="shield" /></span>
                <Badge tone={isSelected ? 'positive' : 'neutral'}>
                  {isSelected ? 'Đang vận hành' : 'Sẵn sàng trên ổ đĩa'}
                </Badge>
              </div>
              <h3>{model.name}</h3>
              <p className="model-metadata">
                {model.repo && <span>Repo: <a href={`https://huggingface.co/${model.repo}`} target="_blank" rel="noreferrer">{model.repo}</a></span>}
                {model.importedAt && <span>Tải lúc {formatTime(model.importedAt)}</span>}
              </p>
              <div className="toolbar" style={{ marginTop: 'auto' }}>
                <Button variant={isSelected ? 'secondary' : 'primary'}
                  disabled={isSelected || Boolean(busy)}
                  onClick={() => void activateModel(model.id, model.name)}>
                  {isSelected ? 'Đang vận hành' : 'Áp dụng'}
                </Button>
                <Button variant="ghost" disabled={Boolean(busy)}
                  onClick={() => void deleteModel(model.id, model.name)}>
                  Xóa
                </Button>
              </div>
            </article>
          })}
        </div> : <Empty icon="shield" title="Chưa có mô hình nào được nạp"
          text="Dán link Hugging Face ở khung phía trên để tải mô hình kiểm duyệt đầu tiên về máy." />}
      </section>
    </>}
  </>
}
