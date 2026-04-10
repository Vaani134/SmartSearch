import { useEffect, useState, useCallback, useRef } from 'react'
import toast from 'react-hot-toast'
import api from '../api/axios'

const PAGE_SIZE = 50

// ── Shared loading spinner ────────────────────────────────────────────────────
const Spinner = ({ size = 'sm', color = 'blue' }) => {
  const s = size === 'sm' ? 'h-3 w-3' : size === 'md' ? 'h-5 w-5' : 'h-8 w-8'
  const c = `border-${color}-400`
  return <span className={`inline-block animate-spin rounded-full ${s} border-b-2 ${c}`} />
}

// ── Full-screen overlay for engine loading ────────────────────────────────────
const EngineLoadingOverlay = ({ status }) => {
  if (status === 'ready' || status === 'idle') return null
  return (
    <div className="fixed inset-0 bg-gray-900 bg-opacity-80 z-50 flex flex-col items-center justify-center gap-4">
      <Spinner size="lg" color="blue" />
      <p className="text-white text-lg font-semibold">
        {status === 'loading' ? 'MBA Engine Loading...' : `Engine: ${status}`}
      </p>
      <p className="text-gray-400 text-sm">Rules are being built from transaction data</p>
    </div>
  )
}

// ── Status badge ──────────────────────────────────────────────────────────────
const StatusBadge = ({ status }) => {
  const cfg = {
    ready:   { dot: 'bg-green-400', text: 'text-green-400', label: 'Ready' },
    loading: { dot: 'bg-yellow-400 animate-pulse', text: 'text-yellow-400', label: 'Loading' },
    error:   { dot: 'bg-red-400', text: 'text-red-400', label: 'Error' },
    idle:    { dot: 'bg-gray-500', text: 'text-gray-400', label: 'Idle' },
  }[status] || { dot: 'bg-gray-500', text: 'text-gray-400', label: status }
  return (
    <span className={`flex items-center gap-1.5 text-sm font-medium ${cfg.text}`}>
      <span className={`inline-block w-2 h-2 rounded-full ${cfg.dot}`} />
      {cfg.label}
    </span>
  )
}

// ── Skeleton row ──────────────────────────────────────────────────────────────
const SkeletonRow = () => (
  <div className="flex gap-3 px-3 py-2 animate-pulse">
    <div className="h-3 w-6 bg-gray-700 rounded" />
    <div className="h-3 flex-1 bg-gray-700 rounded" />
    <div className="h-3 flex-1 bg-gray-700 rounded" />
    <div className="h-3 w-16 bg-gray-700 rounded" />
    <div className="h-3 w-12 bg-gray-700 rounded" />
  </div>
)

// ── DB Check widget ───────────────────────────────────────────────────────────
const DBCheck = () => {
  const [info, setInfo] = useState(null)
  const [loading, setLoading] = useState(false)
  const check = async () => {
    setLoading(true)
    try {
      const res = await api.get('/mba/db-check')
      setInfo(res.data)
    } catch (e) {
      setInfo({ error: e.response?.data?.error || 'Connection failed' })
    } finally { setLoading(false) }
  }
  return (
    <div className="card border border-gray-700 space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-gray-300">Database Connection</h3>
        <button onClick={check} disabled={loading}
          className="flex items-center gap-1.5 text-xs px-3 py-1 bg-gray-700 hover:bg-gray-600 rounded disabled:opacity-50">
          {loading ? <><Spinner /><span>Checking...</span></> : '🔍 Check DB'}
        </button>
      </div>
      {loading && !info && (
        <div className="space-y-1.5">
          {[1,2,3].map(i => <div key={i} className="h-3 bg-gray-700 rounded animate-pulse" />)}
        </div>
      )}
      {info && !info.error && (
        <div className="font-mono text-xs space-y-1">
          <p className="text-gray-400">DB: <span className="text-blue-300">{info.db}</span></p>
          <p className="text-gray-400">Transactions: <span className="text-white">{info.transactions_total?.toLocaleString()}</span></p>
          <p className="text-gray-400">Date range: <span className="text-white">{info.date_min} → {info.date_max}</span></p>
          <p className="text-gray-400">Sell lines: <span className="text-white">{info.sell_lines_total?.toLocaleString()}</span></p>
          <div className="pt-1 space-y-0.5">
            {info.statuses?.map(s => (
              <p key={s.status} className="text-gray-500">
                status=<span className={s.status === 'final' ? 'text-green-400' : 'text-yellow-400'}>'{s.status}'</span>
                {' → '}<span className="text-white">{s.count?.toLocaleString()}</span> rows
              </p>
            ))}
          </div>
        </div>
      )}
      {info?.error && <p className="text-red-400 text-xs">{info.error}</p>}
    </div>
  )
}

