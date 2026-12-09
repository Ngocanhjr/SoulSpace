const authPath = '/api/v1/auth'

const messages: Record<string, string> = {
  AUTH_REQUIRED: 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
  FORBIDDEN: 'Tài khoản này không có quyền quản trị.',
  INVALID_CREDENTIALS: 'Tên đăng nhập hoặc mật khẩu không đúng.',
  CSRF_INVALID: 'Phiên xác thực đã thay đổi. Vui lòng thử lại.',
  PASSWORD_NOT_ENABLED: 'Tài khoản chưa có mật khẩu. Hãy đăng nhập tại SoulSpace để tiếp tục.',
  ALREADY_AUTHENTICATED: 'Bạn đã đăng nhập SoulSpace.',
  BLOG_NOT_FOUND: 'Bài viết không còn khả dụng.',
  VALIDATION_FAILED: 'Dữ liệu gửi lên không hợp lệ.',
  CONCURRENT_MODIFICATION: 'Dữ liệu hoặc mô hình đang thay đổi. Vui lòng tải lại rồi thử lại.',
  RATE_LIMITED: 'Bạn thao tác quá nhanh. Vui lòng thử lại sau.',
  TOPIC_MODEL_ERROR: 'Không thể tải mô hình hoặc xác thực kết quả phân loại.',
  SERVICE_UNAVAILABLE: 'Dịch vụ hiện không khả dụng. Vui lòng thử lại sau.',
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string) {
    super(messages[code] ?? 'Không thể hoàn tất yêu cầu. Vui lòng thử lại.')
    this.status = status
    this.code = code
  }
}

export function errorMessage(error: unknown) {
  return error instanceof ApiError ? error.message : 'Không thể kết nối máy chủ. Vui lòng thử lại.'
}

async function receive<T>(path: string, options: RequestInit): Promise<T> {
  const response = await fetch(path, { ...options, credentials: 'same-origin', cache: 'no-store' })
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { code?: string } | null
    const code = body?.code ?? ''
    const requiresSession = code === 'AUTH_REQUIRED' && path !== `${authPath}/me`
    const lostAdmin = code === 'FORBIDDEN' && path.startsWith('/api/v1/admin/')
    if (!options.signal?.aborted && (requiresSession || lostAdmin)) {
      window.dispatchEvent(new CustomEvent('admin-session-changed', { detail: response.status }))
    }
    throw new ApiError(response.status, code)
  }
  const body = await response.text()
  return (body ? JSON.parse(body) : null) as T
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method ?? 'GET').toUpperCase()
  const headers = new Headers(options.headers)
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const { token, headerName } = await receive<{ token: string; headerName: string }>(
      `${authPath}/csrf`, { signal: options.signal },
    )
    headers.set(headerName, token)
    if (typeof options.body === 'string' && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json')
    }
  }
  return receive<T>(path, { ...options, headers })
}
