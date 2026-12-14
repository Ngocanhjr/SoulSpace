import { useState } from 'react'
import { Empty, Icon, ResourceState, SectionHead, Select, Skeleton, formatNumber, jobLabels, useResource } from './ui'

export type Topic = {
  id: string | null
  slug: string
  name: string
  posts: number
  comments: number
}

type Point = { date: string; users: number; posts: number; comments: number }
type DashboardData = {
  totals: { users: number; posts: number; comments: number }
  users: number
  posts: number
  comments: number
  classified: number
  unclassified: number
  jobs: Record<string, number>
  activeModel: { id: string; version: string } | null
  series: Point[]
  topics: Topic[]
}

const modelNames: Record<string, string> = {
  phobert_base_v2: 'PhoBERT-base-v2',
  bilstm_2layer: 'BiLSTM (2-layer)',
  textcnn_1d: 'TextCNN-1D',
  tfidf_logreg: 'TF-IDF + LogReg',
  bilstm: 'BiLSTM', phobert_large: 'PhoBERT-large',
  visobert: 'ViSoBERT', xlm_roberta: 'XLM-RoBERTa',
}
const shortDate = (date: string) => date.slice(5).split('-').reverse().join('/')
const colors = ['#c28a3c', '#79aaa5', '#306d70', '#c45b5b', '#8a9a9f']

function LineChart({ points, fields, title }: { points: Point[]; fields: ('users' | 'posts' | 'comments')[]; title: string }) {
  if (!points.some(point => fields.some(field => point[field]))) return <Empty title="Chưa có dữ liệu trong kỳ" />
  const height = 160
  const width = 620
  const max = Math.max(2, ...points.flatMap(point => fields.map(field => point[field])))
  const positions = (field: (typeof fields)[number]) => points.map((point, i) => [
    points.length === 1 ? width / 2 : i * width / (points.length - 1),
    height - point[field] * 140 / max,
  ])
  const dateLabels = points.filter((_, index) => index === 0 || index === points.length - 1 || index % Math.ceil(points.length / 5) === 0)

  return <div className="chart-wrap">
    <div className="chart-y" aria-hidden="true"><span>{formatNumber(max)}</span><span>{formatNumber(Math.floor(max / 2))}</span><span>0</span></div>
    <svg className="line-chart" viewBox="0 0 620 165" preserveAspectRatio="none" role="img" aria-label={title}>
      <path className="grid" d="M0 20H620M0 90H620M0 160H620" />
      {fields.map((field, index) => {
        const coords = positions(field)
        return <g key={field}>
          {index === 0 && coords.length > 1 && <polygon className="area" points={`0,160 ${coords.join(' ')} 620,160`} />}
          <polyline className={`line ${index === 0 ? 'line-a' : 'line-b'}`} points={coords.join(' ')} />
          {coords.map(([x, y], i) => <circle key={points[i].date} cx={x} cy={y} r={coords.length < 40 ? 2.5 : 1.5} fill={index === 0 ? 'var(--color-accent)' : '#79aaa5'}>
            <title>{shortDate(points[i].date)} · {formatNumber(points[i][field])}</title>
          </circle>)}
        </g>
      })}
    </svg>
    <div className="chart-x">{dateLabels.map(point => <span key={point.date}>{shortDate(point.date)}</span>)}</div>
  </div>
}

function JobChart({ jobs }: { jobs: Record<string, number> }) {
  const entries = Object.keys(jobLabels).filter(key => key !== 'UNCLASSIFIED')
    .map((key, index) => ({ key, color: colors[index], count: jobs[key] ?? 0 }))
  const total = entries.reduce((sum, entry) => sum + entry.count, 0)
  if (!total) return <Empty title="Chưa có tác vụ phân loại trong kỳ" />

  let offset = 0
  return <div className="donut-layout job-chart">
    <div className="donut" aria-hidden="true">
      <svg viewBox="0 0 42 42">
        <circle className="donut-track" cx="21" cy="21" r="15.9" />
        {entries.map(({ key, color, count }) => {
          const size = 100 * count / total
          const start = offset
          offset += size
          return count > 0 && <circle key={key} cx="21" cy="21" r="15.9" pathLength="100" stroke={color}
            strokeDasharray={`${size} ${100 - size}`} strokeDashoffset={-start} />
        })}
      </svg>
      <div><strong>{formatNumber(total)}</strong><span>tác vụ</span></div>
    </div>
    <div className="legend">{entries.map(({ key, color, count }) =>
      <div key={key}><i className="dot" style={{ backgroundColor: color }} /><span>{jobLabels[key]}</span><strong>{formatNumber(count)}</strong></div>
    )}</div>
  </div>
}

function DashboardSkeleton() {
  return <>
    <div className="kpi-grid">{Array.from({ length: 8 }, (_, index) => <div className="kpi" key={index}>
      <div className="skeleton-stack"><Skeleton width={96} /><Skeleton width={62} height={28} /><Skeleton width={56} /></div>
      <Skeleton width={34} height={34} />
    </div>)}</div>
    <div className="grid-2">
      <div className="panel skeleton-stack"><Skeleton width={144} /><Skeleton height={190} /></div>
      <div className="panel skeleton-stack"><Skeleton width={125} /><div className="donut-layout">
        <Skeleton className="skeleton-circle" width={150} height={150} /><div className="legend skeleton-stack"><Skeleton /><Skeleton /><Skeleton /></div>
      </div></div>
    </div>
    <div className="grid-2 equal">
      <div className="panel skeleton-stack"><Skeleton width={144} /><Skeleton height={190} /></div>
      <div className="panel skeleton-stack"><Skeleton width={125} />{Array.from({ length: 5 }, (_, index) => <Skeleton key={index} height={22} />)}</div>
    </div>
  </>
}

