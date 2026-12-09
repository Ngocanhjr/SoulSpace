type Artifact = { status: string; artifactsReady: boolean; detail: string | null }

export function modelCatalog<T extends Artifact>(models: T[]) {
  const cards = []
  const diagnostics = []
  for (const model of models) {
    const incomplete = model.status === 'NOT_INSTALLED' && model.detail && model.detail !== 'Thiếu file manifest.json'
    if (model.artifactsReady && model.status !== 'NOT_INSTALLED') cards.push(model)
    else if (model.status === 'ERROR' || model.status === 'LOADING' || incomplete) {
      diagnostics.push(model)
    }
  }
  return { cards, diagnostics }
}