// ── Pipeline Log Panel ────────────────────────────────────────────────────────
const LogPanel = ({ logs, polling, status, onClear }) => {
  const bottomRef = useRef(null)
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [logs])
  if (logs.length === 0) return null
  const levelCfg = {
    success: { color: 'text-green-400', icon: '✓' },
    error:   { color: 'text-red-400',   icon: '✗' },
    warning: { color: 'text-yellow-400',icon: '⚠' },
    info:    { color: 'text-gray-300',  icon: '›' },
  }
  return (
    <div className="card border border-gray-700">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-gray-300">Pipeline Logs</span>
          {polling && (
            <span className="flex items-center gap-1 text-yellow-400 text-xs">
              <Spinner color="yellow" /> running...
            </span>
          )}
          {!polling && status === 'ready' && <span className="text-green-400 text-xs">● complete</span>}
          {!polling && status === 'error'  && <span className="text-red-400 text-xs">● failed</span>}
        </div>
        <button onClick={onClear} className="text-xs text-gray-600 hover:text-gray-400">clear</button>
      </div>
      <div className="bg-gray-950 rounded-lg p-3 font-mono text-xs space-y-0.5 overflow-y-auto" style={{ maxHeight: '300px' }}>
        {logs.map((log, i) => {
          const { color, icon } = levelCfg[log.level] || levelCfg.info
          return (
            <div key={i} className="flex items-start gap-2">
              <span className="text-gray-600 shrink-0 w-14">{log.ts}</span>
              <span className={`shrink-0 w-3 ${color}`}>{icon}</span>
              <span className={color}>{log.msg}</span>
            </div>
          )
        })}
        {polling && <div className="text-gray-600 animate-pulse pt-1">▌</div>}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}

