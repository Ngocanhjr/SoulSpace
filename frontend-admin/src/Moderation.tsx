import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage, request } from './api'
import {
  Avatar, Badge, Button, Empty, Icon, Pagination, ResourceState, Select, Skeleton, TableSkeleton,
  formatNumber, formatTime, useResource,
} from './ui'

const prefix = '/api/v1/admin/moderation'
const columns = ['Nội dung', 'Loại', 'Tác giả', 'Phân loại AI', 'Trạng thái', 'Thời gian', '']

type ModerationStats = {
  appealed: number
  autoHidden: number
  restored: number
  confirmedHidden: number
  feedbackSamples: number
}

type CaseSummary = {
  id: string
  targetType: 'BLOG' | 'COMMENT'
  blogId: string
  commentId: string | null
  authorId: string
  authorUsername: string
  authorFullname: string
  content: string
  predictedLabel: number
  confidence: number
  modelId: string | null
  modelVersion: string | null
  status: 'AUTO_HIDDEN' | 'APPEALED' | 'APPROVED_VISIBLE' | 'CONFIRMED_HIDDEN'
  appealReason: string | null
  appealedAt: string | null
  reviewerUsername: string | null
  reviewNote: string | null
  finalLabel: number | null
  reviewedAt: string | null
  createdAt: string
  updatedAt: string
}

type CasePage = { items: CaseSummary[]; page: number; size: number; total: number }

const statusLabels: Record<string, { label: string; tone: string }> = {
  APPEALED: { label: 'Chờ duyệt khiếu nại', tone: 'danger' },
  AUTO_HIDDEN: { label: 'Tự động ẩn', tone: 'neutral' },
  APPROVED_VISIBLE: { label: 'Đã mở lại', tone: 'positive' },
  CONFIRMED_HIDDEN: { label: 'Đã xác nhận vi phạm', tone: 'neutral' },
}

const labelText = (label: number) => (label === 2 ? 'Thù địch (HATE)' : label === 1 ? 'Xúc phạm (OFFENSIVE)' : 'An toàn (CLEAN)')
const pct = (value: number) => `${(value * 100).toLocaleString('vi-VN', { maximumFractionDigits: 1 })}%`