export default function Dashboard({ name, goTopic, goModels }: { name: string; goTopic: (topic: Topic) => void; goModels: () => void }) {
  const [days, setDays] = useState('7')
  const resource = useResource<DashboardData>(`/api/v1/admin/dashboard?days=${days}`)
  const active = useResource<{ id: string; name: string; version: string }>('/api/v1/admin/topic-classification/models/active')
  const data = resource.data
  const selected = data?.activeModel
  const modelName = active.data?.name ?? (selected ? modelNames[selected.id] ?? selected.id : 'Chưa kích hoạt')
  const modelNote = active.data ? `Phiên bản ${active.data.version}` : active.error ? 'Chưa xác nhận được trạng thái' : selected ? 'Đã chọn, chưa hoạt động' : ''
  const rangeLabels: Record<string, string> = {
    '1': 'hôm nay',
    '7': '7 ngày gần nhất',
    '30': '30 ngày gần nhất',
    '90': '90 ngày gần nhất',
    '365': '365 ngày gần nhất',
  }
  const rangeLabel = rangeLabels[days] ?? `${days} ngày gần nhất`
  const allTime = (count: number) => `Toàn hệ thống: ${formatNumber(count)}`
  const inRange = `Trong ${rangeLabel}`
  const kpis: [string, number | string, string, string?][] = data ? [
    ['Người dùng mới', data.users, 'users', allTime(data.totals.users)],
    ['Bài viết công khai', data.posts, 'post', allTime(data.totals.posts)],
    ['Bình luận công khai', data.comments, 'comment', allTime(data.totals.comments)],
    ['Bài đã gán chủ đề', data.classified, 'check', inRange],
    ['Bài chưa gán chủ đề', data.unclassified, 'content', inRange],
    ['Tác vụ đang chờ', data.jobs.PENDING, 'clock', inRange],
    ['Tác vụ thất bại', data.jobs.FAILED, 'alert', inRange],
    ['Mô hình phân loại', modelName, 'spark', modelNote],
  ] : []
  const topics = data?.topics.filter(topic => topic.id !== null) ?? []
  const maxPosts = Math.max(1, ...topics.map(topic => topic.posts))

  return <div className="page">
    <div className="welcome"><div><h2>Xin chào, {name}</h2><p>Thống kê người dùng, bài viết và phân loại trong {rangeLabel}.</p></div>
      <Select aria-label="Khoảng thời gian" value={days} onChange={event => setDays(event.target.value)}>
        <option value="1">Hôm nay</option><option value="7">7 ngày gần nhất</option><option value="30">30 ngày gần nhất</option>
        <option value="90">90 ngày gần nhất</option><option value="365">365 ngày gần nhất</option>
      </Select>
    </div>
    <ResourceState {...resource} skeleton={<DashboardSkeleton />} label="Đang tải tổng quan" />
    {data && <>
      <div className="kpi-grid">{kpis.map(([label, value, icon, note]) => <article className="kpi" key={label}>
        <div><p>{label}</p><strong>{icon === 'spark' && active.loading
          ? <span className="skeleton-frame" role="status" aria-label="Đang xác minh mô hình"><Skeleton width={94} height={27} /></span>
          : typeof value === 'number' ? formatNumber(value) : value}</strong>
          {note && <span>{note}</span>}
        </div><div className="kpi-icon"><Icon name={icon} /></div>
      </article>)}</div>
      <div className="grid-2">
        <section className="panel">
          <SectionHead title="Tăng trưởng người dùng" subtitle="Lượt đăng ký mới mỗi ngày" />
          <LineChart points={data.series} fields={['users']} title="Người dùng mới theo ngày" />
        </section>
        <section className="panel">
          <SectionHead title="Tác vụ phân loại" subtitle="Trạng thái hiện tại của bài đăng trong kỳ" action={<button className="btn btn-link" onClick={goModels}>Quản lý mô hình <Icon name="arrow" size={15} /></button>} />
          <JobChart jobs={data.jobs} />
        </section>
      </div>
      <div className="grid-2 equal">
        <section className="panel">
          <SectionHead title="Bài viết và bình luận" subtitle="Số lượng theo ngày" action={<div className="legend-inline">
            <span><i className="dot slate" />Bài viết</span><span><i className="dot pale" />Bình luận</span>
          </div>} />
          <LineChart points={data.series} fields={['posts', 'comments']} title="Bài viết và bình luận theo ngày" />
        </section>
        <section className="panel">
          <SectionHead title="Phân bố chủ đề" subtitle="Một bài viết có thể thuộc nhiều chủ đề." />
          {topics.length ? <div className="bar-chart">{topics.map(topic => <button key={topic.slug} onClick={() => goTopic(topic)}>
            <span>{topic.name}</span><div><i style={{ width: `${100 * topic.posts / maxPosts}%` }} /><em>{formatNumber(topic.posts)} bài viết</em></div>
            <small>{formatNumber(topic.comments)} bình luận</small>
          </button>)}</div> : <Empty title="Chưa có chủ đề" />}
        </section>
      </div>
    </>}
  </div>
}
