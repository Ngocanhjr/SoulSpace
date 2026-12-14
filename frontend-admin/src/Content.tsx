import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage, request } from './api'
import type { Topic } from './Dashboard'
import {
  Avatar, Badge, Button, Empty, Icon, Pagination, ResourceState, Search, SectionHead,
  Select, Skeleton, TableSkeleton, formatNumber, formatTime, jobLabels, useResource,
} from './ui'

const admin = '/api/v1/admin'
const postColumns = ['Bài viết', 'Tác giả', 'Thời gian đăng', 'Lượt thích', 'Bình luận', 'Chủ đề', 'Phân loại', 'Hiển thị']
const topicImages: Record<string, string> = {
  'hoc-tap': '/topics/hoc-tap.jpg',
  'cong-viec': '/topics/cong-viec.jpg',
  'tinh-cam': '/topics/tinh-cam.jpg',
  'gia-dinh': '/topics/gia-dinh.jpg',
  'suc-khoe': '/topics/suc-khoe.jpg',
  'cuoc-song': '/topics/cuoc-song.jpg',
  'tai-chinh': '/topics/tai-chinh.jpg',
  'cong-nghe': '/topics/cong-nghe.jpg',
  'giai-tri': '/topics/giai-tri.jpg',
  'the-thao': '/topics/the-thao.jpg',
  'du-lich': '/topics/du-lich.jpg',
  'am-thuc': '/topics/am-thuc.jpg',
  'lam-dep': '/topics/lam-dep.jpg',
  'mua-sam': '/topics/mua-sam.jpg',
  'xa-hoi': '/topics/xa-hoi.jpg',
  unclassified: '/topics/unclassified.jpg',
}
const topicImage = (slug: string) => topicImages[slug] ?? topicImages.unclassified

type Post = {
  id: string
  content: string
  author: string
  username: string
  createdAt: string
  likes: number
  comments: number
  categories: { id: string; name: string; confidence: number | null }[]
  categoryMode: 'AUTO' | 'MANUAL'
  status: string | null
  modelId: string | null
  modelVersion: string | null
  classifiedAt: string | null
  published: boolean
}

type Comment = {
  id: string
  parentId: string | null
  content: string | null
  author: string | null
  createdAt: string
  likes: number
  deleted: boolean
}

type PostPageData = { items: Post[]; page: number; size: number; total: number }
type DetailData = { post: Post; comments: Comment[]; imageUrls: string[] }

function ClassificationBadge({ post }: { post: Post }) {
  return <Badge tone={post.categoryMode === 'MANUAL' || post.status === 'COMPLETED' ? 'positive' : post.status === 'FAILED' ? 'danger' : 'neutral'}>
    {post.categoryMode === 'MANUAL' ? 'Gán thủ công' : jobLabels[post.status ?? 'UNCLASSIFIED'] ?? post.status}
  </Badge>
}

function Topics({ select, resource }: { select: (topic: Topic) => void; resource: ReturnType<typeof useResource<Topic[]>> }) {
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('posts')
  const topics = resource.data ?? []
  const filtered = topics.filter(topic => topic.name.toLocaleLowerCase('vi').includes(search.trim().toLocaleLowerCase('vi')))
    .sort((a, b) => {
      if (a.id === null || b.id === null) return Number(a.id === null) - Number(b.id === null)
      if (sort === 'posts') return b.posts - a.posts
      if (sort === 'comments') return b.comments - a.comments
      return a.name.localeCompare(b.name, 'vi')
    })
  return <>
    <div className="page-intro">
      <div><h2>Chủ đề</h2><p>Bài viết và bình luận công khai theo chủ đề.</p></div>
      <div className="toolbar">
        <Search value={search} onChange={setSearch} placeholder="Tìm chủ đề" />
        <Select aria-label="Sắp xếp chủ đề" value={sort} onChange={event => setSort(event.target.value)}>
          <option value="posts">Nhiều bài viết nhất</option><option value="comments">Nhiều bình luận nhất</option><option value="name">Theo tên A–Z</option>
        </Select>
      </div>
    </div>
    <ResourceState {...resource} label="Đang tải chủ đề" skeleton={<div className="topic-grid">
      {Array.from({ length: 6 }, (_, index) => <div className="topic-card topic-card-photo skeleton-topic" key={index}>
        <Skeleton width="55%" height={22} />
        <div className="topic-counts"><Skeleton width="55%" height={32} /><Skeleton width="55%" height={32} /></div>
      </div>)}
    </div>} />
    {filtered.length ? <div className="topic-grid">{filtered.map(topic =>
      <button
        type="button"
        className="topic-card topic-card-photo"
        key={topic.slug}
        onClick={() => select(topic)}
        aria-label={`Xem bài viết chủ đề ${topic.name}`}
      >
        <img className="topic-bg" src={topicImage(topic.slug)} alt="" loading="lazy" />
        <span className="topic-scrim" aria-hidden="true" />
        <div className="topic-content">
          <h3>{topic.name}</h3>
          <div className="topic-counts">
            <div><strong>{formatNumber(topic.posts)}</strong><span>Bài viết</span></div>
            <div><strong>{formatNumber(topic.comments)}</strong><span>Bình luận</span></div>
          </div>
        </div>
      </button>)}</div> : resource.data && <Empty title="Không tìm thấy chủ đề" text="Hãy thử một từ khóa khác." />}
  </>
}

