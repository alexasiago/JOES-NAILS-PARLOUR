/**
 * Comprehensive SEO Management System & Dynamic Content Administration (CMS)
 * Connects all 12 SEO & CMS sections in admin.html to the Django backend REST APIs.
 */

// Automatically attach X-Admin-Token header to all /api/ requests
(function () {
  const prevFetch = window.fetch;
  window.fetch = function (input, init) {
    init = init || {};
    const token = localStorage.getItem('jnp_admin_token');
    if (token) {
      init.headers = Object.assign({}, init.headers || {}, {
        'X-Admin-Token': token,
      });
    }
    return prevFetch(input, init);
  };
})();

let seoPagesCache = [];
let seoContentSectionsCache = [];
let seoBlogCategoriesCache = [];
let seoBlogPostsCache = [];
let seoDynamicPagesCache = [];
let seoManagedImagesCache = [];
let seoSchemasCache = [];
let seoFaqsCache = [];
let seoRedirectsCache = [];

let blogFeaturedBase64 = null;
let dynPageFeaturedBase64 = null;
let managedImageUploadBase64 = null;

// Extend switchAdminTab to load SEO & CMS tabs on focus
const _origSwitchAdminTab = window.switchAdminTab;
window.switchAdminTab = function (tabName, event, subTabName) {
  if (typeof _origSwitchAdminTab === 'function') {
    _origSwitchAdminTab(tabName, event, subTabName);
  }
  if (tabName === 'seo-dashboard') {
    loadSeoDashboard();
  } else if (tabName === 'seo-pages') {
    fetchSeoPages();
  } else if (tabName === 'seo-content') {
    fetchSeoContentSections();
  } else if (tabName === 'seo-blog') {
    fetchBlogCategories();
    fetchBlogPosts();
  } else if (tabName === 'seo-dynamic-pages') {
    fetchDynamicPages();
  } else if (tabName === 'seo-images') {
    fetchManagedImages();
  } else if (tabName === 'seo-schemas') {
    fetchSchemaConfigs();
  } else if (tabName === 'seo-faqs') {
    fetchBlogPosts();
    fetchDynamicPages();
    fetchFaqs();
  } else if (tabName === 'seo-redirects') {
    fetchRedirects();
  } else if (tabName === 'seo-robots') {
    fetchRobotsConfig();
  } else if (tabName === 'seo-business') {
    fetchBusinessInfo();
  } else if (tabName === 'seo-tracking') {
    fetchTrackingCodes();
  }
};

document.addEventListener('DOMContentLoaded', () => {
  // Load role & permissions into badge on startup if logged in
  if (localStorage.getItem('jnp_admin_token')) {
    loadSeoDashboard();
  }
});

// ---------------------------------------------------------------------------
// 1. SEO DASHBOARD & ROLE PERMISSIONS
// ---------------------------------------------------------------------------
function loadSeoDashboard() {
  fetch('/api/seo/dashboard?t=' + Date.now())
    .then(r => r.json())
    .then(data => {
      if (!data.success) return;

      // Update Role Badge & apply role visibility rules
      const roleInfo = data.role || {};
      const roleBadge = document.getElementById('admin-role-badge');
      if (roleBadge && roleInfo.roleLabel) {
        roleBadge.textContent = roleInfo.roleLabel;
      }
      applyRoleNavVisibility(roleInfo);

      const s = data.stats || {};
      const statsGrid = document.getElementById('seo-dashboard-stats-grid');
      if (statsGrid) {
        statsGrid.innerHTML = `
          <div class="admin-stat-card">
            <div class="stat-card-icon"><i data-lucide="globe"></i></div>
            <div class="stat-card-info">
              <span class="stat-card-val">${s.indexedCorePages + s.publishedDynamicPages}</span>
              <span class="stat-card-lbl">Indexed Public Pages</span>
            </div>
          </div>
          <div class="admin-stat-card">
            <div class="stat-card-icon"><i data-lucide="file-text"></i></div>
            <div class="stat-card-info">
              <span class="stat-card-val">${s.publishedBlogPosts} <small style="font-size:0.75rem; color:var(--text-muted);">/ ${s.totalBlogPosts}</small></span>
              <span class="stat-card-lbl">Published Blog Articles</span>
            </div>
          </div>
          <div class="admin-stat-card">
            <div class="stat-card-icon"><i data-lucide="image"></i></div>
            <div class="stat-card-info">
              <span class="stat-card-val">${s.imagesWithAlt} <small style="font-size:0.75rem; color:#2ecc71;">/ ${s.totalImages}</small></span>
              <span class="stat-card-lbl">SEO Managed Images</span>
            </div>
          </div>
          <div class="admin-stat-card">
            <div class="stat-card-icon"><i data-lucide="code-2"></i></div>
            <div class="stat-card-info">
              <span class="stat-card-val">${s.activeSchemas} Schemas / ${s.activeFaqs} FAQs</span>
              <span class="stat-card-lbl">Active Structured Data</span>
            </div>
          </div>
        `;
      }

      const checklistEl = document.getElementById('seo-health-checklist');
      if (checklistEl && Array.isArray(data.healthChecks)) {
        checklistEl.innerHTML = data.healthChecks.map(chk => `
          <div style="display:flex; justify-content:space-between; align-items:center; padding:12px 16px; background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.06); border-radius:8px; flex-wrap:wrap; gap:10px;">
            <div>
              <strong style="color:var(--white); font-size:0.9rem;">${chk.label}</strong>
              <p style="margin:3px 0 0 0; font-size:0.8rem; color:var(--text-muted);">${chk.detail}</p>
            </div>
            <span class="status-badge ${chk.status === 'healthy' ? 'status-active' : 'status-pending'}">
              ${chk.status === 'healthy' ? '✓ Verified Healthy' : '⚠ Review'}
            </span>
          </div>
        `).join('');
      }
      if (window.lucide) window.lucide.createIcons();
    })
    .catch(err => console.error('Failed to load SEO dashboard:', err));
}

function applyRoleNavVisibility(perms) {
  if (!perms) return;
  const map = {
    'seo-pages': perms.can_manage_seo,
    'seo-content': perms.can_manage_content,
    'seo-blog': perms.can_manage_blog,
    'seo-dynamic-pages': perms.can_manage_pages,
    'seo-images': perms.can_manage_images,
    'seo-schemas': perms.can_manage_schema,
    'seo-faqs': perms.can_manage_faqs,
    'seo-redirects': perms.can_manage_redirects,
    'seo-robots': perms.can_manage_robots,
    'seo-business': perms.can_manage_business,
    'seo-tracking': perms.can_manage_tracking,
  };
  Object.keys(map).forEach(navKey => {
    const li = document.querySelector(`[data-seo-nav="${navKey}"]`);
    if (li) {
      li.style.display = map[navKey] === false ? 'none' : '';
    }
  });
}

