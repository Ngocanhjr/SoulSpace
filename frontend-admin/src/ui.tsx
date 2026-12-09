import { useEffect, useState } from 'react'
import type { ReactNode, ButtonHTMLAttributes, SelectHTMLAttributes } from 'react'
import { errorMessage, request } from './api'
const paths: Record<string, string> = {
  dashboard: 'M3 10.5 12 3l9 7.5M5 9.5V21h14V9.5M9 21v-7h6v7',
  content: 'M4 5h16v14H4zM8 9h8M8 13h5',
  shield: 'M12 3 5 6v5c0 5 3 8 7 10 4-2 7-5 7-10V6zM9 12l2 2 4-5',
  activity: 'M3 12h4l2-6 4 12 2-6h6',
  settings: 'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 8 8 0 0 1-2 .8 1.7 1.7 0 0 0-1.2 1.5v.2h-4v-.2A1.7 1.7 0 0 0 6.6 20a8 8 0 0 1-2-.8 1.7 1.7 0 0 0-1.9.3l-.1.1L0 17l.1-.1A1.7 1.7 0 0 0 .4 15a8 8 0 0 1-.8-2A1.7 1.7 0 0 0-2 11.8h-.2v-4h.2A1.7 1.7 0 0 0-.4 6.6a8 8 0 0 1 .8-2 1.7 1.7 0 0 0-.3-1.9L0 2.6 2.8 0l.1.1a1.7 1.7 0 0 0 1.9.3 8 8 0 0 1 2-.8A1.7 1.7 0 0 0 8-2v-.2h4v.2a1.7 1.7 0 0 0 1.2 1.6 8 8 0 0 1 2 .8 1.7 1.7 0 0 0 1.9-.3l.1-.1L20 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9 8 8 0 0 1 .8 2A1.7 1.7 0 0 0 22 8h.2v4H22a1.7 1.7 0 0 0-1.6 1.2 8 8 0 0 1-1 1.8z',
  logout: 'M10 17l5-5-5-5M15 12H3M17 4h3v16h-3',
  switch: 'M4 8h16m-5-5 5 5-5 5M20 16H4m5-5-5 5 5 5',
  bell: 'M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4',
  users: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8',
  post: 'M4 4h16v16H4zM8 8h8M8 12h8M8 16h5',
  comment: 'M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z',
  alert: 'M12 3 2 21h20zM12 9v5M12 18h.01',
  search: 'M21 21l-4.4-4.4M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
  chevron: 'M9 18l6-6-6-6',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  check: 'm5 12 4 4L19 6',
  x: 'M18 6 6 18M6 6l12 12',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6',
  clock: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 6v6l4 2',
  arrow: 'M5 12h14M13 6l6 6-6 6',
  menu: 'M4 7h16M4 12h16M4 17h16',
  spark: 'M12 3l1.4 4.1L17 8.5l-3.6 2.1L12 15l-1.4-4.4L7 8.5l3.6-1.4zM5 15l.8 2.2L8 18l-2.2.8L5 21l-.8-2.2L2 18l2.2-.8z',
}

export function Icon({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>
}

export function Avatar({ name, url, dark = false }: { name: string; url?: string | null; dark?: boolean }) {
  const initials = name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase()
  return <span className={`avatar ${dark ? 'avatar-dark' : ''}`}>
    {initials}{url && <img src={url} alt="" onError={event => { event.currentTarget.hidden = true }} />}
  </span>
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: string }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

export function Button({ children, variant = 'secondary', icon, className = '', ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: string; icon?: string }) {
  return <button type="button" className={`btn btn-${variant} ${className}`} {...props}>
    {icon && <Icon name={icon} size={16} />}{children}
  </button>
}

export function Search({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder: string }) {
  return <label className="search"><Icon name="search" size={16} />
    <input type="search" aria-label={placeholder} value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder} />
  </label>
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className="select" {...props} />
}

export function SectionHead({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return <div className="section-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>
}

export function Empty({ title, text, icon = 'search', action }: { title: string; text?: ReactNode; icon?: string; action?: ReactNode }) {
  return <div className="empty"><div className="kpi-icon"><Icon name={icon} /></div><h3>{title}</h3>{text && <p>{text}</p>}{action}</div>
}

export function Pagination({ page, hasNext, onPage }: { page: number; hasNext: boolean; onPage: (value: number) => void }) {
  if (!page && !hasNext) return null
  return <nav className="pagination" aria-label="Phân trang">
    <span>Trang {page + 1}</span>
    <div><Button disabled={!page} onClick={() => onPage(page - 1)}>Trước</Button><Button disabled={!hasNext} onClick={() => onPage(page + 1)}>Sau</Button></div>
  </nav>
}

export function useResource<T>(path: string, enabled = true) {
  const [result, setResult] = useState<{ path: string; attempt: number; data: T | null; error: string }>()
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    request<T>(path, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setResult({ path, attempt, data, error: '' }) })
      .catch(error => {
        if (controller.signal.aborted) return
        setResult(previous => ({ path, attempt, data: previous?.path === path ? previous.data : null, error: errorMessage(error) }))
      })
    return () => controller.abort()
  }, [path, attempt, enabled])
  const current = result?.path === path ? result : undefined
  const loading = enabled && current?.attempt !== attempt
  return {
    data: current?.data ?? null,
    error: current?.error ?? '',
    loading,
    initialLoading: loading && current?.error !== '' && current?.data == null,
    replace: (data: T) => setResult({ path, attempt, data, error: '' }),
    refresh: () => setAttempt(value => value + 1),
  }
}

export function Skeleton({ width, height, className = '' }: { width?: number | string; height?: number; className?: string }) {
  return <span className={`skeleton ${className}`} style={{ width, height }} aria-hidden="true" />
}

export function TableSkeleton({ columns }: { columns: string[] }) {
  return <div className="table-shell" aria-hidden="true"><table>
    <thead><tr>{columns.map(label => <th key={label}>{label}</th>)}</tr></thead>
    <tbody>{Array.from({ length: 5 }, (_, row) => <tr key={row}>
      {columns.map((label, index) => <td key={label}><Skeleton width={index === 0 ? '82%' : '65%'} /></td>)}
    </tr>)}</tbody>
  </table></div>
}

export function ResourceState({ loading, initialLoading, error, refresh, skeleton, label = 'Đang tải dữ liệu' }: {
  loading: boolean; initialLoading: boolean; error: string; refresh: () => void; skeleton?: ReactNode; label?: string;
}) {
  if (loading) return initialLoading && skeleton ? <div className="skeleton-frame" role="status" aria-label={label}>{skeleton}</div> : null
  if (error) return <div className="resource-message"><p className="danger-text" role="alert">{error}</p><Button onClick={refresh}>Thử lại</Button></div>
  return null
}

const numbers = new Intl.NumberFormat('vi-VN')
const timestamps = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'short', timeStyle: 'short', timeZone: 'Asia/Ho_Chi_Minh' })
export const formatNumber = (value: number) => numbers.format(value)
export const formatTime = (value: string) => timestamps.format(new Date(value))

export const jobStates = {
  PENDING: 'Đang chờ', PROCESSING: 'Đang xử lý', COMPLETED: 'Đã xử lý',
  FAILED: 'Thất bại', SKIPPED: 'Đã bỏ qua',
}
export const jobLabels: Record<string, string> = { ...jobStates, UNCLASSIFIED: 'Chưa gán chủ đề' }