function Posts({ topic, openPost, back }: { topic: Topic; openPost: (id: string) => void; back: () => void }) {
  const [draft, setDraft] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('ALL')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(0)
  const filters = new URLSearchParams({ topic: topic.slug, q: query, status, sort, page: String(page) })
  const resource = useResource<PostPageData>(`${admin}/posts?${filters}`)
  const data = resource.data

  function search(event: FormEvent) {
    event.preventDefault()
    setQuery(draft.trim())
    setPage(0)
  }

  return <>
    <div className="page-intro"><div><button className="back-link" onClick={back}>Quản lý nội dung / Chủ đề</button>
      <h2>{topic.name}</h2><p>{data ? `${formatNumber(data.total)} bài viết công khai phù hợp` : 'Bài viết công khai'}</p>
    </div></div>
    <form className="filterbar" onSubmit={search}>
      <Search value={draft} onChange={setDraft} placeholder="Tìm bài viết hoặc tác giả" />
      <Button type="submit">Tìm</Button>
      <Select aria-label="Trạng thái phân loại" value={status} onChange={event => { setStatus(event.target.value); setPage(0) }}>
        <option value="ALL">Mọi trạng thái phân loại</option>
        {Object.entries(jobLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </Select>
      <Select aria-label="Sắp xếp bài viết" value={sort} onChange={event => { setSort(event.target.value); setPage(0) }}>
        <option value="newest">Mới nhất</option><option value="oldest">Cũ nhất</option><option value="likes">Nhiều lượt thích nhất</option>
        <option value="comments">Nhiều bình luận nhất</option>
      </Select>
    </form>
    <ResourceState {...resource} label="Đang tải bài viết" skeleton={<TableSkeleton columns={postColumns} />} />
    {data && <>
      {data.items.length ? <div className="table-shell"><table>
        <thead><tr>{postColumns.map(label => <th key={label}>{label}</th>)}</tr></thead>
        <tbody>{data.items.map(post => <tr key={post.id}>
          <td><button className="back-link content-preview post-open" onClick={() => openPost(post.id)}>{post.content || 'Bài viết có ảnh'}</button></td>
          <td><div className="author"><Avatar name={post.author} /><span>{post.author}</span></div></td>
          <td className="muted"><time dateTime={post.createdAt}>{formatTime(post.createdAt)}</time></td>
          <td>{formatNumber(post.likes)}</td><td>{formatNumber(post.comments)}</td>
          <td><div className="post-labels">{post.categories.map(category => <Badge key={category.id}>{category.name}</Badge>)}{!post.categories.length && '—'}</div></td>
          <td><ClassificationBadge post={post} />{post.modelId && post.categoryMode === 'AUTO' && <small className="model-meta">{post.modelId} · {post.modelVersion}</small>}</td>
          <td><Badge tone="positive">{post.published ? 'Công khai' : 'Riêng tư'}</Badge></td>
        </tr>)}</tbody>
      </table></div> : <Empty title="Không có bài viết phù hợp" text="Điều chỉnh bộ lọc để xem kết quả." />}
      <Pagination page={data.page} hasNext={(data.page + 1) * data.size < data.total} onPage={setPage} />
    </>}
  </>
}

function CommentTree({ comments }: { comments: Comment[] }) {
  if (!comments.length) return <Empty title="Chưa có bình luận" />
  const children = new Map<string | null, Comment[]>()
  for (const comment of comments) {
    const siblings = children.get(comment.parentId)
    if (siblings) siblings.push(comment)
    else children.set(comment.parentId, [comment])
  }

  function branch(parent: string | null) {
    const list = children.get(parent)
    return list && <ul className="comment-thread">{list.map(comment => <li key={comment.id}>
      <div className="admin-comment">
        <div className="author"><Avatar name={comment.author ?? 'Ẩn danh'} /><strong>{comment.author ?? 'Ẩn danh'}</strong>
          <time className="muted" dateTime={comment.createdAt}>{formatTime(comment.createdAt)}</time>
        </div>
        <p>{comment.deleted ? 'Bình luận đã xóa' : comment.content}</p>
        {!comment.deleted && <small className="muted">{formatNumber(comment.likes)} lượt thích</small>}
      </div>
      {branch(comment.id)}
    </li>)}</ul>
  }

  return <div className="table-shell">{branch(null)}</div>
}

function PostDetailSkeleton() {
  return <>
    <article className="social-post skeleton-stack">
      <div className="author"><Skeleton className="skeleton-circle" width={30} height={30} /><Skeleton width={124} height={18} /></div>
      <Skeleton width="92%" /><Skeleton width="54%" />
      <div className="post-meta"><Skeleton width={86} /><Skeleton width={78} /></div>
    </article>
    <section className="panel skeleton-stack"><Skeleton width={125} /><Skeleton width={80} height={24} /></section>
    <SectionHead title="Bình luận" />
    <div className="table-shell"><div className="comment-thread">
      {Array.from({ length: 3 }, (_, index) => <div className="admin-comment skeleton-stack" key={index}>
        <div className="author"><Skeleton className="skeleton-circle" width={30} height={30} /><Skeleton width={110} /></div>
        <Skeleton width="62%" />
      </div>)}
    </div></div>
  </>
}

function PostDetail({ id, topics, back, topic }: { id: string; topics: Topic[]; back: () => void; topic: Topic }) {
  const path = `${admin}/posts/${id}`
  const resource = useResource<DetailData>(path)
  const [action, setAction] = useState<'assign' | 'retry'>('assign')
  const [selected, setSelected] = useState<string[]>([])
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)
  const data = resource.data
  const post = data?.post

  function ask(next: 'assign' | 'retry') {
    setSelected(post?.categories.map(category => category.id) ?? [])
    setError('')
    setFeedback('')
    setAction(next)
    dialog.current?.showModal()
  }

  function close() {
    dialog.current?.close()
  }

  async function confirm(event: FormEvent) {
    event.preventDefault()
    if (pending || (action === 'assign' && !selected.length)) return
    setPending(true)
    setError('')
    try {
      if (action === 'assign') {
        await request(`${path}/topics`, { method: 'PUT', body: JSON.stringify({ categoryIds: selected }) })
        setFeedback('Đã lưu chủ đề thủ công.')
      } else {
        const { queued } = await request<{ queued: number }>(`${admin}/topic-classification/jobs/reclassify`, {
          method: 'POST', body: JSON.stringify({ scope: 'ONE', blogId: id }),
        })
        setFeedback(queued ? 'Đã đưa bài viết vào hàng đợi phân loại.' : 'Bài viết hiện không đủ điều kiện phân loại lại.')
      }
      close()
      resource.refresh()
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setPending(false)
    }
  }

  return <>
    <div className="page-intro"><div>
      <button className="back-link" onClick={back}>Quản lý nội dung / {topic.name}</button>
      <h2>Chi tiết bài viết</h2>
    </div>{post && <div className="toolbar">
      <Button disabled={post.categoryMode === 'MANUAL' || !post.content.trim()} onClick={() => ask('retry')}>Phân loại lại</Button>
      <Button variant="primary" disabled={!topics.length} onClick={() => ask('assign')}>Gán chủ đề thủ công</Button>
    </div>}</div>
    {feedback && <div className="notice-toast"><p role="status">{feedback}</p><Button variant="ghost" icon="x" aria-label="Đóng thông báo" onClick={() => setFeedback('')} /></div>}
    <ResourceState {...resource} label="Đang tải chi tiết và bình luận" skeleton={<PostDetailSkeleton />} />
    {data && post && <>
      <article className="social-post">
        <div className="post-author"><Avatar name={post.author} dark /><div><strong>{post.author}</strong>
          <span>{post.username && `@${post.username} · `}{formatTime(post.createdAt)}</span></div>
          <Badge tone="positive">{post.published ? 'Công khai' : 'Riêng tư'}</Badge>
        </div>
        <p className="post-body">{post.content}</p>
        {!!data.imageUrls.length && <div className="post-images">{data.imageUrls.map((source, index) => <img key={source} src={source} alt={`Ảnh bài viết ${index + 1}`} />)}</div>}
        <div className="post-meta"><span>{formatNumber(post.likes)} lượt thích</span><span>{formatNumber(post.comments)} bình luận</span></div>
      </article>
      <section className="panel">
        <SectionHead title="Kết quả phân loại" action={<ClassificationBadge post={post} />} />
        <div className="post-labels">{post.categories.length ? post.categories.map(category => <Badge key={category.id}>
          {category.name}{category.confidence !== null && ` · ${(category.confidence * 100).toLocaleString('vi-VN', { maximumFractionDigits: 1 })}%`}
        </Badge>) : <p className="muted">Chưa có chủ đề được gán.</p>}</div>
        {post.modelId && post.categoryMode === 'AUTO' && <p className="model-meta">{post.modelId} · Phiên bản {post.modelVersion}
          {post.classifiedAt && ` · ${formatTime(post.classifiedAt)}`}</p>}
      </section>
      <SectionHead title="Bình luận" />
      <CommentTree comments={data.comments} />
    </>}
    <dialog className="modal admin-dialog" ref={dialog} aria-labelledby="post-action-title"
      onCancel={event => { if (pending) event.preventDefault() }}>
      <form onSubmit={confirm}>
        <div className="modal-head"><h2 id="post-action-title">{action === 'assign' ? 'Gán chủ đề thủ công' : 'Phân loại lại bài viết'}</h2></div>
        <div className="modal-body">
          {action === 'assign' ? <>
            <p>Kết quả phân loại tự động sẽ không ghi đè các chủ đề bạn chọn.</p>
            <div className="topic-options">{topics.map(topic => topic.id !== null && <label key={topic.id}>
              <input type="checkbox" checked={selected.includes(topic.id)} disabled={pending}
                onChange={event => {
                  const { value: id, checked } = event.target
                  setSelected(current => checked ? [...current, id] : current.filter(value => value !== id))
                }} value={topic.id} />{topic.name}
            </label>)}</div>
          </> : <p>Bài viết sẽ được đưa vào hàng đợi và xử lý bằng mô hình đang hoạt động.</p>}
          {error && <p role="alert" className="danger-text">{error}</p>}
        </div>
        <div className="modal-actions"><Button onClick={close} disabled={pending} autoFocus>Hủy</Button><Button type="submit" variant="primary"
          disabled={pending || (action === 'assign' && !selected.length)}>{pending ? 'Đang xử lý…' : 'Xác nhận'}</Button></div>
      </form>
    </dialog>
  </>
}

export default function Content({ topic, setTopic, postId, setPostId }: {
  topic: Topic | null
  setTopic: (topic: Topic | null) => void
  postId: string | null
  setPostId: (id: string | null) => void
}) {
  const resource = useResource<Topic[]>(`${admin}/topics`)
  return <div className="page content-enter" key={postId ?? topic?.slug ?? 'topics'}>
    {topic
      ? postId
        ? <PostDetail id={postId} topic={topic} topics={resource.data?.filter(item => item.id !== null) ?? []} back={() => {
          resource.refresh()
          setPostId(null)
        }} />
        : <Posts topic={topic} openPost={setPostId} back={() => setTopic(null)} />
      : <Topics resource={resource} select={setTopic} />}
  </div>
}