// ---------------------------------------------------------------------------
// 2. INDIVIDUAL PAGE SEO SETTINGS
// ---------------------------------------------------------------------------
function fetchSeoPages() {
  fetch('/api/seo/pages?t=' + Date.now())
    .then(r => r.json())
    .then(pages => {
      seoPagesCache = pages || [];
      const tbody = document.getElementById('seo-pages-tbody');
      if (!tbody) return;
      tbody.innerHTML = '';

      seoPagesCache.forEach(p => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>
            <strong style="color:var(--white); display:block;">${p.pageName}</strong>
            <a href="${p.pagePath}" target="_blank" style="color:var(--gold); font-family:monospace; font-size:0.8rem;">${p.pagePath} &nearr;</a>
          </td>
          <td>
            <div style="font-weight:600; color:var(--white); font-size:0.85rem; margin-bottom:4px;">${p.metaTitle || '<em style="color:#888">Auto Default</em>'}</div>
            <div style="font-size:0.76rem; color:var(--gold);">H1: ${p.customH1 || 'Default Heading'}</div>
          </td>
          <td style="max-width:280px; font-size:0.78rem; color:var(--text-muted);">${p.metaDescription || ''}</td>
          <td>
            <span class="status-badge ${p.indexPage ? 'status-active' : 'status-inactive'}">${p.robotsDirective}</span>
          </td>
          <td><span class="service-pill">${p.autoSchemaType}</span></td>
          <td>
            <button onclick="openSeoPageModal(${p.id})" class="btn btn-gold" style="padding:6px 12px; font-size:0.75rem;">Edit SEO</button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    });
}

function openSeoPageModal(id) {
  const p = id ? seoPagesCache.find(x => x.id === id) : null;
  document.getElementById('modal-seo-page-title').textContent = p ? `Edit SEO: ${p.pageName}` : 'Add Page SEO Configuration';
  document.getElementById('seo-page-id').value = p ? p.id : '';
  document.getElementById('seo-page-name').value = p ? p.pageName : '';
  document.getElementById('seo-page-path').value = p ? p.pagePath : '';
  document.getElementById('seo-page-meta-title').value = p ? p.metaTitle : '';
  document.getElementById('seo-page-meta-desc').value = p ? p.metaDescription : '';
  document.getElementById('seo-page-h1').value = p ? p.customH1 : '';
  document.getElementById('seo-page-canonical').value = p ? p.canonicalUrl : '';
  document.getElementById('seo-page-keywords').value = p ? p.metaKeywords : '';
  document.getElementById('seo-page-og-title').value = p ? p.ogTitle : '';
  document.getElementById('seo-page-og-desc').value = p ? p.ogDescription : '';
  document.getElementById('seo-page-og-image').value = p ? p.ogImage : '';
  document.getElementById('seo-page-og-image-alt').value = p ? p.ogImageAlt : '';
  document.getElementById('seo-page-twitter-card').value = p ? p.twitterCardType : 'summary_large_image';
  document.getElementById('seo-page-tw-title').value = p ? p.twitterTitle : '';
  document.getElementById('seo-page-tw-image').value = p ? p.twitterImage : '';
  document.getElementById('seo-page-schema-type').value = p ? p.autoSchemaType : 'BeautySalon';
  document.getElementById('seo-page-index').checked = p ? Boolean(p.indexPage) : true;
  document.getElementById('seo-page-follow').checked = p ? Boolean(p.followLinks) : true;
  document.getElementById('seo-page-custom-schema').value = p ? (p.customSchemaJson || '') : '';
  openModal('modal-seo-page');
}

function handleSaveSeoPage(event) {
  event.preventDefault();
  const id = document.getElementById('seo-page-id').value;
  const payload = {
    pageName: document.getElementById('seo-page-name').value.trim(),
    pagePath: document.getElementById('seo-page-path').value.trim(),
    metaTitle: document.getElementById('seo-page-meta-title').value.trim(),
    metaDescription: document.getElementById('seo-page-meta-desc').value.trim(),
    customH1: document.getElementById('seo-page-h1').value.trim(),
    canonicalUrl: document.getElementById('seo-page-canonical').value.trim(),
    metaKeywords: document.getElementById('seo-page-keywords').value.trim(),
    ogTitle: document.getElementById('seo-page-og-title').value.trim(),
    ogDescription: document.getElementById('seo-page-og-desc').value.trim(),
    ogImage: document.getElementById('seo-page-og-image').value.trim(),
    ogImageAlt: document.getElementById('seo-page-og-image-alt').value.trim(),
    twitterCardType: document.getElementById('seo-page-twitter-card').value,
    twitterTitle: document.getElementById('seo-page-tw-title').value.trim(),
    twitterImage: document.getElementById('seo-page-tw-image').value.trim(),
    autoSchemaType: document.getElementById('seo-page-schema-type').value,
    indexPage: document.getElementById('seo-page-index').checked,
    followLinks: document.getElementById('seo-page-follow').checked,
    customSchemaJson: document.getElementById('seo-page-custom-schema').value.trim(),
  };

  const url = id ? `/api/seo/pages/${id}` : '/api/seo/pages';
  const method = id ? 'PUT' : 'POST';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-seo-page');
        fetchSeoPages();
        alert('Page SEO settings saved and live on server!');
      } else {
        alert('Error: ' + (data.message || data.error || 'Could not save'));
      }
    });
}

// ---------------------------------------------------------------------------
// 3. DYNAMIC PAGE CONTENT EDITOR
// ---------------------------------------------------------------------------
function fetchSeoContentSections() {
  const pageFilter = document.getElementById('content-editor-page-filter')?.value || '';
  const url = `/api/seo/content-sections?page=${encodeURIComponent(pageFilter)}&t=${Date.now()}`;
  fetch(url)
    .then(r => r.json())
    .then(sections => {
      seoContentSectionsCache = sections || [];
      const container = document.getElementById('seo-content-sections-container');
      if (!container) return;
      container.innerHTML = '';

      seoContentSectionsCache.forEach(sec => {
        const card = document.createElement('div');
        card.className = 'table-wrapper';
        card.style.padding = '20px';
        card.style.display = 'flex';
        card.style.flexDirection = 'column';
        card.style.justifyContent = 'space-between';
        card.innerHTML = `
          <div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
              <span class="service-pill" style="text-transform:uppercase;">Page: ${sec.pageIdentifier}</span>
              <span class="status-badge ${sec.isVisible ? 'status-active' : 'status-inactive'}">${sec.isVisible ? 'Visible' : 'Hidden'}</span>
            </div>
            <h4 style="color:var(--gold); font-size:0.95rem; margin:0 0 8px 0;">${sec.sectionLabel}</h4>
            <div style="font-size:0.88rem; color:var(--white); font-weight:700; margin-bottom:6px;">
              Heading: ${sec.heading || '—'}
            </div>
            ${sec.subheading ? `<div style="font-size:0.8rem; color:#ccc; margin-bottom:6px;">Subheading: ${sec.subheading}</div>` : ''}
            <p style="font-size:0.78rem; color:var(--text-muted); line-height:1.45; margin:0 0 12px 0;">
              ${sec.bodyText ? sec.bodyText.substring(0, 160) + (sec.bodyText.length > 160 ? '...' : '') : 'No paragraph text.'}
            </p>
            ${sec.ctaPrimaryLabel ? `<div style="font-size:0.75rem; color:var(--gold); margin-bottom:12px;">CTA Button: <strong>${sec.ctaPrimaryLabel}</strong> &rarr; <code>${sec.ctaPrimaryUrl}</code></div>` : ''}
          </div>
          <button onclick="openEditContentSectionModal(${sec.id})" class="btn btn-gold" style="width:100%; padding:9px; font-size:0.8rem;">
            Edit Headings, Text &amp; Buttons
          </button>
        `;
        container.appendChild(card);
      });
    });
}

function openEditContentSectionModal(id) {
  const sec = seoContentSectionsCache.find(s => s.id === id);
  if (!sec) return;
  document.getElementById('modal-seo-content-title').textContent = `Edit: ${sec.sectionLabel}`;
  document.getElementById('content-sec-id').value = sec.id;
  document.getElementById('content-sec-label').value = sec.sectionLabel || '';
  document.getElementById('content-sec-subtitle').value = sec.subtitle || '';
  document.getElementById('content-sec-heading').value = sec.heading || '';
  document.getElementById('content-sec-subheading').value = sec.subheading || '';
  document.getElementById('content-sec-body').value = sec.bodyText || '';
  document.getElementById('content-sec-secondary').value = sec.secondaryText || '';
  document.getElementById('content-sec-cta1-label').value = sec.ctaPrimaryLabel || '';
  document.getElementById('content-sec-cta1-url').value = sec.ctaPrimaryUrl || '';
  document.getElementById('content-sec-cta2-label').value = sec.ctaSecondaryLabel || '';
  document.getElementById('content-sec-cta2-url').value = sec.ctaSecondaryUrl || '';
  document.getElementById('content-sec-cta3-label').value = sec.ctaTertiaryLabel || '';
  document.getElementById('content-sec-cta3-url').value = sec.ctaTertiaryUrl || '';
  document.getElementById('content-sec-img-url').value = sec.imageUrl || '';
  document.getElementById('content-sec-img-alt').value = sec.imageAlt || '';
  document.getElementById('content-sec-visible').checked = Boolean(sec.isVisible);
  openModal('modal-seo-content');
}

