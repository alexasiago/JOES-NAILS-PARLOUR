/**
 * ============================================================
 * HIGH PERFORMANCE AJAX CLIENT & GOLD LOADING ENGINE
 * Joe's Nails Bar & Legend K Beauty Academy
 * ============================================================
 */

(function () {
  'use strict';

  const CACHE_TTL_MS = 25000; // 25s client cache for high-speed AJAX responses
  const ajaxCache = new Map();
  const inFlightRequests = new Map();
  let activeRequestsCount = 0;
  let hideLoaderTimer = null;

  // ----------------------------------------------------
  // DOM: Ensure Global Circular Gold AJAX Loader Exists
  // ----------------------------------------------------
  function ensureGlobalLoaderElement() {
    if (document.getElementById('global-ajax-loader')) return;
    const loader = document.createElement('div');
    loader.id = 'global-ajax-loader';
    loader.setAttribute('role', 'status');
    loader.setAttribute('aria-live', 'polite');
    loader.innerHTML = `
      <div class="gold-spinner gold-spinner-sm"></div>
      <span class="loader-text">Loading...</span>
    `;
    if (document.body) {
      document.body.appendChild(loader);
    } else {
      document.addEventListener('DOMContentLoaded', () => document.body.appendChild(loader));
    }
  }

  // Show Global Gold Circular Spinner
  function showGlobalAjaxSpinner(customText) {
    ensureGlobalLoaderElement();
    const loader = document.getElementById('global-ajax-loader');
    if (!loader) return;

    if (hideLoaderTimer) {
      clearTimeout(hideLoaderTimer);
      hideLoaderTimer = null;
    }

    const textEl = loader.querySelector('.loader-text');
    if (textEl && customText) {
      textEl.textContent = customText;
    } else if (textEl && !customText) {
      textEl.textContent = 'Updating...';
    }

    activeRequestsCount++;
    loader.classList.add('active');
  }

  // Hide Global Gold Circular Spinner (with slight debounce to prevent flashing)
  function hideGlobalAjaxSpinner() {
    activeRequestsCount = Math.max(0, activeRequestsCount - 1);
    if (activeRequestsCount === 0) {
      if (hideLoaderTimer) clearTimeout(hideLoaderTimer);
      hideLoaderTimer = setTimeout(() => {
        const loader = document.getElementById('global-ajax-loader');
        if (loader && activeRequestsCount === 0) {
          loader.classList.remove('active');
        }
      }, 160);
    }
  }

  // ----------------------------------------------------
  // Cache Management & Mutation Invalidation
  // ----------------------------------------------------
  function invalidateCacheForUrl(url) {
    if (!url) return;
    const cleanUrl = url.split('?')[0];
    for (const key of ajaxCache.keys()) {
      if (key.includes(cleanUrl) || cleanUrl.includes(key.split('?')[0])) {
        ajaxCache.delete(key);
      }
    }
  }

  function clearAllAjaxCache() {
    ajaxCache.clear();
  }

  // ----------------------------------------------------
  // Optimized Fast Fetch with In-Memory Caching & Dedup
  // ----------------------------------------------------
  const nativeFetch = window.fetch;

  async function optimizedFetch(input, init = {}) {
    const method = (init.method || 'GET').toUpperCase();
    const url = typeof input === 'string' ? input : (input.url || '');
    const isApiRequest = url.includes('/api/');
    const isGet = method === 'GET';

    // Non-API requests or explicit bypass
    if (!isApiRequest || init.cache === 'no-store' || init.headers?.['x-bypass-cache']) {
      if (isApiRequest) showGlobalAjaxSpinner();
      try {
        const res = await nativeFetch(input, init);
        if (!isGet && isApiRequest && res.ok) {
          invalidateCacheForUrl(url);
        }
        return res;
      } finally {
        if (isApiRequest) hideGlobalAjaxSpinner();
      }
    }

    // For Mutations (POST, PUT, DELETE, PATCH): execute and purge cache
    if (!isGet) {
      showGlobalAjaxSpinner();
      try {
        const res = await nativeFetch(input, init);
        if (res.ok) {
          invalidateCacheForUrl(url);
        }
        return res;
      } finally {
        hideGlobalAjaxSpinner();
      }
    }

    // For GET API Requests: check in-memory cache
    const cacheKey = url;
    const now = Date.now();
    const cached = ajaxCache.get(cacheKey);

    if (cached && (now - cached.timestamp < CACHE_TTL_MS)) {
      // Instant cache hit: Return cloned Response object in 0ms!
      return new Response(JSON.stringify(cached.data), {
        status: 200,
        statusText: 'OK (Cached)',
        headers: {
          'Content-Type': 'application/json',
          'X-Cache-Lookup': 'HIT'
        }
      });
    }

    // In-Flight Request Deduplication: if identical request is pending, reuse Promise
    if (inFlightRequests.has(cacheKey)) {
      const existingPromise = inFlightRequests.get(cacheKey);
      const res = await existingPromise;
      return res.clone();
    }

    // Execute Network Request
    showGlobalAjaxSpinner();
    const fetchPromise = (async () => {
      try {
        const response = await nativeFetch(input, init);
        if (response.ok) {
          try {
            const clone = response.clone();
            const data = await clone.json();
            ajaxCache.set(cacheKey, { timestamp: Date.now(), data });
          } catch (e) {
            // Not JSON or stream consumed
          }
        }
        return response;
      } finally {
        inFlightRequests.delete(cacheKey);
        hideGlobalAjaxSpinner();
      }
    })();

    inFlightRequests.set(cacheKey, fetchPromise);
    const finalResponse = await fetchPromise;
    return finalResponse.clone ? finalResponse.clone() : finalResponse;
  }

  // Replace window.fetch transparently
  window.fetch = optimizedFetch;

  // ----------------------------------------------------
  // Public Utility Methods for UI Components & Forms
  // ----------------------------------------------------
  window.getGoldSpinnerHtml = function (caption = 'Loading Joe\'s Nails Bar...', size = 'md') {
    const sizeClass = size === 'sm' ? 'gold-spinner-sm' : (size === 'lg' ? 'gold-spinner-lg' : 'gold-spinner-md');
    return `
      <div class="gold-section-loader">
        <div class="gold-spinner ${sizeClass}"></div>
        <p class="gold-loader-caption">${caption}</p>
      </div>
    `;
  };

  window.showGoldSectionLoader = function (containerIdOrEl, caption = 'Loading Luxury Experience...') {
    const container = typeof containerIdOrEl === 'string' ? document.getElementById(containerIdOrEl) : containerIdOrEl;
    if (container) {
      container.innerHTML = window.getGoldSpinnerHtml(caption);
    }
  };

  window.setButtonLoading = function (buttonEl, isLoading, customLoadingText = '') {
    if (!buttonEl) return;
    if (isLoading) {
      buttonEl.dataset.originalHtml = buttonEl.innerHTML;
      buttonEl.classList.add('is-loading');
      buttonEl.disabled = true;
      buttonEl.innerHTML = `<span class="gold-spinner gold-spinner-sm"></span>`;
    } else {
      buttonEl.classList.remove('is-loading');
      buttonEl.disabled = false;
      if (buttonEl.dataset.originalHtml) {
        buttonEl.innerHTML = buttonEl.dataset.originalHtml;
      }
    }
  };

  window.invalidateAjaxCache = invalidateCacheForUrl;
  window.clearAllAjaxCache = clearAllAjaxCache;
  window.showGlobalAjaxSpinner = showGlobalAjaxSpinner;
  window.hideGlobalAjaxSpinner = hideGlobalAjaxSpinner;

  // Initialize immediately
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', ensureGlobalLoaderElement);
  } else {
    ensureGlobalLoaderElement();
  }

  console.log('⚡ High-Performance AJAX Client & Gold Loading Engine initialized.');
})();
