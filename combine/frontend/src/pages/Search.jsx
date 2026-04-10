import { useEffect, useState, useRef, useCallback } from 'react'
import toast from 'react-hot-toast'
import api from '../api/axios'
import ProductModal from '../components/ProductModal'
import RecommendationPanel from '../components/RecommendationPanel'

const MAX_SELECTION = 50

const Search = () => {
  const [query, setQuery] = useState('')
  const [limit, setLimit] = useState(50)
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [searched, setSearched] = useState(false)
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [imageErrors, setImageErrors] = useState({})
  const [imageLoaded, setImageLoaded] = useState({})
  const [status, setStatus] = useState({ ready: false, record_count: 0 })
  const [suggestions, setSuggestions] = useState([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [activeSuggestion, setActiveSuggestion] = useState(-1)
  const [cart, setCart] = useState([])
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [zipping, setZipping] = useState(false)
  const [pexelsImages, setPexelsImages] = useState([])
  const [pexelsLoading, setPexelsLoading] = useState(false)
  const [pexelsOpen, setPexelsOpen] = useState(true)
  const debounceRef = useRef(null)
  const inputRef = useRef(null)
  const suggestionsRef = useRef(null)

  useEffect(() => {
    api.get('/search/status')
      .then(r => setStatus({ ready: Boolean(r.data?.ready), record_count: r.data?.record_count || 0 }))
      .catch(() => setStatus({ ready: false, record_count: 0 }))
  }, [])

  const fetchSuggestions = useCallback(async (q) => {
    if (!q || q.length < 2) { setSuggestions([]); return }
    try {
      const res = await api.get(`/autocomplete?q=${encodeURIComponent(q)}&limit=8`)
      setSuggestions(res.data?.suggestions || [])
      setShowSuggestions(true)
      setActiveSuggestion(-1)
    } catch { setSuggestions([]) }
  }, [])

  const handleQueryChange = (e) => {
    const val = e.target.value
    setQuery(val)
    clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(() => fetchSuggestions(val), 200)
  }

  const handleSuggestionClick = (text) => {
    setQuery(text)
    setSuggestions([])
    setShowSuggestions(false)
    inputRef.current?.focus()
  }

  const handleKeyDown = (e) => {
    if (!showSuggestions || !suggestions.length) return
    if (e.key === 'ArrowDown') { e.preventDefault(); setActiveSuggestion(i => Math.min(i + 1, suggestions.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActiveSuggestion(i => Math.max(i - 1, -1)) }
    else if (e.key === 'Enter' && activeSuggestion >= 0) { e.preventDefault(); handleSuggestionClick(suggestions[activeSuggestion].text) }
    else if (e.key === 'Escape') setShowSuggestions(false)
  }

  useEffect(() => {
    const handler = (e) => {
      if (!suggestionsRef.current?.contains(e.target) && e.target !== inputRef.current)
        setShowSuggestions(false)
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const getProductImage = (product) => {
    if (imageErrors[product.product_id] || !product.image) return getPlaceholderImage(product)
    return `/api/image-proxy?url=${encodeURIComponent(product.image)}`
  }

  const getPlaceholderImage = (product) => {
    const text = product.title || product.category || 'Product'
    const short = text.length > 20 ? text.slice(0, 17) + '...' : text
    const svg = `<svg width="300" height="200" xmlns="http://www.w3.org/2000/svg"><rect width="300" height="200" fill="#1f2937"/><text x="50%" y="45%" font-family="Arial" font-size="13" fill="#60a5fa" text-anchor="middle" dominant-baseline="middle">${short.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}</text><text x="50%" y="62%" font-family="Arial" font-size="11" fill="#9ca3af" text-anchor="middle">No Image</text></svg>`
    return `data:image/svg+xml;base64,${btoa(svg)}`
  }

  const handleImageError = (productId) => setImageErrors(prev => ({ ...prev, [productId]: true }))
  const handleImageLoad = (productId) => setImageLoaded(prev => ({ ...prev, [productId]: true }))

  const handleSearch = async (e) => {
    e.preventDefault()
    const q = query.trim()
    if (!q) { toast.error('Please enter a search query'); return }
    setLoading(true); setSearched(true); setResults([]); setImageErrors({}); setImageLoaded({})
    setSuggestions([]); setShowSuggestions(false); setPexelsImages([])
    try {
      const res = await api.post('/search', { query: q, top_n: Number(limit) })
      setResults(res.data?.results || [])
      toast.success(`Found ${res.data?.results?.length || 0} results`)
      // Fetch Pexels images in parallel — shown after product results
      setPexelsLoading(true)
      api.get(`/pexels-images?q=${encodeURIComponent(q)}`)
        .then(r => { setPexelsImages(r.data?.images || []); setPexelsOpen(true) })
        .catch(() => setPexelsImages([]))
        .finally(() => setPexelsLoading(false))
    } catch { toast.error('Search failed. Please try again.') }
    finally { setLoading(false) }
  }

  const isInCart = (product) => cart.some(c => c.id === product.product_id)

  const toggleCart = (product) => {
    if (!product.image) { toast.error('This product has no image'); return }
    if (isInCart(product)) {
      setCart(prev => prev.filter(c => c.id !== product.product_id))
    } else {
      if (cart.length >= MAX_SELECTION) { toast.error(`Max ${MAX_SELECTION} images`); return }
      setCart(prev => [...prev, {
        id: product.product_id,
        title: product.title,
        image: product.image,
        proxyImage: getProductImage(product),
      }])
      setSidebarOpen(true)
    }
  }

  const removeFromCart = (id) => setCart(prev => prev.filter(c => c.id !== id))

  const handleDownloadZip = async () => {
    if (!cart.length) return
    setZipping(true)
    try {
      const payload = cart.map(c => ({ url: c.image, name: c.title || c.id }))
      const res = await api.post('/download-images-zip', { images: payload }, { responseType: 'blob' })
      const failed = parseInt(res.headers['x-failed-count'] || '0')
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/zip' }))
      const a = document.createElement('a')
      a.href = url; a.download = 'product_images.zip'
      document.body.appendChild(a); a.click()
      window.URL.revokeObjectURL(url); document.body.removeChild(a)
      toast.success(`ZIP downloaded!${failed > 0 ? ' (' + failed + ' images skipped)' : ''}`)
    } catch { toast.error('ZIP download failed') }
    finally { setZipping(false) }
  }

  const getBucketColor = (b) => ({ high: 'bg-green-600', medium: 'bg-blue-600', low: 'bg-yellow-600' }[b] || 'bg-gray-600')
  const getBucketLabel = (b) => ({ high: 'High Match', medium: 'Good Match', low: 'Possible Match' }[b] || 'Match')

  const handlePexelsDownload = async (img) => {
    try {
      // download_url is '/api/pexels-download/...' — strip /api prefix since axios adds it
      const path = img.download_url.replace(/^\/api/, '')
      const res = await api.get(path, { responseType: 'blob' })
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'image/jpeg' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `pexels_${img.filename}`
      document.body.appendChild(a); a.click()
      window.URL.revokeObjectURL(url); document.body.removeChild(a)
      setPexelsImages(prev => prev.filter(i => i.filename !== img.filename))
      toast.success('Image downloaded')
    } catch { toast.error('Download failed') }
  }

  return (
    <div className="flex gap-0">
      {/* ── Main content ── */}
      <div className={`flex-1 min-w-0 space-y-6 transition-all duration-300 ${sidebarOpen && cart.length ? 'mr-80' : ''}`}>

        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-2">
          <h1 className="text-3xl font-bold">Search Products</h1>
          <div className="flex items-center gap-4">
            <div className="text-sm">
              <span className={`mr-2 ${status.ready ? 'text-green-400' : 'text-yellow-400'}`}>
                {status.ready ? 'Search Ready' : 'Initializing'}
              </span>
              <span className="text-gray-400">{status.record_count.toLocaleString()} records indexed</span>
            </div>
            <button onClick={() => setSidebarOpen(o => !o)} className="relative btn-secondary text-sm px-3 py-2">
              🖼️ Selection
              {cart.length > 0 && (
                <span className="absolute -top-2 -right-2 bg-blue-500 text-white text-xs rounded-full w-5 h-5 flex items-center justify-center font-bold">
                  {cart.length}
                </span>
              )}
            </button>
          </div>
        </div>

        {/* Search Form */}
        <form onSubmit={handleSearch} className="card flex flex-col md:flex-row gap-4">
          <div className="relative flex-1">
            <input
              ref={inputRef}
              type="text"
              className="input-field w-full"
              placeholder="Search by product name, category, brand..."
              value={query}
              onChange={handleQueryChange}
              onKeyDown={handleKeyDown}
              onFocus={() => suggestions.length > 0 && setShowSuggestions(true)}
              autoComplete="off"
            />
            {showSuggestions && suggestions.length > 0 && (
              <ul ref={suggestionsRef} className="absolute z-50 left-0 right-0 top-full mt-1 bg-gray-800 border border-gray-600 rounded-lg shadow-xl overflow-hidden">
                {suggestions.map((s, i) => (
                  <li key={i} onMouseDown={() => handleSuggestionClick(s.text)}
                    className={`px-4 py-2 cursor-pointer flex items-center gap-2 text-sm hover:bg-gray-700 ${i === activeSuggestion ? 'bg-gray-700' : ''}`}>
                    <span className="text-gray-400 text-xs w-6 shrink-0">
                      {s.type === 'prefix' ? '🔤' : s.type === 'product' ? '📦' : '🔍'}
                    </span>
                    <span className="truncate">{s.text}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <select className="input-field md:w-36" value={limit} onChange={e => setLimit(e.target.value)}>
            <option value={10}>Top 10</option>
            <option value={25}>Top 25</option>
            <option value={50}>Top 50</option>
            <option value={100}>Top 100</option>
          </select>
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? 'Searching...' : 'Search'}
          </button>
        </form>

        {loading && <div className="flex justify-center py-12"><div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500" /></div>}

        {!loading && searched && results.length === 0 && (
          <div className="card text-center py-12 text-gray-400">No results found. Try a different query.</div>
        )}

        {/* ── Product Results Grid ── */}
        {!loading && results.length > 0 && (
          <div className="space-y-4">
            <p className="text-gray-400 text-sm">Showing {results.length} results</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
              {results.map((product, index) => {
                const inCart = isInCart(product)
                return (
                  <div key={product.product_id || index}
                    className={`bg-gray-800 rounded-lg overflow-hidden shadow-lg hover:shadow-xl transition-all duration-200 flex flex-col ${inCart ? 'ring-2 ring-blue-500' : ''}`}>
                    <div className="relative h-48 bg-gray-700 overflow-hidden cursor-pointer" onClick={() => setSelectedProduct(product)}>
                      {!imageLoaded[product.product_id] && !imageErrors[product.product_id] && (
                        <div className="absolute inset-0 bg-gray-700 animate-pulse" />
                      )}
                      <img
                        src={getProductImage(product)}
                        alt={product.title}
                        onError={() => handleImageError(product.product_id)}
                        onLoad={() => handleImageLoad(product.product_id)}
                        className={`w-full h-full object-cover hover:scale-105 transition-all duration-300 ${imageLoaded[product.product_id] || imageErrors[product.product_id] ? 'opacity-100' : 'opacity-0'}`}
                        loading="lazy"
                      />
                      <div className={`absolute top-2 right-2 ${getBucketColor(product.bucket)} px-2 py-1 rounded-full text-xs font-bold shadow`}>
                        {product.score_percentage || product.score || 0}%
                      </div>
                      <div className={`absolute top-2 left-2 ${getBucketColor(product.bucket)} px-2 py-1 rounded text-xs shadow`}>
                        {getBucketLabel(product.bucket)}
                      </div>
                      <div className="absolute bottom-2 right-2" onClick={e => { e.stopPropagation(); toggleCart(product) }}>
                        <div className={`w-6 h-6 rounded border-2 flex items-center justify-center transition-colors ${inCart ? 'bg-blue-500 border-blue-500' : 'bg-gray-900 bg-opacity-70 border-gray-400 hover:border-blue-400'}`}>
                          {inCart && <span className="text-white text-xs font-bold">✓</span>}
                        </div>
                      </div>
                    </div>
                    <div className="p-4 flex flex-col flex-1">
                      <h3 className="font-semibold text-sm leading-snug line-clamp-2 min-h-[2.5rem] mb-2">{product.title}</h3>
                      <div className="text-xs text-gray-400 space-y-1 flex-1">
                        {product.category && <p className="truncate"><span className="text-gray-500">Category:</span> {product.category}</p>}
                        {product.brand && product.brand !== 'NULL' && <p className="truncate"><span className="text-gray-500">Brand:</span> {product.brand}</p>}
                        {product.price > 0 && <p className="text-blue-400 font-semibold text-sm mt-1">${parseFloat(product.price).toFixed(2)}</p>}
                      </div>
                      <div className="mt-3 flex gap-2">
                        <button onClick={() => setSelectedProduct(product)} className="flex-1 btn-primary text-xs py-2">View Details</button>
                        <button
                          onClick={() => toggleCart(product)}
                          disabled={!product.image}
                          title={!product.image ? 'No image' : inCart ? 'Remove from selection' : 'Add to selection'}
                          className={`px-3 py-2 rounded text-xs font-medium transition-colors ${inCart ? 'bg-blue-600 hover:bg-red-600 text-white' : 'bg-gray-700 hover:bg-blue-600 text-gray-300 hover:text-white'} disabled:opacity-40 disabled:cursor-not-allowed`}
                        >
                          {inCart ? '✓' : '+'}
                        </button>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* ── Pexels Images — shown after product results ── */}
        {(pexelsLoading || pexelsImages.length > 0) && (
          <div className="card">
            <div className="flex items-center justify-between mb-3 cursor-pointer" onClick={() => setPexelsOpen(o => !o)}>
              <h2 className="font-semibold flex items-center gap-2">
                📷 Pexels Images
                <span className="text-xs text-gray-400 font-normal">— related stock photos for "{query}"</span>
                {pexelsLoading && <span className="animate-spin rounded-full h-3 w-3 border-b-2 border-blue-400 inline-block" />}
              </h2>
              <span className="text-gray-400 text-sm">{pexelsOpen ? '▲' : '▼'}</span>
            </div>
            {pexelsOpen && (
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
                {pexelsLoading && pexelsImages.length === 0 && [...Array(5)].map((_, i) => (
                  <div key={i} className="h-36 bg-gray-700 animate-pulse rounded-lg" />
                ))}
                {pexelsImages.map(img => (
                  <div key={img.filename} className="relative group rounded-lg overflow-hidden bg-gray-700">
                    <img
                      src={img.preview_url}
                      alt={img.photographer}                      className="w-full h-36 object-cover"
                      loading="lazy"
                    />
                    <div className="absolute inset-0 bg-black bg-opacity-0 group-hover:bg-opacity-50 transition-all flex items-center justify-center opacity-0 group-hover:opacity-100">
                      <button
                        onClick={() => handlePexelsDownload(img)}
                        className="bg-blue-600 hover:bg-blue-500 text-white text-xs px-3 py-1.5 rounded font-medium"
                      >
                        ⬇ Download
                      </button>
                    </div>
                    <p className="text-xs text-gray-400 truncate px-2 py-1">📸 {img.photographer}</p>
                  </div>
                ))}
              </div>
            )}
            {!pexelsLoading && pexelsImages.length === 0 && pexelsOpen && (
              <p className="text-sm text-gray-500">No Pexels images found for this query.</p>
            )}
          </div>
        )}
      </div>

      {/* ── Selection Sidebar ── */}
      <div className={`fixed top-0 right-0 h-full w-80 bg-gray-900 border-l border-gray-700 flex flex-col z-40 transition-transform duration-300 ${sidebarOpen ? 'translate-x-0' : 'translate-x-full'}`}>
        <div className="flex items-center justify-between p-4 border-b border-gray-700 shrink-0">
          <h2 className="font-semibold text-lg">
            Selected
            <span className="ml-2 bg-blue-600 text-white text-xs px-2 py-0.5 rounded-full">{cart.length}</span>
          </h2>
          <div className="flex gap-2">
            {cart.length > 0 && (
              <button onClick={() => setCart([])} className="text-xs text-red-400 hover:text-red-300">Clear all</button>
            )}
            <button onClick={() => setSidebarOpen(false)} className="text-gray-400 hover:text-white text-xl leading-none">×</button>
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          {cart.length === 0 ? (
            <div className="text-center text-gray-500 text-sm mt-12">
              <p className="text-3xl mb-3">🖼️</p>
              <p>No images selected.</p>
              <p className="mt-1">Click + on any product card.</p>
            </div>
          ) : (
            cart.map(item => (
              <div key={item.id} className="flex items-center gap-3 bg-gray-800 rounded-lg p-2">
                <img
                  src={item.proxyImage}
                  alt={item.title}
                  className="w-14 h-14 object-cover rounded shrink-0"
                  onError={e => { e.target.src = `data:image/svg+xml;base64,${btoa('<svg width="56" height="56" xmlns="http://www.w3.org/2000/svg"><rect width="56" height="56" fill="#374151"/><text x="50%" y="55%" font-family="Arial" font-size="9" fill="#9ca3af" text-anchor="middle">No img</text></svg>')}` }}
                />
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium line-clamp-2 leading-snug">{item.title}</p>
                </div>
                <button onClick={() => removeFromCart(item.id)} className="text-gray-500 hover:text-red-400 shrink-0 text-lg leading-none">×</button>
              </div>
            ))
          )}
          {/* MBA Recommendations */}
          <RecommendationPanel
            cartIds={cart.map(c => c.id)}
            onAddToCart={(item) => {
              toast.success(`${item.name} added to search`)
            }}
          />
        </div>
        <div className="p-4 border-t border-gray-700 shrink-0">
          <p className="text-xs text-gray-500 mb-2 text-center">Max {MAX_SELECTION} images · {cart.length} selected</p>
          <button
            onClick={handleDownloadZip}
            disabled={cart.length === 0 || zipping}
            className="w-full btn-primary py-3 font-semibold disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {zipping ? (
              <span className="flex items-center justify-center gap-2">
                <span className="animate-spin rounded-full h-4 w-4 border-b-2 border-white" />
                Preparing ZIP...
              </span>
            ) : `⬇ Download ZIP (${cart.length})`}
          </button>
        </div>
      </div>

      {selectedProduct && (
        <ProductModal
          product={selectedProduct}
          onClose={() => setSelectedProduct(null)}
          getProductImage={getProductImage}
          imageErrors={imageErrors}
          onImageError={handleImageError}
        />
      )}
    </div>
  )
}

export default Search
