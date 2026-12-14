import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage, request } from './api'
import { modelCatalog } from './modelCatalog'
import {
  Avatar, Badge, Button, Empty, Icon, ResourceState, SectionHead, Select, Skeleton,
  formatNumber, formatTime, jobStates, useResource,
} from './ui'

const prefix = '/api/v1/admin/topic-classification'
const modelStates: Record<string, string> = {
  NOT_INSTALLED: 'Chưa cài đặt', AVAILABLE: 'Sẵn sàng', LOADING: 'Đang nạp', ACTIVE: 'Đang hoạt động', ERROR: 'Lỗi',
}
const scopes = {
  FAILED: 'Thử lại các tác vụ thất bại', ALL: 'Phân loại lại mọi bài đủ điều kiện',
  UNCLASSIFIED: 'Phân loại lại các bài chưa có chủ đề', ONE: 'Phân loại lại một bài viết',
}
const modelLabels: Record<string, string> = {
  phobert_base_v2: 'PhoBERT-base-v2',
  bilstm_2layer: 'BiLSTM (2-layer)',
  textcnn_1d: 'TextCNN-1D',
  tfidf_logreg: 'TF-IDF + LogReg',
  bilstm: 'BiLSTM',
  phobert_large: 'PhoBERT-large',
  visobert: 'ViSoBERT',
  xlm_roberta: 'XLM-RoBERTa',
}
const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 2 })
const liveRanges = {
  '1h': '1 giờ qua',
  today: 'Hôm nay',
  '3d': '3 ngày gần nhất',
  '7d': '7 ngày gần nhất',
  '30d': '30 ngày gần nhất',
  '90d': '90 ngày gần nhất',
  all: 'Tất cả thời gian',
} as const
type LiveRange = keyof typeof liveRanges
const shortPercent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 1 })
const clockFormat = new Intl.DateTimeFormat('vi-VN', {
  hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone: 'Asia/Ho_Chi_Minh',
})

type Model = {
  id: string; name: string; version: string | null; status: string;
  threshold: number | null; activatedAt: string | null; artifactsReady: boolean; detail: string | null;
}
type Prediction = {
  modelId: string; modelVersion: string; inferenceMs: number; threshold: number;
  selected: string[]; probabilities: Record<string, number>;
}
type TopicCount = {
  id: string | null; slug: string; name: string; posts: number; comments: number;
}
type PostLabel = {
  id: string; slug: string; name: string; confidence: number | null;
}
type LivePost = {
  id: string; content: string; author: string; username: string; createdAt: string;
  categories: PostLabel[]; categoryMode: string; status: string | null;
  modelId: string | null; modelVersion: string | null; classifiedAt: string | null;
}
type LiveResults = {
  fetchedAt: string;
  activeModel: { id: string; version: string; threshold: number; activatedAt: string } | null;
  totalPosts: number;
  totalEligible: number;
  classifiedTotal: number;
  classifiedByActiveModel: number;
  jobs: Record<string, number>;
  topics: TopicCount[];
  recentPostsTotal?: number;
  recentPosts: LivePost[];
}
type Scope = keyof typeof scopes
type Jobs = Record<keyof typeof jobStates, number>
type QueueConfirmation = { scope: Scope; blogId?: string }
type ModelFeedbackStat = {
  modelId: string; total: number; accurateCount: number; correctedCount: number; accuracyRate: number;
}
type RecentFeedback = {
  id: number; blogId: string; content: string; username: string; source: string;
  modelId: string | null; modelVersion: string | null;
  predictedSlugs: string[]; finalSlugs: string[]; accurate: boolean; updatedAt: string;
}
type FeedbackSummary = {
  total: number; accurateCount: number; correctedCount: number; authorCount: number; readerCount: number;
  accuracyRate: number; byModel: ModelFeedbackStat[]; recent: RecentFeedback[];
}

function jobBadgeTone(status: string | null) {
  if (status === 'COMPLETED') return 'positive'
  if (status === 'FAILED') return 'danger'
  if (status === 'PROCESSING' || status === 'PENDING') return 'warning'
  return 'neutral'
}