export default function Moderation() {
  const [status, setStatus] = useState('APPEALED')
  const [targetType, setTargetType] = useState('ALL')
  const [label, setLabel] = useState('ALL')
  const [page, setPage] = useState(0)
  const [active, setActive] = useState<CaseSummary | null>(null)
  const [note, setNote] = useState('')
  const [confirmedLabel, setConfirmedLabel] = useState<number>(1)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)

  const stats = useResource<ModerationStats>(`${prefix}/stats`)
  const query = new URLSearchParams({
    status, targetType, page: String(page), size: '20',
    ...(label !== 'ALL' ? { label } : {}),
  })
  const cases = useResource<CasePage>(`${prefix}/cases?${query}`)

  function reload() {
    stats.refresh()
    cases.refresh()
  }

  function openReview(item: CaseSummary) {
    setActive(item)
    setNote(item.reviewNote ?? '')
    setConfirmedLabel(item.finalLabel && item.finalLabel > 0 ? item.finalLabel : item.predictedLabel)
    setError('')
    dialog.current?.showModal()
  }

  function closeReview() {
    dialog.current?.close()
  }

  async function submitDecision(decision: 'RESTORE' | 'CONFIRM_HIDDEN') {
    if (!active || pending) return
    setPending(true)
    setError('')
    try {
      await request(`${prefix}/cases/${active.id}/review`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          finalLabel: decision === 'RESTORE' ? 0 : confirmedLabel,
          note: note.trim() || null,
        }),
      })
      closeReview()
      setNotice(
        decision === 'RESTORE'
          ? 'Đã mở lại nội dung cho người dùng và lưu mẫu sạch cho lần huấn luyện tiếp theo.'
          : 'Đã xác nhận vi phạm, giữ ẩn nội dung và lưu mẫu cho lần huấn luyện tiếp theo.',
      )
      reload()
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setPending(false)
    }
  }

  const statData = stats.data
  const data = cases.data

  return <div className="page">
    <div className="page-intro">
      <div>
        <h2>Trung tâm kiểm duyệt</h2>
        <p>Quản lý bài viết và bình luận bị hệ thống gắn cờ OFFENSIVE / HATE và xử lý khiếu nại của người dùng.</p>
      </div>
      <Button onClick={reload} disabled={cases.loading || stats.loading}>Làm mới</Button>
    </div>

    {notice && <div className="notice-toast">
      <p role="status">{notice}</p>
      <Button variant="ghost" icon="x" aria-label="Đóng thông báo" onClick={() => setNotice('')} />
    </div>}

    <div className="kpi-grid moderation-kpis">
      {statData ? <>
        <article className="kpi">
          <div><p>Khiếu nại chờ duyệt</p><strong>{formatNumber(statData.appealed)}</strong><span>Ưu tiên xử lý</span></div>
          <div className="kpi-icon"><Icon name="alert" /></div>
        </article>
        <article className="kpi">
          <div><p>Đang tự động ẩn</p><strong>{formatNumber(statData.autoHidden)}</strong><span>Chưa có khiếu nại</span></div>
          <div className="kpi-icon"><Icon name="shield" /></div>
        </article>
        <article className="kpi">
          <div><p>Đã duyệt mở lại</p><strong>{formatNumber(statData.restored)}</strong><span>Báo nhầm (CLEAN)</span></div>
          <div className="kpi-icon"><Icon name="check" /></div>
        </article>
        <article className="kpi">
          <div><p>Mẫu học từ Admin</p><strong>{formatNumber(statData.feedbackSamples)}</strong><span>Tự động gộp khi train</span></div>
          <div className="kpi-icon"><Icon name="spark" /></div>
        </article>
      </> : Array.from({ length: 4 }, (_, i) => <div className="kpi" key={i}>
        <div className="skeleton-stack"><Skeleton width={96} /><Skeleton width={54} height={26} /></div>
        <Skeleton width={34} height={34} />
      </div>)}
    </div>

    <div className="tab-strip" role="tablist" aria-label="Lọc trạng thái kiểm duyệt">
      {[
        ['APPEALED', `Khiếu nại chờ duyệt${statData ? ` (${statData.appealed})` : ''}`],
        ['AUTO_HIDDEN', `Tự động ẩn${statData ? ` (${statData.autoHidden})` : ''}`],
        ['RESOLVED', 'Đã xử lý'],
        ['ALL', 'Tất cả'],
      ].map(([key, text]) => (
        <button key={key} role="tab" aria-selected={status === key}
          className={`tab-btn ${status === key ? 'active' : ''}`}
          onClick={() => { setStatus(key); setPage(0) }}>{text}</button>
      ))}
    </div>

    <div className="filterbar">
      <Select aria-label="Loại nội dung" value={targetType} onChange={e => { setTargetType(e.target.value); setPage(0) }}>
        <option value="ALL">Mọi loại nội dung</option>
        <option value="BLOG">Bài viết</option>
        <option value="COMMENT">Bình luận</option>
      </Select>
      <Select aria-label="Nhãn vi phạm" value={label} onChange={e => { setLabel(e.target.value); setPage(0) }}>
        <option value="ALL">Cả OFFENSIVE & HATE</option>
        <option value="2">Thù địch (HATE)</option>
        <option value="1">Xúc phạm (OFFENSIVE)</option>
      </Select>
    </div>

    <ResourceState {...cases} label="Đang tải danh sách kiểm duyệt" skeleton={<TableSkeleton columns={columns} />} />

    {data && <>
      {data.items.length ? <div className="table-shell"><table>
        <thead><tr>{columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{data.items.map(item => {
          const st = statusLabels[item.status] ?? { label: item.status, tone: 'neutral' }
          return <tr key={item.id}>
            <td>
              <div className="moderation-preview">
                <p className="content-preview">{item.content}</p>
                {item.appealReason && <small className="appeal-chip">Khiếu nại: “{item.appealReason}”</small>}
              </div>
            </td>
            <td><Badge>{item.targetType === 'BLOG' ? 'Bài viết' : 'Bình luận'}</Badge></td>
            <td><div className="author"><Avatar name={item.authorFullname || item.authorUsername} /><span>@{item.authorUsername}</span></div></td>
            <td>
              <Badge tone="danger">{labelText(item.predictedLabel)}</Badge>
              <small className="model-meta">Độ tin cậy {pct(item.confidence)}</small>
            </td>
            <td><Badge tone={st.tone}>{st.label}</Badge></td>
            <td className="muted"><time dateTime={item.updatedAt}>{formatTime(item.updatedAt)}</time></td>
            <td><Button variant={item.status === 'APPEALED' ? 'primary' : 'secondary'} onClick={() => openReview(item)}>Xem xét</Button></td>
          </tr>
        })}</tbody>
      </table></div> : <Empty icon="shield" title="Không có hồ sơ nào trong mục này"
        text="Các bài viết hoặc bình luận bị gắn cờ HATE / OFFENSIVE sẽ xuất hiện tại đây để quản trị viên xem xét." />}
      <Pagination page={data.page} hasNext={(data.page + 1) * data.size < data.total} onPage={setPage} />
    </>}

    <dialog className="modal admin-dialog moderation-dialog" ref={dialog} aria-labelledby="mod-review-title"
      onCancel={e => { if (pending) e.preventDefault() }}>
      {active && <form onSubmit={(e: FormEvent) => e.preventDefault()}>
        <div className="modal-head">
          <h2 id="mod-review-title">Xem xét {active.targetType === 'BLOG' ? 'bài viết' : 'bình luận'} bị ẩn</h2>
        </div>
        <div className="modal-body moderation-modal-body">
          <div className="moderation-meta-row">
            <span>Tác giả: <strong>{active.authorFullname}</strong> (@{active.authorUsername})</span>
            <Badge tone="danger">{labelText(active.predictedLabel)} · {pct(active.confidence)}</Badge>
          </div>

          <div className="moderation-quote">
            <small>Nội dung bị gắn cờ</small>
            <p>{active.content}</p>
          </div>

          {active.appealReason && <div className="moderation-appeal-box">
            <small>Lý do khiếu nại của người dùng {active.appealedAt ? `· ${formatTime(active.appealedAt)}` : ''}</small>
            <p>{active.appealReason}</p>
          </div>}

          <label className="template-field">
            Nhãn xác nhận nếu giữ ẩn (dùng để huấn luyện lại mô hình)
            <Select value={String(confirmedLabel)} onChange={e => setConfirmedLabel(Number(e.target.value))} disabled={pending}>
              <option value="1">1 — Xúc phạm / không chuẩn mực (OFFENSIVE)</option>
              <option value="2">2 — Công kích / thù địch (HATE)</option>
            </Select>
          </label>

          <label className="template-field">
            Ghi chú phản hồi cho người dùng (không bắt buộc)
            <textarea rows={3} maxLength={1000} value={note} disabled={pending}
              placeholder="Ví dụ: Nội dung đã được xem xét lại và phù hợp tiêu chuẩn cộng đồng."
              onChange={e => setNote(e.target.value)} />
          </label>

          {error && <p role="alert" className="danger-text">{error}</p>}
        </div>
        <div className="modal-actions moderation-actions">
          <Button onClick={closeReview} disabled={pending}>Đóng</Button>
          <Button variant="secondary" disabled={pending} onClick={() => void submitDecision('CONFIRM_HIDDEN')}>
            {pending ? 'Đang lưu…' : 'Giữ ẩn (Xác nhận vi phạm)'}
          </Button>
          <Button variant="primary" disabled={pending} onClick={() => void submitDecision('RESTORE')}>
            {pending ? 'Đang lưu…' : 'Mở lại nội dung (Nhầm lẫn)'}
          </Button>
        </div>
      </form>}
    </dialog>
  </div>
}