function handleSaveContentSection(event) {
  event.preventDefault();
  const id = document.getElementById('content-sec-id').value;
  const payload = {
    sectionLabel: document.getElementById('content-sec-label').value.trim(),
    subtitle: document.getElementById('content-sec-subtitle').value.trim(),
    heading: document.getElementById('content-sec-heading').value.trim(),
    subheading: document.getElementById('content-sec-subheading').value.trim(),
    bodyText: document.getElementById('content-sec-body').value.trim(),
    secondaryText: document.getElementById('content-sec-secondary').value.trim(),
    ctaPrimaryLabel: document.getElementById('content-sec-cta1-label').value.trim(),
    ctaPrimaryUrl: document.getElementById('content-sec-cta1-url').value.trim(),
    ctaSecondaryLabel: document.getElementById('content-sec-cta2-label').value.trim(),
    ctaSecondaryUrl: document.getElementById('content-sec-cta2-url').value.trim(),
    ctaTertiaryLabel: document.getElementById('content-sec-cta3-label').value.trim(),
    ctaTertiaryUrl: document.getElementById('content-sec-cta3-url').value.trim(),
    imageUrl: document.getElementById('content-sec-img-url').value.trim(),
    imageAlt: document.getElementById('content-sec-img-alt').value.trim(),
    isVisible: document.getElementById('content-sec-visible').checked,
  };

  fetch(`/api/seo/content-sections/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-seo-content');
        fetchSeoContentSections();
        alert('Page section content updated and rendered live on the server!');
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

// ---------------------------------------------------------------------------
// SEMANTIC RICH TEXT EDITOR HELPERS (Requirement 3.3)
// ---------------------------------------------------------------------------
function rteExec(prefix, command, value = null) {
  const visual = document.getElementById(`${prefix}-visual`);
  if (!visual) return;
  visual.focus();
  if (command === 'formatBlock' && value) {
    document.execCommand('formatBlock', false, `<${value}>`);
  } else {
    document.execCommand(command, false, value);
  }
  syncRteToSource(prefix);
}

function rteInsertLink(prefix) {
  const url = prompt('Enter destination URL (e.g. /#booking-section or https://...):', 'https://');
  if (!url) return;
  const text = prompt('Enter hyperlink anchor text:', 'Book Your Session');
  const visual = document.getElementById(`${prefix}-visual`);
  if (!visual) return;
  visual.focus();
  document.execCommand('insertHTML', false, `<a href="${url}">${text || url}</a>`);
  syncRteToSource(prefix);
}

function rteInsertImageWithAlt(prefix) {
  const url = prompt('Enter Image URL (e.g. /uploads/... or /assets/...):', '/assets/beauty_salon_hero.png');
  if (!url) return;
  const alt = prompt('Enter meaningful SEO Alt Text for this image (Required):', "Joe's Nails Bar Luxury Nail Artistry");
  if (!alt || !alt.trim()) {
    alert('SEO Alt Text is required for all embedded images.');
    return;
  }
  const visual = document.getElementById(`${prefix}-visual`);
  if (!visual) return;
  visual.focus();
  document.execCommand(
    'insertHTML',
    false,
    `<figure><img src="${url.trim()}" alt="${alt.trim()}" loading="lazy"><figcaption>${alt.trim()}</figcaption></figure><p></p>`
  );
  syncRteToSource(prefix);
}

function rteInsertTable(prefix) {
  const visual = document.getElementById(`${prefix}-visual`);
  if (!visual) return;
  visual.focus();
  const tableHtml = `
    <table>
      <thead>
        <tr><th>Service / Feature</th><th>Details</th><th>Price / Rate</th></tr>
      </thead>
      <tbody>
        <tr><td>Gel X Extensions</td><td>Full set with Russian dry prep</td><td>KSh 2,000</td></tr>
        <tr><td>Ombré Microshading</td><td>Semi-permanent powder brows</td><td>KSh 4,000</td></tr>
      </tbody>
    </table><p></p>
  `;
  document.execCommand('insertHTML', false, tableHtml);
  syncRteToSource(prefix);
}

function rteInsertEmbed(prefix) {
  const embedUrl = prompt('Enter YouTube Embed URL (e.g. https://www.youtube.com/embed/VIDEO_ID):', 'https://www.youtube.com/embed/');
  if (!embedUrl) return;
  const visual = document.getElementById(`${prefix}-visual`);
  if (!visual) return;
  visual.focus();
  document.execCommand(
    'insertHTML',
    false,
    `<div class="video-embed"><iframe src="${embedUrl.trim()}" width="560" height="315" title="Embedded Video" frameborder="0" allowfullscreen loading="lazy"></iframe></div><p></p>`
  );
  syncRteToSource(prefix);
}

function toggleRichEditorSource(prefix) {
  const visual = document.getElementById(`${prefix}-visual`);
  const source = document.getElementById(`${prefix}-source`);
  if (!visual || !source) return;
  if (source.style.display === 'none') {
    source.value = visual.innerHTML;
    visual.style.display = 'none';
    source.style.display = 'block';
  } else {
    visual.innerHTML = source.value;
    source.style.display = 'none';
    visual.style.display = 'block';
  }
}

function syncRteToSource(prefix) {
  const visual = document.getElementById(`${prefix}-visual`);
  const source = document.getElementById(`${prefix}-source`);
  if (visual && source && source.style.display === 'none') {
    source.value = visual.innerHTML;
  }
}

function getRteHtml(prefix) {
  const visual = document.getElementById(`${prefix}-visual`);
  const source = document.getElementById(`${prefix}-source`);
  if (source && source.style.display !== 'none') {
    return source.value;
  }
  return visual ? visual.innerHTML : '';
}

function setRteHtml(prefix, htmlContent) {
  const visual = document.getElementById(`${prefix}-visual`);
  const source = document.getElementById(`${prefix}-source`);
  if (visual) {
    visual.innerHTML = htmlContent || '';
    visual.style.display = 'block';
  }
  if (source) {
    source.value = htmlContent || '';
    source.style.display = 'none';
  }
}

// ---------------------------------------------------------------------------
// 4. BLOG MANAGEMENT SYSTEM (Requirement 3)
// ---------------------------------------------------------------------------
function fetchBlogCategories() {
  return fetch('/api/seo/blog/categories?t=' + Date.now())
    .then(r => r.json())
    .then(cats => {
      seoBlogCategoriesCache = cats || [];
      const select = document.getElementById('blog-post-category');
      if (select) {
        select.innerHTML = '<option value="">-- Select Category --</option>' +
          seoBlogCategoriesCache.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
      }
      const listEl = document.getElementById('blog-categories-list');
      if (listEl) {
        listEl.innerHTML = seoBlogCategoriesCache.map(c => `
          <div style="display:flex; justify-content:space-between; align-items:center; padding:10px 14px; background:rgba(255,255,255,0.03); border-radius:6px;">
            <div>
              <strong style="color:var(--white);">${c.name}</strong>
              <span style="font-size:0.75rem; color:var(--text-muted); margin-left:8px;">(/blog/?category=${c.slug} • ${c.postCount} posts)</span>
            </div>
            <button onclick="deleteBlogCategory(${c.id})" class="btn btn-outline" style="padding:4px 10px; font-size:0.72rem; color:#dc3545; border-color:#dc3545;">Delete</button>
          </div>
        `).join('');
      }
      return seoBlogCategoriesCache;
    });
}

function openBlogCategoryModal() {
  fetchBlogCategories();
  openModal('modal-blog-categories');
}

function handleCreateBlogCategory(event) {
  event.preventDefault();
  const name = document.getElementById('new-blog-cat-name').value.trim();
  if (!name) return;
  fetch('/api/seo/blog/categories', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        document.getElementById('new-blog-cat-name').value = '';
        fetchBlogCategories();
      }
    });
}

function deleteBlogCategory(id) {
  fetch(`/api/seo/blog/categories/${id}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(() => fetchBlogCategories());
}

function fetchBlogPosts() {
  fetch('/api/seo/blog/posts?t=' + Date.now())
    .then(r => r.json())
    .then(posts => {
      seoBlogPostsCache = posts || [];
      const tbody = document.getElementById('seo-blog-posts-tbody');
      if (!tbody) return;
      tbody.innerHTML = '';

      seoBlogPostsCache.forEach(p => {
        const statusClass = p.status === 'published' ? 'status-active' : p.status === 'scheduled' ? 'status-pending' : 'status-inactive';
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>
            <img src="${p.featuredImage || '/assets/beauty_salon_hero.png'}" alt="${p.featuredImageAlt || p.title}" style="width:64px; height:44px; object-fit:cover; border-radius:6px; border:1px solid var(--gold);">
          </td>
          <td>
            <strong style="color:var(--white); display:block;">${p.title}</strong>
            <a href="${p.status === 'published' ? p.url : p.previewUrl}" target="_blank" style="color:var(--gold); font-size:0.76rem; font-family:monospace;">${p.url} &nearr;</a>
          </td>
          <td><span class="service-pill">${p.categoryName}</span></td>
          <td><span class="status-badge ${statusClass}">${p.status.toUpperCase()}</span></td>
          <td style="font-size:0.78rem; color:var(--text-muted);">${p.publishedAt ? p.publishedAt.split('T')[0] : '—'}</td>
          <td><span class="status-badge ${p.indexPost ? 'status-active' : 'status-inactive'}">${p.indexPost ? 'index' : 'noindex'}</span></td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a href="${p.previewUrl}" target="_blank" class="btn btn-dark" style="padding:5px 10px; font-size:0.72rem;" title="Preview Post">Preview</a>
              <button onclick="openBlogPostModal(${p.id})" class="btn btn-gold" style="padding:5px 10px; font-size:0.72rem;">Edit</button>
              <button onclick="toggleBlogPostStatus(${p.id}, '${p.status === 'published' ? 'draft' : 'published'}')" class="btn btn-outline" style="padding:5px 10px; font-size:0.72rem;">
                ${p.status === 'published' ? 'Unpublish' : 'Publish'}
              </button>
              <button onclick="deleteBlogPost(${p.id})" class="btn btn-outline" style="padding:5px 10px; font-size:0.72rem; color:#dc3545; border-color:#dc3545;">Delete</button>
            </div>
          </td>
        `;
        tbody.appendChild(tr);
      });
    });
}

function autoSlugifyBlogTitle(val) {
  const id = document.getElementById('blog-post-id').value;
  if (id) return; // Don't overwrite slug when editing existing post
  const slugInput = document.getElementById('blog-post-slug');
  if (slugInput) {
    slugInput.value = val.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  }
}

function handleBlogFeaturedFile(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = e => {
      blogFeaturedBase64 = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function openBlogPostModal(id) {
  fetchBlogCategories().then(() => {
    const p = id ? seoBlogPostsCache.find(x => x.id === id) : null;
    blogFeaturedBase64 = null;
    document.getElementById('modal-blog-post-title').textContent = p ? `Edit Blog Post: ${p.title}` : 'Create New Blog Article';
    document.getElementById('blog-post-id').value = p ? p.id : '';
    document.getElementById('blog-post-title').value = p ? p.title : '';
    document.getElementById('blog-post-slug').value = p ? p.slug : '';
    document.getElementById('blog-post-status').value = p ? p.status : 'published';
    document.getElementById('blog-post-category').value = p && p.categoryId ? p.categoryId : '';
    document.getElementById('blog-post-author').value = p ? p.authorName : "Joe's Nails Bar Editorial Team";
    document.getElementById('blog-post-date').value = p && p.publishedAt ? p.publishedAt.substring(0, 16) : new Date().toISOString().substring(0, 16);
    document.getElementById('blog-post-img-file').value = '';
    document.getElementById('blog-post-img-url').value = p ? p.featuredImage : '';
    document.getElementById('blog-post-img-alt').value = p ? p.featuredImageAlt : '';
    document.getElementById('blog-post-excerpt').value = p ? p.excerpt : '';
    setRteHtml('blog-rte', p ? p.content : '<h2>Article Subheading</h2><p>Write your article content here...</p>');
    document.getElementById('blog-post-meta-title').value = p ? p.metaTitle : '';
    document.getElementById('blog-post-h1').value = p ? p.h1Heading : '';
    document.getElementById('blog-post-meta-desc').value = p ? p.metaDescription : '';
    document.getElementById('blog-post-canonical').value = p ? p.canonicalUrl : '';
    document.getElementById('blog-post-schema-type').value = p ? p.schemaType : 'BlogPosting';
    document.getElementById('blog-post-custom-schema').value = p ? (p.customSchemaJson || '') : '';
    document.getElementById('blog-post-index').checked = p ? Boolean(p.indexPost) : true;
    document.getElementById('blog-post-follow').checked = p ? Boolean(p.followLinks) : true;
    openModal('modal-blog-post');
  });
}

function handleSaveBlogPost(event) {
  event.preventDefault();
  const id = document.getElementById('blog-post-id').value;
  const payload = {
    title: document.getElementById('blog-post-title').value.trim(),
    slug: document.getElementById('blog-post-slug').value.trim(),
    status: document.getElementById('blog-post-status').value,
    categoryId: document.getElementById('blog-post-category').value || null,
    authorName: document.getElementById('blog-post-author').value.trim(),
    publishedAt: document.getElementById('blog-post-date').value,
    featuredImage: document.getElementById('blog-post-img-url').value.trim(),
    featuredImageAlt: document.getElementById('blog-post-img-alt').value.trim(),
    excerpt: document.getElementById('blog-post-excerpt').value.trim(),
    content: getRteHtml('blog-rte'),
    metaTitle: document.getElementById('blog-post-meta-title').value.trim(),
    h1Heading: document.getElementById('blog-post-h1').value.trim(),
    metaDescription: document.getElementById('blog-post-meta-desc').value.trim(),
    canonicalUrl: document.getElementById('blog-post-canonical').value.trim(),
    schemaType: document.getElementById('blog-post-schema-type').value,
    customSchemaJson: document.getElementById('blog-post-custom-schema').value.trim(),
    indexPost: document.getElementById('blog-post-index').checked,
    followLinks: document.getElementById('blog-post-follow').checked,
  };
  if (blogFeaturedBase64) {
    payload.featuredImageBase64 = blogFeaturedBase64;
  }

  const url = id ? `/api/seo/blog/posts/${id}` : '/api/seo/blog/posts';
  const method = id ? 'PUT' : 'POST';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-blog-post');
        fetchBlogPosts();
        loadSeoDashboard();
        alert('Blog article saved! Sitemap and public blog updated.');
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

function toggleBlogPostStatus(id, newStatus) {
  fetch(`/api/seo/blog/posts/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: newStatus }),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        fetchBlogPosts();
        loadSeoDashboard();
      }
    });
}

