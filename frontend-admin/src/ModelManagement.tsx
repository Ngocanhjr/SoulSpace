import { useEffect, useRef, useState } from 'react'
import { errorMessage, request } from './api'
import { Button, SectionHead, Select, formatTime, jobStates, useResource } from './ui'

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
  id: string; name: string; architecture: string; version: string | null; status: string;
  threshold: number | null; activatedAt: string | null; artifactsReady: boolean; detail: string | null;
}
type Prediction = {
  modelId: string; modelVersion: string; inferenceMs: number; threshold: number;
  selected: string[]; probabilities: Record<string, number>;
}
type Scope = keyof typeof scopes
type Jobs = Record<keyof typeof jobStates, number>
type Confirmation = { model: Model } | { scope: Scope; blogId?: string }

function canApply(model: Model) {
  return ['AVAILABLE', 'ACTIVE'].includes(model.status) || (model.status === 'ERROR' && model.artifactsReady)
}

export default function ModelManagement() {
  const catalog = useResource<Model[]>(`${prefix}/models`)
  const current = useResource<Model>(`${prefix}/models/active`)
  const counts = useResource<Jobs>(`${prefix}/jobs`)
  const topics = useResource<{ slug: string; name: string }[]>('/api/v1/admin/topics')
  const models = catalog.data ?? []
  const active = current.data
  const jobs = counts.data
  const loading = catalog.loading || current.loading || counts.loading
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

  useEffect(() => {
    if (confirm) dialog.current?.showModal()
    else dialog.current?.close()
  }, [confirm])

  function reload() {
    catalog.refresh()
    current.refresh()
    counts.refresh()
    topics.refresh()
  }

  async function perform(label: string, handler: () => Promise<void>, refresh = false) {
    if (lock.current || loading) return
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

  function applyConfirmation() {
    if (!confirm) return
    setConfirm(null)
    if ('model' in confirm) {
      const modelId = confirm.model.id
      void perform('Đang kích hoạt mô hình…', async () => {
        const model = await request<Model>(`${prefix}/models/activate`, {
          method: 'POST', body: JSON.stringify({ modelId, reclassify }),
        })
        setPrediction(null)
        setNotice(`Đã kích hoạt ${model.name}.`)
      }, true)
    } else {
      void perform('Đang cập nhật hàng đợi…', async () => {
        const result = await request<{ queued: number }>(`${prefix}/jobs/reclassify`, {
          method: 'POST', body: JSON.stringify(confirm),
        })
        setNotice(`Đã đưa ${result.queued} bài viết vào hàng đợi.`)
      }, true)
    }
  }

  const disabled = Boolean(busy) || loading
  const validBlogId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(blogId.trim())
  return <>
    <div className="page-intro">
      <div><h2>Quản lý mô hình</h2><p>Chọn mô hình phân loại chủ đề và quản lý hàng đợi.</p></div>
      <Button onClick={reload} disabled={disabled}>Làm mới</Button>
    </div>
    {(busy || loading || notice) && <p className="panel" role="status">{busy || (loading ? 'Đang tải dữ liệu…' : notice)}</p>}
    {error && <p className="panel danger-text" role="alert">{error}</p>}

    <section className="panel">
      <SectionHead title="Mô hình đang hoạt động" />
      {current.error && <p role="alert" className="danger-text">{current.error}</p>}
      {active ? <>
        <p><strong>{active.name}</strong> · {modelStates[active.status]} · Phiên bản {active.version} · Ngưỡng {active.threshold}</p>
        {active.activatedAt && <p>Kích hoạt {formatTime(active.activatedAt)} (GMT+7)</p>}
      </> : !current.loading && !current.error && <p>Chưa kích hoạt mô hình.</p>}
    </section>

    <section className="panel">
      <SectionHead title="Danh sách mô hình" />
      {catalog.error && <p role="alert" className="danger-text">{catalog.error}</p>}
      {models.length > 0 && <div className="table-shell"><table>
        <thead><tr><th>Mô hình</th><th>Kiến trúc</th><th>Phiên bản</th><th>Ngưỡng</th><th>Tệp mô hình</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
        <tbody>{models.map(model => <tr key={model.id}>
          <td><strong>{model.name}</strong>{model.detail && <p className="text-muted">{model.detail}</p>}</td>
          <td>{model.architecture}</td><td>{model.version ?? '—'}</td><td>{model.threshold ?? '—'}</td>
          <td>{model.artifactsReady ? 'Sẵn sàng' : 'Chưa sẵn sàng'}</td>
          <td>{modelStates[model.status] ?? model.status}</td>
          <td><Button variant="primary" disabled={disabled || !canApply(model)} onClick={() => {
            setReclassify(false)
            setConfirm({ model })
          }}>Áp dụng</Button></td>
        </tr>)}</tbody>
      </table></div>}
      {!catalog.loading && !catalog.error && models.length === 0 && <p>Chưa có dữ liệu mô hình.</p>}
    </section>

    <div className="grid-2 equal">
      <section className="panel">
        <SectionHead title="Thử phân loại" />
        <form className="admin-model-form" onSubmit={event => {
          event.preventDefault()
          setPrediction(null)
          void perform('Đang dự đoán…', async () => {
            setPrediction(await request<Prediction>(`${prefix}/predict`, {
              method: 'POST', body: JSON.stringify({ text }),
            }))
          })
        }}>
          <label className="template-field">Văn bản thử nghiệm<textarea required maxLength={5000} rows={4}
            value={text} disabled={disabled} onChange={event => { setText(event.target.value); setPrediction(null) }} /></label>
          <Button type="submit" variant="primary" disabled={disabled || !active || !text.trim()}>Dự đoán</Button>
        </form>
        {prediction && <div className="admin-model-form">
          <p><strong>{models.find(model => model.id === prediction.modelId)?.name ?? prediction.modelId}</strong> · {prediction.modelVersion} · {prediction.inferenceMs.toFixed(1)} ms · Ngưỡng {prediction.threshold}</p>
          <p>{prediction.selected.length ? `Đạt ngưỡng: ${prediction.selected.map(topicName).join(', ')}` : 'Chưa có chủ đề đạt ngưỡng.'}</p>
          <dl className="admin-model-counts">{Object.entries(prediction.probabilities).map(([id, score]) =>
            <div key={id}><dt>{topicName(id)}</dt><dd>{percent.format(score)}</dd></div>)}</dl>
        </div>}
      </section>

      <section className="panel">
        <SectionHead title="Hàng đợi phân loại" />
        {counts.error && <p role="alert" className="danger-text">{counts.error}</p>}
        {jobs && <dl className="admin-model-counts">{Object.entries(jobStates).map(([id, label]) =>
          <div key={id}><dt>{label}</dt><dd>{jobs[id as keyof Jobs] ?? 0}</dd></div>)}</dl>}
        <form className="admin-model-form" onSubmit={event => {
          event.preventDefault()
          setConfirm(scope === 'ONE' ? { scope, blogId: blogId.trim() } : { scope })
        }}>
          <label>Phạm vi <Select value={scope} disabled={disabled} onChange={event => setScope(event.target.value as Scope)}>
            {Object.entries(scopes).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </Select></label>
          {scope === 'ONE' && <label className="search">ID bài viết <input required value={blogId}
            onChange={event => setBlogId(event.target.value)} disabled={disabled}/></label>}
          <Button type="submit" variant="primary" disabled={disabled || (scope === 'ONE' && !validBlogId)}>Đưa vào hàng đợi</Button>
        </form>
      </section>
    </div>

    <dialog className="modal admin-dialog" ref={dialog} aria-labelledby="model-confirm-title" onCancel={() => setConfirm(null)}>
      <div className="modal-head"><h2 id="model-confirm-title">{confirm && 'model' in confirm ? `Áp dụng ${confirm.model.name}` : 'Xác nhận phân loại lại'}</h2></div>
      <div className="modal-body">
      {confirm && ('model' in confirm ? <fieldset className="admin-model-form">
        <legend>Phạm vi áp dụng</legend>
        <label><input type="radio" name="apply-scope" checked={!reclassify} onChange={() => setReclassify(false)} /> Chỉ áp dụng cho các lượt phân loại mới</label>
        <label><input type="radio" name="apply-scope" checked={reclassify} onChange={() => setReclassify(true)} /> Áp dụng và phân loại lại các bài viết cũ đủ điều kiện</label>
      </fieldset> : <p>{scopes[confirm.scope]}{confirm.blogId ? ` · ${confirm.blogId}` : ''}?</p>)}
      </div>
      <div className="modal-actions">
        <Button onClick={() => setConfirm(null)}>Hủy</Button>
        <Button variant="primary" onClick={applyConfirmation} disabled={disabled}>Xác nhận</Button>
      </div>
    </dialog>
  </>
}
