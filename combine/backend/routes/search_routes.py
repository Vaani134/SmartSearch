from flask import Blueprint, request, jsonify, Response
from flask_login import login_required, current_user
from services.audit_service import AuditService
from search_service.orchestrator import SearchEngineOrchestrator
import logging
import requests
import urllib3
import hashlib
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed

# Suppress SSL warnings for development (remove in production)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

search_bp = Blueprint('search', __name__)
logger = logging.getLogger(__name__)

# LRU image cache — max 500 entries, evicts oldest on overflow
_IMAGE_CACHE_MAX = 500

class _LRUCache:
    def __init__(self, maxsize):
        self._maxsize = maxsize
        self._cache = OrderedDict()

    def get(self, key):
        if key not in self._cache:
            return None
        self._cache.move_to_end(key)
        return self._cache[key]

    def set(self, key, value):
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = value
        if len(self._cache) > self._maxsize:
            self._cache.popitem(last=False)

_image_cache = _LRUCache(_IMAGE_CACHE_MAX)

orchestrator = None

def get_orchestrator():
    global orchestrator
    if orchestrator is None:
        try:
            logger.info("Initializing Search Engine Orchestrator...")
            orchestrator = SearchEngineOrchestrator()
            orchestrator.initialize()
            logger.info("Search Engine Orchestrator initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize search orchestrator: {str(e)}", exc_info=True)
            raise
    return orchestrator

@search_bp.route('/search', methods=['POST'])
@login_required
def search():
    data = request.get_json()
    
    if not data or not data.get('query'):
        return jsonify({'error': 'Query is required'}), 400
    
    query = data['query']
    limit = int(data.get('top_n', 50))
    
    try:
        orch = get_orchestrator()
        
        # Call the search method with limit parameter
        search_results = orch.search(query, limit=limit)
        
        # Extract results and suggestions from the response
        bucketed_results = search_results.get('results', {})
        suggestions = search_results.get('suggestions', {})
        
        # Flatten bucketed results into a single list
        all_results = []
        
        # Add high priority results first
        for result in bucketed_results.get('high_priority', []):
            result['bucket'] = 'high'
            all_results.append(result)
        
        # Add medium priority results
        for result in bucketed_results.get('medium_priority', []):
            result['bucket'] = 'medium'
            all_results.append(result)
        
        # Add low priority results
        for result in bucketed_results.get('low_priority', []):
            result['bucket'] = 'low'
            all_results.append(result)
        
        # Log the search action
        AuditService.log(
            current_user.id,
            'search',
            'search',
            after_state={'query': query, 'results_count': len(all_results)},
            details=f'Searched: "{query}" — {len(all_results)} result(s)',
            user_email=current_user.email,
        )
        
        # Format results for API response
        formatted_results = []
        for result in all_results:
            # Use final_score from the ranker
            score = result.get('final_score', result.get('score', 0))

            # DEBUG: log all keys from first result to find image column name
            if not formatted_results:
                logger.info(f"RESULT KEYS: {list(result.keys())}")
                for k, v in result.items():
                    if 'image' in k.lower() or 'img' in k.lower() or 'photo' in k.lower() or 'pic' in k.lower():
                        logger.info(f"  IMAGE FIELD -> {k}: {v}")

            # Try every possible image column name
            image_url = (
                result.get('main_image') or
                result.get('imagelink') or
                result.get('image') or
                result.get('image_url') or
                result.get('img') or
                result.get('photo') or
                result.get('picture') or
                ''
            )
            
            # Clean and validate image URL
            cleaned_image_url = None
            if image_url:
                image_str = str(image_url).strip()
                if image_str and image_str.lower() not in ['null', 'nan', 'none', '']:
                    cleaned_image_url = image_str if image_str.startswith('http') else f"https://novxcloud.com/uploads/{image_str}"
            
            formatted_results.append({
                'product_id': result.get('product_id'),
                'title': result.get('name', result.get('title', 'Untitled Product')),
                'description': result.get('description', ''),
                'category': result.get('category', ''),
                'brand': result.get('brand', ''),
                'price': result.get('price', 0),
                'image': cleaned_image_url,  # Will be None if invalid
                'barcode': result.get('barcode', ''),
                'item_code': result.get('item_code', ''),
                'score': round(score, 2),
                'score_percentage': round(score, 2),
                'bucket': result.get('bucket', 'medium'),
                'fuzzy_score': round(result.get('fuzzy_score', 0), 2),
                'semantic_score': round(result.get('semantic_score', 0), 2)
            })
        
        logger.info(f"Search completed: query='{query}', results={len(formatted_results)}")
        
        return jsonify({
            'query': query,
            'results': formatted_results,
            'total': len(formatted_results),
            'suggestions': suggestions
        }), 200
        
    except Exception as e:
        logger.error(f"Search failed: {str(e)}", exc_info=True)
        return jsonify({'error': f'Search failed: {str(e)}'}), 500