function deleteBlogPost(id) {
  if (!confirm('Are you sure you want to permanently delete this blog post?')) return;
  fetch(`/api/seo/blog/posts/${id}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        fetchBlogPosts();
        loadSeoDashboard();
      }
    });
}

// ---------------------------------------------------------------------------
// 5. DYNAMIC PAGES MANAGER (Requirement 4)
// ---------------------------------------------------------------------------
function fetchDynamicPages() {
  fetch('/api/seo/dynamic-pages?t=' + Date.now())
    .then(r => r.json())
    .then(pages => {
      seoDynamicPagesCache = pages || [];
      const tbody = document.getElementById('seo-dynamic-pages-tbody');
      if (!tbody) return;
      tbody.innerHTML = '';

      seoDynamicPagesCache.forEach(p => {
        const navBadges = [];
        if (p.showInNav) navBadges.push(`<span class="service-pill" style="color:var(--gold);">Main Nav (#${p.navOrder})</span>`);
        if (p.showInFooter) navBadges.push(`<span class="service-pill">Footer (#${p.footerOrder})</span>`);
        if (navBadges.length === 0) navBadges.push('<span style="font-size:0.75rem; color:#888;">Standalone Landing Page</span>');

        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>
            <strong style="color:var(--white); display:block;">${p.title}</strong>
            <a href="${p.status === 'published' ? p.url : p.previewUrl}" target="_blank" style="color:var(--gold); font-family:monospace; font-size:0.78rem;">${p.url} &nearr;</a>
          </td>
          <td><span class="service-pill">${p.templateStyle}</span></td>
          <td><span class="status-badge ${p.status === 'published' ? 'status-active' : 'status-inactive'}">${p.status.toUpperCase()}</span></td>
          <td>${navBadges.join(' ')}</td>
          <td><span class="status-badge ${p.indexPage ? 'status-active' : 'status-inactive'}">${p.indexPage ? 'index' : 'noindex'}</span></td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <a href="${p.status === 'published' ? p.url : p.previewUrl}" target="_blank" class="btn btn-dark" style="padding:5px 10px; font-size:0.72rem;">Open</a>
              <button onclick="openDynamicPageModal(${p.id})" class="btn btn-gold" style="padding:5px 10px; font-size:0.72rem;">Edit</button>
              <button onclick="deleteDynamicPage(${p.id})" class="btn btn-outline" style="padding:5px 10px; font-size:0.72rem; color:#dc3545; border-color:#dc3545;">Delete</button>
            </div>
          </td>
        `;
        tbody.appendChild(tr);
      });
    });
}

function autoSlugifyDynPage(val) {
  const id = document.getElementById('dyn-page-id').value;
  if (id) return;
  const slugInput = document.getElementById('dyn-page-slug');
  if (slugInput) {
    slugInput.value = val.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  }
}

function handleDynPageFile(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = e => {
      dynPageFeaturedBase64 = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function openDynamicPageModal(id) {
  const p = id ? seoDynamicPagesCache.find(x => x.id === id) : null;
  dynPageFeaturedBase64 = null;
  document.getElementById('modal-dynamic-page-title').textContent = p ? `Edit Page: ${p.title}` : 'Create New Dynamic Landing Page';
  document.getElementById('dyn-page-id').value = p ? p.id : '';
  document.getElementById('dyn-page-title').value = p ? p.title : '';
  document.getElementById('dyn-page-slug').value = p ? p.slug : '';
  document.getElementById('dyn-page-status').value = p ? p.status : 'published';
  document.getElementById('dyn-page-style').value = p ? p.templateStyle : 'salon';
  document.getElementById('dyn-page-schema-type').value = p ? p.schemaType : 'Service';
  document.getElementById('dyn-page-show-nav').checked = p ? Boolean(p.showInNav) : false;
  document.getElementById('dyn-page-nav-label').value = p ? p.navLabel : '';
  document.getElementById('dyn-page-nav-order').value = p ? p.navOrder : 20;
  document.getElementById('dyn-page-show-footer').checked = p ? Boolean(p.showInFooter) : true;
  document.getElementById('dyn-page-footer-label').value = p ? p.footerLabel : '';
  document.getElementById('dyn-page-footer-order').value = p ? p.footerOrder : 20;
  document.getElementById('dyn-page-h1').value = p ? p.h1Heading : '';
  document.getElementById('dyn-page-subtitle').value = p ? p.subtitle : '';
  document.getElementById('dyn-page-img-file').value = '';
  document.getElementById('dyn-page-img-url').value = p ? p.featuredImage : '';
  document.getElementById('dyn-page-img-alt').value = p ? p.featuredImageAlt : '';
  document.getElementById('dyn-page-excerpt').value = p ? p.excerpt : '';
  setRteHtml('dyn-rte', p ? p.content : '<h2>Service Overview</h2><p>Describe your luxury beauty service or location details here...</p>');
  document.getElementById('dyn-page-meta-title').value = p ? p.metaTitle : '';
  document.getElementById('dyn-page-canonical').value = p ? p.canonicalUrl : '';
  document.getElementById('dyn-page-meta-desc').value = p ? p.metaDescription : '';
  document.getElementById('dyn-page-cta1-label').value = p ? p.ctaPrimaryLabel : 'Book Appointment';
  document.getElementById('dyn-page-cta1-url').value = p ? p.ctaPrimaryUrl : '/#booking-section';
  document.getElementById('dyn-page-custom-schema').value = p ? (p.customSchemaJson || '') : '';
  openModal('modal-dynamic-page');
}

function handleSaveDynamicPage(event) {
  event.preventDefault();
  const id = document.getElementById('dyn-page-id').value;
  const payload = {
    title: document.getElementById('dyn-page-title').value.trim(),
    slug: document.getElementById('dyn-page-slug').value.trim(),
    status: document.getElementById('dyn-page-status').value,
    templateStyle: document.getElementById('dyn-page-style').value,
    schemaType: document.getElementById('dyn-page-schema-type').value,
    showInNav: document.getElementById('dyn-page-show-nav').checked,
    navLabel: document.getElementById('dyn-page-nav-label').value.trim(),
    navOrder: Number(document.getElementById('dyn-page-nav-order').value || 20),
    showInFooter: document.getElementById('dyn-page-show-footer').checked,
    footerLabel: document.getElementById('dyn-page-footer-label').value.trim(),
    footerOrder: Number(document.getElementById('dyn-page-footer-order').value || 20),
    h1Heading: document.getElementById('dyn-page-h1').value.trim(),
    subtitle: document.getElementById('dyn-page-subtitle').value.trim(),
    featuredImage: document.getElementById('dyn-page-img-url').value.trim(),
    featuredImageAlt: document.getElementById('dyn-page-img-alt').value.trim(),
    excerpt: document.getElementById('dyn-page-excerpt').value.trim(),
    content: getRteHtml('dyn-rte'),
    metaTitle: document.getElementById('dyn-page-meta-title').value.trim(),
    canonicalUrl: document.getElementById('dyn-page-canonical').value.trim(),
    metaDescription: document.getElementById('dyn-page-meta-desc').value.trim(),
    ctaPrimaryLabel: document.getElementById('dyn-page-cta1-label').value.trim(),
    ctaPrimaryUrl: document.getElementById('dyn-page-cta1-url').value.trim(),
    customSchemaJson: document.getElementById('dyn-page-custom-schema').value.trim(),
  };
  if (dynPageFeaturedBase64) {
    payload.featuredImageBase64 = dynPageFeaturedBase64;
  }

  const url = id ? `/api/seo/dynamic-pages/${id}` : '/api/seo/dynamic-pages';
  const method = id ? 'PUT' : 'POST';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-dynamic-page');
        fetchDynamicPages();
        loadSeoDashboard();
        alert(`Dynamic page saved! Live at ${data.page.url}`);
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

function deleteDynamicPage(id) {
  if (!confirm('Are you sure you want to delete this dynamic page?')) return;
  fetch(`/api/seo/dynamic-pages/${id}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        fetchDynamicPages();
        loadSeoDashboard();
      }
    });
}

