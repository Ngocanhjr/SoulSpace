import { useEffect, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { errorMessage, request } from './api'
import {
  Badge, Button, Empty, Icon, ResourceState, SectionHead, Skeleton, formatNumber, formatTime, useResource,
} from './ui'

const prefix = '/api/v1/admin/moderation'

type Sensitivity = {
  id: string
  name: string
  description: string
  offensiveThreshold: number
  hateThreshold: number
}

type TrainingPreset = {
  id: string
  name: string
  epochs: number
  learningRate: number
  batchSize: number
  description: string
}

type Architecture = {
  id: string
  baseModel: string
  name: string
  shortName: string
  description: string
  estimatedTime: string
  trainable: boolean
  recommended: boolean
  needsWordSegmentation?: boolean
}

type Metrics = {
  accuracy: number
  macroF1: number
  cleanF1: number
  offensiveF1: number
  hateF1: number
  toxicRecall: number
  falsePositiveRate: number
  trainSamples: number
  valSamples: number
  feedbackSamples: number
  durationSeconds: number
}

type ModModel = {
  id: string
  name: string
  architecture: string
  architectureName?: string
  version: string | null
  status: string
  artifactsReady: boolean
  pretrainedSlot?: boolean
  description?: string
  detail?: string | null
  trainedAt: string | null
  metrics: Metrics | null
}

type ModelsPayload = {
  activeModelId: string | null
  activeModel: ModModel | null
  runtime?: { torchInstalled: boolean; cudaAvailable: boolean; device: string }
  sensitivity: Sensitivity
  sensitivityPresets: Sensitivity[]
  trainingPresets?: TrainingPreset[]
  architectures: Architecture[]
  dataset: {
    available: boolean
    trainRows: number
    validationRows: number
    labelCounts: { CLEAN: number; OFFENSIVE: number; HATE: number }
  }
  models: ModModel[]
  feedbackSamplesCount: number
}

type TrainJob = {
  jobId: string
  modelId: string
  modelName: string
  architecture: string
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED'
  stage: string
  progress: number
  startedAt: string
  finishedAt: string | null
  error: string | null
  metrics: Metrics | null
  trainSamples: number
  valSamples: number
  feedbackSamples: number
  autoActivated: boolean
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

  // Step 1-2-3 No-code trainer state
  const [architecture, setArchitecture] = useState('visobert')
  const [trainingPreset, setTrainingPreset] = useState('STANDARD')
  const [displayName, setDisplayName] = useState('')
  const [useDefaultDataset, setUseDefaultDataset] = useState(true)
  const [includeFeedback, setIncludeFeedback] = useState(true)
  const [autoActivate, setAutoActivate] = useState(true)
  const [extraCsv, setExtraCsv] = useState('')
  const [csvFileName, setCsvFileName] = useState('')
  const [job, setJob] = useState<TrainJob | null>(null)

  // Live playground test state
  const [sampleText, setSampleText] = useState('')
  const [prediction, setPrediction] = useState<Prediction | null>(null)

  // Poll running training job every 1s
  useEffect(() => {
    if (!job || (job.status !== 'QUEUED' && job.status !== 'RUNNING')) return
    const timer = window.setInterval(async () => {
      try {
        const updated = await request<TrainJob>(`${prefix}/train/jobs/${job.jobId}`)
        setJob(updated)
        if (updated.status === 'COMPLETED') {
          setNotice(
            updated.autoActivated
              ? `Huấn luyện xong và đã tự động áp dụng mô hình “${updated.modelName}”.`
              : `Huấn luyện xong mô hình “${updated.modelName}”. Bạn có thể bấm Áp dụng ngay bên dưới.`,
          )
          resource.refresh()
        } else if (updated.status === 'FAILED') {
          setError(updated.error || 'Huấn luyện thất bại.')
        }
      } catch (err) {
        setError(errorMessage(err))
      }
    }, 1000)
    return () => window.clearInterval(timer)
  }, [job, resource])

  async function handleCsvUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file) {
      setExtraCsv('')
      setCsvFileName('')
      return
    }
    const text = await file.text()
    setExtraCsv(text)
    setCsvFileName(`${file.name} (${formatNumber(Math.max(0, text.trim().split('\n').length - 1))} dòng)`)
  }

  async function startTraining(event: FormEvent) {
    event.preventDefault()
    if (busy || (job && (job.status === 'QUEUED' || job.status === 'RUNNING'))) return
    setBusy('Đang gửi yêu cầu huấn luyện…')
    setError('')
    setNotice('')
    try {
      const created = await request<TrainJob>(`${prefix}/train`, {
        method: 'POST',
        body: JSON.stringify({
          architecture,
          trainingPreset,
          displayName: displayName.trim() || null,
          useDefaultDataset,
          includeFeedback,
          extraCsv: extraCsv || null,
          autoActivate,
        }),
      })
      setJob(created)
      setDisplayName('')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  async function activateModel(modelId: string, modelName: string) {
    if (busy) return
    setBusy(`Đang kích hoạt ${modelName}…`)
    setError('')
    setNotice('')
    try {
      await request(`${prefix}/models/activate`, {
        method: 'POST',
        body: JSON.stringify({ modelId }),
      })
      setPrediction(null)
      setNotice(`Đã kích hoạt mô hình kiểm duyệt “${modelName}”.`)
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

  const isTraining = Boolean(job && (job.status === 'QUEUED' || job.status === 'RUNNING'))
  const active = data?.activeModel ?? null

  return <>
    <div className="page-intro">
      <div>
        <h2>Kiểm duyệt nội dung & Huấn luyện mô hình</h2>
        <p>Chọn mô hình phát hiện bình luận/bài viết HATE & OFFENSIVE hoặc tự huấn luyện mô hình mới chỉ với 3 bước — không cần kiến thức lập trình AI.</p>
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
      {/* 1. Mô hình đang vận hành + Độ nhạy */}
      <div className="grid-2 equal">
        <section className="panel model-current">
          <SectionHead
            title="Mô hình kiểm duyệt đang hoạt động"
            action={<Badge tone={active ? 'positive' : 'danger'}>{active ? 'Đang hoạt động' : 'Chưa kích hoạt'}</Badge>}
          />
          {active ? <>
            <div className="model-heading"><span className="kpi-icon"><Icon name="shield" /></span><h3>{active.name}</h3></div>
            <p className="model-metadata">
              {active.version && <span>Phiên bản <strong>{active.version}</strong></span>}
              {active.metrics && <>
                <span>Điểm tổng thể (F1): <strong>{pct(active.metrics.macroF1)}</strong></span>
                <span>Bắt đúng vi phạm: <strong>{pct(active.metrics.toxicRecall)}</strong></span>
                <span>Báo nhầm: <strong>{pct(active.metrics.falsePositiveRate)}</strong></span>
              </>}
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
            text="Hãy bấm Bắt đầu huấn luyện ở khung 3 bước bên dưới (~10 giây) để tạo mô hình kiểm duyệt đầu tiên." />}
        </section>

        {/* Thử kiểm tra câu bất kỳ */}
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

      {/* 2. Trình hướng dẫn Huấn luyện 3 bước không cần code */}
      <section className="panel trainer-panel">
        <SectionHead
          title="Huấn luyện mô hình mới tại trình duyệt (3 bước đơn giản)"
          subtitle="Hệ thống tự lo toàn bộ bước làm sạch văn bản, chia tập kiểm thử và đánh giá kết quả."
        />
        <form className="trainer-steps" onSubmit={startTraining}>
          <div className="trainer-step">
            <div className="step-badge">1</div>
            <div className="step-body">
              <h3>Chọn dữ liệu để mô hình học</h3>
              <label className="check-row">
                <input type="checkbox" checked={useDefaultDataset} disabled={isTraining}
                  onChange={e => setUseDefaultDataset(e.target.checked)} />
                <span>
                  <strong>Dùng bộ dữ liệu tiếng Việt chuẩn của SoulSpace (ViHSD)</strong>
                  {data.dataset.available && (
                    <small className="muted"> · {formatNumber(data.dataset.trainRows)} mẫu huấn luyện ({formatNumber(data.dataset.labelCounts.CLEAN)} an toàn, {formatNumber(data.dataset.labelCounts.OFFENSIVE)} xúc phạm, {formatNumber(data.dataset.labelCounts.HATE)} thù địch)</small>
                  )}
                </span>
              </label>
              <label className="check-row">
                <input type="checkbox" checked={includeFeedback} disabled={isTraining}
                  onChange={e => setIncludeFeedback(e.target.checked)} />
                <span>
                  <strong>Gộp thêm các ca Admin đã duyệt (Active Learning)</strong>
                  <small className="muted"> · Hiện có {formatNumber(data.feedbackSamplesCount)} mẫu đã duyệt từ Trung tâm kiểm duyệt</small>
                </span>
              </label>
              <div className="csv-upload-row">
                <label className="btn btn-secondary">
                  Tải thêm file .CSV (không bắt buộc)
                  <input type="file" accept=".csv,text/csv" hidden disabled={isTraining} onChange={handleCsvUpload} />
                </label>
                {csvFileName
                  ? <small className="muted">Đã chọn: <strong>{csvFileName}</strong></small>
                  : <small className="muted">Cần 2 cột: <code>free_text</code> và <code>label_id</code> (0 = An toàn, 1 = Xúc phạm, 2 = Thù địch)</small>}
              </div>
            </div>
          </div>

          <div className="trainer-step">
            <div className="step-badge">2</div>
            <div className="step-body">
              <h3>Chọn mô hình Deep Learning / LLM & chế độ học</h3>
              {data.runtime && (
                <p className="muted">
                  Môi trường chạy: <strong>{data.runtime.device}</strong> · PyTorch & Transformers:{' '}
                  <strong>{data.runtime.torchInstalled ? 'Đã sẵn sàng' : 'Chưa cài đặt (cần cài torch + transformers để fine-tune/nạp checkpoint)'}</strong>
                </p>
              )}
              <div className="arch-grid">
                {data.architectures.map(arch => (
                  <button key={arch.id} type="button" disabled={isTraining || !arch.trainable}
                    className={`arch-card ${architecture === arch.id ? 'active' : ''}`}
                    onClick={() => arch.trainable && setArchitecture(arch.id)}>
                    <div className="model-card-header">
                      <strong>{arch.name}</strong>
                      {arch.recommended && <Badge tone="positive">Khuyên dùng</Badge>}
                      {!arch.trainable && <Badge>Chỉ suy luận</Badge>}
                    </div>
                    <p>{arch.description}</p>
                    <small className="muted">{arch.estimatedTime}</small>
                  </button>
                ))}
              </div>
              {data.trainingPresets && data.trainingPresets.length > 0 && (
                <div className="sensitivity-group">
                  <p className="muted">Mức độ huấn luyện (không cần tự chỉnh thông số kỹ thuật):</p>
                  <div className="sensitivity-options">
                    {data.trainingPresets.map(preset => (
                      <button key={preset.id} type="button" disabled={isTraining}
                        className={`sensitivity-card ${trainingPreset === preset.id ? 'active' : ''}`}
                        onClick={() => setTrainingPreset(preset.id)}>
                        <strong>{preset.name}</strong>
                        <small>{preset.description}</small>
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div className="trainer-options-row">
                <label className="template-field">
                  Đặt tên dễ nhớ cho mô hình (không bắt buộc)
                  <input type="text" maxLength={80} value={displayName} disabled={isTraining}
                    placeholder="Ví dụ: ViSoBERT tháng 12"
                    onChange={e => setDisplayName(e.target.value)} />
                </label>
                <label className="check-row">
                  <input type="checkbox" checked={autoActivate} disabled={isTraining}
                    onChange={e => setAutoActivate(e.target.checked)} />
                  <span>Tự động áp dụng ngay sau khi huấn luyện xong</span>
                </label>
              </div>
            </div>
          </div>

          <div className="trainer-step">
            <div className="step-badge">3</div>
            <div className="step-body">
              <h3>Bắt đầu huấn luyện & xem kết quả</h3>
              <div className="toolbar">
                <Button type="submit" variant="primary"
                  disabled={isTraining || Boolean(busy) || (!useDefaultDataset && !extraCsv)}>
                  {isTraining ? 'Đang huấn luyện…' : 'Bắt đầu huấn luyện ngay'}
                </Button>
              </div>

              {job && <div className="train-progress-box">
                <div className="moderation-meta-row">
                  <strong>{job.modelName}</strong>
                  <Badge tone={job.status === 'COMPLETED' ? 'positive' : job.status === 'FAILED' ? 'danger' : 'neutral'}>
                    {job.status === 'COMPLETED' ? 'Hoàn tất' : job.status === 'FAILED' ? 'Thất bại' : `${job.progress}%`}
                  </Badge>
                </div>
                <p className="muted">{job.stage}</p>
                <div className="progress-track"><i style={{ width: `${job.progress}%` }} /></div>
                {job.error && <p className="danger-text">{job.error}</p>}
                {job.metrics && <div className="metrics-strip">
                  <div><span>Điểm tổng thể (Macro-F1)</span><strong>{pct(job.metrics.macroF1)}</strong></div>
                  <div><span>Bắt đúng nội dung độc hại</span><strong>{pct(job.metrics.toxicRecall)}</strong></div>
                  <div><span>Tỷ lệ báo nhầm bài sạch</span><strong>{pct(job.metrics.falsePositiveRate)}</strong></div>
                  <div><span>Thời gian huấn luyện</span><strong>{job.metrics.durationSeconds}s</strong></div>
                </div>}
              </div>}
            </div>
          </div>
        </form>
      </section>

      {/* 3. Danh sách mô hình đã huấn luyện & Checkpoint PhoBERT/ViSoBERT */}
      <section className="panel">
        <SectionHead title="Danh sách mô hình kiểm duyệt" subtitle="Chọn mô hình bất kỳ để vận hành cho toàn bộ bài viết và bình luận trên SoulSpace." />
        <div className="model-grid">
          {data.models.map(model => {
            const isSelected = model.status === 'ACTIVE'
            return <article className={`model-card${isSelected ? ' model-card-active' : ''}`} key={model.id}>
              <div className="model-card-header">
                <span className="kpi-icon"><Icon name={model.pretrainedSlot ? 'spark' : 'shield'} /></span>
                <Badge tone={isSelected ? 'positive' : model.artifactsReady ? 'neutral' : 'danger'}>
                  {isSelected ? 'Đang hoạt động' : model.artifactsReady ? 'Sẵn sàng' : 'Chưa cài đặt'}
                </Badge>
              </div>
              <h3>{model.name}</h3>
              {model.metrics ? <p className="model-metadata">
                <span>Macro-F1: <strong>{pct(model.metrics.macroF1)}</strong></span>
                <span>Bắt vi phạm: <strong>{pct(model.metrics.toxicRecall)}</strong></span>
                <span>Báo nhầm: <strong>{pct(model.metrics.falsePositiveRate)}</strong></span>
                {model.trainedAt && <span>Train lúc {formatTime(model.trainedAt)}</span>}
              </p> : <p className="muted">{model.detail || model.description}</p>}
              <Button variant={isSelected ? 'secondary' : 'primary'}
                disabled={!model.artifactsReady || isSelected || Boolean(busy)}
                onClick={() => void activateModel(model.id, model.name)}>
                {isSelected ? 'Đang sử dụng' : 'Áp dụng mô hình này'}
              </Button>
            </article>
          })}
        </div>
      </section>
    </>}
  </>
}
