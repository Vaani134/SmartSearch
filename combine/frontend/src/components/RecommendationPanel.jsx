import { useEffect, useState } from 'react'
import api from '../api/axios'

const Spinner = () => (
  <span className="inline-block animate-spin rounded-full h-3 w-3 border-b-2 border-blue-400" />
)

const RecommendationPanel = ({ cartIds, onAddToCart }) => {
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(false)
  const [engineStatus, setEngineStatus] = useState(null)

  // Check engine status once on mount
  useEffect(() => {
    api.get('/mba/status').then(r => setEngineStatus(r.data?.status)).catch(() => {})
  }, [])

  useEffect(() => {
    if (!cartIds || cartIds.length === 0) {
      setData([])
      return
    }
    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        const res = await api.post('/recommend', { cart_ids: cartIds })
        setData(Array.isArray(res.data) ? res.data : [])
      } catch {
        setData([])
      } finally {
        setLoading(false)
      }
    }, 500)
    return () => clearTimeout(timer)
  }, [cartIds])

  if (!cartIds || cartIds.length === 0) return null

  // Engine not ready
  if (engineStatus && engineStatus !== 'ready') {
    return (
      <div className="card mt-4 border border-yellow-700">
        <div className="flex items-center gap-2 text-yellow-400 text-sm">
          {engineStatus === 'loading' && <Spinner />}
          <span>MBA engine {engineStatus} — recommendations unavailable</span>
        </div>
      </div>
    )
  }

  return (
    <div className="card mt-4">
      <div className="flex items-center gap-2 mb-3">
        <h3 className="font-semibold text-sm text-blue-400">🛒 Frequently Bought Together</h3>
        {loading && <Spinner />}
      </div>

      {loading && data.length === 0 && (
        <div className="space-y-2">
          {[1, 2, 3].map(i => (
            <div key={i} className="h-10 bg-gray-800 rounded animate-pulse" />
          ))}
        </div>
      )}

      {!loading && data.length === 0 && (
        <p className="text-gray-500 text-xs">No recommendations for current selection.</p>
      )}

      {data.length > 0 && (
        <div className="space-y-1.5">
          {data.map(item => (
            <div key={item.id} className="flex items-center justify-between bg-gray-800 rounded-lg px-3 py-2">
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{item.name || item.id}</p>
                <p className="text-xs text-gray-500">
                  ID: {item.id} · Score: {(item.score * 100).toFixed(1)}%
                </p>
              </div>
              {onAddToCart && (
                <button
                  onClick={() => onAddToCart(item)}
                  className="ml-3 px-2 py-1 bg-blue-600 hover:bg-blue-500 text-white text-xs rounded shrink-0"
                >
                  + Add
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default RecommendationPanel