@search_bp.route('/autocomplete', methods=['GET'])
@login_required
def autocomplete():
    """Fast autocomplete - call on every keystroke (debounced on frontend)."""
    query = request.args.get('q', '').strip()
    limit = min(int(request.args.get('limit', 8)), 20)

    if not query or len(query) < 2:
        return jsonify({'suggestions': []}), 200

    try:
        orch = get_orchestrator()
        suggestions = orch.autocomplete(query, limit=limit)
        return jsonify({'suggestions': suggestions}), 200
    except Exception as e:
        logger.error(f"Autocomplete failed: {str(e)}", exc_info=True)
        return jsonify({'suggestions': []}), 200


@search_bp.route('/suggestions', methods=['GET'])
@login_required
def get_suggestions():
    query = request.args.get('query', '')
    if not query:
        return jsonify({'suggestions': []}), 200
    try:
        orch = get_orchestrator()
        search_results = orch.search(query, limit=10)
        return jsonify({'suggestions': search_results.get('suggestions', {})}), 200
    except Exception as e:
        logger.error(f"Suggestions failed: {str(e)}", exc_info=True)
        return jsonify({'error': f'Suggestions failed: {str(e)}'}), 500

@search_bp.route('/search/status', methods=['GET'])
@login_required
def search_status():
    """Get search engine status"""
    try:
        orch = get_orchestrator()
        return jsonify({
            'ready': orch.is_ready(),
            'record_count': orch.get_record_count()
        }), 200
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}", exc_info=True)
        return jsonify({
            'ready': False,
            'error': str(e)
        }), 500

@search_bp.route('/download-images-zip', methods=['POST'])
@login_required
def download_images_zip():
    """Accept list of {url, name} objects, fetch images, return ZIP."""
    import zipfile
    import io
    import re

    data = request.get_json()
    images = data.get('images', []) if data else []

    if not images:
        return jsonify({'error': 'No images provided'}), 400
    if len(images) > 50:
        return jsonify({'error': 'Maximum 50 images allowed'}), 400

    zip_buffer = io.BytesIO()
    failed = 0
    added = 0

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'image/*,*/*;q=0.8',
    }

    def fetch_image(item):
        url = item.get('url', '').strip()
        name = item.get('name', 'image').strip()
        if not url or not url.startswith('http'):
            return None, name, 'invalid url'
        try:
            resp = requests.get(url, timeout=10, headers=headers, verify=False)
            resp.raise_for_status()
            ct = resp.headers.get('Content-Type', 'image/jpeg')
            ext = ct.split('/')[-1].split(';')[0].strip() or 'jpg'
            if ext == 'jpeg':
                ext = 'jpg'
            safe_name = re.sub(r'[^\w\-.]', '_', name)[:80]
            return resp.content, f"{safe_name}.{ext}", None
        except Exception as e:
            logger.warning(f"ZIP: failed to fetch {url}: {e}")
            return None, name, str(e)

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {executor.submit(fetch_image, item): item for item in images}
            for future in as_completed(futures):
                data, filename, err = future.result()
                if data:
                    zf.writestr(filename, data)
                    added += 1
                else:
                    failed += 1

    if added == 0:
        return jsonify({'error': 'No images could be downloaded'}), 502

    zip_buffer.seek(0)
    logger.info(f"ZIP download: {added} images, {failed} failed")

    AuditService.log(
        current_user.id,
        'zip_download',
        'download',
        after_state={'images_requested': len(images), 'images_downloaded': added, 'images_failed': failed},
        details=f'Downloaded ZIP with {added} image(s){f", {failed} failed" if failed else ""}',
        user_email=current_user.email,
    )

    return Response(
        zip_buffer.read(),
        mimetype='application/zip',
        headers={
            'Content-Disposition': 'attachment; filename=product_images.zip',
            'X-Failed-Count': str(failed),
        }
    )



import os
import tempfile
import uuid

PEXELS_API_KEY = os.environ.get('PEXELS_API_KEY', '')
# Temp folder for Pexels images — cleared after each download
_PEXELS_TEMP_DIR = os.path.join(tempfile.gettempdir(), 'pexels_tmp')
os.makedirs(_PEXELS_TEMP_DIR, exist_ok=True)

