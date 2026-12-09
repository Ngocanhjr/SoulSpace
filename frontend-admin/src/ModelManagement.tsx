import { useRef, useState } from 'react'
import { errorMessage, request } from './api'
import { modelCatalog } from './modelCatalog'
import { Badge, Button, Empty, Icon, ResourceState, SectionHead, Select, Skeleton, formatTime, jobStates, useResource } from './ui'

const prefix = '/api/v1/admin/topic-classification'
const modelStates: Record<string, string> = {
  NOT_INSTALLED: 'Chưa cài đặt', AVAILABLE: 'Sẵn sàng', LOADING: 'Đang nạp', ACTIVE: 'Đang hoạt động', ERROR: 'Lỗi',
}
const scopes = {
  FAILED: 'Thử lại các tác vụ thất bại', ALL: 'Phân loại lại mọi bài đủ điều kiện',
  UNCLASSIFIED: 'Phân loại lại các bài chưa có chủ đề', ONE: 'Phân loại lại một bài viết',
}
const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 2 })

type Model = {
  id: string; name: string; version: string | null; status: string;
  threshold: number | null; activatedAt: string | null; artifactsReady: boolean; detail: string | null;
}
type Prediction = {
  modelId: string; modelVersion: string; inferenceMs: number; threshold: number;
  selected: string[]; probabilities: Record<string, number>;
}
type Scope = keyof typeof scopes
type Jobs = Record<keyof typeof jobStates, number>
type Confirmation = { model: Model } | { scope: Scope; blogId?: string }

function ModelCardSkeleton() {
  return <div className="model-card skeleton-stack">
    <Skeleton width={34} height={34} /><Skeleton width="62%" height={18} />
    <Skeleton width="75%" /><Skeleton width={78} height={36} />
  </div>
}