// ── Main Dashboard ────────────────────────────────────────────────────────────
const MBADashboard = () => {
  const [status, setStatus]         = useState({ status: 'idle', rules: 0, last_run: null, error: null })
  const [stats, setStats]           = useState(null)
  const [statsLoading, setStatsLoading] = useState(false)
  const [config, setConfig]         = useState(null)
  const [configDraft, setConfigDraft] = useState({})
  const [rerunning, setRerunning]   = useState(false)
  const [savingConfig, setSavingConfig] = useState(false)
  const [activeTab, setActiveTab]   = useState('rules')
  const [pipelineLogs, setPipelineLogs] = useState([])
  const [logPolling, setLogPolling] = useState(false)

  // Rules tab
  const [ignoreSameGroup, setIgnoreSameGroup] = useState(false)
  const [ruleSearch, setRuleSearch] = useState('')
  const [page, setPage]             = useState(1)

  // Basket tab
  const [basket, setBasket]               = useState([])
  const [recommendations, setRecommendations] = useState([])
  const [recsLoading, setRecsLoading]     = useState(false)
  const [productSearch, setProductSearch] = useState('')
  const [products, setProducts]           = useState({})
  const [productsLoading, setProductsLoading] = useState(false)

  const fetchStatus = useCallback(async () => {
    try { const r = await api.get('/mba/status'); setStatus(r.data) } catch {}
  }, [])

  const fetchStats = useCallback(async (isg = ignoreSameGroup) => {
    setStatsLoading(true)
    try {
      const r = await api.get(`/mba/stats?ignore_same_group=${isg}`)
      setStats(r.data); setPage(1)
    } catch {} finally { setStatsLoading(false) }
  }, [ignoreSameGroup])

  const fetchConfig = useCallback(async () => {
    try { const r = await api.get('/mba/config'); setConfig(r.data); setConfigDraft(r.data) } catch {}
  }, [])

  const fetchProducts = useCallback(async () => {
    setProductsLoading(true)
    try { const r = await api.get('/mba/products'); setProducts(r.data || {}) }
    catch {} finally { setProductsLoading(false) }
  }, [])

  useEffect(() => {
    fetchStatus(); fetchStats(); fetchConfig(); fetchProducts()
  }, [fetchStatus, fetchStats, fetchConfig, fetchProducts])

  useEffect(() => { fetchStats(ignoreSameGroup) }, [ignoreSameGroup]) // eslint-disable-line

  // Stable 5s status poll
  useEffect(() => {
    const iv = setInterval(async () => {
      const r = await api.get('/mba/status').catch(() => null)
      if (!r) return
      setStatus(r.data)
      if (r.data.status === 'ready') fetchStats(ignoreSameGroup)
    }, 5000)
    return () => clearInterval(iv)
  }, [fetchStats, ignoreSameGroup])

  // Recommendations on basket change
  useEffect(() => {
    if (basket.length === 0) { setRecommendations([]); return }
    const t = setTimeout(async () => {
      setRecsLoading(true)
      try {
        const r = await api.post('/recommend', { cart_ids: basket.map(b => b.id), ignore_same_group: ignoreSameGroup })
        setRecommendations(Array.isArray(r.data) ? r.data : [])
      } catch { setRecommendations([]) }
      finally { setRecsLoading(false) }
    }, 400)
    return () => clearTimeout(t)
  }, [basket, ignoreSameGroup])

  // Log polling while pipeline runs
  useEffect(() => {
    if (!logPolling) return
    const iv = setInterval(async () => {
      try {
        const [lr, sr] = await Promise.all([api.get('/mba/logs'), api.get('/mba/status')])
        setPipelineLogs(lr.data || [])
        setStatus(sr.data)
        if (sr.data.status === 'ready' || sr.data.status === 'error') {
          setLogPolling(false); setRerunning(false); setSavingConfig(false)
          if (sr.data.status === 'ready') {
            fetchStats(ignoreSameGroup)
            toast.success(`Pipeline complete — ${sr.data.rules?.toLocaleString()} rules loaded`)
          } else {
            toast.error('Pipeline failed — check logs')
          }
        }
      } catch {}
    }, 1500)
    return () => clearInterval(iv)
  }, [logPolling, fetchStats, ignoreSameGroup])

  const handleRerun = async () => {
    setRerunning(true)
    try { await api.post('/mba/rerun'); toast.success('Pipeline started'); setTimeout(fetchStatus, 2000) }
    catch (e) { toast.error(e.response?.data?.error || 'Rerun failed') }
    finally { setRerunning(false) }
  }

  const handleSaveConfig = async () => {
    setSavingConfig(true)
    try { await api.post('/mba/config', configDraft); setConfig(configDraft); toast.success('Config saved') }
    catch { toast.error('Failed to save config') }
    finally { setSavingConfig(false) }
  }

  const handleSaveAndRerun = async () => {
    setSavingConfig(true); setPipelineLogs([]); setActiveTab('config')
    try {
      await api.post('/mba/config', configDraft); setConfig(configDraft)
      await api.post('/mba/rerun')
      setRerunning(true); setLogPolling(true)
    } catch (e) { toast.error(e.response?.data?.error || 'Failed'); setSavingConfig(false) }
  }

  const addToBasket = (id, name) => {
    if (basket.some(b => b.id === id)) return
    if (basket.length >= 20) { toast.error('Max 20 items'); return }
    setBasket(p => [...p, { id, name }])
  }
  const removeFromBasket = (id) => setBasket(p => p.filter(b => b.id !== id))
  const inBasket = (id) => basket.some(b => b.id === id)

  // Rules filter + pagination
  const allRules = stats?.top_rules || []
  const filteredRules = allRules.filter(r => {
    if (!ruleSearch) return true
    const q = ruleSearch.toLowerCase()
    return r.antecedents?.toLowerCase().includes(q) || r.consequents?.toLowerCase().includes(q)
  })
  const totalPages = Math.max(1, Math.ceil(filteredRules.length / PAGE_SIZE))
  const pagedRules = filteredRules.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  const handleRuleSearch = v => { setRuleSearch(v); setPage(1) }

  // Product list
  const productList = Object.entries(products).map(([id, name]) => ({ id, name }))
  const filteredProducts = productList
    .filter(p => !productSearch || p.name.toLowerCase().includes(productSearch.toLowerCase()) || p.id.includes(productSearch))
    .slice(0, 100)

  const isPipelineRunning = status.status === 'loading' || logPolling

  return (
    <div className="space-y-6">
      {/* Full-screen overlay when engine is loading on startup */}
      <EngineLoadingOverlay status={status.status} />

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">MBA Dashboard</h1>
          {status.last_run && (
            <p className="text-xs text-gray-500 mt-0.5">Last run: {new Date(status.last_run).toLocaleString()}</p>
          )}
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge status={status.status} />
          <button onClick={handleRerun}
            disabled={rerunning || isPipelineRunning}
            className="btn-primary text-sm disabled:opacity-50 flex items-center gap-1.5">
            {rerunning ? <><Spinner /><span>Starting...</span></> : '↺ Rerun Pipeline'}
          </button>
        </div>
      </div>

      {/* Stats cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Rules',        value: stats?.rules ?? status.rules },
          { label: 'Transactions', value: stats?.transactions },
          { label: 'Products',     value: stats?.products },
          { label: 'Avg Basket',   value: stats?.avg_basket },
        ].map(({ label, value }) => (
          <div key={label} className="card text-center relative overflow-hidden">
            {statsLoading && (
              <div className="absolute inset-0 bg-gray-800 bg-opacity-60 flex items-center justify-center">
                <Spinner />
              </div>
            )}
            <p className="text-2xl font-bold text-blue-400">
              {value == null ? '—' : typeof value === 'number' ? value.toLocaleString() : value}
            </p>
            <p className="text-xs text-gray-400 mt-1">{label}</p>
          </div>
        ))}
      </div>

      {status.error && (
        <div className="card border border-red-700 text-red-400 text-sm flex items-center gap-2">
          <span>✗</span> {status.error}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-2 border-b border-gray-700">
        {['rules', 'basket', 'config'].map(tab => (
          <button key={tab} onClick={() => setActiveTab(tab)}
            className={`px-4 py-2 text-sm capitalize relative ${activeTab === tab ? 'border-b-2 border-blue-500 text-white' : 'text-gray-400 hover:text-white'}`}>
            {tab}
            {tab === 'basket' && basket.length > 0 && (
              <span className="ml-1.5 bg-blue-600 text-white text-xs px-1.5 py-0.5 rounded-full">{basket.length}</span>
            )}
          </button>
        ))}
      </div>

      {/* ── Rules tab ── */}
      {activeTab === 'rules' && (
        <div className="card">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div className="flex items-center gap-3">
              <h2 className="font-semibold text-sm text-gray-300">
                Association Rules
                <span className="ml-2 text-gray-500 font-normal">
                  ({filteredRules.length} {ignoreSameGroup ? 'filtered' : 'total'})
                </span>
              </h2>
              <label className="flex items-center gap-2 cursor-pointer select-none bg-gray-800 border border-gray-600 rounded-full px-3 py-1">
                <input type="checkbox" checked={ignoreSameGroup}
                  onChange={e => setIgnoreSameGroup(e.target.checked)} className="w-3 h-3 cursor-pointer" />
                <span className="text-xs text-gray-300">Ignore Same Group</span>
              </label>
              {statsLoading && <Spinner />}
            </div>
            <input type="text" placeholder="Search rules..."
              value={ruleSearch} onChange={e => handleRuleSearch(e.target.value)}
              className="input-field text-sm w-56 py-1" />
          </div>

          {/* Loading skeleton */}
          {statsLoading && allRules.length === 0 && (
            <div className="space-y-1">{[...Array(8)].map((_, i) => <SkeletonRow key={i} />)}</div>
          )}

          {!statsLoading && pagedRules.length === 0 && (
            <p className="text-gray-500 text-sm py-8 text-center">
              {status.status !== 'ready' ? (
                <span className="flex items-center justify-center gap-2">
                  <Spinner color="gray" /> Engine {status.status}...
                </span>
              ) : 'No rules found.'}
            </p>
          )}

          {pagedRules.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-gray-900 sticky top-0">
                  <tr className="text-gray-400 border-b border-gray-700">
                    <th className="py-2 pr-3 w-8">#</th>
                    <th className="py-2 pr-4">Antecedents</th>
                    <th className="py-2 pr-4">Consequents</th>
                    <th className="py-2 pr-4">Conf %</th>
                    <th className="py-2 pr-4">Lift</th>
                    <th className="py-2">Support %</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedRules.map((r, i) => (
                    <tr key={i} className="border-b border-gray-800 hover:bg-gray-800">
                      <td className="py-1.5 pr-3 text-gray-600">{(page - 1) * PAGE_SIZE + i + 1}</td>
                      <td className="py-1.5 pr-4 text-blue-300">{r.antecedents}</td>
                      <td className="py-1.5 pr-4 text-green-300">{r.consequents}</td>
                      <td className="py-1.5 pr-4">{r.confidence_pct}%</td>
                      <td className="py-1.5 pr-4">{r.lift}</td>
                      <td className="py-1.5">{r.support_pct ?? '—'}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-4 pt-3 border-t border-gray-700">
              <p className="text-xs text-gray-500">Page {page} of {totalPages} · {filteredRules.length} rules</p>
              <div className="flex items-center gap-1">
                {[['«', () => setPage(1)], ['‹', () => setPage(p => Math.max(1, p-1))]].map(([lbl, fn]) => (
                  <button key={lbl} onClick={fn} disabled={page === 1}
                    className="px-2 py-1 text-xs rounded bg-gray-800 hover:bg-gray-700 disabled:opacity-40">{lbl}</button>
                ))}
                {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                  const start = Math.max(1, Math.min(page - 2, totalPages - 4))
                  return start + i
                }).map(p => (
                  <button key={p} onClick={() => setPage(p)}
                    className={`px-2.5 py-1 text-xs rounded ${p === page ? 'bg-blue-600 text-white' : 'bg-gray-800 hover:bg-gray-700 text-gray-300'}`}>{p}</button>
                ))}
                {[['›', () => setPage(p => Math.min(totalPages, p+1))], ['»', () => setPage(totalPages)]].map(([lbl, fn]) => (
                  <button key={lbl} onClick={fn} disabled={page === totalPages}
                    className="px-2 py-1 text-xs rounded bg-gray-800 hover:bg-gray-700 disabled:opacity-40">{lbl}</button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Basket tab ── */}
      {activeTab === 'basket' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Product picker */}
          <div className="card space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-sm text-gray-300">Add Products to Basket</h2>
              {productsLoading && <Spinner />}
            </div>
            <input type="text" placeholder="Search by name or ID..."
              value={productSearch} onChange={e => setProductSearch(e.target.value)}
              className="input-field text-sm w-full" />
            <div className="overflow-y-auto space-y-1" style={{ maxHeight: '45vh' }}>
              {productsLoading && filteredProducts.length === 0 && (
                <div className="space-y-1.5">{[...Array(6)].map((_, i) => (
                  <div key={i} className="h-10 bg-gray-800 rounded animate-pulse" />
                ))}</div>
              )}
              {!productsLoading && filteredProducts.length === 0 && (
                <p className="text-gray-500 text-sm text-center py-4">No products found.</p>
              )}
              {filteredProducts.map(p => (
                <div key={p.id} className="flex items-center justify-between bg-gray-800 rounded px-3 py-2">
                  <div className="min-w-0">
                    <p className="text-sm truncate">{p.name}</p>
                    <p className="text-xs text-gray-500">ID: {p.id}</p>
                  </div>
                  <button onClick={() => addToBasket(p.id, p.name)} disabled={inBasket(p.id)}
                    className={`ml-3 px-2 py-1 text-xs rounded shrink-0 ${inBasket(p.id) ? 'bg-gray-600 text-gray-400 cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-500 text-white'}`}>
                    {inBasket(p.id) ? '✓' : '+ Add'}
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Basket + Recommendations */}
          <div className="space-y-4">
            <div className="card">
              <div className="flex items-center justify-between mb-3">
                <h2 className="font-semibold text-sm text-gray-300">
                  Basket <span className="ml-1.5 bg-blue-600 text-white text-xs px-1.5 py-0.5 rounded-full">{basket.length}</span>
                </h2>
                <div className="flex items-center gap-3">
                  <label className="flex items-center gap-1.5 cursor-pointer select-none text-xs text-gray-400">
                    <input type="checkbox" checked={ignoreSameGroup}
                      onChange={e => setIgnoreSameGroup(e.target.checked)} className="w-3 h-3 cursor-pointer" />
                    Ignore Same Group
                  </label>
                  {basket.length > 0 && (
                    <button onClick={() => setBasket([])} className="text-xs text-red-400 hover:text-red-300">Clear all</button>
                  )}
                </div>
              </div>
              {basket.length === 0 ? (
                <p className="text-gray-500 text-sm text-center py-4">Add products from the left panel.</p>
              ) : (
                <div className="space-y-1">
                  {basket.map(b => (
                    <div key={b.id} className="flex items-center justify-between bg-gray-800 rounded px-3 py-2">
                      <div className="min-w-0">
                        <p className="text-sm truncate">{b.name}</p>
                        <p className="text-xs text-gray-500">ID: {b.id}</p>
                      </div>
                      <button onClick={() => removeFromBasket(b.id)}
                        className="ml-3 text-gray-500 hover:text-red-400 text-lg leading-none shrink-0">×</button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Recommendations */}
            {basket.length > 0 && (
              <div className="card">
                <div className="flex items-center gap-2 mb-3">
                  <h2 className="font-semibold text-sm text-gray-300">🛒 Recommendations</h2>
                  {recsLoading && <Spinner />}
                </div>
                {recsLoading && recommendations.length === 0 && (
                  <div className="space-y-1.5">{[...Array(4)].map((_, i) => (
                    <div key={i} className="h-10 bg-gray-800 rounded animate-pulse" />
                  ))}</div>
                )}
                {!recsLoading && recommendations.length === 0 && (
                  <p className="text-gray-500 text-sm">No recommendations for this basket.</p>
                )}
                {recommendations.map(rec => (
                  <div key={rec.id} className="flex items-center justify-between bg-gray-800 rounded px-3 py-2 mb-1">
                    <div className="min-w-0">
                      <p className="text-sm truncate">{rec.name || rec.id}</p>
                      <p className="text-xs text-gray-500">
                        ID: {rec.id} · Score: {(rec.score * 100).toFixed(1)}%
                      </p>
                    </div>
                    <button onClick={() => addToBasket(rec.id, rec.name || rec.id)} disabled={inBasket(rec.id)}
                      className={`ml-3 px-2 py-1 text-xs rounded shrink-0 ${inBasket(rec.id) ? 'bg-gray-600 text-gray-400 cursor-not-allowed' : 'bg-green-700 hover:bg-green-600 text-white'}`}>
                      {inBasket(rec.id) ? '✓' : '+ Add'}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── Config tab ── */}
      {activeTab === 'config' && (
        <div className="space-y-4 max-w-lg">
          <DBCheck />

          {config ? (
            <>
              <h2 className="font-semibold text-sm text-gray-300">Pipeline Configuration</h2>
              {[
                { key: 'min_support',     label: 'Min Support',       step: 0.001 },
                { key: 'min_confidence',  label: 'Min Confidence',    step: 0.01  },
                { key: 'min_lift',        label: 'Min Lift',          step: 0.1   },
                { key: 'min_product_freq',label: 'Min Product Freq',  step: 1     },
                { key: 'min_basket_size', label: 'Min Basket Size',   step: 1     },
                { key: 'max_itemset_len', label: 'Max Itemset Length',step: 1     },
              ].map(({ key, label, step }) => (
                <div key={key} className="flex items-center justify-between gap-4">
                  <label className="text-sm text-gray-300 w-44">{label}</label>
                  <input type="number" step={step} value={configDraft[key] ?? ''}
                    onChange={e => setConfigDraft(d => ({ ...d, [key]: parseFloat(e.target.value) }))}
                    className="input-field w-32 text-sm" />
                </div>
              ))}

              <div className="border-t border-gray-700 pt-3 space-y-3">
                <p className="text-xs text-gray-500">Date Range — leave blank for all data</p>
                {[
                  { key: 'date_from', label: 'Date From', placeholder: 'e.g. 2024-01-01' },
                  { key: 'date_to',   label: 'Date To',   placeholder: 'blank = no limit' },
                ].map(({ key, label, placeholder }) => (
                  <div key={key} className="flex items-center justify-between gap-4">
                    <label className="text-sm text-gray-300 w-44">{label}</label>
                    <input type="text" placeholder={placeholder} value={configDraft[key] ?? ''}
                      onChange={e => setConfigDraft(d => ({ ...d, [key]: e.target.value }))}
                      className="input-field w-48 text-sm" />
                  </div>
                ))}
              </div>

              <div className="flex gap-2 pt-2">
                <button onClick={handleSaveConfig} disabled={savingConfig || rerunning}
                  className="btn-secondary text-sm disabled:opacity-50 flex items-center gap-1.5">
                  {savingConfig && !rerunning ? <><Spinner /><span>Saving...</span></> : 'Save Config'}
                </button>
                <button onClick={handleSaveAndRerun}
                  disabled={savingConfig || rerunning || isPipelineRunning}
                  className="btn-primary text-sm disabled:opacity-50 flex items-center gap-1.5">
                  {savingConfig || rerunning
                    ? <><Spinner color="white" /><span>Running...</span></>
                    : '🔄 Save & Regenerate'}
                </button>
              </div>
            </>
          ) : (
            <div className="space-y-3">
              {[...Array(6)].map((_, i) => (
                <div key={i} className="flex items-center justify-between gap-4">
                  <div className="h-4 w-36 bg-gray-700 rounded animate-pulse" />
                  <div className="h-8 w-32 bg-gray-700 rounded animate-pulse" />
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Pipeline log panel — always visible in config tab after a run */}
      {activeTab === 'config' && (
        <LogPanel
          logs={pipelineLogs}
          polling={logPolling}
          status={status.status}
          onClear={() => setPipelineLogs([])}
        />
      )}
    </div>
  )
}

export default MBADashboard