// ---------------------------------------------------------------------------
// 6. CENTRALIZED IMAGE SEO & OPTIMIZATION MANAGER (Requirement 5 & 7.7)
// ---------------------------------------------------------------------------
function fetchManagedImages() {
  const ctx = document.getElementById('seo-image-context-filter')?.value || '';
  fetch(`/api/seo/images?context=${encodeURIComponent(ctx)}&t=${Date.now()}`)
    .then(r => r.json())
    .then(images => {
      seoManagedImagesCache = images || [];
      const tbody = document.getElementById('seo-images-tbody');
      if (!tbody) return;
      tbody.innerHTML = '';

      seoManagedImagesCache.forEach(img => {
        const kbOrig = img.originalSizeBytes ? Math.round(img.originalSizeBytes / 1024) + ' KB' : '—';
        const kbOpt = img.optimizedSizeBytes ? Math.round(img.optimizedSizeBytes / 1024) + ' KB' : '—';
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>
            <img src="${img.imageUrl}" alt="${img.altText}" style="width:68px; height:48px; object-fit:cover; border-radius:6px; border:1px solid var(--gold);">
          </td>
          <td>
            <strong style="color:var(--white); display:block; font-size:0.84rem;">${img.title}</strong>
            <span style="font-family:monospace; font-size:0.72rem; color:var(--text-muted);">${img.imageUrl}</span>
          </td>
          <td style="min-width:260px;">
            <div style="display:flex; gap:6px;">
              <input type="text" id="inline-alt-${img.id}" class="form-input" value="${(img.altText || '').replace(/"/g, '&quot;')}" style="padding:6px 10px; font-size:0.8rem;">
              <button onclick="saveInlineImageAlt(${img.id})" class="btn btn-gold" style="padding:6px 12px; font-size:0.75rem; white-space:nowrap;">Save Alt</button>
            </div>
          </td>
          <td><span class="service-pill">${img.usageContext}</span></td>
          <td style="font-size:0.76rem; color:var(--text-muted);">
            <div>${img.width && img.height ? `${img.width}&times;${img.height}px` : ''} (${kbOrig} &rarr; ${kbOpt})</div>
            ${img.isOptimized ? `<span style="color:#2ecc71; font-weight:700;">✓ Optimized (${img.savingsPercent}% saved)</span>` : '<span style="color:#2ecc71;">✓ Ready</span>'}
          </td>
          <td>
            <button onclick="saveInlineImageAlt(${img.id})" class="btn btn-dark" style="padding:5px 10px; font-size:0.72rem;">Update</button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    });
}

