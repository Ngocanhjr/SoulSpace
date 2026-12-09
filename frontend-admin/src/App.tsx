import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, errorMessage, request } from './api'
import Content from './Content'
import Dashboard from './Dashboard'
import type { Topic } from './Dashboard'
import ModelManagement from './ModelManagement'
import {
  Avatar, Badge, Button, Empty, Icon, Pagination, ResourceState, SectionHead, formatTime, useResource,
} from './ui'

const auth = '/api/v1/auth'
const userApp = (import.meta.env.VITE_USER_APP_URL || 'http://localhost:5173').replace(/\/+$/, '')
const titles = {
  dashboard: 'Tổng quan', content: 'Quản lý nội dung', moderation: 'Trung tâm kiểm duyệt',
  models: 'Quản lý mô hình', logs: 'Nhật ký hoạt động', settings: 'Cài đặt',
}
type Page = keyof typeof titles
type User = { id: string; username: string; avatarUrl: string | null; role: string }
type Activity = { id: number | string; action: string; target: string | null; result: string | null; createdAt: string | null }
type ActorActivity = Activity & { actor: string | null }

const actionLabels: Record<string, string> = {
  ACTIVATE_MODEL: 'Kích hoạt mô hình', TEST_PREDICTION: 'Thử phân loại',
  RECLASSIFY_JOBS: 'Đưa bài viết vào hàng đợi', ASSIGN_TOPICS: 'Gán chủ đề thủ công',
  RECLASSIFY_POST: 'Phân loại lại bài viết', CLASSIFICATION_FAILED: 'Tác vụ phân loại thất bại',
}
const targetLabels: Record<string, string> = {
  ALL: 'Mọi bài viết đủ điều kiện', FAILED: 'Các tác vụ thất bại', UNCLASSIFIED: 'Bài chưa gán chủ đề', ONE: 'Một bài viết',
}
const resultLabels: Record<string, string> = {
  SUCCESS: 'Thành công', FAILED: 'Thất bại', CLASSIFICATION_ERROR: 'Lỗi phân loại',
  VALIDATION_FAILED: 'Dữ liệu không hợp lệ', SERVICE_UNAVAILABLE: 'Dịch vụ không khả dụng',
  TOPIC_MODEL_ERROR: 'Lỗi mô hình', CONCURRENT_MODIFICATION: 'Đang có thay đổi khác',
}
const activityLabel = (item: Activity) => actionLabels[item.action] ?? item.action
const resultLabel = (item: Activity) => item.result ? resultLabels[item.result] ?? item.result : '—'

function readPage(): Page {
  const candidate = window.location.hash.replace(/^#\//, '')
  return Object.prototype.hasOwnProperty.call(titles, candidate) ? candidate as Page : 'dashboard'
}

function Sidebar({ page, setPage, open, close, user, name, logout, loggingOut }: {
  page: Page; setPage: (page: Page) => void; open: boolean; close: () => void;
  user: User; name: string; logout: () => void; loggingOut: boolean
}) {
  const nav = (item: Page, icon: string) => <button className={`nav-item ${page === item ? 'active' : ''}`}
    aria-current={page === item ? 'page' : undefined} onClick={() => { setPage(item); close() }}>
    <Icon name={icon} /><span>{titles[item]}</span>
  </button>
  return <>
    {open && <button className="scrim" onClick={close} aria-label="Đóng điều hướng" />}
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <div className="brand"><div className="brand-mark">S</div><div><strong>SoulSpace</strong><span>Quản trị</span></div></div>
      <nav aria-label="Không gian làm việc"><p>Không gian làm việc</p>{nav('dashboard', 'dashboard')}{nav('content', 'content')}{nav('moderation', 'shield')}</nav>
      <div className="sidebar-bottom">
        <nav aria-label="Hệ thống"><p>Hệ thống</p>{nav('models', 'spark')}{nav('logs', 'activity')}{nav('settings', 'settings')}
          <button className="nav-item" onClick={logout} disabled={loggingOut}><Icon name="logout" /><span>{loggingOut ? 'Đang đăng xuất…' : 'Đăng xuất'}</span></button>
        </nav>
        <div className="admin-card"><Avatar name={name} url={user.avatarUrl} dark /><div><strong title={name}>{name}</strong>
          <span>Quản trị viên ({user.role})</span></div>
        </div>
      </div>
    </aside>
  </>
}

function Header({ title, breadcrumb, onMenu }: { title: string; breadcrumb?: string[]; onMenu: () => void }) {
  const [open, setOpen] = useState(false)
  const anchor = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const resource = useResource<Activity[]>(open ? '/api/v1/admin/notifications' : null)

  useEffect(() => {
    if (!open) return
    const clickOutside = (event: MouseEvent) => {
      if (!anchor.current?.contains(event.target as Node)) setOpen(false)
    }
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false)
        trigger.current?.focus()
      }
    }
    document.addEventListener('mousedown', clickOutside)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('mousedown', clickOutside)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  return <header className="topbar">
    <div className="title-group">
      <button className="mobile-menu" aria-label="Mở điều hướng" onClick={onMenu}><Icon name="menu" /></button>
      <div>{breadcrumb && <div className="breadcrumb">{breadcrumb.join(' / ')}</div>}<h1>{title}</h1></div>
    </div>
    <div className="top-actions">
      <div className="notification-anchor" ref={anchor}>
        <button ref={trigger} className={`icon-btn ${open ? 'is-open' : ''}`} onClick={() => {
          if (!open) resource.refresh()
          setOpen(!open)
        }} aria-label="Thông báo" aria-expanded={open} aria-controls="admin-notifications"><Icon name="bell" /></button>
        {open && <section className="notification-panel" id="admin-notifications" aria-labelledby="notification-title">
          <div className="notification-head"><div><h2 id="notification-title">Thông báo</h2><span>Sự kiện phân loại chủ đề gần đây</span></div>
            <button onClick={resource.refresh} disabled={resource.loading}>Làm mới</button></div>
          <div className="notification-list">
            <ResourceState {...resource} />
            {resource.data?.length === 0 && <Empty title="Chưa có thông báo" />}
            {resource.data?.map(item => <div className="notification-item" key={item.id}>
              <span className="notification-icon"><Icon name={item.result === 'SUCCESS' ? 'check' : 'alert'} size={17} /></span>
              <div className="notification-copy"><strong>{activityLabel(item)}</strong><span>{resultLabel(item)}</span>
                {item.target && <small>{targetLabels[item.target] ?? item.target}</small>}
                {item.createdAt ? <time dateTime={item.createdAt}>{formatTime(item.createdAt)}</time> : '—'}
              </div>
            </div>)}
          </div>
        </section>}
      </div>
    </div>
  </header>
}

