import { useEffect, useMemo, useRef, useState } from 'react'
import ModerationModels from './ModerationModels'

type Page = 'dashboard' | 'content' | 'moderation' | 'models' | 'logs' | 'settings'
type ContentLevel = 'topics' | 'bài viết' | 'detail'

const paths: Record<string, string> = {
  dashboard: 'M3 10.5 12 3l9 7.5M5 9.5V21h14V9.5M9 21v-7h6v7',
  content: 'M4 5h16v14H4zM8 9h8M8 13h5',
  shield: 'M12 3 5 6v5c0 5 3 8 7 10 4-2 7-5 7-10V6zM9 12l2 2 4-5',
  activity: 'M3 12h4l2-6 4 12 2-6h6',
  settings: 'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 8 8 0 0 1-2 .8 1.7 1.7 0 0 0-1.2 1.5v.2h-4v-.2A1.7 1.7 0 0 0 6.6 20a8 8 0 0 1-2-.8 1.7 1.7 0 0 0-1.9.3l-.1.1L0 17l.1-.1A1.7 1.7 0 0 0 .4 15a8 8 0 0 1-.8-2A1.7 1.7 0 0 0-2 11.8h-.2v-4h.2A1.7 1.7 0 0 0-.4 6.6a8 8 0 0 1 .8-2 1.7 1.7 0 0 0-.3-1.9L0 2.6 2.8 0l.1.1a1.7 1.7 0 0 0 1.9.3 8 8 0 0 1 2-.8A1.7 1.7 0 0 0 8-2v-.2h4v.2a1.7 1.7 0 0 0 1.2 1.6 8 8 0 0 1 2 .8 1.7 1.7 0 0 0 1.9-.3l.1-.1L20 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9 8 8 0 0 1 .8 2A1.7 1.7 0 0 0 22 8h.2v4H22a1.7 1.7 0 0 0-1.6 1.2 8 8 0 0 1-1 1.8z',
  logout: 'M10 17l5-5-5-5M15 12H3M17 4h3v16h-3',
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

function Icon({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>
}

const topics = [
  { name: 'Giáo dục', icon: '✦', posts: 2847, comments: 14230, recent: 126, flagged: 18 },
  { name: 'Cuộc sống thường ngày', icon: '○', posts: 6432, comments: 27819, recent: 294, flagged: 42 },
  { name: 'Các mối quan hệ', icon: '⌁', posts: 3918, comments: 21604, recent: 182, flagged: 36 },
  { name: 'Sức khỏe tinh thần', icon: '◇', posts: 2651, comments: 18927, recent: 98, flagged: 24 },
  { name: 'Câu chuyện cá nhân', icon: '□', posts: 4106, comments: 20218, recent: 171, flagged: 29 },
  { name: 'Khác', icon: '＋', posts: 1904, comments: 8351, recent: 73, flagged: 14 },
]

const posts = [
  { id: 1, text: 'Tiến bộ nhỏ vẫn là tiến bộ. Hôm nay tôi cuối cùng cũng nộp bài tập đã trì hoãn cả tuần.', author: 'Maya Chen', avatar: 'MC', time: '8 phút trước', comments: 184, reports: 0, status: 'Hiển thị', sentiment: [68, 24, 8] },
  { id: 2, text: 'Phương pháp học nào thực sự thay đổi cách bạn chuẩn bị cho kỳ thi?', author: 'Theo Martin', avatar: 'TM', time: '24 phút trước', comments: 96, reports: 2, status: 'Hiển thị', sentiment: [54, 39, 7] },
  { id: 3, text: 'Điểm số là phản hồi, không phải thước đo giá trị của bạn.', author: 'Leah Brooks', avatar: 'LB', time: '1 giờ trước', comments: 241, reports: 1, status: 'Hiển thị', sentiment: [74, 20, 6] },
  { id: 4, text: 'Danh sách khóa học trực tuyến miễn phí dành cho những ai muốn học khoa học dữ liệu hè này.', author: 'Noah Ellis', avatar: 'NE', time: '2 giờ trước', comments: 58, reports: 7, status: 'Đang xem xét', sentiment: [46, 45, 9] },
  { id: 5, text: 'Tôi cảm thấy mình tụt lại phía sau mọi người. Làm sao để ngừng so sánh bản thân?', author: 'Sara Kim', avatar: 'SK', time: '3 giờ trước', comments: 312, reports: 0, status: 'Hiển thị', sentiment: [38, 30, 32] },
]

const comments = [
  { id: 1, author: 'Jamie Ford', avatar: 'JF', text: 'Rất tự hào vì bạn đã hoàn thành. Bắt đầu thường là phần khó nhất.', time: '3 phút trước', sentiment: 'Tích cực', violation: 'Bình thường', reports: 0, visible: true },
  { id: 2, author: 'Ari Singh', avatar: 'AS', text: 'Đây chính là điều tôi cần đọc hôm nay. Cảm ơn bạn đã chia sẻ.', time: '5 phút trước', sentiment: 'Tích cực', violation: 'Bình thường', reports: 0, visible: true },
  { id: 3, author: 'Robin Hale', avatar: 'RH', text: 'Tôi không đồng ý với cách này, nhưng hiểu vì sao nó hiệu quả với bạn.', time: '11 phút trước', sentiment: 'Tiêu cực', violation: 'Bình thường', reports: 0, visible: true },
  { id: 4, author: 'Khuyến mãi', avatar: 'KM', text: 'Nhận hỗ trợ bài tập tức thì — nhấp vào hồ sơ của tôi để có kết quả đảm bảo!', time: '13 phút trước', sentiment: 'Trung lập', violation: 'Nghi ngờ spam', reports: 3, visible: true },
  { id: 5, author: 'Nina Park', avatar: 'NP', text: 'Bạn có thể chia sẻ cách lên kế hoạch cho những bước cuối không?', time: '19 phút trước', sentiment: 'Trung lập', violation: 'Bình thường', reports: 0, visible: true },
]

const cases = [
  { id: 1, content: 'Nhận hàng nghìn người theo dõi ngay lập tức. Ưu đãi có hạn trong hồ sơ của tôi.', author: 'Growth Wizard', type: 'Bình luận', reason: 'Nghi ngờ spam', source: 'ML phát hiện', confidence: '96%', reports: 4, time: '2 phút trước', severity: 'Cao' },
  { id: 2, content: 'Bạn hoàn toàn không biết mình đang nói gì. Biến đi.', author: 'Ẩn danh 381', type: 'Bình luận', reason: 'Nội dung lạm dụng', source: 'Báo cáo người dùng', confidence: '88%', reports: 12, time: '7 phút trước', severity: 'Cao' },
  { id: 3, content: '“Lời khuyên” này hoàn toàn vô ích và thiếu căn cứ.', author: 'Owen Ray', type: 'Bài viết', reason: 'Nội dung bị báo cáo', source: 'Báo cáo người dùng', confidence: '—', reports: 3, time: '18 phút trước', severity: 'Trung bình' },
  { id: 4, content: 'Danh sách tài nguyên để đối phó với những tuần khó khăn và kiệt sức.', author: 'Mila Jones', type: 'Bài viết', reason: 'Có khả năng gây hại', source: 'Kiểm tra thủ công', confidence: '72%', reports: 1, time: '34 phút trước', severity: 'Thấp' },
]

type AdminNotification = {
  id: number
  category: 'spam' | 'harmful' | 'report' | 'deadline' | 'expired' | 'resolved' | 'completed'
  title: string
  description: string
  context: string
  time: string
  read: boolean
  caseId: number
}

const initialNotifications: AdminNotification[] = [
  { id: 1, category: 'spam', title: 'AI phát hiện 12 bình luận nghi ngờ spam', description: 'Các phát hiện tương tự đã được gộp thành một thông báo để bạn xem xét.', context: 'Chủ đề: Giáo dục · Độ tin cậy trung bình 94%', time: '2 phút trước', read: false, caseId: 1 },
  { id: 2, category: 'harmful', title: 'Phát hiện nội dung có khả năng gây hại', description: 'Một bình luận có dấu hiệu công kích cá nhân và cần được ưu tiên xem xét.', context: 'Bình luận của Ẩn danh 381 · Mức độ cao', time: '7 phút trước', read: false, caseId: 2 },
  { id: 3, category: 'report', title: 'Báo cáo mới từ người dùng', description: 'Ba người dùng đã báo cáo một bài viết vì thông tin thiếu căn cứ.', context: 'Chủ đề: Giáo dục · Bài viết #3821', time: '18 phút trước', read: false, caseId: 3 },
  { id: 4, category: 'deadline', title: 'Cảnh báo sắp hết hạn', description: 'Thời hạn chỉnh sửa nội dung của Maya S. sẽ kết thúc sau 2 giờ.', context: 'Cảnh báo #1048 · Còn lại 2 giờ 14 phút', time: '32 phút trước', read: false, caseId: 4 },
  { id: 5, category: 'expired', title: 'Cảnh báo đã hết hạn', description: 'Người dùng chưa xóa hoặc chỉnh sửa nội dung vi phạm trong vòng 24 giờ.', context: 'Vụ việc #1036 · Cần quyết định cuối cùng', time: '1 giờ trước', read: true, caseId: 2 },
  { id: 6, category: 'resolved', title: 'Vi phạm đã được khắc phục', description: 'Người dùng đã chủ động xóa bình luận bị báo cáo.', context: 'Chủ đề: Các mối quan hệ · Vụ việc #1029', time: '3 giờ trước', read: true, caseId: 3 },
  { id: 7, category: 'completed', title: 'Hoàn tất kiểm duyệt nội dung', description: 'Vụ việc spam đã được xử lý và nội dung không còn hiển thị công khai.', context: 'Xử lý bởi Marcus Lee · Vụ việc #1018', time: 'Hôm qua', read: true, caseId: 1 },
]

function Avatar({ initials, dark = false }: { initials: string; dark?: boolean }) {
  return <span className={`avatar ${dark ? 'avatar-dark' : ''}`}>{initials}</span>
}

function Badge({ children, tone = 'neutral' }: { children: React.ReactNode; tone?: string }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

function Button({ children, variant = 'secondary', icon, onClick, disabled, className = '' }: { children?: React.ReactNode; variant?: string; icon?: keyof typeof paths; onClick?: () => void; disabled?: boolean; className?: string }) {
  return <button className={`btn btn-${variant} ${className}`} onClick={onClick} disabled={disabled}>{icon && <Icon name={icon} size={16} />}{children}</button>
}

function Search({ value, onChange, placeholder = 'Tìm kiếm' }: { value: string; onChange: (v: string) => void; placeholder?: string }) {
  return <label className="search"><Icon name="search" size={16} /><input value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder} /></label>
}

function Select({ children, value, onChange }: { children: React.ReactNode; value?: string; onChange?: (v: string) => void }) {
  return <select className="select" value={value} onChange={e => onChange?.(e.target.value)}>{children}</select>
}

function LineChart({ live = false }: { live?: boolean }) {
  return <div className="chart-wrap">
    <div className="chart-y"><span>{live ? '80' : '25k'}</span><span>{live ? '40' : '20k'}</span><span>0</span></div>
    <svg className="line-chart" viewBox="0 0 620 180" preserveAspectRatio="none" role="img" aria-label={live ? 'Bài viết and bình luận over the last 15 phút' : 'Tăng trưởng người dùng over six months'}>
      <g className="grid"><path d="M0 20H620M0 90H620M0 160H620" /></g>
      <path className="area" d={live ? 'M0 142C55 130 70 110 118 119S190 80 240 105 318 54 365 75 450 96 496 52 560 62 620 25V180H0Z' : 'M0 148C55 140 80 130 118 125S195 111 240 101 315 95 365 72 445 66 496 48 565 38 620 22V180H0Z'} />
      <path className="line line-a" d={live ? 'M0 142C55 130 70 110 118 119S190 80 240 105 318 54 365 75 450 96 496 52 560 62 620 25' : 'M0 148C55 140 80 130 118 125S195 111 240 101 315 95 365 72 445 66 496 48 565 38 620 22'} />
      <path className="line line-b" d={live ? 'M0 158C60 146 82 154 125 137S195 128 245 132 318 100 370 113 444 85 500 104 566 75 620 83' : 'M0 165C70 163 90 150 130 154S200 139 250 145 315 123 370 131 435 110 500 117 565 92 620 99'} />
    </svg>
    <div className="chart-x">{(live ? ['-15m', '-12m', '-9m', '-6m', '-3m', 'Now'] : ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun']).map(x => <span key={x}>{x}</span>)}</div>
  </div>
}

function Donut() {
  return <div className="donut-layout"><div className="donut"><svg viewBox="0 0 42 42" aria-label="Phân bố cảm xúc bình luận"><circle className="donut-track" cx="21" cy="21" r="15.9"/><circle className="donut-positive" cx="21" cy="21" r="15.9" strokeDasharray="62 38" strokeDashoffset="25"/><circle className="donut-neutral" cx="21" cy="21" r="15.9" strokeDasharray="28 72" strokeDashoffset="63"/><circle className="donut-negative" cx="21" cy="21" r="15.9" strokeDasharray="10 90" strokeDashoffset="35"/></svg><div><strong>48.6k</strong><span>bình luận</span></div></div><div className="legend">
    <div><i className="dot positive" /><span>Tích cực</span><strong>62%</strong><small>30,132</small></div>
    <div><i className="dot neutral" /><span>Trung lập</span><strong>28%</strong><small>13,608</small></div>
    <div><i className="dot negative" /><span>Tiêu cực</span><strong>10%</strong><small>4,860</small></div>
  </div></div>
}

function Sidebar({ page, setPage, open, close }: { page: Page; setPage: (p: Page) => void; open: boolean; close: () => void }) {
  const nav = (p: Page, label: string, icon: keyof typeof paths) => <button className={`nav-item ${page === p ? 'active' : ''}`} onClick={() => { setPage(p); close() }}><Icon name={icon} /><span>{label}</span></button>
  return <>
    {open && <button className="scrim" onClick={close} aria-label="Đóng điều hướng" />}
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <div className="brand"><div className="brand-mark">S</div><div><strong>SoulSpace</strong><span>Quản trị</span></div></div>
      <nav><p>Không gian làm việc</p>{nav('dashboard', 'Tổng quan', 'dashboard')}{nav('content', 'Quản lý nội dung', 'content')}{nav('moderation', 'Trung tâm kiểm duyệt', 'shield')}{nav('models', 'Mô hình kiểm duyệt', 'shield')}</nav>
      <div className="sidebar-bottom"><nav><p>Hệ thống</p>{nav('logs', 'Nhật ký hoạt động', 'activity')}{nav('settings', 'Cài đặt', 'settings')}<button className="nav-item"><Icon name="logout" /><span>Đăng xuất</span></button></nav>
        <div className="admin-card"><Avatar initials="EK" dark /><div><strong>Elena Kim</strong><span>Quản trị viên cấp cao</span></div><Icon name="more" /></div>
      </div>
    </aside>
  </>
}

function Header({ title, breadcrumb, onMenu, onOpenCase }: { title: string; breadcrumb?: string[]; onMenu: () => void; onOpenCase: (id: number) => void }) {
  const [open, setOpen] = useState(false)
  const [tab, setTab] = useState<'all' | 'unread'>('all')
  const [loading, setLoading] = useState(false)
  const [notifications, setNotifications] = useState(initialNotifications)
  const panelRef = useRef<HTMLDivElement>(null)
  const unread = notifications.filter(n => !n.read).length
  const visible = tab === 'unread' ? notifications.filter(n => !n.read) : notifications

  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  useEffect(() => {
    const timer = window.setInterval(() => {
      setNotifications(current => {
        const existing = current.find(n => n.category === 'spam' && !n.read)
        if (existing) return current.map(n => n.id === existing.id ? { ...n, title: 'AI phát hiện 16 bình luận nghi ngờ spam', description: '4 phát hiện mới đã được thêm vào nhóm thông báo này.', time: 'Vừa xong' } : n)
        return [{ id: Date.now(), category: 'spam', title: 'AI phát hiện 4 bình luận nghi ngờ spam', description: 'Các phát hiện mới đã được gộp để tránh làm gián đoạn công việc.', context: 'Chủ đề: Cuộc sống thường ngày · Độ tin cậy 91%', time: 'Vừa xong', read: false, caseId: 1 }, ...current]
      })
    }, 30000)
    return () => window.clearInterval(timer)
  }, [])

  const togglePanel = () => {
    const next = !open
    setOpen(next)
    if (next) {
      setLoading(true)
      window.setTimeout(() => setLoading(false), 420)
    }
  }
  const readOne = (id: number) => setNotifications(items => items.map(n => n.id === id ? { ...n, read: true } : n))
  const openNotification = (notification: AdminNotification) => {
    readOne(notification.id)
    setOpen(false)
    onOpenCase(notification.caseId)
  }
  const categoryIcon = (category: AdminNotification['category']): keyof typeof paths =>
    category === 'spam' ? 'spark' : category === 'harmful' || category === 'expired' ? 'alert' : category === 'report' ? 'comment' : category === 'deadline' ? 'clock' : category === 'resolved' ? 'check' : 'shield'

  return <header className="topbar"><div className="title-group"><button className="mobile-menu" onClick={onMenu}><Icon name="menu" /></button><div>{breadcrumb && <div className="breadcrumb">{breadcrumb.map((b, i) => <span key={b}>{i > 0 && ' / '}{b}</span>)}</div>}<h1>{title}</h1></div></div><div className="top-actions"><span className="connection"><i />Đã kết nối thời gian thực</span><div className="notification-anchor" ref={panelRef}><button className={`icon-btn ${open ? 'is-open' : ''}`} onClick={togglePanel} aria-label="Mở thông báo" aria-expanded={open}><Icon name="bell" />{unread > 0 && <b>{unread > 9 ? '9+' : unread}</b>}</button>{open && <div className="notification-panel">
    <div className="notification-head"><div><h2>Thông báo</h2><span>{unread} thông báo chưa đọc</span></div><button onClick={() => setNotifications(items => items.map(n => ({ ...n, read: true })))} disabled={unread === 0}>Đánh dấu tất cả đã đọc</button></div>
    <div className="notification-tabs"><button className={tab === 'all' ? 'active' : ''} onClick={() => setTab('all')}>Tất cả <span>{notifications.length}</span></button><button className={tab === 'unread' ? 'active' : ''} onClick={() => setTab('unread')}>Chưa đọc <span>{unread}</span></button></div>
    <div className="notification-list">{loading ? <div className="notification-loading">{[1,2,3].map(i => <div className="notification-skeleton" key={i}><i/><div><b/><span/><span/></div></div>)}</div> : visible.length ? visible.map(notification => <button className={`notification-item ${notification.read ? '' : 'unread'} tone-${notification.category}`} key={notification.id} onClick={() => openNotification(notification)}><span className="notification-icon"><Icon name={categoryIcon(notification.category)} size={17}/></span><span className="notification-copy"><strong>{notification.title}</strong><span>{notification.description}</span><small>{notification.context}</small><time>{notification.time}</time></span>{!notification.read && <i className="unread-dot"/>}{!notification.read && <span className="read-action" role="button" aria-label="Đánh dấu đã đọc" onClick={event => { event.stopPropagation(); readOne(notification.id) }}><Icon name="check" size={13}/></span>}</button>) : <div className="notification-empty"><div><Icon name="bell"/></div><h3>Không có thông báo</h3><p>{tab === 'unread' ? 'Bạn đã xem tất cả thông báo mới.' : 'Thông báo kiểm duyệt mới sẽ xuất hiện tại đây.'}</p></div>}</div>
    <div className="notification-foot"><span><i/> Cập nhật theo thời gian thực</span><small>Chỉ hiển thị hoạt động kiểm duyệt quan trọng</small></div>
  </div>}</div><Avatar initials="EK" dark /></div></header>
}

function SectionHead({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return <div className="section-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>
}

function Dashboard({ goModeration, goTopic }: { goModeration: () => void; goTopic: (name: string) => void }) {
  const [range, setRange] = useState('24 giờ gần nhất')
  const kpis = [
    ['Tổng người dùng', '24,892', '+8.2% trong tháng này', 'users'],
    ['Tổng bài viết', '21,858', '+1,284 trong tuần này', 'post'],
    ['Tổng bình luận', '111,149', '+4,731 trong tuần này', 'bình luận'],
    ['Chờ kiểm duyệt', '86', '18 ưu tiên cao', 'alert'],
  ] as const
  return <div className="page">
    <div className="welcome"><div><p className="eyebrow">Tổng quan</p><h2>Chào buổi sáng, Elena.</h2><p>Đây là tình hình hoạt động trên SoulSpace hôm nay.</p></div><Select value={range} onChange={setRange}><option>15 phút gần nhất</option><option>24 giờ gần nhất</option><option>7 ngày gần nhất</option><option>30 ngày gần nhất</option><option>Khoảng thời gian tùy chỉnh</option></Select></div>
    <div className="kpi-grid">{kpis.map(([label, value, note, icon]) => <article className="kpi" key={label}><div><p>{label}</p><strong>{value}</strong><span className={label === 'Chờ kiểm duyệt' ? 'warn-text' : ''}>{note}</span></div><div className="kpi-icon"><Icon name={icon} /></div></article>)}</div>
    <div className="grid-2">
      <section className="panel wide"><SectionHead title="Tăng trưởng người dùng" subtitle="Tổng số và người dùng mới đăng ký" action={<div className="legend-inline"><span><i className="dot slate" />Tổng người dùng</span><span><i className="dot pale" />Người dùng mới</span></div>} /><LineChart /><div className="chart-summary"><span><strong>+1,892</strong> tổng tăng trưởng</span><span><strong>+428</strong> người dùng mới tháng này</span><span><strong>8.2%</strong> tỷ lệ tăng trưởng</span></div></section>
      <section className="panel"><SectionHead title="Cảm xúc" subtitle="Phân bố cảm xúc bình luận" /><Donut /></section>
    </div>
    <div className="grid-2 equal">
      <section className="panel"><SectionHead title="Hoạt động thời gian thực" subtitle="Cửa sổ 15 phút gần nhất" action={<span className="live"><i /> Trực tiếp</span>} /><LineChart live /><div className="chart-footer"><div className="legend-inline"><span><i className="dot slate" />Bài viết</span><span><i className="dot pale" />Bình luận</span></div><small>Vừa cập nhật</small></div></section>
      <section className="panel"><SectionHead title="Phân bố chủ đề" subtitle="Bài viết và bình luận theo chủ đề cộng đồng" />
        <div className="bar-chart">{topics.slice(0, 5).map((t, i) => <button key={t.name} onClick={() => goTopic(t.name)}><span>{t.name}</span><div><i style={{ width: `${90 - i * 10}%` }} /><em>{t.posts.toLocaleString()} bài viết</em></div><small>{t.comments.toLocaleString()} bình luận</small></button>)}</div>
      </section>
    </div>
    <section className="panel"><SectionHead title="Tổng quan kiểm duyệt" subtitle="Nội dung cần quản trị viên xử lý" action={<Button variant="link" onClick={goModeration}>Mở Trung tâm kiểm duyệt <Icon name="arrow" size={15} /></Button>} />
      <div className="moderation-stats">{[['Báo cáo mới','32'],['Spam do AI phát hiện','18'],['Nội dung có hại','11'],['Cảnh báo đang hiệu lực','25'],['Cảnh báo hết hạn','7']].map(([l,v],i)=><div key={l}><span>{l}</span><strong className={i===2||i===4?'danger-text':''}>{v}</strong></div>)}</div>
      <div className="mini-table"><div className="tr head"><span>Hoạt động gần đây</span><span>Nguồn</span><span>Trạng thái</span><span>Thời gian</span></div>{cases.slice(0,3).map(c=><div className="tr" key={c.id}><span className="truncate">{c.content}</span><span>{c.source}</span><span><Badge tone={c.severity === 'Cao' ? 'danger' : 'warning'}>{c.reason}</Badge></span><span>{c.time}</span></div>)}</div>
    </section>
  </div>
}

function Topics({ select }: { select: (name: string) => void }) {
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('Hoạt động nhiều nhất')
  const filtered = topics.filter(t => t.name.toLowerCase().includes(search.toLowerCase()))
  return <div className="page"><div className="page-intro"><div><h2>Chủ đề</h2><p>Khám phá nội dung và hoạt động theo từng chủ đề cộng đồng.</p></div><div className="toolbar"><Search value={search} onChange={setSearch} placeholder="Tìm chủ đề" /><Select value={sort} onChange={setSort}><option>Hoạt động nhiều nhất</option><option>Nhiều bài viết nhất</option><option>Nhiều nội dung bị gắn cờ nhất</option><option>A–Z</option></Select></div></div>
    {filtered.length ? <div className="topic-grid">{filtered.map(t => <article className="topic-card" key={t.name}><div className="topic-top"><span className="topic-icon">{t.icon}</span><Badge tone={t.flagged > 30 ? 'warning' : 'neutral'}>{t.flagged} bị gắn cờ</Badge></div><h3>{t.name}</h3><div className="topic-counts"><div><strong>{t.posts.toLocaleString()}</strong><span>Bài viết</span></div><div><strong>{t.comments.toLocaleString()}</strong><span>Bình luận</span></div></div><div className="topic-foot"><span><i /> +{t.recent} bài viết tuần này</span><Button variant="link" onClick={() => select(t.name)}>Xem bài viết <Icon name="arrow" size={15} /></Button></div></article>)}</div> : <Empty title="Không tìm thấy chủ đề" text="Hãy thử một từ khóa khác." />}
  </div>
}

function Posts({ topic, openPost, back }: { topic: string; openPost: (id: number) => void; back: () => void }) {
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('Mọi trạng thái hiển thị')
  const filtered = posts.filter(p => p.text.toLowerCase().includes(search.toLowerCase()) && (status === 'Mọi trạng thái hiển thị' || p.status === status))
  return <div className="page"><div className="page-intro"><div><button className="back-link" onClick={back}>Quản lý nội dung / <strong>{topic}</strong></button><h2>{topic} — Bài viết</h2><p>{posts.length.toLocaleString()} bài viết trong chủ đề này · cập nhật theo thời gian thực</p></div><Button variant="secondary"><span className="live-dot" /> Hoạt động trực tiếp</Button></div>
    <div className="filterbar"><Search value={search} onChange={setSearch} placeholder="Tìm bài viết hoặc tác giả" /><Select><option>Mọi thời điểm</option><option>15 phút gần nhất</option><option>24 giờ gần nhất</option><option>7 ngày gần nhất</option></Select><Select><option>Mọi trạng thái báo cáo</option><option>Đã báo cáo</option><option>Chưa báo cáo</option></Select><Select value={status} onChange={setStatus}><option>Mọi trạng thái hiển thị</option><option>Hiển thị</option><option>Đang xem xét</option><option>Đã ẩn</option></Select><Select><option>Mới nhất trước</option><option>Nhiều bình luận nhất</option><option>Bị báo cáo nhiều nhất</option></Select></div>
    <div className="table-shell"><table><thead><tr><th>Bài viết</th><th>Tác giả</th><th>Thời gian đăng</th><th>Bình luận</th><th>Cảm xúc</th><th>Báo cáo</th><th>Trạng thái</th><th /></tr></thead><tbody>{filtered.map(p => <tr key={p.id} onClick={() => openPost(p.id)}><td><p className="content-preview">{p.text}</p></td><td><div className="author"><Avatar initials={p.avatar} /><span>{p.author}</span></div></td><td className="muted">{p.time}</td><td>{p.comments}</td><td><div className="sentiment-bar" title={`${p.sentiment[0]}% tích cực, ${p.sentiment[1]}% trung lập, ${p.sentiment[2]}% tiêu cực`}><i style={{width:`${p.sentiment[0]}%`}}/><i style={{width:`${p.sentiment[1]}%`}}/><i style={{width:`${p.sentiment[2]}%`}}/></div></td><td>{p.reports || '—'}</td><td><Badge tone={p.status === 'Hiển thị' ? 'positive' : 'warning'}>{p.status}</Badge></td><td><button className="row-action"><Icon name="chevron" size={16}/></button></td></tr>)}</tbody></table>{!filtered.length && <Empty title="Không có bài viết phù hợp" text="Điều chỉnh bộ lọc để xem kết quả." />}</div><Pagination count={filtered.length} />
  </div>
}

function PostDetail({ back }: { back: () => void }) {
  const [selected, setSelected] = useState<number[]>([])
  const [search, setSearch] = useState('')
  const [sentiment, setSentiment] = useState('Mọi cảm xúc')
  const [toast, setToast] = useState('')
  const [confirm, setConfirm] = useState('')
  const filtered = comments.filter(c => c.text.toLowerCase().includes(search.toLowerCase()) && (sentiment === 'Mọi cảm xúc' || c.sentiment === sentiment))
  const toggle = (id: number) => setSelected(s => s.includes(id) ? s.filter(x => x !== id) : [...s, id])
  const act = (label: string) => { setConfirm(''); setToast(`${label} đã hoàn tất cho ${selected.length || 1} bình luận.`); setSelected([]); setTimeout(() => setToast(''), 2600) }
  return <div className="page">
    {toast && <div className="toast"><Icon name="check" size={16}/>{toast}</div>}
    <div className="page-intro"><div><button className="back-link" onClick={back}>Quản lý nội dung / Education / <strong>Chi tiết bài viết</strong></button><h2>Chi tiết bài viết</h2><p>Xem bài viết gốc và quản lý bình luận.</p></div><div className="toolbar"><Button variant="secondary">Ẩn bài viết</Button><Button variant="danger" onClick={() => setConfirm('Xóa vĩnh viễn bài viết này?')}>Xóa</Button></div></div>
    <article className="social-post"><div className="post-author"><Avatar initials="MC" dark/><div><strong>Maya Chen</strong><span>@mayac · 8 phút trước</span></div><Badge tone="positive">Hiển thị</Badge></div><p>Tiến bộ nhỏ vẫn là tiến bộ. Hôm nay tôi cuối cùng cũng nộp bài tập đã trì hoãn cả tuần. Dù chưa hoàn hảo, nhưng tôi đã hoàn thành — và hôm nay như vậy là đủ.</p><div className="media-placeholder"><span>Góc học tập yên tĩnh</span></div><div className="post-meta"><span>1.248 lượt tương tác</span><span>184 bình luận</span><span>0 báo cáo</span></div></article>
    <div className="comment-kpis">{[['Tổng bình luận','184',''],['Tích cực','125','positive-text'],['Trung lập','44',''],['Tiêu cực','15','danger-text']].map(([l,v,c])=><div key={l}><span>{l}</span><strong className={c}>{v}</strong></div>)}</div>
    <SectionHead title="Bình luận" subtitle="Cảm xúc và dấu hiệu vi phạm được đánh giá độc lập." />
    <div className="filterbar comments-filter"><Search value={search} onChange={setSearch} placeholder="Tìm bình luận" /><Select value={sentiment} onChange={setSentiment}><option>Mọi cảm xúc</option><option>Tích cực</option><option>Trung lập</option><option>Tiêu cực</option></Select><Select><option>Mọi loại vi phạm</option><option>Bình thường</option><option>Nghi ngờ spam</option><option>Lạm dụng hoặc có hại</option><option>Nội dung bị báo cáo</option></Select><Select><option>Mọi trạng thái hiển thị</option><option>Hiển thị</option><option>Đã ẩn</option></Select><Select><option>Mọi thời điểm</option><option>15 phút gần nhất</option><option>24 giờ gần nhất</option></Select></div>
    {selected.length > 0 && <div className="bulkbar"><strong>{selected.length} đã chọn</strong><button>Chọn tất cả {filtered.length} kết quả</button><span /><Button variant="ghost" onClick={() => setConfirm('Gửi các bình luận đã chọn tới kiểm duyệt?')}>Gửi kiểm duyệt</Button><Button variant="ghost" onClick={() => setConfirm('Gửi cảnh báo cho các bình luận đã chọn?')}>Gửi cảnh báo</Button><Button variant="dark" onClick={() => setConfirm('Ẩn các bình luận đã chọn khỏi chế độ công khai?')}>Ẩn mục đã chọn</Button><button onClick={() => setSelected([])}><Icon name="x" size={16}/></button></div>}
    <div className="table-shell"><table><thead><tr><th><input type="checkbox" aria-label="Chọn tất cả" checked={selected.length === filtered.length && filtered.length > 0} onChange={() => setSelected(selected.length === filtered.length ? [] : filtered.map(c => c.id))}/></th><th>Tác giả</th><th>Bình luận</th><th>Thời gian đăng</th><th>Cảm xúc</th><th>Phân loại</th><th>Báo cáo</th><th>Trạng thái</th><th /></tr></thead><tbody>{filtered.map(c=><tr key={c.id}><td><input type="checkbox" checked={selected.includes(c.id)} onChange={() => toggle(c.id)} aria-label={`Chọn bình luận của ${c.author}`}/></td><td><div className="author"><Avatar initials={c.avatar}/><span>{c.author}</span></div></td><td><p className="comment-text">{c.text}</p></td><td className="muted">{c.time}</td><td><Badge tone={c.sentiment === 'Tích cực' ? 'positive' : c.sentiment === 'Tiêu cực' ? 'danger' : 'neutral'}>{c.sentiment}</Badge></td><td><Badge tone={c.violation === 'Bình thường' ? 'neutral' : 'warning'}>{c.violation}</Badge></td><td>{c.reports || '—'}</td><td><Badge tone="positive">{c.visible ? 'Hiển thị' : 'Đã ẩn'}</Badge></td><td><button className="row-action" onClick={() => setConfirm('Gắn cờ bình luận này để kiểm duyệt?')}><Icon name="more" size={17}/></button></td></tr>)}</tbody></table></div><Pagination count={filtered.length}/>
    {confirm && <Confirm title="Xác nhận thao tác" text={confirm} onClose={() => setConfirm('')} onConfirm={() => act(confirm.split(' ')[0])}/>}
  </div>
}

function Content({ level, setLevel, topic, setTopic }: { level: ContentLevel; setLevel: (l: ContentLevel) => void; topic: string; setTopic: (s: string) => void }) {
  if (level === 'topics') return <Topics select={name => { setTopic(name); setLevel('bài viết') }} />
  if (level === 'bài viết') return <Posts topic={topic} back={() => setLevel('topics')} openPost={() => setLevel('detail')} />
  return <PostDetail back={() => setLevel('bài viết')} />
}

function Moderation({ initialCase }: { initialCase?: { id: number; token: number } }) {
  const tabs = ['Chờ xem xét', 'Cảnh báo đang hiệu lực', 'Cảnh báo hết hạn', 'Nội dung đã ẩn', 'Vụ việc đã xử lý']
  const [tab, setTab] = useState('Chờ xem xét')
  const [drawer, setDrawer] = useState<typeof cases[number] | null>(null)
  const [warning, setWarning] = useState(false)
  const [toast, setToast] = useState('')
  const summary = [['Chờ xem xét','86'],['Cảnh báo đang hiệu lực','25'],['Cảnh báo hết hạn','7'],['Nội dung đã ẩn','148'],['Vụ việc đã xử lý','1,204']]
  useEffect(() => {
    if (initialCase) {
      setTab('Chờ xem xét')
      setDrawer(cases.find(item => item.id === initialCase.id) || cases[0])
    }
  }, [initialCase])
  return <div className="page">
    {toast && <div className="toast"><Icon name="check" size={16}/>{toast}</div>}
    <div className="page-intro"><div><h2>Trung tâm kiểm duyệt</h2><p>Xem xét báo cáo, tín hiệu AI, cảnh báo và quyết định nội dung tại một nơi.</p></div><Button variant="secondary"><Icon name="activity" size={16}/> Hàng đợi trực tiếp</Button></div>
    <div className="moderation-counters">{summary.map(([l,v])=><button className={tab===l?'selected':''} key={l} onClick={()=>setTab(l)}><span>{l}</span><strong>{v}</strong></button>)}</div>
    <div className="tabs">{tabs.map(t=><button className={tab===t?'active':''} onClick={()=>setTab(t)} key={t}>{t}</button>)}</div>
    <div className="filterbar moderation-filter"><Search value="" onChange={()=>{}} placeholder={`Tìm kiếm trong ${tab.toLowerCase()}`} /><Select><option>Bài viết và bình luận</option><option>Chỉ bài viết</option><option>Chỉ bình luận</option></Select><Select><option>Mọi loại vi phạm</option><option>Spam</option><option>Lạm dụng</option><option>Có hại</option></Select><Select><option>Mọi nguồn</option><option>ML phát hiện</option><option>Báo cáo người dùng</option><option>Kiểm tra thủ công</option></Select><Select><option>Mọi mức độ</option><option>Cao</option><option>Trung bình</option><option>Thấp</option></Select></div>
    {tab === 'Chờ xem xét' ? <div className="table-shell"><table><thead><tr><th>Nội dung</th><th>Tác giả</th><th>Loại</th><th>Lý do vi phạm</th><th>Nguồn</th><th>Độ tin cậy AI</th><th>Báo cáo</th><th>Thời gian</th><th>Trạng thái</th><th /></tr></thead><tbody>{cases.map(c=><tr key={c.id} onClick={()=>setDrawer(c)}><td><p className="content-preview">{c.content}</p></td><td>{c.author}</td><td>{c.type}</td><td><Badge tone={c.severity==='Cao'?'danger':'warning'}>{c.reason}</Badge></td><td>{c.source}</td><td><strong>{c.confidence}</strong></td><td>{c.reports}</td><td className="muted">{c.time}</td><td><Badge tone="warning">Đang chờ</Badge></td><td><Icon name="chevron" size={16}/></td></tr>)}</tbody></table></div> : <StatusPanel tab={tab} onOpen={()=>setDrawer(cases[1])}/>}
    <Pagination count={tab==='Chờ xem xét'?cases.length:12}/>
    {drawer && <CaseDrawer item={drawer} close={()=>setDrawer(null)} warn={()=>setWarning(true)} resolve={(message)=>{setDrawer(null);setToast(message);setTimeout(()=>setToast(''),2600)}}/>}
    {warning && <WarningModal item={drawer || cases[0]} close={()=>setWarning(false)} send={()=>{setWarning(false);setDrawer(null);setTab('Cảnh báo đang hiệu lực');setToast('Đã gửi cảnh báo. Vụ việc được chuyển sang Cảnh báo đang hiệu lực.');setTimeout(()=>setToast(''),2800)}}/>}
  </div>
}

function StatusPanel({ tab, onOpen }: { tab: string; onOpen: () => void }) {
  const copy: Record<string,[string,string,string]> = {
    'Cảnh báo đang hiệu lực':['Thời hạn chỉnh sửa được theo dõi tự động.','14h 22m còn lại','Maya S. · Lạm dụng content'],
    'Cảnh báo hết hạn':['Các vụ việc này cần quyết định cuối cùng từ quản trị viên.','Đã hết hạn 2h trước','Jordan K. · Nghi ngờ spam'],
    'Nội dung đã ẩn':['Nội dung chỉ còn hiển thị với quản trị viên.','Đã ẩn yesterday','Anonymous 381 · Nội dung có hại'],
    'Vụ việc đã xử lý':['Các quyết định đã hoàn tất và toàn bộ lịch sử kiểm duyệt.','Đã xử lý Jun 18','Growth Wizard · Spam'],
  }
  const d=copy[tab]
  return <div className="status-panel"><div className="status-intro"><div className="kpi-icon"><Icon name={tab==='Vụ việc đã xử lý'?'check':'clock'}/></div><div><h3>{tab}</h3><p>{d[0]}</p></div></div>{[1,2,3].map((x)=><button className="warning-row" key={x} onClick={onOpen}><div><strong>{d[2]}</strong><span>“Nội dung này đang được xem xét theo chính sách an toàn cộng đồng...”</span></div><div className="deadline"><strong>{d[1]}</strong>{tab==='Cảnh báo đang hiệu lực'&&<i><b style={{width:`${64-x*8}%`}}/></i>}</div><Badge tone={tab==='Vụ việc đã xử lý'?'positive':tab==='Cảnh báo hết hạn'?'danger':'warning'}>{tab}</Badge><Icon name="chevron" size={16}/></button>)}</div>
}

function CaseDrawer({ item, close, warn, resolve }: { item: typeof cases[number]; close:()=>void; warn:()=>void; resolve:(m:string)=>void }) {
  return <><button className="drawer-scrim" onClick={close}/><aside className="drawer"><div className="drawer-head"><div><span>Vụ việc kiểm duyệt #{String(item.id).padStart(4,'0')}</span><h2>Xem xét nội dung bị báo cáo</h2></div><button onClick={close}><Icon name="x"/></button></div><div className="drawer-body"><div className="drawer-section"><label>Nội dung bị báo cáo</label><div className="reported-content"><div className="author"><Avatar initials={item.author.slice(0,2).toUpperCase()}/><div><strong>{item.author}</strong><span>{item.type} · {item.time}</span></div></div><p>{item.content}</p></div></div><div className="drawer-section"><label>Phân tích phát hiện</label><dl><div><dt>Phân loại vi phạm</dt><dd><Badge tone="danger">{item.reason}</Badge></dd></div><div><dt>Cảm xúc</dt><dd><Badge tone="neutral">Tiêu cực</Badge></dd></div><div><dt>Nguồn phát hiện</dt><dd>{item.source}</dd></div><div><dt>Độ tin cậy AI</dt><dd><strong>{item.confidence}</strong></dd></div><div><dt>Báo cáo người dùng</dt><dd>{item.reports} báo cáo</dd></div></dl><p className="insight"><Icon name="alert" size={17}/><span><strong>Nhận định từ AI</strong> Phát hiện nội dung quảng bá lặp lại và lời kêu gọi hành động không được yêu cầu.</span></p></div><div className="drawer-section"><label>Ngữ cảnh hội thoại</label><div className="context"><span>Bài viết gốc · Cuộc sống thường ngày</span><p>Điều gì giúp bạn giữ cân bằng trong một tuần căng thẳng?</p><small>42 bình luận · Đăng 2 giờ trước</small></div></div><div className="drawer-section"><label>Lịch sử kiểm duyệt</label><div className="history"><i/><div><strong>Đã tạo vụ việc</strong><span>{item.source} · {item.time}</span></div></div><div className="history"><i/><div><strong>Chưa có cảnh báo trước đó</strong><span>Tác giả không có vi phạm gần đây</span></div></div></div></div><div className="drawer-actions"><Button variant="ghost" onClick={()=>resolve('Đã bỏ qua báo cáo.')}>Bỏ qua</Button><Button variant="secondary" onClick={warn}>Gửi cảnh báo</Button><Button variant="dark" onClick={()=>resolve('Nội dung đã được ẩn khỏi chế độ công khai.')}>Ẩn nội dung</Button><button className="more-action"><Icon name="more"/></button></div></aside></>
}

function WarningModal({ item, close, send }: { item: typeof cases[number]; close:()=>void; send:()=>void }) {
  const [reason,setReason]=useState(item.reason)
  return <div className="modal-wrap"><button className="modal-scrim" onClick={close}/><div className="modal warning-modal"><div className="modal-head"><div><span>Quy trình cảnh báo</span><h2>Gửi cảnh báo chỉnh sửa</h2></div><button onClick={close}><Icon name="x"/></button></div><div className="modal-body"><div className="warning-step"><b>1</b><div><label>Nội dung vi phạm</label><p className="quote">“{item.content}”</p></div></div><div className="warning-step"><b>2</b><div><label>Lý do vi phạm</label><Select value={reason} onChange={setReason}><option>Nghi ngờ spam</option><option>Lạm dụng hoặc có hại</option><option>Vi phạm nguyên tắc cộng đồng</option><option>Thông tin sai lệch</option></Select></div></div><div className="warning-step"><b>3</b><div><label>Xem trước thông báo</label><div className="notification-preview"><strong>Bạn cần xử lý nội dung trên SoulSpace</strong><p>{item.type} của bạn có thể vi phạm nguyên tắc cộng đồng về <b>{reason.toLowerCase()}</b>. Vui lòng xem lại hoặc xóa nội dung trong vòng 24 giờ để tránh bị kiểm duyệt.</p><span>Hạn chỉnh sửa · 24 giờ kể từ khi gửi</span></div></div></div></div><div className="modal-actions"><Button onClick={close}>Hủy</Button><Button variant="primary" onClick={send}>Xác nhận và gửi cảnh báo</Button></div></div></div>
}

function Logs() {
  const [q,setQ]=useState('')
  const logs=[['Elena Kim','Đã ẩn bình luận','“Get thousands trên followers...”','Xác nhận spam','Jun 18, 10:42','Hiển thị → Đã ẩn'],['Marcus Lee','Đã sửa phân loại','Comment by Robin Hale','Cảm xúc tiêu cực không đồng nghĩa với lạm dụng','Jun 18, 10:18','Lạm dụng → Bình thường'],['Elena Kim','Đã gửi cảnh báo','Comment by Anonymous 381','Lạm dụng content','Jun 18, 09:56','Đang chờ → Active warning'],['Priya Shah','Đã khôi phục bài viết','Bài viết by Mila Jones','Đã chấp nhận kháng nghị','Jun 17, 16:22','Đã ẩn → Hiển thị'],['Marcus Lee','Đã bỏ qua báo cáo','Giáo dục post #3821','Không vi phạm chính sách','Jun 17, 14:09','Đang chờ → Đã xử lý']]
  return <div className="page"><div className="page-intro"><div><h2>Nhật ký hoạt động</h2><p>Toàn bộ lịch sử thao tác của quản trị viên.</p></div><Button variant="secondary">Xuất CSV</Button></div><div className="filterbar"><Search value={q} onChange={setQ} placeholder="Tìm quản trị viên hoặc nội dung"/><Select><option>Mọi quản trị viên</option><option>Elena Kim</option><option>Marcus Lee</option></Select><Select><option>Mọi thao tác</option><option>Ẩn</option><option>Cảnh báo</option><option>Khôi phục</option></Select><Select><option>7 ngày gần nhất</option><option>30 ngày gần nhất</option><option>Khoảng thời gian tùy chỉnh</option></Select></div><div className="table-shell"><table><thead><tr><th>Quản trị viên</th><th>Thao tác</th><th>Nội dung bị tác động</th><th>Lý do</th><th>Thời gian</th><th>Thay đổi trạng thái</th></tr></thead><tbody>{logs.filter(r=>r.join(' ').toLowerCase().includes(q.toLowerCase())).map((r,i)=><tr key={i}>{r.map((v,j)=><td key={v}>{j===0?<div className="author"><Avatar initials={v.split(' ').map(x=>x[0]).join('')}/><strong>{v}</strong></div>:j===5?<Badge tone="neutral">{v}</Badge>:v}</td>)}</tr>)}</tbody></table></div><Pagination count={logs.length}/></div>
}

function Settings() {
  const [saved,setSaved]=useState(false)
  return <div className="page settings-page">{saved&&<div className="toast"><Icon name="check" size={16}/>Đã lưu cài đặt.</div>}<div className="page-intro"><div><h2>Cài đặt</h2><p>Cấu hình ngưỡng kiểm duyệt, khoảng thời gian và mẫu cảnh báo.</p></div><Button variant="primary" onClick={()=>{setSaved(true);setTimeout(()=>setSaved(false),2500)}}>Lưu thay đổi</Button></div><section className="settings-section"><div><h3>Khoảng thời gian theo dõi</h3><p>Khoảng thời gian mặc định dùng trong phân tích và kiểm duyệt.</p></div><div className="settings-fields"><label><span>Thời hạn cảnh báo</span><Select><option>24 giờ</option><option>48 giờ</option><option>72 giờ</option></Select><small>Thời gian cho phép trước khi cảnh báo hết hạn.</small></label><label><span>Cửa sổ theo dõi thời gian thực</span><Select><option>15 phút</option><option>30 phút</option><option>60 phút</option></Select><small>Khoảng thời gian cuộn hiển thị trong chế độ trực tiếp.</small></label></div></section><section className="settings-section"><div><h3>Ngưỡng máy học</h3><p>Độ tin cậy cần thiết trước khi nội dung vào hàng đợi xem xét.</p></div><div className="settings-fields sliders"><label><span>Phát hiện spam <b>82%</b></span><input type="range" defaultValue="82"/><small>Giá trị cao hơn giúp giảm cảnh báo sai.</small></label><label><span>Phát hiện nội dung có hại <b>76%</b></span><input type="range" defaultValue="76"/><small>Các trường hợp nghiêm trọng được ưu tiên.</small></label></div></section><section className="settings-section"><div><h3>Tùy chọn kiểm duyệt</h3><p>Quy tắc đưa vụ việc mới vào không gian làm việc.</p></div><div className="toggle-list"><label><div><strong>Ưu tiên vụ việc có độ tin cậy cao</strong><span>Đưa vụ việc có độ tin cậy trên 90% lên đầu hàng đợi.</span></div><input type="checkbox" defaultChecked/></label><label><div><strong>Ẩn ngay nội dung nghiêm trọng</strong><span>Cho phép quản trị viên bỏ qua thời gian cảnh báo.</span></div><input type="checkbox" defaultChecked/></label><label><div><strong>Thông báo khi cảnh báo hết hạn</strong><span>Báo cho quản trị viên khi quá hạn chỉnh sửa.</span></div><input type="checkbox" defaultChecked/></label></div></section><section className="settings-section"><div><h3>Mẫu thông báo cảnh báo</h3><p>Nội dung mặc định gửi tới người dùng nhận cảnh báo chỉnh sửa.</p></div><div className="template-field"><label>Nội dung mặc định</label><textarea defaultValue="Nội dung của bạn có thể vi phạm nguyên tắc cộng đồng về {{violation_reason}}. Vui lòng xem lại hoặc xóa nội dung trong vòng {{correction_period}} để tránh bị kiểm duyệt."/><small>Biến có sẵn: {'{{violation_reason}}'}, {'{{correction_period}}'}, {'{{content_type}}'}</small></div></section></div>
}

function Empty({title,text}:{title:string;text:string}) { return <div className="empty"><div className="kpi-icon"><Icon name="search"/></div><h3>{title}</h3><p>{text}</p></div> }
function Pagination({count}:{count:number}) { return <div className="pagination"><span>Hiển thị 1–{count} trên {Math.max(count,124)} kết quả</span><div><Button disabled>Trước</Button><button className="page-num active">1</button><button className="page-num">2</button><button className="page-num">3</button><Button>Sau</Button></div></div> }
function Confirm({title,text,onClose,onConfirm}:{title:string;text:string;onClose:()=>void;onConfirm:()=>void}) { return <div className="modal-wrap"><button className="modal-scrim" onClick={onClose}/><div className="modal confirm-modal"><div className="confirm-icon"><Icon name="alert"/></div><h2>{title}</h2><p>{text}</p><div className="modal-actions"><Button onClick={onClose}>Hủy</Button><Button variant="danger" onClick={onConfirm}>Xác nhận thao tác</Button></div></div></div> }

export default function App() {
  const [page,setPage]=useState<Page>('dashboard')
  const [contentLevel,setContentLevel]=useState<ContentLevel>('topics')
  const [topic,setTopic]=useState('Giáo dục')
  const [menu,setMenu]=useState(false)
  const [notificationCase,setNotificationCase]=useState<{id:number;token:number}>()
  const setMainPage=(p:Page)=>{setPage(p); if(p==='content')setContentLevel('topics')}
  const titles:Record<Page,string>={dashboard:'Tổng quan',content:'Quản lý nội dung',moderation:'Trung tâm kiểm duyệt',models:'Mô hình kiểm duyệt',logs:'Nhật ký hoạt động',settings:'Cài đặt'}
  const breadcrumb=page==='content'&&contentLevel!=='topics'?['Quản lý nội dung',topic,...(contentLevel==='detail'?['Bài viết Details']:[])]:undefined
  const screen=useMemo(()=>{
    if(page==='dashboard')return <Dashboard goModeration={()=>setPage('moderation')} goTopic={name=>{setTopic(name);setContentLevel('bài viết');setPage('content')}}/>
    if(page==='content')return <Content level={contentLevel} setLevel={setContentLevel} topic={topic} setTopic={setTopic}/>
    if(page==='moderation')return <Moderation initialCase={notificationCase}/>
    if(page==='models')return <ModerationModels/>
    if(page==='logs')return <Logs/>
    return <Settings/>
  },[page,contentLevel,topic,notificationCase])
  const openNotificationCase = (id:number) => { setNotificationCase({id,token:Date.now()}); setPage('moderation') }
  return <div className="app"><Sidebar page={page} setPage={setMainPage} open={menu} close={()=>setMenu(false)}/><main className="main"><Header title={titles[page]} breadcrumb={breadcrumb} onMenu={()=>setMenu(true)} onOpenCase={openNotificationCase}/>{screen}<footer>SOULSPACE QUẢN TRỊ · HỆ THỐNG HOẠT ĐỘNG BÌNH THƯỜNG</footer></main></div>
}
