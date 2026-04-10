import { useState, useEffect, useCallback } from 'react'
import { useAuth } from '../context/AuthContext'
import api from '../api/axios'
import toast from 'react-hot-toast'

const PER_PAGE = 20

// ── helpers ──────────────────────────────────────────────────────────────────

const MODULE_COLORS = {
  auth:     'bg-purple-900 text-purple-300',
  search:   'bg-blue-900 text-blue-300',
  download: 'bg-cyan-900 text-cyan-300',
  users:    'bg-yellow-900 text-yellow-300',
  passkeys: 'bg-indigo-900 text-indigo-300',
  products: 'bg-green-900 text-green-300',
}

const ACTION_ICONS = {
  login:           '🔑',
  login_failed:    '🚫',
  logout:          '👋',
  register:        '✍️',
  search:          '🔍',
  zip_download:    '📦',
  create_user:     '👤',
  update_user:     '✏️',
  delete_user:     '🗑️',
  passkey_register:'🔐',
  passkey_login:   '🔐',
  passkey_delete:  '🗑️',
  import_products: '📥',
}

function formatDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleString(undefined, {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}

function StatusBadge({ status }) {
  const ok = status === 'success'
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold ${ok ? 'bg-green-900 text-green-300' : 'bg-red-900 text-red-300'}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${ok ? 'bg-green-400' : 'bg-red-400'}`} />
      {ok ? 'Success' : 'Failure'}
    </span>
  )
}

function ModuleBadge({ module }) {
  const cls = MODULE_COLORS[module] || 'bg-gray-700 text-gray-300'
  return <span className={`px-2 py-0.5 rounded text-xs font-medium ${cls}`}>{module}</span>
}

// ── component ─────────────────────────────────────────────────────────────────

const EMPTY_FILTERS = {
  module: '', action: '', status: '', user_email: '', start_date: '', end_date: '',
}

const AuditLogs = () => {
  const { user } = useAuth()
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)
  const [total, setTotal] = useState(0)
  const [expandedId, setExpandedId] = useState(null)

  const fetchLogs = useCallback(async (currentPage = 1, currentFilters = filters) => {
    setLoading(true)
    try {
      const params = new URLSearchParams({ page: currentPage, per_page: PER_PAGE })
      Object.entries(currentFilters).forEach(([k, v]) => { if (v) params.append(k, v) })
      const res = await api.get(`/audit/logs?${params}`)
      setLogs(res.data.logs || [])
      setTotal(res.data.total || 0)
      setTotalPages(res.data.pages || 1)
      setPage(currentPage)
    } catch {
      toast.error('Failed to fetch audit logs')
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => { fetchLogs(1, EMPTY_FILTERS) }, [])

  const handleFilterChange = (e) =>
    setFilters(f => ({ ...f, [e.target.name]: e.target.value }))

  const applyFilters = () => fetchLogs(1, filters)

  const clearFilters = () => {
    setFilters(EMPTY_FILTERS)
    fetchLogs(1, EMPTY_FILTERS)
  }

  const goToPage = (p) => {
    if (p < 1 || p > totalPages) return
    fetchLogs(p, filters)
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Audit Logs</h1>
        <span className="text-sm text-gray-400">{total.toLocaleString()} total entries</span>
      </div>

      {/* ── Filters ── */}
      <div className="card space-y-4">
        <h3 className="font-semibold text-sm text-gray-300 uppercase tracking-wide">Filters</h3>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <div>
            <label className="block text-xs text-gray-400 mb-1">Module</label>
            <select name="module" value={filters.module} onChange={handleFilterChange} className="input-field text-sm">
              <option value="">All</option>
              <option value="auth">Auth</option>
              <option value="search">Search</option>
              <option value="download">Download</option>
              <option value="users">Users</option>
              <option value="passkeys">Passkeys</option>
              <option value="products">Products</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">Action</label>
            <input type="text" name="action" value={filters.action} onChange={handleFilterChange}
              placeholder="e.g. login" className="input-field text-sm" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">Status</label>
            <select name="status" value={filters.status} onChange={handleFilterChange} className="input-field text-sm">
              <option value="">All</option>
              <option value="success">Success</option>
              <option value="failure">Failure</option>
            </select>
          </div>
          {user?.role === 'admin' && (
            <div>
              <label className="block text-xs text-gray-400 mb-1">User email</label>
              <input type="text" name="user_email" value={filters.user_email} onChange={handleFilterChange}
                placeholder="@example.com" className="input-field text-sm" />
            </div>
          )}
          <div>
            <label className="block text-xs text-gray-400 mb-1">From</label>
            <input type="date" name="start_date" value={filters.start_date} onChange={handleFilterChange} className="input-field text-sm" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">To</label>
            <input type="date" name="end_date" value={filters.end_date} onChange={handleFilterChange} className="input-field text-sm" />
          </div>
        </div>
        <div className="flex gap-3">
          <button onClick={applyFilters} className="btn-primary text-sm px-4 py-2">Apply</button>
          <button onClick={clearFilters} className="btn-secondary text-sm px-4 py-2">Clear</button>
        </div>
      </div>

      {/* ── Table ── */}
      <div className="card overflow-x-auto p-0">
        {loading ? (
          <div className="flex justify-center py-16">
            <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-500" />
          </div>
        ) : logs.length === 0 ? (
          <div className="text-center py-16 text-gray-500">
            <p className="text-4xl mb-3">📋</p>
            <p>No audit logs found.</p>
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-700 text-xs text-gray-400 uppercase tracking-wide">
                <th className="text-left py-3 px-4">Time</th>
                {user?.role === 'admin' && <th className="text-left py-3 px-4">User</th>}
                <th className="text-left py-3 px-4">Module</th>
                <th className="text-left py-3 px-4">Action</th>
                <th className="text-left py-3 px-4">Details</th>
                <th className="text-left py-3 px-4">Status</th>
                <th className="text-left py-3 px-4">IP</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => {
                const isExpanded = expandedId === log.id
                const hasExtra = log.before_state || log.after_state
                return (
                  <>
                    <tr
                      key={log.id}
                      onClick={() => hasExtra && setExpandedId(isExpanded ? null : log.id)}
                      className={`border-b border-gray-700/50 transition-colors ${hasExtra ? 'cursor-pointer hover:bg-gray-750' : ''} ${log.status === 'failure' ? 'bg-red-950/20' : ''}`}
                    >
                      <td className="py-3 px-4 text-gray-400 whitespace-nowrap">{formatDate(log.created_at)}</td>
                      {user?.role === 'admin' && (
                        <td className="py-3 px-4 text-gray-300 max-w-[140px] truncate" title={log.user_email}>
                          {log.user_email || <span className="text-gray-600">—</span>}
                        </td>
                      )}
                      <td className="py-3 px-4"><ModuleBadge module={log.module} /></td>
                      <td className="py-3 px-4">
                        <span className="flex items-center gap-1.5 font-mono text-xs text-gray-200">
                          <span>{ACTION_ICONS[log.action] || '⚙️'}</span>
                          {log.action}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-gray-300 max-w-xs">
                        {log.details
                          ? <span className="line-clamp-1">{log.details}</span>
                          : <span className="text-gray-600">—</span>}
                      </td>
                      <td className="py-3 px-4"><StatusBadge status={log.status} /></td>
                      <td className="py-3 px-4 text-gray-500 font-mono text-xs">{log.ip_address || '—'}</td>
                    </tr>
                    {isExpanded && hasExtra && (
                      <tr key={`${log.id}-detail`} className="bg-gray-800/60">
                        <td colSpan={user?.role === 'admin' ? 7 : 6} className="px-6 py-4">
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                            {log.before_state && (
                              <div>
                                <p className="text-gray-400 font-semibold mb-1">Before</p>
                                <pre className="bg-gray-900 rounded p-3 overflow-x-auto text-gray-300 leading-relaxed">
                                  {JSON.stringify(log.before_state, null, 2)}
                                </pre>
                              </div>
                            )}
                            {log.after_state && (
                              <div>
                                <p className="text-gray-400 font-semibold mb-1">After</p>
                                <pre className="bg-gray-900 rounded p-3 overflow-x-auto text-gray-300 leading-relaxed">
                                  {JSON.stringify(log.after_state, null, 2)}
                                </pre>
                              </div>
                            )}
                          </div>
                        </td>
                      </tr>
                    )}
                  </>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* ── Pagination ── */}
      {!loading && totalPages > 1 && (
        <div className="flex items-center justify-between text-sm">
          <span className="text-gray-400">
            Page {page} of {totalPages} &nbsp;·&nbsp; {total.toLocaleString()} entries
          </span>
          <div className="flex items-center gap-1">
            <button onClick={() => goToPage(1)} disabled={page === 1}
              className="px-2 py-1 rounded bg-gray-700 hover:bg-gray-600 disabled:opacity-40 disabled:cursor-not-allowed">«</button>
            <button onClick={() => goToPage(page - 1)} disabled={page === 1}
              className="px-3 py-1 rounded bg-gray-700 hover:bg-gray-600 disabled:opacity-40 disabled:cursor-not-allowed">‹</button>

            {/* page number pills */}
            {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
              const start = Math.max(1, Math.min(page - 2, totalPages - 4))
              const p = start + i
              return (
                <button key={p} onClick={() => goToPage(p)}
                  className={`px-3 py-1 rounded font-medium ${p === page ? 'bg-blue-600 text-white' : 'bg-gray-700 hover:bg-gray-600 text-gray-300'}`}>
                  {p}
                </button>
              )
            })}

            <button onClick={() => goToPage(page + 1)} disabled={page === totalPages}
              className="px-3 py-1 rounded bg-gray-700 hover:bg-gray-600 disabled:opacity-40 disabled:cursor-not-allowed">›</button>
            <button onClick={() => goToPage(totalPages)} disabled={page === totalPages}
              className="px-2 py-1 rounded bg-gray-700 hover:bg-gray-600 disabled:opacity-40 disabled:cursor-not-allowed">»</button>
          </div>
        </div>
      )}
    </div>
  )
}

export default AuditLogs