export default function ModelManagement() {
  const catalog = useResource<Model[]>(`${prefix}/models`)
  const current = useResource<Model>(`${prefix}/models/active`)
  const counts = useResource<Jobs>(`${prefix}/jobs`)
  const topics = useResource<{ slug: string; name: string }[]>('/api/v1/admin/topics')
  const { cards: models, diagnostics } = modelCatalog(catalog.data ?? [])
  const active = current.data?.status === 'ACTIVE' ? current.data : null
  const jobs = counts.data
  const topicNames = new Map(topics.data?.map(({ slug, name }) => [slug, name]))
  const topicName = (id: string) => topicNames.get(id.replace(/_/g, '-')) ?? id
  const [busy, setBusy] = useState('')
  const lock = useRef(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [confirm, setConfirm] = useState<Confirmation | null>(null)
  const [reclassify, setReclassify] = useState(false)
  const [text, setText] = useState('')
  const [prediction, setPrediction] = useState<Prediction | null>(null)
  const [scope, setScope] = useState<Scope>('UNCLASSIFIED')
  const [blogId, setBlogId] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)

  function reload() {
    catalog.refresh()
    current.refresh()
    counts.refresh()
    topics.refresh()
  }

  async function perform(label: string, handler: () => Promise<void>, refresh = false) {
    if (lock.current) return
    lock.current = true
    setBusy(label)
    setNotice('')
    setError('')
    try {
      await handler()
      if (refresh) reload()
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy('')
      lock.current = false
    }
  }

  function ask(next: Confirmation) {
    setConfirm(next)
    setReclassify(false)
    dialog.current?.showModal()
  }

  function applyConfirmation() {
    if (!confirm) return
    dialog.current?.close()
    if ('model' in confirm) {
      if (catalog.loading || current.loading || catalog.error || current.error) return
      const modelId = confirm.model.id
      void perform('Đang kích hoạt mô hình…', async () => {
        const model = await request<Model>(`${prefix}/models/activate`, {
          method: 'POST', body: JSON.stringify({ modelId, reclassify }),
        }).catch(failure => {
          catalog.refresh()
          throw failure
        })
        current.replace(model)
        setPrediction(null)
        setNotice(`Đã kích hoạt ${model.name}.`)
      }, true)
    } else {
      if (!canQueue) return
      void perform('Đang cập nhật hàng đợi…', async () => {
        const result = await request<{ queued: number }>(`${prefix}/jobs/reclassify`, {
          method: 'POST', body: JSON.stringify(confirm),
        })
        setNotice(`Đã đưa ${result.queued} bài viết vào hàng đợi.`)
      }, true)
    }
  }

  const refreshing = catalog.loading || current.loading || counts.loading
  const disabled = Boolean(busy)
  const canApplyModels = !disabled && !catalog.loading && !current.loading && !catalog.error && !current.error
  const canQueue = !disabled && !counts.loading && jobs !== null && (scope !== 'FAILED' || (!counts.error && jobs.FAILED > 0))
  const validBlogId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(blogId.trim())
  return <>
    <div className="page-intro">
      <div><h2>Quản lý mô hình</h2><p>Chọn mô hình phân loại chủ đề và quản lý hàng đợi.</p></div>
      {(models.length > 0 || catalog.error) && <Button onClick={reload} disabled={disabled || refreshing}>Làm mới</Button>}
    </div>
    {(busy || notice || error) && <div className={`notice-toast ${error ? 'danger-text' : ''}`}>
      <p role={error ? 'alert' : 'status'}>{busy || error || notice}</p>
      {!busy && <Button variant="ghost" icon="x" aria-label="Đóng thông báo" onClick={() => { setNotice(''); setError('') }} />}
    </div>}

    <ResourceState {...current} label="Đang tải mô hình hoạt động" skeleton={<div className="panel skeleton-stack">
      <Skeleton width={162} height={16} /><Skeleton width={98} height={24} /><Skeleton width={188} />
    </div>} />
    {active && <section className="panel model-current">
      <SectionHead title="Mô hình đang hoạt động" action={<Badge tone="positive">{modelStates.ACTIVE}</Badge>} />
      <div className="model-heading"><span className="kpi-icon"><Icon name="spark" /></span><h3>{active.name}</h3></div>
      <p className="model-metadata">{active.version && <span>Phiên bản <strong>{active.version}</strong></span>}
        <span>Ngưỡng <strong>{active.threshold ?? '—'}</strong></span>
        {active.activatedAt && <span>Kích hoạt {formatTime(active.activatedAt)} (GMT+7)</span>}
      </p>
    </section>}

    <section className="panel">
      <SectionHead title="Danh sách mô hình" />
      <ResourceState {...catalog} label="Đang tải danh sách mô hình" skeleton={<div className="model-grid"><ModelCardSkeleton /><ModelCardSkeleton /></div>} />
      {models.length > 0 && <div className="model-grid">{models.map(model => {
        const selected = active?.id === model.id
        const status = selected ? 'ACTIVE' : active && model.status === 'ACTIVE' ? 'AVAILABLE' : model.status
        const canApply = ['AVAILABLE', 'ACTIVE', 'ERROR'].includes(status)
        return <article className={`model-card${selected ? ' model-card-active' : ''}`} key={model.id} data-model-id={model.id}>
          <div className="model-card-header">
            <span className="kpi-icon"><Icon name="spark" /></span>
            <Badge tone={selected ? 'positive' : status === 'ERROR' ? 'danger' : 'neutral'}>{modelStates[status] ?? status}</Badge>
          </div>
          <h3>{model.name}</h3>
          <p className="model-metadata">{model.version && <span>Phiên bản <strong>{model.version}</strong></span>}
            <span>Ngưỡng <strong>{model.threshold ?? '—'}</strong></span></p>
          {model.detail && <p className="model-diagnostic danger-text">{model.detail}</p>}
          <Button variant={selected ? 'secondary' : 'primary'} disabled={!canApplyModels || !canApply}
            onClick={() => ask({ model })}>Áp dụng</Button>
        </article>
      })}</div>}
      {catalog.data && !catalog.error && models.length === 0 && <Empty title="Chưa có mô hình nào" icon="spark"
        text={<>Bổ sung tệp mô hình vào <code>ML/topic-classification/models/</code> rồi làm mới danh sách.</>}
        action={<Button onClick={reload} disabled={disabled || refreshing}>Làm mới danh sách</Button>} />}
      {diagnostics.length > 0 && <ul className="model-diagnostics" aria-label="Chẩn đoán mô hình">{diagnostics.map(model =>
        <li className="model-diagnostic" key={model.id}><strong>{model.name}</strong> · {model.detail || modelStates[model.status]}</li>)}</ul>}
    </section>

    <div className={active ? 'grid-2 equal' : undefined}>
      {active && <section className="panel model-predict">
        <SectionHead title="Thử phân loại" />
        <form className="admin-model-form" onSubmit={event => {
          event.preventDefault()
          if (disabled || current.loading || current.error || !text.trim()) return
          setPrediction(null)
          void perform('Đang dự đoán…', async () => {
            setPrediction(await request<Prediction>(`${prefix}/predict`, {
              method: 'POST', body: JSON.stringify({ text }),
            }).catch(failure => {
              current.refresh()
              throw failure
            }))
          })
        }}>
          <label className="template-field">Văn bản thử nghiệm<textarea required maxLength={5000} rows={4}
            value={text} disabled={disabled} onChange={event => { setText(event.target.value); setPrediction(null) }} /></label>
          <Button type="submit" variant="primary" disabled={disabled || current.loading || Boolean(current.error) || !text.trim()}>Dự đoán</Button>
        </form>
        {prediction && <div className="admin-model-form">
          <p><strong>{models.find(model => model.id === prediction.modelId)?.name ?? prediction.modelId}</strong> · {prediction.modelVersion} · {prediction.inferenceMs.toFixed(1)} ms · Ngưỡng {prediction.threshold}</p>
          <p>{prediction.selected.length ? `Đạt ngưỡng: ${prediction.selected.map(topicName).join(', ')}` : 'Chưa có chủ đề đạt ngưỡng.'}</p>
          <dl className="admin-model-counts">{Object.entries(prediction.probabilities).map(([id, score]) =>
            <div key={id}><dt>{topicName(id)}</dt><dd>{percent.format(score)}</dd></div>)}</dl>
        </div>}
      </section>}

      <section className="panel">
        <SectionHead title="Hàng đợi phân loại" />
        <ResourceState {...counts} label="Đang tải hàng đợi" skeleton={<div className="admin-model-counts">
          {Object.keys(jobStates).map(id => <div key={id}><Skeleton width="56%" /><Skeleton width={20} /></div>)}
        </div>} />
        {jobs && <dl className="admin-model-counts">{Object.entries(jobStates).map(([id, label]) =>
          <div key={id}><dt>{label}</dt><dd>{jobs[id as keyof Jobs] ?? 0}</dd></div>)}</dl>}
        <form className="admin-model-form" onSubmit={event => {
          event.preventDefault()
          if (canQueue && (scope !== 'ONE' || validBlogId)) ask(scope === 'ONE' ? { scope, blogId: blogId.trim() } : { scope })
        }}>
          <label>Phạm vi <Select value={scope} disabled={disabled} onChange={event => setScope(event.target.value as Scope)}>
            {Object.entries(scopes).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </Select></label>
          {scope === 'ONE' && <label className="search">ID bài viết <input required value={blogId}
            onChange={event => setBlogId(event.target.value)} disabled={disabled}/></label>}
          <Button type="submit" variant="primary" disabled={!canQueue || (scope === 'ONE' && !validBlogId)}>Đưa vào hàng đợi</Button>
        </form>
      </section>
    </div>

    <dialog className="modal admin-dialog" ref={dialog} aria-labelledby="model-confirm-title">
      <div className="modal-head"><h2 id="model-confirm-title">{confirm && 'model' in confirm ? `Áp dụng ${confirm.model.name}` : 'Xác nhận phân loại lại'}</h2></div>
      <div className="modal-body">
      {confirm && ('model' in confirm ? <fieldset className="admin-model-form">
        <legend>Phạm vi áp dụng</legend>
        <label><input type="radio" name="apply-scope" checked={!reclassify} onChange={() => setReclassify(false)} /> Chỉ áp dụng cho các lượt phân loại mới</label>
        <label><input type="radio" name="apply-scope" checked={reclassify} onChange={() => setReclassify(true)} /> Áp dụng và phân loại lại các bài viết cũ đủ điều kiện</label>
      </fieldset> : <p>{scopes[confirm.scope]}{confirm.blogId ? ` · ${confirm.blogId}` : ''}?</p>)}
      </div>
      <div className="modal-actions">
        <Button onClick={() => dialog.current?.close()} autoFocus>Hủy</Button>
        <Button variant="primary" onClick={applyConfirmation} disabled={confirm && 'model' in confirm ? !canApplyModels : !canQueue}>Xác nhận</Button>
      </div>
    </dialog>
  </>
}