export default function ModelManagement() {
  const catalog = useResource<Model[]>(`${prefix}/models`)
  const current = useResource<Model>(`${prefix}/models/active`)
  const counts = useResource<Jobs>(`${prefix}/jobs`)
  const topics = useResource<{ slug: string; name: string }[]>('/api/v1/admin/topics')
  const feedback = useResource<FeedbackSummary>(`${prefix}/feedback-summary`)
  const { cards: models, diagnostics } = modelCatalog(catalog.data ?? [])
  const active = current.data?.status === 'ACTIVE' ? current.data : null
  const jobs = counts.data
  const topicNames = new Map(topics.data?.map(({ slug, name }) => [slug, name]))
  const topicName = (id: string) => topicNames.get(id.replace(/_/g, '-')) ?? id
  const modelName = (id: string | null) => {
    if (!id) return '—'
    return models.find(model => model.id === id)?.name ?? modelLabels[id] ?? id
  }

  const [selectedId, setSelectedId] = useState('')
  const [resultsOpen, setResultsOpen] = useState(false)
  const [autoPoll, setAutoPoll] = useState(true)
  const [liveRange, setLiveRange] = useState<LiveRange>('all')
  const [live, setLive] = useState<LiveResults | null>(null)
  const [liveError, setLiveError] = useState('')
  const [liveLoading, setLiveLoading] = useState(false)
  const [busy, setBusy] = useState('')
  const lock = useRef(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [confirm, setConfirm] = useState<QueueConfirmation | null>(null)
  const [text, setText] = useState('')
  const [prediction, setPrediction] = useState<Prediction | null>(null)
  const [scope, setScope] = useState<Scope>('UNCLASSIFIED')
  const [blogId, setBlogId] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)

  // Keep selected dropdown model valid when models load or active model changes.
  useEffect(() => {
    if (models.length === 0) return
    setSelectedId(prev => {
      if (prev && models.some(model => model.id === prev)) return prev
      if (active && models.some(model => model.id === active.id)) return active.id
      return models[0].id
    })
  }, [models, active])

  // Auto-open live results panel if a classification run is already in progress.
  useEffect(() => {
    if (jobs && (jobs.PENDING > 0 || jobs.PROCESSING > 0)) {
      setResultsOpen(true)
    }
  }, [jobs])

  const countsReplaceRef = useRef(counts.replace)
  countsReplaceRef.current = counts.replace
  const hasLiveRef = useRef(false)
  const liveRangeRef = useRef<LiveRange>(liveRange)
  liveRangeRef.current = liveRange

  const fetchLiveResults = useCallback(async (signal?: AbortSignal, silent = false, rangeOverride?: LiveRange) => {
    if (!silent) setLiveLoading(true)
    const range = rangeOverride ?? liveRangeRef.current
    try {
      const data = await request<LiveResults>(`${prefix}/live-results?limit=20&range=${encodeURIComponent(range)}`, { signal })
      if (signal?.aborted) return data
      hasLiveRef.current = true
      setLive(data)
      setLiveError('')
      countsReplaceRef.current({
        PENDING: data.jobs.PENDING ?? 0,
        PROCESSING: data.jobs.PROCESSING ?? 0,
        COMPLETED: data.jobs.COMPLETED ?? 0,
        FAILED: data.jobs.FAILED ?? 0,
        SKIPPED: data.jobs.SKIPPED ?? 0,
      })
      return data
    } catch (failure) {
      if (!signal?.aborted) setLiveError(errorMessage(failure))
      return null
    } finally {
      if (!signal?.aborted && !silent) setLiveLoading(false)
    }
  }, [])

  // Real-time polling loop when results panel is open.
  useEffect(() => {
    if (!resultsOpen) return
    let activeLoop = true
    let timer: ReturnType<typeof setTimeout> | undefined
    const controller = new AbortController()

    const tick = async (silent: boolean) => {
      const data = await fetchLiveResults(controller.signal, silent, liveRange)
      if (!activeLoop || !autoPoll) return
      const pending = (data?.jobs.PENDING ?? 0) + (data?.jobs.PROCESSING ?? 0)
      timer = setTimeout(() => { void tick(true) }, pending > 0 ? 1500 : 4000)
    }

    void tick(hasLiveRef.current)

    return () => {
      activeLoop = false
      if (timer) clearTimeout(timer)
      controller.abort()
    }
  }, [resultsOpen, autoPoll, liveRange, fetchLiveResults])

  const selectedModel = models.find(model => model.id === selectedId) ?? models[0] ?? null
  const selectedIsActive = Boolean(selectedModel && active?.id === selectedModel.id)
  const selectedStatus = selectedModel
    ? (selectedIsActive ? 'ACTIVE' : active && selectedModel.status === 'ACTIVE' ? 'AVAILABLE' : selectedModel.status)
    : 'NOT_INSTALLED'
  const canUseSelected = Boolean(selectedModel && ['AVAILABLE', 'ACTIVE', 'ERROR'].includes(selectedStatus))

  function reload() {
    catalog.refresh()
    current.refresh()
    counts.refresh()
    topics.refresh()
    feedback.refresh()
    if (resultsOpen) void fetchLiveResults()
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

  function applySelectedModel() {
    if (!selectedModel || !canApplyModels || !canUseSelected) return
    const targetId = selectedModel.id
    void perform(`Đang áp dụng ${selectedModel.name}…`, async () => {
      const model = await request<Model>(`${prefix}/models/activate`, {
        method: 'POST',
        body: JSON.stringify({ modelId: targetId, reclassify: false }),
      }).catch(failure => {
        catalog.refresh()
        throw failure
      })
      current.replace(model)
      setPrediction(null)
      setNotice(`Đã áp dụng ${model.name}.`)
      if (resultsOpen) await fetchLiveResults(undefined, true)
    }, true)
  }

  function runSelectedModel() {
    if (!selectedModel || !canApplyModels || !canUseSelected) return
    const targetId = selectedModel.id
    const needsActivate = !selectedIsActive
    setResultsOpen(true)
    setAutoPoll(true)
    void perform(
      needsActivate
        ? `Đang nạp ${selectedModel.name} và chạy phân loại dữ liệu real-time…`
        : `Đang chạy phân loại real-time bằng ${selectedModel.name}…`,
      async () => {
        if (needsActivate) {
          const model = await request<Model>(`${prefix}/models/activate`, {
            method: 'POST',
            body: JSON.stringify({ modelId: targetId, reclassify: true }),
          }).catch(failure => {
            catalog.refresh()
            throw failure
          })
          current.replace(model)
          setPrediction(null)
          const snapshot = await fetchLiveResults(undefined, true)
          const queued = (snapshot?.jobs.PENDING ?? 0) + (snapshot?.jobs.PROCESSING ?? 0)
          const restored = snapshot?.classifiedByActiveModel ?? 0
          if (restored > 0 && queued > 0) {
            setNotice(`Đã áp dụng ${model.name}: khôi phục ${formatNumber(restored)} bài từ cache và đưa ${formatNumber(queued)} bài mới/thay đổi vào hàng đợi phân loại.`)
          } else if (restored > 0 && queued === 0) {
            setNotice(`Đã áp dụng ${model.name} và khôi phục tức thì ${formatNumber(restored)} bài viết từ cache (không cần chạy lại).`)
          } else {
            setNotice(`Đã áp dụng ${model.name} và đưa ${formatNumber(queued)} bài viết thật vào hàng đợi phân loại real-time.`)
          }
        } else {
          const result = await request<{ queued: number; restored?: number }>(`${prefix}/jobs/reclassify`, {
            method: 'POST',
            body: JSON.stringify({ scope: 'ALL' }),
          })
          await fetchLiveResults(undefined, true)
          const restored = result.restored ?? 0
          if (restored > 0 && result.queued > 0) {
            setNotice(`Đã khôi phục ${formatNumber(restored)} bài từ cache và chạy phân loại real-time cho ${formatNumber(result.queued)} bài mới/thay đổi bằng ${selectedModel.name}.`)
          } else if (restored > 0 && result.queued === 0) {
            setNotice(`Đã khôi phục tức thì ${formatNumber(restored)} bài viết từ cache của ${selectedModel.name} (không cần chạy lại).`)
          } else {
            setNotice(`Đang chạy phân loại real-time cho ${formatNumber(result.queued)} bài viết thật bằng ${selectedModel.name}.`)
          }
        }
      },
      true,
    )
  }

  function askQueue(next: QueueConfirmation) {
    setConfirm(next)
    dialog.current?.showModal()
  }

  function applyQueueConfirmation() {
    if (!confirm) return
    dialog.current?.close()
    if (!canQueue) return
    setResultsOpen(true)
    setAutoPoll(true)
    void perform('Đang cập nhật hàng đợi…', async () => {
      const result = await request<{ queued: number; restored?: number }>(`${prefix}/jobs/reclassify`, {
        method: 'POST', body: JSON.stringify(confirm),
      })
      await fetchLiveResults(undefined, true)
      const restored = result.restored ?? 0
      if (restored > 0 && result.queued > 0) {
        setNotice(`Đã khôi phục ${formatNumber(restored)} bài từ cache và đưa ${formatNumber(result.queued)} bài viết vào hàng đợi.`)
      } else if (restored > 0 && result.queued === 0) {
        setNotice(`Đã khôi phục tức thì ${formatNumber(restored)} bài viết từ cache (không cần chạy lại).`)
      } else {
        setNotice(`Đã đưa ${formatNumber(result.queued)} bài viết vào hàng đợi.`)
      }
    }, true)
  }

  const refreshing = catalog.loading || current.loading || counts.loading
  const disabled = Boolean(busy)
  const canApplyModels = !disabled && !catalog.loading && !current.loading && !catalog.error && !current.error
  const canQueue = !disabled && !counts.loading && jobs !== null && (scope !== 'FAILED' || (!counts.error && jobs.FAILED > 0))
  const validBlogId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(blogId.trim())

  const liveJobs = live?.jobs
  const pendingCount = (liveJobs?.PENDING ?? 0) + (liveJobs?.PROCESSING ?? 0)
  const completedCount = liveJobs?.COMPLETED ?? 0
  const failedCount = liveJobs?.FAILED ?? 0
  const runTotal = pendingCount + completedCount + failedCount
  const progressPct = runTotal > 0 ? Math.min(100, Math.round((completedCount / runTotal) * 100)) : 0
  const isRunning = pendingCount > 0

  const sortedTopics = (live?.topics ?? [])
    .slice()
    .sort((a, b) => {
      if ((a.id === null) !== (b.id === null)) return a.id === null ? 1 : -1
      if (b.posts !== a.posts) return b.posts - a.posts
      return a.name.localeCompare(b.name, 'vi')
    })
  const maxTopicPosts = Math.max(1, ...sortedTopics.map(t => t.posts))

  return <>
    {(models.length > 0 || catalog.error) && <div className="page-intro page-intro-actions-only">
      <Button onClick={reload} disabled={disabled || refreshing}>Làm mới</Button>
    </div>}
    {(busy || notice || error) && <div className={`notice-toast ${error ? 'danger-text' : ''}`}>
      <p role={error ? 'alert' : 'status'}>{busy || error || notice}</p>
      {!busy && <Button variant="ghost" icon="x" aria-label="Đóng thông báo" onClick={() => { setNotice(''); setError('') }} />}
    </div>}

    <ResourceState {...current} label="Đang tải mô hình hoạt động" skeleton={<div className="panel skeleton-stack">
      <Skeleton width={162} height={16} /><Skeleton width={220} height={24} /><Skeleton width={260} />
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
      <SectionHead
        title="Chọn và chạy mô hình"
        action={!resultsOpen && active ? <Button variant="ghost" onClick={() => setResultsOpen(true)}>Xem kết quả hiện tại</Button> : undefined}
      />
      <ResourceState {...catalog} label="Đang tải danh sách mô hình" skeleton={<div className="skeleton-stack">
        <Skeleton width="60%" height={38} /><Skeleton width="42%" />
      </div>} />

      {models.length > 0 && selectedModel && <div className="model-selector-box">
        <div className="model-selector-bar">
          <div className="model-selector-field">
            <label htmlFor="topic-model-select" className="model-selector-label">Mô hình phân loại chủ đề</label>
            <Select
              id="topic-model-select"
              value={selectedModel.id}
              disabled={disabled}
              onChange={event => setSelectedId(event.target.value)}
            >
              {models.map(model => {
                const isAct = active?.id === model.id
                const st = isAct ? 'ACTIVE' : active && model.status === 'ACTIVE' ? 'AVAILABLE' : model.status
                return <option key={model.id} value={model.id}>
                  {model.name} — {modelStates[st] ?? st}{model.threshold != null ? ` (Ngưỡng ${model.threshold})` : ''}
                </option>
              })}
            </Select>
          </div>
          <div className="model-selector-actions">
            <Button
              variant="secondary"
              disabled={!canApplyModels || !canUseSelected || selectedIsActive}
              onClick={applySelectedModel}
            >
              Áp dụng
            </Button>
            <Button
              variant="primary"
              disabled={!canApplyModels || !canUseSelected}
              onClick={runSelectedModel}
            >
              Chạy
            </Button>
          </div>
        </div>

        <div className="model-selected-meta">
          <Badge tone={selectedIsActive ? 'positive' : selectedStatus === 'ERROR' ? 'danger' : 'neutral'}>
            {modelStates[selectedStatus] ?? selectedStatus}
          </Badge>
          {selectedModel.version && <span>Phiên bản <strong>{selectedModel.version}</strong></span>}
          <span>Ngưỡng <strong>{selectedModel.threshold ?? '—'}</strong></span>
          {selectedIsActive && active?.activatedAt && <span>Kích hoạt {formatTime(active.activatedAt)} (GMT+7)</span>}
        </div>
        {selectedModel.detail && <p className="model-diagnostic danger-text">{selectedModel.detail}</p>}
      </div>}

      {catalog.data && !catalog.error && models.length === 0 && <Empty title="Chưa có mô hình nào" icon="spark"
        text={<>Bổ sung tệp mô hình vào <code>ML/topic-classification/models/</code> rồi làm mới danh sách.</>}
        action={<Button onClick={reload} disabled={disabled || refreshing}>Làm mới danh sách</Button>} />}
      {diagnostics.length > 0 && <ul className="model-diagnostics" aria-label="Chẩn đoán mô hình">{diagnostics.map(model =>
        <li className="model-diagnostic" key={model.id}><strong>{model.name}</strong> · {model.detail || modelStates[model.status]}</li>)}</ul>}
    </section>

    {resultsOpen && <section className="panel live-results-panel" aria-live="polite">
      <div className="live-results-head">
        <div>
          <div className="live-title-row">
            <h2>Kết quả phân loại (Real-time)</h2>
            <span className={`live-pill ${isRunning ? 'running' : autoPoll ? 'online' : 'paused'}`}>
              <i aria-hidden="true" />
              {isRunning ? 'Đang xử lý dữ liệu thật…' : autoPoll ? 'Trực tiếp từ CSDL' : 'Đã tạm dừng tự cập nhật'}
            </span>
          </div>
          <p className="live-subtitle">
            {live?.activeModel
              ? <>Mô hình đang chạy: <strong>{modelName(live.activeModel.id)}</strong> ({live.activeModel.version}) · Ngưỡng <strong>{live.activeModel.threshold}</strong></>
              : 'Chưa có mô hình đang hoạt động.'}
            {live?.fetchedAt && <> · Cập nhật lúc <strong>{clockFormat.format(new Date(live.fetchedAt))}</strong></>}
          </p>
        </div>
        <div className="toolbar">
          <Button variant="secondary" onClick={() => setAutoPoll(v => !v)}>
            {autoPoll ? 'Tạm dừng tự cập nhật' : 'Bật tự cập nhật'}
          </Button>
          <Button onClick={() => { void fetchLiveResults() }} disabled={liveLoading}>
            Cập nhật ngay
          </Button>
        </div>
      </div>

      {liveError && <div className="resource-message">
        <p className="danger-text" role="alert">{liveError}</p>
        <Button onClick={() => { void fetchLiveResults() }}>Thử lại</Button>
      </div>}

      {!live && liveLoading && <div className="skeleton-stack">
        <Skeleton height={14} width="45%" />
        <Skeleton height={10} width="100%" />
        <Skeleton height={160} width="100%" />
      </div>}

      {live && <>
        <div className="live-progress-card">
          <div className="live-progress-row">
            <span>
              {isRunning
                ? <>Đang phân loại bài viết thật trong CSDL: <strong>{formatNumber(completedCount)} / {formatNumber(runTotal)}</strong> ({progressPct}%)</>
                : <>Đồng bộ real-time: <strong>{formatNumber(live.classifiedByActiveModel)} / {formatNumber(live.totalEligible)}</strong> bài hợp lệ đã phân loại bằng mô hình hiện tại</>}
            </span>
            <span className="muted">
              Tổng bài công khai: <strong>{formatNumber(live.totalPosts)}</strong> · Đã có chủ đề: <strong>{formatNumber(live.classifiedTotal)}</strong>
            </span>
          </div>
          <div className="progress-track" role="progressbar" aria-valuenow={isRunning ? progressPct : (live.totalEligible > 0 ? Math.round((live.classifiedByActiveModel / live.totalEligible) * 100) : 100)} aria-valuemin={0} aria-valuemax={100}>
            <i style={{
              width: `${isRunning
                ? progressPct
                : (live.totalEligible > 0 ? Math.min(100, Math.round((live.classifiedByActiveModel / live.totalEligible) * 100)) : 0)}%`,
            }} />
          </div>
          <dl className="admin-model-counts live-job-counts">
            {Object.entries(jobStates).map(([id, label]) => (
              <div key={id}>
                <dt>{label}</dt>
                <dd>{formatNumber(live.jobs[id] ?? 0)}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="live-section">
          <SectionHead
            title="Phân bố bài viết theo 15 chủ đề"
            subtitle="Số liệu tính trực tiếp từ bảng bài viết và phân loại trong PostgreSQL, tự động đổi khi bài mới được đăng hoặc phân loại xong."
          />
          <div className="live-topic-bars">
            {sortedTopics.map(topic => {
              const share = live.totalPosts > 0 ? topic.posts / live.totalPosts : 0
              const width = Math.round((topic.posts / maxTopicPosts) * 100)
              return <div className={`live-topic-row${topic.id === null ? ' unclassified' : ''}`} key={topic.slug}>
                <div className="live-topic-meta">
                  <span>{topic.name}</span>
                  <strong>{formatNumber(topic.posts)} <small>({shortPercent.format(share)})</small></strong>
                </div>
                <div className="live-topic-track">
                  <i style={{ width: `${width}%` }} />
                </div>
              </div>
            })}
          </div>
        </div>

        <div className="live-section">
          <SectionHead
            title="Bài viết phân loại gần nhất (Real-time)"
            subtitle={`Hiển thị ${formatNumber(live.recentPosts.length)}${live.recentPostsTotal != null ? ` / ${formatNumber(live.recentPostsTotal)}` : ''} bài viết trong ${liveRanges[liveRange].toLowerCase()}.`}
            action={
              <Select
                aria-label="Phạm vi thời gian bài viết"
                value={liveRange}
                onChange={event => setLiveRange(event.target.value as LiveRange)}
              >
                {Object.entries(liveRanges).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </Select>
            }
          />
          {live.recentPosts.length === 0 ? (
            <Empty
              title={`Chưa có bài viết nào trong ${liveRanges[liveRange].toLowerCase()}`}
              icon="post"
              text="Thử chọn phạm vi thời gian rộng hơn hoặc đăng bài mới trên SoulSpace để xem kết quả phân loại theo thời gian thực."
            />
          ) : (
            <div className="table-shell">
              <table className="live-posts-table">
                <thead>
                  <tr>
                    <th>Nội dung bài viết</th>
                    <th>Tác giả</th>
                    <th>Chủ đề &amp; Độ tin cậy</th>
                    <th>Mô hình</th>
                    <th>Trạng thái</th>
                    <th>Cập nhật</th>
                  </tr>
                </thead>
                <tbody>
                  {live.recentPosts.map(post => (
                    <tr key={post.id}>
                      <td>
                        <p className="content-preview" title={post.content}>{post.content || '(Không có văn bản)'}</p>
                        <small className="muted">Đăng lúc {formatTime(post.createdAt)}</small>
                      </td>
                      <td>
                        <div className="author">
                          <Avatar name={post.author || post.username} />
                          <div>
                            <span>{post.author}</span>
                            <small className="muted" style={{ display: 'block' }}>@{post.username}</small>
                          </div>
                        </div>
                      </td>
                      <td>
                        {post.categories.length > 0 ? (
                          <div className="post-labels">
                            {post.categories.map(cat => (
                              <Badge key={cat.id} tone="positive">
                                {cat.name}{cat.confidence != null ? ` · ${shortPercent.format(cat.confidence)}` : ''}
                              </Badge>
                            ))}
                          </div>
                        ) : (
                          <span className="muted">
                            {post.status === 'PENDING' || post.status === 'PROCESSING'
                              ? 'Đang chờ mô hình dự đoán…'
                              : 'Chưa có chủ đề đạt ngưỡng'}
                          </span>
                        )}
                      </td>
                      <td>
                        <span>{modelName(post.modelId)}</span>
                        {post.modelVersion && <small className="muted" style={{ display: 'block' }}>{post.modelVersion}</small>}
                      </td>
                      <td>
                        <Badge tone={jobBadgeTone(post.status)}>
                          {post.status ? (jobStates[post.status as keyof typeof jobStates] ?? post.status) : 'Chưa xếp hàng'}
                        </Badge>
                      </td>
                      <td className="muted">
                        {post.classifiedAt ? formatTime(post.classifiedAt) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </>}
    </section>}

    <section className="panel">
      <SectionHead
        title="Đánh giá phân loại từ người dùng"
        subtitle="Tổng hợp phản hồi thực tế khi tác giả duyệt gợi ý AI lúc đăng bài và khi người đọc đánh giá trên trang chi tiết bài viết."
      />
      <ResourceState {...feedback} label="Đang tải đánh giá người dùng" skeleton={<div className="skeleton-stack">
        <Skeleton width="45%" height={18} /><Skeleton width="100%" height={70} />
      </div>} />
      {feedback.data && (
        feedback.data.total === 0 ? (
          <Empty
            title="Chưa có phản hồi đánh giá nào"
            icon="spark"
            text="Khi người dùng đăng bài có gợi ý AI hoặc bấm Đúng / Góp ý lại trên bài viết, thống kê đánh giá theo từng mô hình sẽ xuất hiện tại đây."
          />
        ) : (
          <div className="live-section">
            <dl className="admin-model-counts">
              <div><dt>Tổng lượt đánh giá</dt><dd>{formatNumber(feedback.data.total)}</dd></div>
              <div><dt>Đồng ý / Chính xác</dt><dd>{formatNumber(feedback.data.accurateCount)}</dd></div>
              <div><dt>Đã chỉnh sửa / Góp ý lại</dt><dd>{formatNumber(feedback.data.correctedCount)}</dd></div>
              <div><dt>Tỷ lệ chấp nhận</dt><dd>{shortPercent.format(feedback.data.accuracyRate)}</dd></div>
              <div><dt>Từ tác giả / Người đọc</dt><dd>{formatNumber(feedback.data.authorCount)} / {formatNumber(feedback.data.readerCount)}</dd></div>
            </dl>

            {feedback.data.byModel.length > 0 && (
              <div className="live-topic-bars">
                {feedback.data.byModel.map(stat => (
                  <div className="live-topic-row" key={stat.modelId}>
                    <div className="live-topic-meta">
                      <span>{stat.modelId === 'unknown' ? 'Khác / Chưa rõ mô hình' : modelName(stat.modelId)}</span>
                      <strong>
                        {shortPercent.format(stat.accuracyRate)}{' '}
                        <small>({formatNumber(stat.accurateCount)}/{formatNumber(stat.total)} đúng)</small>
                      </strong>
                    </div>
                    <div className="live-topic-track">
                      <i style={{ width: `${Math.round(stat.accuracyRate * 100)}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            )}

            {feedback.data.recent.length > 0 && (
              <div className="table-shell">
                <table className="live-posts-table">
                  <thead>
                    <tr>
                      <th>Nội dung bài viết</th>
                      <th>Người đánh giá</th>
                      <th>AI gợi ý</th>
                      <th>Nhãn sau đánh giá</th>
                      <th>Mô hình</th>
                      <th>Kết quả</th>
                      <th>Thời gian</th>
                    </tr>
                  </thead>
                  <tbody>
                    {feedback.data.recent.map(item => (
                      <tr key={item.id}>
                        <td><p className="content-preview" title={item.content}>{item.content || '(Không có văn bản)'}</p></td>
                        <td>
                          <span>@{item.username}</span>
                          <small className="muted" style={{ display: 'block' }}>
                            {item.source === 'AUTHOR_COMPOSE' ? 'Tác giả lúc đăng' : 'Đánh giá trên bài'}
                          </small>
                        </td>
                        <td>
                          {item.predictedSlugs.length > 0 ? (
                            <div className="post-labels">
                              {item.predictedSlugs.map(slug => <Badge key={slug}>{topicName(slug)}</Badge>)}
                            </div>
                          ) : <span className="muted">—</span>}
                        </td>
                        <td>
                          {item.finalSlugs.length > 0 ? (
                            <div className="post-labels">
                              {item.finalSlugs.map(slug => <Badge key={slug} tone="positive">{topicName(slug)}</Badge>)}
                            </div>
                          ) : <span className="muted">—</span>}
                        </td>
                        <td>
                          <span>{modelName(item.modelId)}</span>
                          {item.modelVersion && <small className="muted" style={{ display: 'block' }}>{item.modelVersion}</small>}
                        </td>
                        <td>
                          <Badge tone={item.accurate ? 'positive' : 'warning'}>
                            {item.accurate ? 'Chính xác' : 'Đã hiệu chỉnh'}
                          </Badge>
                        </td>
                        <td className="muted">{formatTime(item.updatedAt)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )
      )}
    </section>

    <div className={active ? 'grid-2 equal' : undefined}>
      {active && <section className="panel model-predict">
        <SectionHead title="Thử phân loại văn bản" />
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
        <SectionHead title="Hàng đợi phân loại nâng cao" />
        <ResourceState {...counts} label="Đang tải hàng đợi" skeleton={<div className="admin-model-counts">
          {Object.keys(jobStates).map(id => <div key={id}><Skeleton width="56%" /><Skeleton width={20} /></div>)}
        </div>} />
        {jobs && <dl className="admin-model-counts">{Object.entries(jobStates).map(([id, label]) =>
          <div key={id}><dt>{label}</dt><dd>{jobs[id as keyof Jobs] ?? 0}</dd></div>)}</dl>}
        <form className="admin-model-form" onSubmit={event => {
          event.preventDefault()
          if (canQueue && (scope !== 'ONE' || validBlogId)) askQueue(scope === 'ONE' ? { scope, blogId: blogId.trim() } : { scope })
        }}>
          <label>Phạm vi <Select value={scope} disabled={disabled} onChange={event => setScope(event.target.value as Scope)}>
            {Object.entries(scopes).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </Select></label>
          {scope === 'ONE' && <label className="search">ID bài viết <input required value={blogId}
            onChange={event => setBlogId(event.target.value)} disabled={disabled} /></label>}
          <Button type="submit" variant="primary" disabled={!canQueue || (scope === 'ONE' && !validBlogId)}>Đưa vào hàng đợi</Button>
        </form>
      </section>
    </div>

    <dialog className="modal admin-dialog" ref={dialog} aria-labelledby="model-confirm-title">
      <div className="modal-head"><h2 id="model-confirm-title">Xác nhận phân loại lại</h2></div>
      <div className="modal-body">
        {confirm && <p>{scopes[confirm.scope]}{confirm.blogId ? ` · ${confirm.blogId}` : ''}?</p>}
      </div>
      <div className="modal-actions">
        <Button onClick={() => dialog.current?.close()} autoFocus>Hủy</Button>
        <Button variant="primary" onClick={applyQueueConfirmation} disabled={!canQueue}>Xác nhận</Button>
      </div>
    </dialog>
  </>
}