@search_bp.route('/pexels-images', methods=['GET'])
@login_required
def pexels_images():
    """Fetch 5 images from Pexels for the given query and store them temporarily."""
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify({'error': 'Query required'}), 400
    if not PEXELS_API_KEY:
        return jsonify({'error': 'Pexels API key not configured'}), 503

    try:
        resp = requests.get(
            'https://api.pexels.com/v1/search',
            headers={'Authorization': PEXELS_API_KEY},
            params={'query': query, 'per_page': 5},
            timeout=10,
        )
        resp.raise_for_status()
        photos = resp.json().get('photos', [])
    except Exception as e:
        logger.error(f"Pexels search failed: {e}")
        return jsonify({'error': 'Pexels fetch failed'}), 502

    results = []
    for photo in photos:
        img_url = photo['src']['large']
        photographer = photo.get('photographer', '')
        try:
            img_resp = requests.get(img_url, timeout=15)
            img_resp.raise_for_status()
            # Save to temp file with unique name
            filename = f"{uuid.uuid4().hex}.jpg"
            filepath = os.path.join(_PEXELS_TEMP_DIR, filename)
            with open(filepath, 'wb') as f:
                f.write(img_resp.content)
            results.append({
                'filename': filename,
                'photographer': photographer,
                'pexels_url': photo.get('url', ''),
                'preview_url': f'/api/pexels-preview/{filename}',
                'download_url': f'/api/pexels-download/{filename}',
            })
        except Exception as e:
            logger.warning(f"Pexels image download failed: {e}")

    return jsonify({'images': results, 'query': query}), 200


@search_bp.route('/pexels-preview/<filename>', methods=['GET'])
@login_required
def pexels_preview(filename):
    """Serve a temp Pexels image for preview WITHOUT deleting it."""
    # UUID hex is 32 chars, allow only hex chars + .jpg
    safe = filename.replace('.jpg', '').replace('.png', '')
    if not safe.isalnum() or len(safe) != 32:
        return Response(status=400)
    filepath = os.path.join(_PEXELS_TEMP_DIR, filename)
    if not os.path.exists(filepath):
        return Response(status=404)
    with open(filepath, 'rb') as f:
        data = f.read()
    return Response(data, mimetype='image/jpeg',
                    headers={'Cache-Control': 'private, max-age=300'})


@search_bp.route('/pexels-download/<filename>', methods=['GET'])
@login_required
def pexels_download(filename):
    """Serve a temp Pexels image and delete it immediately after sending."""
    safe = filename.replace('.jpg', '').replace('.png', '')
    if not safe.isalnum() or len(safe) != 32:
        return Response(status=400)

    filepath = os.path.join(_PEXELS_TEMP_DIR, filename)
    if not os.path.exists(filepath):
        return Response(status=404)

    # Read first, then delete — don't use finally (would delete on read error too)
    with open(filepath, 'rb') as f:
        data = f.read()

    try:
        os.remove(filepath)
    except Exception:
        pass

    return Response(
        data,
        mimetype='image/jpeg',
        headers={
            'Content-Disposition': f'attachment; filename="pexels_{safe}.jpg"',
            'Cache-Control': 'no-store',
        }
    )


@search_bp.route('/image-proxy', methods=['GET'])
def image_proxy():
    """Proxy external images to bypass hotlink protection and CORS."""
    image_url = request.args.get('url')

    if not image_url or not image_url.startswith('http'):
        return Response(status=400)

    # Serve from cache if available
    cached = _image_cache.get(image_url)
    if cached:
        etag = cached['etag']
        if request.headers.get('If-None-Match') == etag:
            return Response(status=304, headers={
                'ETag': etag,
                'Cache-Control': 'public, max-age=604800',
            })
        return Response(cached['data'], content_type=cached['ct'],
                        headers={
                            'Cache-Control': 'public, max-age=604800',
                            'ETag': etag,
                            'X-Cache': 'HIT',
                        })

    try:
        fetch_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://novxcloud.com/',
        }
        resp = requests.get(image_url, timeout=15, headers=fetch_headers, verify=False)
        resp.raise_for_status()

        content_type = resp.headers.get('Content-Type', 'image/jpeg')
        data = resp.content
        etag = f'"{hashlib.md5(data).hexdigest()}"'

        # Cache images under 2MB
        if len(data) < 2 * 1024 * 1024:
            _image_cache.set(image_url, {'data': data, 'ct': content_type, 'etag': etag})

        return Response(data, content_type=content_type,
                        headers={
                            'Cache-Control': 'public, max-age=604800',
                            'ETag': etag,
                            'Access-Control-Allow-Origin': '*',
                            'X-Cache': 'MISS',
                        })

    except requests.exceptions.HTTPError as e:
        logger.warning(f"Image proxy {e.response.status_code}: {image_url}")
        return Response(status=e.response.status_code)
    except Exception as e:
        logger.warning(f"Image proxy failed: {image_url} - {e}")
        return Response(status=502)

