import { useState } from 'react'
import toast from 'react-hot-toast'

const ProductModal = ({ product, onClose, getProductImage, imageErrors, onImageError }) => {
  const [downloading, setDownloading] = useState(false)
  const [imgLoaded, setImgLoaded] = useState(false)

  const handleDownload = async () => {
    setDownloading(true)
    try {
      // Create a downloadable JSON file with product details
      const productData = {
        product_id: product.product_id,
        title: product.title,
        description: product.description,
        category: product.category,
        brand: product.brand,
        price: product.price,
        barcode: product.barcode,
        item_code: product.item_code,
        image: product.image,
        score: product.score,
        score_percentage: product.score_percentage,
        bucket: product.bucket,
        fuzzy_score: product.fuzzy_score,
        semantic_score: product.semantic_score,
        downloaded_at: new Date().toISOString()
      }

      const blob = new Blob([JSON.stringify(productData, null, 2)], { type: 'application/json' })
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `product_${product.product_id}_details.json`
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)
      
      toast.success('Product details downloaded')
    } catch (error) {
      console.error('Download error:', error)
      toast.error('Download failed')
    } finally {
      setDownloading(false)
    }
  }

  const handleImageDownload = async () => {
    try {
      // Get the actual image URL (not the proxy URL)
      let imageUrl = product.image
      
      if (!imageUrl) {
        toast.error('No image available for download')
        return
      }
      
      // Use the proxy to fetch the image
      const proxyUrl = `/api/image-proxy?url=${encodeURIComponent(imageUrl)}`
      
      // Fetch the image through proxy
      const response = await fetch(proxyUrl)
      if (!response.ok) throw new Error('Image fetch failed')
      
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      
      // Extract filename from URL or use product ID
      const filename = imageUrl.split('/').pop().split('?')[0] || `product_${product.product_id}_image.jpg`
      a.download = filename
      
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)
      
      toast.success('Image downloaded successfully')
    } catch (error) {
      console.error('Image download error:', error)
      toast.error('Image download failed. Image may be protected or unavailable.')
    }
  }

  const getBucketColor = (bucket) => {
    switch (bucket) {
      case 'high':
        return 'bg-green-600'
      case 'medium':
        return 'bg-blue-600'
      case 'low':
        return 'bg-yellow-600'
      default:
        return 'bg-gray-600'
    }
  }

  const getBucketLabel = (bucket) => {
    switch (bucket) {
      case 'high':
        return 'High Match'
      case 'medium':
        return 'Good Match'
      case 'low':
        return 'Possible Match'
      default:
        return 'Match'
    }
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-75 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-800 rounded-lg max-w-4xl w-full max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="sticky top-0 bg-gray-800 border-b border-gray-700 p-6 flex justify-between items-start z-10">
          <div className="flex-1">
            <h2 className="text-2xl font-bold mb-2">{product.title}</h2>
            <div className="flex gap-2 flex-wrap">
              <span className={`${getBucketColor(product.bucket)} px-3 py-1 rounded-full text-sm`}>
                {getBucketLabel(product.bucket)}
              </span>
              <span className="bg-blue-600 px-3 py-1 rounded-full text-sm font-semibold">
                {product.score_percentage || product.score || 0}% match
              </span>
              {product.fuzzy_score > 0 && (
                <span className="bg-purple-600 px-3 py-1 rounded-full text-xs">
                  Fuzzy: {product.fuzzy_score}%
                </span>
              )}
              {product.semantic_score > 0 && (
                <span className="bg-indigo-600 px-3 py-1 rounded-full text-xs">
                  Semantic: {product.semantic_score}%
                </span>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-white text-3xl ml-4 leading-none"
          >
            ×
          </button>
        </div>

        {/* Content */}
        <div className="p-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Image Section */}
            <div className="space-y-4">
              <div className="relative bg-gray-700 rounded-lg overflow-hidden">
                {/* Skeleton until image loads */}
                {!imgLoaded && !imageErrors[product.product_id] && (
                  <div className="absolute inset-0 bg-gray-700 animate-pulse rounded-lg" style={{ minHeight: '240px' }} />
                )}
                <img
                  src={getProductImage(product)}
                  alt={product.title}
                  onError={() => onImageError && onImageError(product.product_id)}
                  onLoad={() => setImgLoaded(true)}
                  className={`w-full rounded-lg transition-opacity duration-300 ${imgLoaded || imageErrors[product.product_id] ? 'opacity-100' : 'opacity-0'}`}
                  loading="lazy"
                />
              </div>
              <button
                onClick={handleImageDownload}
                className="btn-secondary w-full"
                disabled={!product.image}
                title={!product.image ? 'No image available' : 'Download image'}
              >
                📥 Download Image
              </button>
            </div>

            {/* Details Section */}
            <div className="space-y-4">
              <div>
                <h3 className="text-lg font-semibold mb-3">Product Details</h3>
                <div className="space-y-3">
                  <div>
                    <label className="text-sm text-gray-400">Product ID</label>
                    <p className="text-white">{product.product_id}</p>
                  </div>

                  {product.item_code && (
                    <div>
                      <label className="text-sm text-gray-400">Item Code</label>
                      <p className="text-white">{product.item_code}</p>
                    </div>
                  )}

                  {product.barcode && (
                    <div>
                      <label className="text-sm text-gray-400">Barcode</label>
                      <p className="text-white font-mono">{product.barcode}</p>
                    </div>
                  )}

                  {product.category && (
                    <div>
                      <label className="text-sm text-gray-400">Category</label>
                      <p className="text-white">{product.category}</p>
                    </div>
                  )}

                  {product.brand && product.brand !== 'NULL' && (
                    <div>
                      <label className="text-sm text-gray-400">Brand</label>
                      <p className="text-white">{product.brand}</p>
                    </div>
                  )}

                  {product.price && product.price > 0 && (
                    <div>
                      <label className="text-sm text-gray-400">Price</label>
                      <p className="text-blue-400 text-xl font-semibold">
                        ${parseFloat(product.price).toFixed(2)}
                      </p>
                    </div>
                  )}

                  <div>
                    <label className="text-sm text-gray-400">Match Score</label>
                    <div className="flex items-center gap-2 mt-1">
                      <div className="flex-1 bg-gray-700 rounded-full h-3">
                        <div
                          className={`${getBucketColor(product.bucket)} h-3 rounded-full transition-all`}
                          style={{ width: `${product.score_percentage || product.score || 0}%` }}
                        ></div>
                      </div>
                      <span className="text-white font-semibold">
                        {product.score_percentage || product.score || 0}%
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {product.description && (
                <div>
                  <h3 className="text-lg font-semibold mb-2">Description</h3>
                  <p className="text-gray-300 text-sm leading-relaxed">
                    {product.description}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Action Buttons */}
          <div className="mt-6 flex gap-4">
            <button
              onClick={handleDownload}
              disabled={downloading}
              className="btn-primary flex-1"
            >
              {downloading ? 'Downloading...' : '📥 Download Product Details'}
            </button>
            <button
              onClick={onClose}
              className="btn-secondary"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ProductModal