function Logs() {
  const [page, setPage] = useState(0)
  const resource = useResource<{ items: ActorActivity[]; page: number; hasNext: boolean }>(`/api/v1/admin/activity?page=${page}`)
  const data = resource.data
  return <div className="page">
    <div className="page-intro"><div><h2>Nhật ký hoạt động</h2><p>Lịch sử thao tác quản trị trên SoulSpace.</p></div>
      <Button onClick={resource.refresh} disabled={resource.loading}>Làm mới</Button></div>
    <ResourceState {...resource} />
    {data && <>
      {data.items.length ? <div className="table-shell"><table><thead><tr>
        <th>Người thực hiện</th><th>Thao tác</th><th>Đối tượng</th><th>Thời gian</th><th>Kết quả</th>
      </tr></thead><tbody>
        {data.items.map(item => <tr key={item.id}>
          <td>{item.actor || '—'}</td><td>{activityLabel(item)}</td><td>{item.target ? targetLabels[item.target] ?? item.target : '—'}</td>
          <td>{item.createdAt ? <time dateTime={item.createdAt}>{formatTime(item.createdAt)}</time> : '—'}</td>
          <td><Badge tone={item.result === 'SUCCESS' ? 'positive' : 'danger'}>{resultLabel(item)}</Badge></td>
        </tr>)}
      </tbody></table></div> : <Empty title="Chưa có hoạt động quản trị" />}
      <Pagination page={data.page} hasNext={data.hasNext} onPage={setPage} />
    </>}
  </div>
}

function Moderation() {
  return <div className="page">
    <div className="page-intro"><div><h2>Trung tâm kiểm duyệt</h2><p>Báo cáo, cảnh báo và xử lý vi phạm.</p></div></div>
    <div className="status-panel"><div className="status-intro"><div className="kpi-icon"><Icon name="shield" /></div>
      <div><h3>Kiểm duyệt chưa khả dụng</h3><p>SoulSpace chưa có quy trình báo cáo, gửi cảnh báo hoặc ẩn nội dung dành cho quản trị viên.</p></div>
    </div></div>
  </div>
}

function Settings({ goModels }: { goModels: () => void }) {
  return <div className="page settings-page">
    <div className="page-intro"><div><h2>Cài đặt</h2></div></div>
    <section className="settings-section">
      <SectionHead title="Phân loại chủ đề" subtitle="Xem ngưỡng dự đoán và chọn mô hình từ trang quản lý mô hình." />
      <Button onClick={goModels}>Quản lý mô hình</Button>
    </section>
    <section className="settings-section">
      <SectionHead title="Kiểm duyệt" subtitle="Cấu hình cảnh báo và kiểm duyệt chưa khả dụng." />
    </section>
  </div>
}