function saveInlineImageAlt(id) {
  const input = document.getElementById(`inline-alt-${id}`);
  if (!input || !input.value.trim()) {
    alert('Meaningful alt text is required.');
    return;
  }
  fetch(`/api/seo/images/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ altText: input.value.trim() }),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        alert('Alt text updated across website and database!');
        fetchManagedImages();
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

function optimizeSingleImage(id) {
  fetch(`/api/seo/images/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ optimizeNow: true }),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        fetchManagedImages();
      }
    });
}

function optimizeAllManagedImages() {
  fetch('/api/seo/images/optimize-all', { method: 'POST' })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        fetchManagedImages();
        loadSeoDashboard();
      }
    });
}

function handleManagedImageFile(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = e => {
      managedImageUploadBase64 = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function openUploadManagedImageModal() {
  managedImageUploadBase64 = null;
  document.getElementById('seo-img-id').value = '';
  document.getElementById('seo-img-title').value = '';
  document.getElementById('seo-img-alt').value = '';
  document.getElementById('seo-img-file').value = '';
  openModal('modal-seo-image');
}

function handleSaveManagedImage(event) {
  event.preventDefault();
  const payload = {
    title: document.getElementById('seo-img-title').value.trim(),
    altText: document.getElementById('seo-img-alt').value.trim(),
    usageContext: document.getElementById('seo-img-context').value,
    imageBase64: managedImageUploadBase64,
  };
  fetch('/api/seo/images', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-seo-image');
        fetchManagedImages();
        loadSeoDashboard();
        alert('Image uploaded and saved successfully!');
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

// ---------------------------------------------------------------------------
// 7. SCHEMA MARKUP MANAGER (Requirement 7.1)
// ---------------------------------------------------------------------------
const SCHEMA_TEMPLATES = {
  LocalBusiness: {
    "@context": "https://schema.org",
    "@type": "BeautySalon",
    "name": "Joe's Nails Bar",
    "telephone": "0795005029",
    "address": {
      "@type": "PostalAddress",
      "streetAddress": "Joari Building, Lumumba Drive, Roysambu, Nairobi",
      "addressLocality": "Nairobi",
      "addressCountry": "KE"
    }
  },
  Organization: {
    "@context": "https://schema.org",
    "@type": "Organization",
    "name": "Joe's Nails Bar",
    "url": "https://joesnailsparlour.co.ke",
    "telephone": "0795005029"
  },
  EducationalOrganization: {
    "@context": "https://schema.org",
    "@type": "EducationalOrganization",
    "name": "Legend K Beauty Academy",
    "url": "https://joesnailsparlour.co.ke/academy.html"
  },
  WebSite: {
    "@context": "https://schema.org",
    "@type": "WebSite",
    "name": "Joe's Nails Bar",
    "url": "https://joesnailsparlour.co.ke"
  },
  WebPage: {
    "@context": "https://schema.org",
    "@type": "WebPage",
    "name": "Joe's Nails Bar Luxury Salon",
    "url": "https://joesnailsparlour.co.ke"
  },
  Service: {
    "@context": "https://schema.org",
    "@type": "Service",
    "name": "Gel X Nail Extensions & Lash Artistry",
    "provider": { "@type": "BeautySalon", "name": "Joe's Nails Bar" }
  },
  Article: {
    "@context": "https://schema.org",
    "@type": "Article",
    "headline": "Beauty & Nail Care Guide"
  },
  BlogPosting: {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    "headline": "Luxury Nail Artistry Insights"
  },
  FAQPage: {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    "mainEntity": []
  },
  BreadcrumbList: {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
      { "@type": "ListItem", "position": 1, "name": "Home", "item": "https://joesnailsparlour.co.ke/" }
    ]
  }
};

function fetchSchemaConfigs() {
  fetch('/api/seo/schemas?t=' + Date.now())
    .then(r => r.json())
    .then(schemas => {
      seoSchemasCache = schemas || [];
      const tbody = document.getElementById('seo-schemas-tbody');
      if (!tbody) return;
      tbody.innerHTML = '';

      seoSchemasCache.forEach(s => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong style="color:var(--white);">${s.name}</strong></td>
          <td><span class="service-pill">${s.schemaType}</span></td>
          <td><span class="service-pill" style="color:var(--gold);">${s.targetScope}${s.targetPath ? `: ${s.targetPath}` : ''}</span></td>
          <td>${s.autoSyncBusinessInfo ? '✓ Auto-Synced' : 'Manual JSON'}</td>
          <td><span class="status-badge ${s.isActive ? 'status-active' : 'status-inactive'}">${s.isActive ? 'Active' : 'Disabled'}</span></td>
          <td>
            <div style="display:flex; gap:6px;">
              <button onclick="openSchemaModal(${s.id})" class="btn btn-gold" style="padding:5px 10px; font-size:0.74rem;">Edit JSON-LD</button>
              <button onclick="deleteSchemaConfig(${s.id})" class="btn btn-outline" style="padding:5px 10px; font-size:0.74rem; color:#dc3545; border-color:#dc3545;">Delete</button>
            </div>
          </td>
        `;
        tbody.appendChild(tr);
      });
    });
}

function loadSchemaTemplate(typeVal) {
  const id = document.getElementById('seo-schema-id').value;
  if (id) return;
  const tpl = SCHEMA_TEMPLATES[typeVal] || SCHEMA_TEMPLATES.LocalBusiness;
  document.getElementById('seo-schema-json').value = JSON.stringify(tpl, null, 2);
}

function openSchemaModal(id) {
  const s = id ? seoSchemasCache.find(x => x.id === id) : null;
  document.getElementById('modal-seo-schema-title').textContent = s ? `Edit Schema: ${s.name}` : 'Add JSON-LD Schema Configuration';
  document.getElementById('seo-schema-id').value = s ? s.id : '';
  document.getElementById('seo-schema-name').value = s ? s.name : '';
  document.getElementById('seo-schema-type').value = s ? s.schemaType : 'LocalBusiness';
  document.getElementById('seo-schema-scope').value = s ? s.targetScope : 'global';
  document.getElementById('seo-schema-path').value = s ? s.targetPath : '';
  document.getElementById('seo-schema-json').value = s ? s.schemaJson : JSON.stringify(SCHEMA_TEMPLATES.LocalBusiness, null, 2);
  document.getElementById('seo-schema-autosync').checked = s ? Boolean(s.autoSyncBusinessInfo) : true;
  document.getElementById('seo-schema-active').checked = s ? Boolean(s.isActive) : true;
  openModal('modal-seo-schema');
}

function handleSaveSchemaConfig(event) {
  event.preventDefault();
  const id = document.getElementById('seo-schema-id').value;
  const rawJson = document.getElementById('seo-schema-json').value.trim();
  try {
    JSON.parse(rawJson);
  } catch (err) {
    alert('Invalid JSON-LD syntax: ' + err.message);
    return;
  }

  const payload = {
    name: document.getElementById('seo-schema-name').value.trim(),
    schemaType: document.getElementById('seo-schema-type').value,
    targetScope: document.getElementById('seo-schema-scope').value,
    targetPath: document.getElementById('seo-schema-path').value.trim(),
    schemaJson: rawJson,
    autoSyncBusinessInfo: document.getElementById('seo-schema-autosync').checked,
    isActive: document.getElementById('seo-schema-active').checked,
  };

  const url = id ? `/api/seo/schemas/${id}` : '/api/seo/schemas';
  const method = id ? 'PUT' : 'POST';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-seo-schema');
        fetchSchemaConfigs();
        loadSeoDashboard();
        alert('JSON-LD Schema validated and saved!');
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

function deleteSchemaConfig(id) {
  if (!confirm('Delete this JSON-LD schema configuration?')) return;
  fetch(`/api/seo/schemas/${id}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(data => {
      if (data.success) fetchSchemaConfigs();
    });
}

// ---------------------------------------------------------------------------
// 8. FAQ MANAGER (Requirement 7.3)
// ---------------------------------------------------------------------------
function fetchFaqs() {
  fetch('/api/seo/faqs?t=' + Date.now())
    .then(r => r.json())
    .then(faqs => {
      seoFaqsCache = faqs || [];
      const tbody = document.getElementById('seo-faqs-tbody');
      if (!tbody) return;
      tbody.innerHTML = '';

      seoFaqsCache.forEach(f => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong>#${f.displayOrder}</strong></td>
          <td><span class="service-pill" style="color:var(--gold);">${f.targetLabel}</span></td>
          <td><strong style="color:var(--white);">${f.question}</strong></td>
          <td style="max-width:300px; font-size:0.78rem; color:var(--text-muted);">${f.answer.substring(0, 120)}${f.answer.length > 120 ? '...' : ''}</td>
          <td>${f.includeInSchema ? '<span style="color:#2ecc71;">✓ FAQPage JSON-LD</span>' : 'No'}</td>
          <td><span class="status-badge ${f.isActive ? 'status-active' : 'status-inactive'}">${f.isActive ? 'Active' : 'Hidden'}</span></td>
          <td>
            <div style="display:flex; gap:6px;">
              <button onclick="openFaqModal(${f.id})" class="btn btn-gold" style="padding:5px 10px; font-size:0.74rem;">Edit</button>
              <button onclick="deleteFaq(${f.id})" class="btn btn-outline" style="padding:5px 10px; font-size:0.74rem; color:#dc3545; border-color:#dc3545;">Delete</button>
            </div>
          </td>
        `;
        tbody.appendChild(tr);
      });
    });
}

function handleFaqTargetTypeChange(val) {
  document.getElementById('seo-faq-page-group').style.display = val === 'page' ? 'block' : 'none';
  document.getElementById('seo-faq-blog-group').style.display = val === 'blog_post' ? 'block' : 'none';
  document.getElementById('seo-faq-dynpage-group').style.display = val === 'dynamic_page' ? 'block' : 'none';
}

function openFaqModal(id) {
  const blogSel = document.getElementById('seo-faq-blog-id');
  if (blogSel) {
    blogSel.innerHTML = seoBlogPostsCache.map(p => `<option value="${p.id}">${p.title}</option>`).join('');
  }
  const dynSel = document.getElementById('seo-faq-dynpage-id');
  if (dynSel) {
    dynSel.innerHTML = seoDynamicPagesCache.map(p => `<option value="${p.id}">${p.title}</option>`).join('');
  }

  const f = id ? seoFaqsCache.find(x => x.id === id) : null;
  document.getElementById('modal-seo-faq-title').textContent = f ? 'Edit FAQ Item' : 'Add FAQ Item';
  document.getElementById('seo-faq-id').value = f ? f.id : '';
  const targetType = f ? f.targetType : 'page';
  document.getElementById('seo-faq-target-type').value = targetType;
  handleFaqTargetTypeChange(targetType);
  document.getElementById('seo-faq-page-id').value = f && f.pageIdentifier ? f.pageIdentifier : 'home';
  if (f && f.blogPostId && blogSel) blogSel.value = f.blogPostId;
  if (f && f.dynamicPageId && dynSel) dynSel.value = f.dynamicPageId;
  document.getElementById('seo-faq-question').value = f ? f.question : '';
  document.getElementById('seo-faq-answer').value = f ? f.answer : '';
  document.getElementById('seo-faq-order').value = f ? f.displayOrder : 1;
  document.getElementById('seo-faq-schema').checked = f ? Boolean(f.includeInSchema) : true;
  document.getElementById('seo-faq-active').checked = f ? Boolean(f.isActive) : true;
  openModal('modal-seo-faq');
}

function handleSaveFaq(event) {
  event.preventDefault();
  const id = document.getElementById('seo-faq-id').value;
  const targetType = document.getElementById('seo-faq-target-type').value;
  const payload = {
    targetType,
    pageIdentifier: document.getElementById('seo-faq-page-id').value,
    blogPostId: document.getElementById('seo-faq-blog-id').value || null,
    dynamicPageId: document.getElementById('seo-faq-dynpage-id').value || null,
    question: document.getElementById('seo-faq-question').value.trim(),
    answer: document.getElementById('seo-faq-answer').value.trim(),
    displayOrder: Number(document.getElementById('seo-faq-order').value || 1),
    includeInSchema: document.getElementById('seo-faq-schema').checked,
    isActive: document.getElementById('seo-faq-active').checked,
  };

  const url = id ? `/api/seo/faqs/${id}` : '/api/seo/faqs';
  const method = id ? 'PUT' : 'POST';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-seo-faq');
        fetchFaqs();
        loadSeoDashboard();
        alert('FAQ saved and FAQPage structured data updated!');
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

function deleteFaq(id) {
  if (!confirm('Delete this FAQ item?')) return;
  fetch(`/api/seo/faqs/${id}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(data => {
      if (data.success) fetchFaqs();
    });
}

// ---------------------------------------------------------------------------
// 9. URL REDIRECT MANAGER (Requirement 7.4)
// ---------------------------------------------------------------------------
function fetchRedirects() {
  fetch('/api/seo/redirects?t=' + Date.now())
    .then(r => r.json())
    .then(redirects => {
      seoRedirectsCache = redirects || [];
      const tbody = document.getElementById('seo-redirects-tbody');
      if (!tbody) return;
      tbody.innerHTML = '';

      if (seoRedirectsCache.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:var(--text-muted); padding:25px;">No URL redirects configured yet. Click "+ Add URL Redirect" to create a 301 redirect.</td></tr>';
        return;
      }

      seoRedirectsCache.forEach(r => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><code style="color:var(--gold);">${r.oldPath}</code></td>
          <td><code style="color:#2ecc71;">${r.newDestination}</code></td>
          <td><span class="service-pill">${r.redirectType} Redirect</span></td>
          <td><strong>${r.hitCount}</strong></td>
          <td><span class="status-badge ${r.isActive ? 'status-active' : 'status-inactive'}">${r.isActive ? 'Active' : 'Paused'}</span></td>
          <td style="font-size:0.78rem; color:var(--text-muted);">${r.notes || '—'}</td>
          <td>
            <div style="display:flex; gap:6px;">
              <button onclick="openRedirectModal(${r.id})" class="btn btn-gold" style="padding:5px 10px; font-size:0.74rem;">Edit</button>
              <button onclick="deleteRedirect(${r.id})" class="btn btn-outline" style="padding:5px 10px; font-size:0.74rem; color:#dc3545; border-color:#dc3545;">Delete</button>
            </div>
          </td>
        `;
        tbody.appendChild(tr);
      });
    });
}

function openRedirectModal(id) {
  const r = id ? seoRedirectsCache.find(x => x.id === id) : null;
  document.getElementById('modal-seo-redirect-title').textContent = r ? 'Edit URL Redirect' : 'Add URL Redirect Rule';
  document.getElementById('seo-redirect-id').value = r ? r.id : '';
  document.getElementById('seo-redirect-old').value = r ? r.oldPath : '';
  document.getElementById('seo-redirect-new').value = r ? r.newDestination : '';
  document.getElementById('seo-redirect-type').value = r ? r.redirectType : '301';
  document.getElementById('seo-redirect-notes').value = r ? r.notes : '';
  document.getElementById('seo-redirect-active').checked = r ? Boolean(r.isActive) : true;
  openModal('modal-seo-redirect');
}

function handleSaveRedirect(event) {
  event.preventDefault();
  const id = document.getElementById('seo-redirect-id').value;
  const payload = {
    oldPath: document.getElementById('seo-redirect-old').value.trim(),
    newDestination: document.getElementById('seo-redirect-new').value.trim(),
    redirectType: Number(document.getElementById('seo-redirect-type').value || 301),
    notes: document.getElementById('seo-redirect-notes').value.trim(),
    isActive: document.getElementById('seo-redirect-active').checked,
  };

  const url = id ? `/api/seo/redirects/${id}` : '/api/seo/redirects';
  const method = id ? 'PUT' : 'POST';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-seo-redirect');
        fetchRedirects();
        loadSeoDashboard();
        alert('URL Redirect validated and activated!');
      } else {
        alert('Validation Error: ' + (data.message || data.error));
      }
    });
}

function deleteRedirect(id) {
  if (!confirm('Delete this redirect rule?')) return;
  fetch(`/api/seo/redirects/${id}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(data => {
      if (data.success) fetchRedirects();
    });
}

// ---------------------------------------------------------------------------
// 10. ROBOTS.TXT MANAGER (Requirement 7.5)
// ---------------------------------------------------------------------------
function fetchRobotsConfig() {
  fetch('/api/seo/robots?t=' + Date.now())
    .then(r => r.json())
    .then(data => {
      if (!data.success) return;
      document.getElementById('robots-txt-editor').value = data.content || '';
      document.getElementById('robots-auto-sitemap').checked = Boolean(data.autoAppendSitemap);
    });
}

function handleSaveRobotsTxt(event) {
  event.preventDefault();
  const content = document.getElementById('robots-txt-editor').value;
  const autoAppendSitemap = document.getElementById('robots-auto-sitemap').checked;
  const fb = document.getElementById('robots-validation-feedback');

  fetch('/api/seo/robots', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content, autoAppendSitemap }),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        if (fb) {
          fb.style.display = 'block';
          fb.style.background = 'rgba(46,204,113,0.15)';
          fb.style.border = '1px solid #2ecc71';
          fb.style.color = '#2ecc71';
          fb.textContent = '✓ robots.txt validated and saved! Live at /robots.txt';
        }
      } else {
        if (fb) {
          fb.style.display = 'block';
          fb.style.background = 'rgba(220,53,69,0.15)';
          fb.style.border = '1px solid #dc3545';
          fb.style.color = '#dc3545';
          fb.textContent = '✖ Validation blocked unsafe change: ' + (data.message || data.error);
        }
      }
    });
}

function resetDefaultRobotsTxt() {
  document.getElementById('robots-txt-editor').value =
    "User-agent: *\nAllow: /\nAllow: /blog/\nAllow: /academy.html\nAllow: /css/\nAllow: /js/\nAllow: /assets/\nAllow: /uploads/\nDisallow: /admin.html\nDisallow: /django-admin/\nDisallow: /api/\n\nSitemap: https://joesnailsparlour.co.ke/sitemap.xml\n";
}

// ---------------------------------------------------------------------------
// 11. CENTRALIZED BUSINESS INFORMATION MANAGER (Requirement 7.6)
// ---------------------------------------------------------------------------
function fetchBusinessInfo() {
  fetch('/api/seo/business-info?t=' + Date.now())
    .then(r => r.json())
    .then(data => {
      if (!data.success || !data.business) return;
      const b = data.business;
      document.getElementById('biz-name').value = b.businessName || '';
      document.getElementById('biz-secondary-name').value = b.secondaryBrandName || '';
      document.getElementById('biz-tagline').value = b.tagline || '';
      document.getElementById('biz-description').value = b.businessDescription || '';
      document.getElementById('biz-address').value = b.physicalAddress || '';
      document.getElementById('biz-landmark').value = b.streetLandmark || '';
      document.getElementById('biz-city').value = b.city || '';
      document.getElementById('biz-country').value = b.country || '';
      document.getElementById('biz-phone').value = b.phoneNumber || '';
      document.getElementById('biz-phone2').value = b.secondaryPhone || '';
      document.getElementById('biz-whatsapp').value = b.whatsappNumber || '';
      document.getElementById('biz-email').value = b.emailAddress || '';
      document.getElementById('biz-website').value = b.websiteUrl || '';
      document.getElementById('biz-price-range').value = b.priceRange || '';
      document.getElementById('biz-hours').value = b.openingHours || '';
      document.getElementById('biz-acad-hours').value = b.academyOpeningHours || '';
      document.getElementById('biz-instagram').value = b.instagramUrl || '';
      document.getElementById('biz-facebook').value = b.facebookUrl || '';
      document.getElementById('biz-tiktok').value = b.tiktokUrl || '';
      document.getElementById('biz-maps-url').value = b.googleMapsUrl || '';
      document.getElementById('biz-logo-url').value = b.logoUrl || '';
      document.getElementById('biz-logo-alt').value = b.logoAltText || '';
    });
}

function handleSaveBusinessInfo(event) {
  event.preventDefault();
  const payload = {
    businessName: document.getElementById('biz-name').value.trim(),
    secondaryBrandName: document.getElementById('biz-secondary-name').value.trim(),
    tagline: document.getElementById('biz-tagline').value.trim(),
    businessDescription: document.getElementById('biz-description').value.trim(),
    physicalAddress: document.getElementById('biz-address').value.trim(),
    streetLandmark: document.getElementById('biz-landmark').value.trim(),
    city: document.getElementById('biz-city').value.trim(),
    country: document.getElementById('biz-country').value.trim(),
    phoneNumber: document.getElementById('biz-phone').value.trim(),
    secondaryPhone: document.getElementById('biz-phone2').value.trim(),
    whatsappNumber: document.getElementById('biz-whatsapp').value.trim(),
    emailAddress: document.getElementById('biz-email').value.trim(),
    websiteUrl: document.getElementById('biz-website').value.trim(),
    priceRange: document.getElementById('biz-price-range').value.trim(),
    openingHours: document.getElementById('biz-hours').value.trim(),
    academyOpeningHours: document.getElementById('biz-acad-hours').value.trim(),
    instagramUrl: document.getElementById('biz-instagram').value.trim(),
    facebookUrl: document.getElementById('biz-facebook').value.trim(),
    tiktokUrl: document.getElementById('biz-tiktok').value.trim(),
    googleMapsUrl: document.getElementById('biz-maps-url').value.trim(),
    logoUrl: document.getElementById('biz-logo-url').value.trim(),
    logoAltText: document.getElementById('biz-logo-alt').value.trim(),
  };

  fetch('/api/seo/business-info', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        alert('Centralized Business Information saved and synced to templates & JSON-LD structured data!');
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}

// ---------------------------------------------------------------------------
// 12. GLOBAL TRACKING CODES MANAGER (Requirement 7.2)
// ---------------------------------------------------------------------------
function fetchTrackingCodes() {
  fetch('/api/seo/tracking-codes?t=' + Date.now())
    .then(r => r.json())
    .then(data => {
      if (!data.success || !data.tracking) return;
      const t = data.tracking;
      document.getElementById('trk-gsc').value = t.googleSearchConsoleVerification || '';
      document.getElementById('trk-bing').value = t.bingWebmasterVerification || '';
      document.getElementById('trk-ga4').value = t.googleAnalyticsId || '';
      document.getElementById('trk-gtm').value = t.googleTagManagerId || '';
      document.getElementById('trk-head-code').value = t.headSectionCode || '';
      document.getElementById('trk-body-open-code').value = t.bodyOpeningCode || '';
      document.getElementById('trk-body-close-code').value = t.bodyClosingCode || '';
      document.getElementById('trk-enabled').checked = Boolean(t.isEnabled);
    });
}

function handleSaveTrackingCodes(event) {
  event.preventDefault();
  const payload = {
    googleSearchConsoleVerification: document.getElementById('trk-gsc').value.trim(),
    bingWebmasterVerification: document.getElementById('trk-bing').value.trim(),
    googleAnalyticsId: document.getElementById('trk-ga4').value.trim(),
    googleTagManagerId: document.getElementById('trk-gtm').value.trim(),
    headSectionCode: document.getElementById('trk-head-code').value,
    bodyOpeningCode: document.getElementById('trk-body-open-code').value,
    bodyClosingCode: document.getElementById('trk-body-close-code').value,
    isEnabled: document.getElementById('trk-enabled').checked,
  };

  fetch('/api/seo/tracking-codes', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
    .then(r => r.json())
    .then(data => {
      if (data.success) {
        alert('Global Tracking & Verification Codes saved!');
      } else {
        alert('Error: ' + (data.message || data.error));
      }
    });
}
