import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

const labels = ['CLEAN', 'OFFENSIVE', 'HATE'] as const
const api = '/api/admin/moderation'
const percent = new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 2 })

type Model = {
  id: string
  name: string
  repo: string
  available: boolean
  accuracy: number
  macroF1: number
}

type Prediction = {
  modelId: string
  label: typeof labels[number]
  probabilities: Record<typeof labels[number], number>
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(api + path, options)
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('Chưa kết nối được dịch vụ mô hình kiểm duyệt.')
  }
  const data = await response.json()
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Yêu cầu kiểm duyệt thất bại.')
  }
  return data
}

export default function ModerationModels() {
  const [models, setModels] = useState<Model[]>([])
  const [selected, setSelected] = useState('')
  const [content, setContent] = useState('')
  const [prediction, setPrediction] = useState<Prediction>()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [predicting, setPredicting] = useState(false)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    request<Model[]>('/models', { signal: controller.signal }).then(items => {
      setModels(items)
      setSelected(current => items.some(model => model.id === current && model.available)
        ? current
        : items.find(model => model.available)?.id ?? '')
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [refresh])

  async function predict(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (predicting || !selected || !content.trim()) return
    setPredicting(true)
    setPrediction(undefined)
    setError('')
    try {
      setPrediction(await request<Prediction>('/predict', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ modelId: selected, text: content }),
      }))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Không thể chạy dự đoán.')
    } finally {
      setPredicting(false)
    }
  }

  return <div className="page">
    <div className="page-intro">
      <div><h2>Mô hình kiểm duyệt</h2><p>Chọn checkpoint Hugging Face để thử phân loại văn bản tiếng Việt.</p></div>
      <button className="btn btn-secondary" type="button" disabled={loading || predicting} onClick={() => {
        setError('')
        setLoading(true)
        setRefresh(index => index + 1)
      }}>Làm mới</button>
    </div>
    {error && <p className="mb-4 text-sm text-red-700" role="alert">{error}</p>}
    {loading && <p role="status">Đang tải danh sách mô hình…</p>}
    <div className="grid gap-3 lg:grid-cols-3">
      {models.map(model => <label className="panel block p-4 has-checked:ring-2 has-checked:ring-slate-500" key={model.id}>
        <span className="flex items-baseline gap-2">
          <input type="radio" name="model" value={model.id} checked={selected === model.id}
            disabled={!model.available || predicting} onChange={() => {
              setSelected(model.id)
              setPrediction(undefined)
              setError('')
            }} />
          <strong>{model.name}</strong>
        </span>
        <span className="my-2 block text-sm text-slate-600">{model.available ? 'Đã cài' : 'Chưa cài'}</span>
        <span className="block text-sm">Accuracy {percent.format(model.accuracy)} · Macro F1 {percent.format(model.macroF1)}</span>
        <a className="mt-2 inline-block text-sm underline" href={'https://huggingface.co/' + model.repo}
          target="_blank" rel="noreferrer">Hugging Face</a>
      </label>)}
    </div>
    <form className="panel mt-5 grid gap-3 p-4" onSubmit={predict}>
      <label htmlFor="moderation-test" className="font-semibold">Nội dung thử</label>
      <textarea id="moderation-test" className="w-full rounded border border-slate-300 p-3" rows={4}
        value={content} maxLength={10000} disabled={predicting}
        onChange={event => { setContent(event.target.value); setPrediction(undefined) }} />
      <button className="btn btn-primary justify-self-start" disabled={predicting || !selected || !content.trim()}>
        {predicting ? 'Đang dự đoán…' : 'Dự đoán'}
      </button>
      {prediction && <div role="status">
        <strong>Kết quả {prediction.label}</strong>
        <dl className="mt-2 grid gap-2 sm:grid-cols-3">
          {labels.map(label => <div className="rounded bg-slate-100 p-3" key={label}>
            <dt>{label}</dt><dd>{percent.format(prediction.probabilities[label])}</dd>
          </div>)}
        </dl>
      </div>}
    </form>
  </div>
}