function SignIn({ user, loading, error, onSubmit, onLogout, retry }: {
  user: User | null; loading: boolean; error: string;
  onSubmit: (username: string, password: string) => void; onLogout: () => void; retry: () => void
}) {
  return <main className="login-page"><section className="panel login-panel">
    <div className="brand"><div className="brand-mark">S</div><div><strong>SoulSpace</strong><span>Quản trị</span></div></div>
    {user ? <>
      <h1>Tài khoản chưa có quyền quản trị</h1><p className="muted">Bạn đang đăng nhập với @{user.username}.</p>
      <div className="toolbar"><Button disabled={loading} onClick={retry}>Kiểm tra lại quyền</Button>
        <Button variant="primary" disabled={loading} onClick={onLogout}>Đăng xuất</Button></div>
    </> : <>
      <h1>Đăng nhập quản trị</h1>
      <form onSubmit={(event: FormEvent<HTMLFormElement>) => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        onSubmit(String(form.get('username')).trim(), String(form.get('password')))
      }}>
        <label>Tên đăng nhập<input name="username" autoComplete="username" required disabled={loading} /></label>
        <label>Mật khẩu<input name="password" type="password" autoComplete="current-password" required disabled={loading} /></label>
        <Button variant="primary" type="submit" disabled={loading}>{loading ? 'Đang kiểm tra…' : 'Đăng nhập'}</Button>
      </form>
      <a className="back-link" href={`${userApp}/#/signin`}>Đăng nhập qua SoulSpace</a>
    </>}
    {error && <p role="alert" className="danger-text">{error}</p>}
  </section></main>
}

export default function App() {
  const [page, setPage] = useState(readPage)
  const [topic, setTopic] = useState<Topic | null>(null)
  const [postId, setPostId] = useState<string | null>(null)
  const [menu, setMenu] = useState(false)
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(true)
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const profile = useResource<{ fullname: string }>(user?.role === 'ADMIN' ? `/api/v1/users/${user.id}` : null)
  const name = profile.data?.fullname || user?.username || ''

  const refreshSession = useCallback(async (signal?: AbortSignal) => {
    setChecking(true)
    try {
      const response = await request<{ user: User }>(`${auth}/me`, { signal })
      if (!signal?.aborted) { setUser(response.user); setMessage('') }
    } catch (error) {
      if (signal?.aborted) return
      setUser(null)
      if (!(error instanceof ApiError && error.status === 401)) setMessage(errorMessage(error))
    } finally {
      if (!signal?.aborted) setChecking(false)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const onHashChange = () => setPage(readPage())
    const onSessionChange = (event: Event) => {
      const status = (event as CustomEvent<number>).detail
      if (status === 403) {
        setUser(current => current && { ...current, role: 'USER' })
      } else {
        setUser(null)
        setMessage('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.')
      }
    }
    window.addEventListener('hashchange', onHashChange)
    window.addEventListener('admin-session-changed', onSessionChange)
    void refreshSession(controller.signal)
    return () => {
      controller.abort()
      window.removeEventListener('hashchange', onHashChange)
      window.removeEventListener('admin-session-changed', onSessionChange)
    }
  }, [refreshSession])

  function navigate(destination: Page) {
    setPage(destination)
    window.location.hash = `/${destination}`
  }

  async function login(username: string, password: string) {
    if (pending) return
    setPending(true)
    setMessage('')
    try {
      await request(`${auth}/log-in`, { method: 'POST', body: JSON.stringify({ username, password }) })
      await refreshSession()
    } catch (error) {
      if (error instanceof ApiError && error.code === 'ALREADY_AUTHENTICATED') await refreshSession()
      else setMessage(errorMessage(error))
    } finally {
      setPending(false)
    }
  }

  async function logout() {
    if (pending) return
    setPending(true)
    setMessage('')
    try {
      await request(`${auth}/log-out`, { method: 'POST' })
      setUser(null)
      setTopic(null)
      setPostId(null)
    } catch (error) {
      setMessage(errorMessage(error))
    } finally {
      setPending(false)
    }
  }

  if (checking || user?.role !== 'ADMIN') {
    return <SignIn user={user?.role === 'ADMIN' ? null : user} loading={checking || pending} error={message} onSubmit={login}
      onLogout={logout} retry={() => void refreshSession()} />
  }

  const goModels = () => navigate('models')
  const goTopic = (selected: Topic) => { setTopic(selected); setPostId(null); navigate('content') }
  const breadcrumb = page === 'content' && topic ? [topic.name, ...(postId ? ['Chi tiết bài viết'] : [])] : undefined

  return <div className="app">
    <Sidebar page={page} setPage={destination => {
      if (destination === 'content') { setTopic(null); setPostId(null) }
      navigate(destination)
    }} open={menu} close={() => setMenu(false)} user={user} name={name} logout={logout} loggingOut={pending} />
    <main className="main"><Header title={titles[page]} breadcrumb={breadcrumb} onMenu={() => setMenu(true)} />
      {message && <p role="alert" className="resource-message danger-text">{message}</p>}
      {page === 'dashboard' && <Dashboard name={name} goTopic={goTopic} goModels={goModels} />}
      {page === 'content' && <Content topic={topic} setTopic={setTopic} postId={postId} setPostId={setPostId} />}
      {page === 'moderation' && <Moderation />}
      {page === 'models' && <div className="page"><ModelManagement /></div>}
      {page === 'logs' && <Logs />}
      {page === 'settings' && <Settings goModels={goModels} />}
    </main>
  </div>
}
