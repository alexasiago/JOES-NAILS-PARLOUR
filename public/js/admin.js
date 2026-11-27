// ----------------------------------------------------
// AUTH & INITIALIZATION
// ----------------------------------------------------
const API_BASE = (window.location.protocol === 'file:' || (window.location.port && window.location.port !== '3000'))
  ? 'http://localhost:3000'
  : '';

// Override window.fetch to automatically prepend API_BASE to relative API calls
const originalFetch = window.fetch;
window.fetch = function (input, init) {
  if (typeof input === 'string' && input.startsWith('/api/')) {
    input = API_BASE + input;
  }
  return originalFetch(input, init);
};

let chartPopularServices = null;
let chartCustomerGrowth = null;
let chartSmsPerformance = null;
let loyaltySettings = {};

document.addEventListener('DOMContentLoaded', () => {
  // Check auth state
  const token = localStorage.getItem('jnp_admin_token');
  if (token) {
    document.getElementById('login-overlay').style.display = 'none';
    document.getElementById('admin-dashboard-container').style.display = 'flex';
    initializeDashboard();
  } else {
    document.getElementById('login-overlay').style.display = 'flex';
    document.getElementById('admin-dashboard-container').style.display = 'none';
  }
  
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // File Upload Dropzone & Drag-and-Drop Listeners
  const dropzone = document.getElementById('gallery-dropzone');
  const fileInput = document.getElementById('gallery-image-file');
  
  if (fileInput) {
    fileInput.addEventListener('change', function(e) {
      if (e.target.files && e.target.files[0]) {
        handleSelectedGalleryFile(e.target.files[0]);
      }
    });
  }

  if (dropzone) {
    ['dragenter', 'dragover'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.add('dragover');
      }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.remove('dragover');
      }, false);
    });

    dropzone.addEventListener('drop', (e) => {
      const dt = e.dataTransfer;
      const files = dt.files;
      if (files && files[0]) {
        if (fileInput) fileInput.files = files;
        handleSelectedGalleryFile(files[0]);
      }
    }, false);
  }

  // Service Dropzone & Drag-and-Drop Listeners
  const srvDropzone = document.getElementById('service-dropzone');
  const srvFileInput = document.getElementById('service-image-file');
  
  if (srvFileInput) {
    srvFileInput.addEventListener('change', function(e) {
      if (e.target.files && e.target.files[0]) {
        handleSelectedServiceFile(e.target.files[0]);
      }
    });
  }

  if (srvDropzone) {
    ['dragenter', 'dragover'].forEach(eventName => {
      srvDropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        srvDropzone.classList.add('dragover');
      }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
      srvDropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        srvDropzone.classList.remove('dragover');
      }, false);
    });

    srvDropzone.addEventListener('drop', (e) => {
      const dt = e.dataTransfer;
      const files = dt.files;
      if (files && files[0]) {
        if (srvFileInput) srvFileInput.files = files;
        handleSelectedServiceFile(files[0]);
      }
    }, false);
  }
});

function handleAdminLogin(event) {
  event.preventDefault();
  const email = document.getElementById('login-email').value;
  const password = document.getElementById('login-password').value;
  const errorMsg = document.getElementById('login-error-msg');
  const submitBtn = event.target.querySelector('button[type="submit"]') || event.submitter;
  
  if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, true);

  fetch('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password })
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      localStorage.setItem('jnp_admin_token', data.token);
      if (data.roleLabel) {
        const badge = document.getElementById('admin-role-badge');
        if (badge) badge.textContent = data.roleLabel;
      }
      errorMsg.style.display = 'none';
      document.getElementById('login-overlay').style.display = 'none';
      document.getElementById('admin-dashboard-container').style.display = 'flex';
      initializeDashboard();
      if (typeof loadSeoDashboard === 'function') loadSeoDashboard();
    } else {
      errorMsg.style.display = 'block';
    }
  })
  .catch(err => {
    console.error(err);
    alert('Network error connecting to login server.');
  })
  .finally(() => {
    if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, false);
  });
}

function handleAdminLogout() {
  localStorage.removeItem('jnp_admin_token');
  location.reload();
}

// ----------------------------------------------------
// TAB SYSTEM NAVIGATION
// ----------------------------------------------------
function switchAdminTab(tabName, event, subTabName) {
  if (event) event.preventDefault();
  
  // Set link active state
  const links = document.querySelectorAll('.sidebar-link');
  links.forEach(l => {
    const clickAttr = l.getAttribute('onclick') || '';
    if (subTabName) {
      if (clickAttr.includes(`'${subTabName}'`)) {
        l.classList.add('active');
      } else {
        l.classList.remove('active');
      }
    } else {
      if (clickAttr.includes(`'${tabName}'`) && !clickAttr.includes('gallery')) {
        l.classList.add('active');
      } else {
        l.classList.remove('active');
      }
    }
  });

  // Switch display panes
  const sections = document.querySelectorAll('.admin-main .admin-section');
  sections.forEach(sec => {
    if (sec.id === `sec-${tabName}`) {
      sec.classList.add('active');
    } else {
      sec.classList.remove('active');
    }
  });
  
  // Perform actions on tab focus
  if (tabName === 'overview') {
    loadOverviewStats();
  } else if (tabName === 'members') {
    fetchMembers();
  } else if (tabName === 'bookings') {
    fetchBookings();
  } else if (tabName === 'gallery') {
    fetchAdminGallery();
  } else if (tabName === 'services') {
    fetchAdminServices();
  } else if (tabName === 'offers') {
    fetchAdminOffers();
  } else if (tabName === 'analytics') {
    loadAnalyticsCharts();
  } else if (tabName === 'loyalty') {
    fetchLoyaltyData();
  } else if (tabName === 'academy') {
    fetchAcademyData();
    if (subTabName) {
      switchAcademySubTab(subTabName);
    } else {
      switchAcademySubTab('students');
    }
  } else if (tabName === 'hero-banner') {
    fetchMainHeroImage();
  }
  if (window.lucide) window.lucide.createIcons();
}

// ----------------------------------------------------
// MAIN INITIALIZATION
// ----------------------------------------------------
function initializeDashboard() {
  loadOverviewStats();
  fetchSettings();
  fetchMainHeroImage();

  // Auto-refresh active dashboard views every 15 seconds to reflect user side actions
  setInterval(() => {
    const container = document.getElementById('admin-dashboard-container');
    if (container && container.style.display !== 'none') {
      const activeTab = document.querySelector('.admin-main .admin-section.active');
      if (activeTab) {
        if (activeTab.id === 'sec-overview') {
          loadOverviewStats();
        } else if (activeTab.id === 'sec-bookings') {
          fetchBookings();
        } else if (activeTab.id === 'sec-members') {
          fetchMembers();
        } else if (activeTab.id === 'sec-academy') {
          fetchAcademyStudents();
        }
      }
    }
  }, 15000);

  const templatesForm = document.getElementById('loyalty-templates-form');
  if (templatesForm) {
    templatesForm.addEventListener('submit', function(e) {
      e.preventDefault();
      
      const updatedSettings = {
        thankYouTemplate: document.getElementById('template-thankyou').value,
        birthdayTemplate: document.getElementById('template-birthday').value,
        earlyBirthdayTemplate: document.getElementById('template-early-birthday').value,
        reward5pctTemplate: document.getElementById('template-reward-5pct').value,
        welcomeSmsTemplate: document.getElementById('template-welcome').value
      };

      fetch('/api/settings', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(updatedSettings)
      })
      .then(r => r.json())
      .then(data => {
        if (data.success) {
          loyaltySettings = data.settings;
          alert('Templates successfully saved!');
        } else {
          alert('Failed to save templates: ' + data.message);
        }
      })
      .catch(err => {
        console.error('Error saving templates:', err);
        alert('Network error saving templates.');
      });
    });
  }

  // Pre-load Lucide icons inside menus
  setTimeout(() => { if (window.lucide) window.lucide.createIcons(); }, 100);
}

function fetchSettings() {
  return fetch('/api/settings?t=' + Date.now())
    .then(r => r.json())
    .then(settings => {
      loyaltySettings = settings;
      return settings;
    })
    .catch(err => console.error('Failed to load settings:', err));
}

function formatTemplate(templateStr, data) {
  if (!templateStr) return '';
  const displayVisitCount = data.visitCount || 1;
  return templateStr
    .replace(/{Customer Name}/g, data.fullName || '')
    .replace(/{Selected Services}/g, (data.services || []).join(', '))
    .replace(/{Visit Number}/g, displayVisitCount)
    .replace(/{Visit Count}/g, displayVisitCount)
    .replace(/{Discount}/g, data.discountPercent || '5');
}

// ----------------------------------------------------
// TAB 1: OVERVIEW METRICS LOGS
// ----------------------------------------------------
function loadOverviewStats() {
  // Fetch members count, gallery count, active offers count, total bookings
  Promise.all([
    fetch('/api/members?t=' + Date.now()).then(r => r.json()),
    fetch('/api/gallery?t=' + Date.now()).then(r => r.json()),
    fetch('/api/offers?t=' + Date.now()).then(r => r.json()),
    fetch('/api/bookings?t=' + Date.now()).then(r => r.json())
  ])
  .then(([members, gallery, offers, bookings]) => {
    document.getElementById('stat-total-members').textContent = members.length;
    document.getElementById('stat-total-gallery').textContent = gallery.length;
    const todayStr = new Date().toLocaleDateString('en-CA');
    const activeOffersCount = offers.filter(o => o.active && o.expiryDate >= todayStr).length;
    document.getElementById('stat-active-offers').textContent = activeOffersCount;
    
    const totalBookingsEl = document.getElementById('stat-total-bookings');
    if (totalBookingsEl) totalBookingsEl.textContent = bookings.length;

    // Render Recent Members (last 5)
    const recentTable = document.getElementById('recent-members-table').querySelector('tbody');
    recentTable.innerHTML = '';
    const sortedMembers = [...members].sort((a,b) => new Date(b.dateRegistered + 'T' + b.timeRegistered) - new Date(a.dateRegistered + 'T' + a.timeRegistered)).slice(0, 5);
    
    if (sortedMembers.length === 0) {
      recentTable.innerHTML = '<tr><td colspan="5" style="text-align:center; color:var(--text-muted);">No members registered yet.</td></tr>';
    } else {
        sortedMembers.forEach(m => {
          const row = document.createElement('tr');
          row.innerHTML = `
            <td><strong style="color:var(--gold)">${m.id}</strong></td>
            <td>${m.fullName}</td>
            <td>${m.phoneNumber}</td>
            <td>${m.services.map(s => `<span class="service-pill">${s}</span>`).join('')}</td>
            <td class="hide-mobile">${m.dateRegistered}</td>
          `;
          recentTable.appendChild(row);
        });
    }

    // Render Upcoming Birthdays (next 7 days)
    const birthdayList = document.getElementById('upcoming-birthdays-list');
    birthdayList.innerHTML = '';
    
    const now = new Date();
    const upcoming = members.filter(m => {
      if (!m.birthday) return false;
      const bDate = new Date(m.birthday);
      
      // Calculate next birthday timestamp
      const nextBday = new Date(now.getFullYear(), bDate.getMonth(), bDate.getDate());
      if (nextBday < now && nextBday.getDate() !== now.getDate()) {
        nextBday.setFullYear(now.getFullYear() + 1);
      }
      
      const diffTime = nextBday - now;
      const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
      
      return diffDays >= 0 && diffDays <= 7;
    }).slice(0, 5);

    if (upcoming.length === 0) {
      birthdayList.innerHTML = '<li style="color:var(--text-muted); font-size:0.85rem;"><i data-lucide="calendar" style="width:14px; color:#888;"></i> No upcoming birthdays this week.</li>';
    } else {
      upcoming.forEach(m => {
        const bDate = new Date(m.birthday);
        const day = bDate.getDate();
        const monthName = bDate.toLocaleString('default', { month: 'short' });
        
        const li = document.createElement('li');
        li.innerHTML = `<i data-lucide="gift" style="color:var(--gold);"></i> <div><strong>${m.fullName}</strong> (${m.phoneNumber}) <br><span style="font-size:0.75rem; color:var(--text-muted);">Birthday on ${day} ${monthName}</span></div>`;
        birthdayList.appendChild(li);
      });
    }

    if (window.lucide) window.lucide.createIcons();
  })
  .catch(err => console.error('Failed to load overview data:', err));
}

// ----------------------------------------------------
// TAB 2: MEMBERS MANAGEMENT & CSV EXPORT
// ----------------------------------------------------
function fetchMembers() {
  const service = document.getElementById('filter-service').value;
  const month = document.getElementById('filter-birthday-month').value;
  const date = document.getElementById('filter-date').value;
  const search = document.getElementById('search-member-input').value;

  let url = `/api/members?t=${Date.now()}&`;
  if (service) url += `service=${encodeURIComponent(service)}&`;
  if (month) url += `birthdayMonth=${month}&`;
  if (date) url += `date=${date}&`;
  if (search) url += `search=${encodeURIComponent(search)}&`;

  fetch(url)
  .then(res => res.json())
  .then(members => {
    const tableBody = document.getElementById('full-members-table').querySelector('tbody');
    tableBody.innerHTML = '';

    if (members.length === 0) {
      tableBody.innerHTML = '<tr><td colspan="9" style="text-align:center; color:var(--text-muted)">No matching Loyal Club VIP records found.</td></tr>';
      return;
    }

    members.forEach(m => {
      const tr = document.createElement('tr');
      const displayVisits = m.visitCount === 5 ? '5 (Eligible)' : (m.visitCount || 1);
      const visitBadge = `<span class="service-pill" style="background:rgba(212,175,55,0.18); color:var(--gold); border:1px solid rgba(212,175,55,0.4); font-weight:700;">${displayVisits} Visits</span>`;
      tr.innerHTML = `
        <td><strong style="color:var(--gold)">${m.id}</strong></td>
        <td><strong>${m.fullName}</strong></td>
        <td>${m.phoneNumber}</td>
        <td class="hide-mobile">${m.birthday ? m.birthday : '<span style="color:#555">Not Provided</span>'}</td>
        <td>${m.services.map(s => `<span class="service-pill">${s}</span>`).join('')}</td>
        <td>${visitBadge}</td>
        <td class="hide-mobile">${m.dateRegistered}</td>
        <td class="hide-mobile" style="font-size:0.8rem; color:#aaa;">${m.lastSmsSent || 'Pending'}</td>
        <td>
          <div class="action-buttons">
            <button onclick="sendWhatsAppMessage('welcome', { fullName: '${m.fullName.replace(/'/g, "\\'")}', phoneNumber: '${m.phoneNumber}' })" class="action-btn" title="Send Welcome Note" style="background:rgba(212,175,55,0.1); border-color:var(--gold); color:var(--gold);"><i data-lucide="message-square" style="width:14px"></i></button>
            <button onclick="openLogVisitModal('${m.id}', '${m.fullName.replace(/'/g, "\\'")}')" class="action-btn" title="Log Visit" style="background:rgba(40,167,69,0.1); border-color:#28a745; color:#28a745;"><i data-lucide="plus-circle" style="width:14px"></i></button>
            <button onclick="openEditMemberModal('${m.id}')" class="action-btn btn-edit" title="Edit Profile"><i data-lucide="edit-2" style="width:14px"></i></button>
            <button onclick="deleteMember('${m.id}')" class="action-btn btn-delete" title="Delete Profile"><i data-lucide="trash-2" style="width:14px"></i></button>
          </div>
        </td>
      `;
      tableBody.appendChild(tr);
    });

    if (window.lucide) window.lucide.createIcons();
  })
  .catch(err => console.error(err));
}

function clearMemberFilters() {
  document.getElementById('filter-service').value = '';
  document.getElementById('filter-birthday-month').value = '';
  document.getElementById('filter-date').value = '';
  document.getElementById('search-member-input').value = '';
  fetchMembers();
}

function openAddMemberModal() {
  document.getElementById('modal-member-title').textContent = 'Add Loyal Club VIP';
  document.getElementById('modal-member-id').value = '';
  document.getElementById('modal-member-form').reset();
  openModal('modal-member');
}

function openEditMemberModal(id) {
  fetch(`/api/members?t=${Date.now()}`)
  .then(res => res.json())
  .then(members => {
    const member = members.find(m => m.id === id);
    if (!member) return;

    document.getElementById('modal-member-title').textContent = 'Modify Loyal Club Profile';
    document.getElementById('modal-member-id').value = member.id;
    document.getElementById('member-fullname').value = member.fullName;
    document.getElementById('member-phone').value = member.phoneNumber;
    document.getElementById('member-birthday').value = member.birthday || '';

    // Check boxes
    const checkboxes = document.getElementsByName('member-services');
    checkboxes.forEach(box => {
      box.checked = member.services.includes(box.value);
    });

    openModal('modal-member');
  });
}

function handleSaveMember(event) {
  event.preventDefault();
  const id = document.getElementById('modal-member-id').value;
  const fullName = document.getElementById('member-fullname').value;
  const phoneNumber = document.getElementById('member-phone').value;
  const birthday = document.getElementById('member-birthday').value;

  const checkboxes = document.getElementsByName('member-services');
  const services = [];
  checkboxes.forEach(box => {
    if (box.checked) services.push(box.value);
  });

  if (services.length === 0) {
    alert('Please select at least one service category.');
    return;
  }

  const payload = { fullName, phoneNumber, birthday, services };
  const method = id ? 'PUT' : 'POST';
  const url = id ? `/api/members/${id}` : '/api/members';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      closeModal('modal-member');
      fetchMembers();
      loadOverviewStats();
    } else {
      alert('Error saving profile: ' + data.message);
    }
  })
  .catch(err => console.error(err));
}

function deleteMember(id) {
  showDeleteConfirmation(
    'Delete VIP Profile?',
    `Are you sure you want to permanently remove customer ${id} from Loyal Club database?`,
    function() {
      fetch(`/api/members/${id}`, { method: 'DELETE' })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          fetchMembers();
          loadOverviewStats();
        } else {
          alert('Error deleting: ' + data.message);
        }
      })
      .catch(err => console.error(err));
    }
  );
}

// Client-Side CSV / Excel Exporter tool
function exportTableToCSV(filename) {
  fetch('/api/members?t=' + Date.now())
  .then(res => res.json())
  .then(members => {
    let csv = 'ID,Full Name,WhatsApp Number,Birthday,Registered Services,Date Joined,Time Joined,Last SMS,Membership Status\n';
    
    members.forEach(m => {
      const servicesStr = `"${m.services.join(', ')}"`;
      csv += `${m.id},"${m.fullName}",${m.phoneNumber},${m.birthday || ''},${servicesStr},${m.dateRegistered},${m.timeRegistered},"${m.lastSmsSent || ''}",${m.membershipStatus}\n`;
    });

    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    link.setAttribute('href', url);
    link.setAttribute('download', `joes-nails-bar-${filename}-${new Date().toISOString().split('T')[0]}.csv`);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  })
  .catch(err => console.error(err));
}

// ----------------------------------------------------
// TAB 3: BOOKINGS MANAGER & DAY SCHEDULER
// ----------------------------------------------------
function filterBookingsToday() {
  const todayStr = new Date().toLocaleDateString('en-CA');
  const dateInput = document.getElementById('filter-booking-date');
  if (dateInput) dateInput.value = todayStr;
  fetchBookings();
}

function filterBookingsTomorrow() {
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  const tomorrowStr = tomorrow.toLocaleDateString('en-CA');
  const dateInput = document.getElementById('filter-booking-date');
  if (dateInput) dateInput.value = tomorrowStr;
  fetchBookings();
}

function fetchBookings() {
  const status = document.getElementById('filter-booking-status').value;
  const date = document.getElementById('filter-booking-date').value;
  const search = document.getElementById('search-booking-input').value;

  fetch('/api/bookings?t=' + Date.now())
  .then(res => res.json())
  .then(bookings => {
    let filtered = [...bookings];

    if (status) {
      filtered = filtered.filter(b => b.status === status);
    }
    if (date) {
      filtered = filtered.filter(b => (b.bookingDate && b.bookingDate.startsWith(date)));
    }
    if (search) {
      const q = search.toLowerCase();
      filtered = filtered.filter(b => b.fullName.toLowerCase().includes(q) || b.phoneNumber.includes(q));
    }

    // Update Individual Day Banner Stats
    const bannerTitle = document.getElementById('booking-day-title');
    const totalEl = document.getElementById('day-stat-total');
    const pendingEl = document.getElementById('day-stat-pending');
    const confirmedEl = document.getElementById('day-stat-confirmed');

    if (bannerTitle) {
      if (date) {
        bannerTitle.textContent = `Schedule for ${date}`;
      } else {
        bannerTitle.textContent = `All Scheduled Appointments (${bookings.length} Total)`;
      }
    }

    if (totalEl) totalEl.textContent = filtered.length;
    if (pendingEl) pendingEl.textContent = filtered.filter(b => b.status === 'Pending').length;
    if (confirmedEl) confirmedEl.textContent = filtered.filter(b => b.status === 'Confirmed').length;

    const tableBody = document.getElementById('bookings-table').querySelector('tbody');
    tableBody.innerHTML = '';

    if (filtered.length === 0) {
      tableBody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:var(--text-muted); padding:30px;">No bookings found for the selected criteria.</td></tr>';
      return;
    }

    filtered.forEach(b => {
      const tr = document.createElement('tr');
      
      let dateDisplay = b.bookingDate;
      if (b.bookingDate && b.bookingDate.includes('T')) {
        const parts = b.bookingDate.split('T');
        dateDisplay = `${parts[0]} (${b.slot || parts[1].substring(0, 5)})`;
      } else if (b.slot) {
        dateDisplay = `${b.bookingDate} (${b.slot})`;
      }

      const createdDisplay = b.createdDate ? new Date(b.createdDate).toLocaleDateString() : 'Direct';
      
      tr.innerHTML = `
        <td><strong style="color:var(--gold)">${b.id}</strong></td>
        <td><strong>${b.fullName}</strong></td>
        <td>${b.phoneNumber}</td>
        <td><strong style="color:var(--white);">${dateDisplay}</strong></td>
        <td><span class="status-badge ${b.status === 'Confirmed' ? 'status-active' : b.status === 'Cancelled' ? 'status-inactive' : 'status-pending'}">${b.status}</span></td>
        <td>${createdDisplay}</td>
        <td>
          <div class="action-buttons">
            <button onclick="updateBookingStatus('${b.id}', 'Confirmed')" class="action-btn" title="Confirm Booking" style="background:rgba(40,167,69,0.1); border-color:#28a745; color:#28a745;"><i data-lucide="check" style="width:14px"></i></button>
            <button onclick="updateBookingStatus('${b.id}', 'Cancelled')" class="action-btn" title="Cancel Booking" style="background:rgba(220,53,69,0.1); border-color:#dc3545; color:#dc3545;"><i data-lucide="x" style="width:14px"></i></button>
            <button onclick="sendWhatsAppMessage('booking-confirm', { fullName: '${b.fullName.replace(/'/g, "\\'")}', phoneNumber: '${b.phoneNumber}', bookingDate: '${b.bookingDate}' })" class="action-btn" title="Chat on WhatsApp" style="background:rgba(37,211,102,0.1); border-color:#25d366; color:#25d366;"><i data-lucide="message-square" style="width:14px"></i></button>
            <button onclick="deleteBooking('${b.id}')" class="action-btn btn-delete" title="Delete Record"><i data-lucide="trash-2" style="width:14px"></i></button>
          </div>
        </td>
      `;
      tableBody.appendChild(tr);
    });

    if (window.lucide) window.lucide.createIcons();
  })
  .catch(err => console.error(err));
}

function clearBookingFilters() {
  document.getElementById('filter-booking-status').value = '';
  document.getElementById('filter-booking-date').value = '';
  document.getElementById('search-booking-input').value = '';
  fetchBookings();
}

function updateBookingStatus(id, status) {
  fetch(`/api/bookings/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status })
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      alert(`Booking status successfully updated to ${status}!`);
      if (status === 'Confirmed') {
        sendWhatsAppMessage('booking-confirm', data.booking);
      } else if (status === 'Cancelled') {
        sendWhatsAppMessage('booking-cancel', data.booking);
      }
      fetchBookings();
      loadOverviewStats();
    } else {
      alert('Error updating status: ' + data.message);
    }
  })
  .catch(err => console.error(err));
}

function deleteBooking(id) {
  showDeleteConfirmation(
    'Delete Booking Record?',
    `Are you sure you want to delete booking ${id}?`,
    function() {
      fetch(`/api/bookings/${id}`, { method: 'DELETE' })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          fetchBookings();
          loadOverviewStats();
        } else {
          alert('Error deleting: ' + data.message);
        }
      })
      .catch(err => console.error(err));
    }
  );
}

// ----------------------------------------------------
// TAB 4: GALLERY PORTFOLIO MANAGEMENT
// ----------------------------------------------------
function fetchAdminGallery() {
  fetch('/api/gallery?t=' + Date.now())
  .then(res => res.json())
  .then(photos => {
    // Show newest first
    photos.reverse();
    const grid = document.getElementById('admin-gallery-grid');
    grid.innerHTML = '';

    photos.forEach(item => {
      const card = document.createElement('div');
      card.className = 'gallery-card';
      card.style.height = '340px';
      card.innerHTML = `
        <img src="${item.image}" alt="${item.service}">
        <div style="background:var(--dark-surface); padding:15px; position:absolute; bottom:0; left:0; width:100%; border-top:1px solid rgba(255,255,255,0.05);">
          <span style="font-size:0.7rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; display:block;">${item.category}</span>
          <strong style="color:var(--white); font-size:1rem; display:block; margin-bottom:5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${item.service}">${item.service}</strong>
          <span style="font-family:var(--font-serif); font-size:1.1rem; color:var(--white); font-weight:700; display:block; margin-bottom:10px;">KSh ${item.price.toLocaleString()}</span>
          <div class="action-buttons">
            <button onclick="openEditGalleryModal('${item.id}')" class="btn btn-dark" style="padding:6px 12px; font-size:0.75rem; flex:1;"><i data-lucide="edit-2" style="width:12px; display:inline-block; vertical-align:-1px;"></i> Edit</button>
            <button onclick="deleteGalleryItem('${item.id}')" class="btn btn-outline" style="padding:6px 12px; font-size:0.75rem; flex:1; border-color:#dc3545; color:#dc3545;"><i data-lucide="trash-2" style="width:12px; display:inline-block; vertical-align:-1px;"></i> Delete</button>
          </div>
        </div>
      `;
      grid.appendChild(card);
    });

    if (window.lucide) window.lucide.createIcons();
  });
}

function handleGalleryFileSelected(input) {
  if (!input || !input.files || !input.files[0]) return;
  const file = input.files[0];
  const reader = new FileReader();
  reader.onload = function(evt) {
    const previewImg = document.getElementById('gallery-image-preview');
    const previewContainer = document.getElementById('gallery-image-preview-container');
    if (previewImg) previewImg.src = evt.target.result;
    if (previewContainer) previewContainer.style.display = 'block';
    if (window.lucide) window.lucide.createIcons();
  };
  reader.readAsDataURL(file);
}

function updateGalleryPreviewFromUrl(url) {
  const previewImg = document.getElementById('gallery-image-preview');
  const previewContainer = document.getElementById('gallery-image-preview-container');
  if (url && url.trim() !== '') {
    if (previewImg) previewImg.src = url;
    if (previewContainer) previewContainer.style.display = 'block';
  } else {
    const fileInput = document.getElementById('gallery-image-file');
    if (!fileInput || !fileInput.files || !fileInput.files[0]) {
      if (previewContainer) previewContainer.style.display = 'none';
    }
  }
}

function removeGalleryImagePreview() {
  const fileInput = document.getElementById('gallery-image-file');
  const imageUrlInput = document.getElementById('gallery-image-url');
  const previewImg = document.getElementById('gallery-image-preview');
  const previewContainer = document.getElementById('gallery-image-preview-container');

  if (fileInput) fileInput.value = '';
  if (imageUrlInput) imageUrlInput.value = '';
  if (previewImg) previewImg.src = '';
  if (previewContainer) previewContainer.style.display = 'none';
}

function openAddPhotoModal() {
  document.getElementById('modal-gallery-title').textContent = 'Add Design Portfolio Work';
  document.getElementById('modal-gallery-id').value = '';
  document.getElementById('modal-gallery-form').reset();
  removeGalleryImagePreview();
  openModal('modal-gallery');
}

function openEditGalleryModal(id) {
  fetch('/api/gallery?t=' + Date.now())
  .then(res => res.json())
  .then(photos => {
    const item = photos.find(p => p.id === id);
    if (!item) return;

    document.getElementById('modal-gallery-title').textContent = 'Edit Portfolio Details';
    document.getElementById('modal-gallery-id').value = item.id;
    document.getElementById('gallery-service').value = item.service;
    document.getElementById('gallery-price').value = item.price;
    document.getElementById('gallery-category').value = item.category;
    document.getElementById('gallery-description').value = item.description || '';
    
    document.getElementById('gallery-image-file').value = '';
    document.getElementById('gallery-image-url').value = item.image || '';
    
    const previewImg = document.getElementById('gallery-image-preview');
    const previewContainer = document.getElementById('gallery-image-preview-container');

    if (item.image) {
      if (previewImg) previewImg.src = item.image;
      if (previewContainer) previewContainer.style.display = 'block';
    } else {
      if (previewContainer) previewContainer.style.display = 'none';
    }

    if (window.lucide) window.lucide.createIcons();

    openModal('modal-gallery');
  });
}

function handleSaveGallery(event) {
  event.preventDefault();
  const id = document.getElementById('modal-gallery-id').value;
  const service = document.getElementById('gallery-service').value;
  const price = document.getElementById('gallery-price').value;
  const category = document.getElementById('gallery-category').value;
  const imageUrl = document.getElementById('gallery-image-url').value;
  const description = document.getElementById('gallery-description').value;

  const fileInput = document.getElementById('gallery-image-file');
  const file = fileInput ? fileInput.files[0] : null;

  const saveGalleryWithPayload = (payload) => {
    const method = id ? 'PUT' : 'POST';
    const url = id ? `/api/gallery/${id}` : '/api/gallery';

    fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-gallery');
        fetchAdminGallery();
        loadOverviewStats();
      } else {
        alert('Error saving photo: ' + data.message);
      }
    })
    .catch(err => console.error(err));
  };

  const payload = { service, price, category, description };

  if (file) {
    const reader = new FileReader();
    reader.onload = function(evt) {
      payload.imageFile = evt.target.result;
      payload.image = '';
      saveGalleryWithPayload(payload);
    };
    reader.readAsDataURL(file);
  } else {
    payload.image = imageUrl;
    if (!imageUrl) {
      alert('Please select or upload an image file from your device.');
      return;
    }
    saveGalleryWithPayload(payload);
  }
}

let pendingDeleteAction = null;

function showDeleteConfirmation(title, message, onConfirmCallback) {
  const titleEl = document.getElementById('confirm-delete-title');
  const msgEl = document.getElementById('confirm-delete-message');
  if (titleEl) titleEl.textContent = title || 'Confirm Delete';
  if (msgEl) msgEl.textContent = message || 'This item will be permanently removed.';
  
  pendingDeleteAction = onConfirmCallback;
  
  const confirmBtn = document.getElementById('confirm-delete-btn');
  if (confirmBtn) {
    confirmBtn.onclick = function() {
      if (pendingDeleteAction) pendingDeleteAction();
      closeModal('modal-confirm-delete');
    };
  }
  
  if (window.lucide) window.lucide.createIcons();
  openModal('modal-confirm-delete');
}

function deleteGalleryItem(id) {
  showDeleteConfirmation(
    'Remove Photo Design?',
    'This photo design will be permanently deleted from your gallery portfolio and website sliders.',
    function() {
      fetch(`/api/gallery/${id}`, { method: 'DELETE' })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          fetchAdminGallery();
          loadOverviewStats();
        } else {
          alert('Error deleting: ' + data.message);
        }
      })
      .catch(err => console.error(err));
    }
  );
}

// ----------------------------------------------------
// TAB: PREMIUM SERVICES SHOWCASE MANAGEMENT
// ----------------------------------------------------
function fetchAdminServices() {
  fetch('/api/services?t=' + Date.now())
  .then(res => res.json())
  .then(services => {
    const grid = document.getElementById('admin-services-grid');
    if (!grid) return;
    grid.innerHTML = '';

    if (services.length === 0) {
      grid.innerHTML = '<div style="grid-column: 1/-1; text-align:center; padding:30px; color:var(--text-muted)">No services found. Click "Add New Service" to create one.</div>';
      return;
    }

    services.forEach(item => {
      const card = document.createElement('div');
      card.className = 'gallery-card';
      card.style.height = '340px';
      card.innerHTML = `
        <img src="${item.image || 'https://images.unsplash.com/photo-1604654894610-df63bc536371?q=80&w=600&auto=format&fit=crop'}" alt="${item.title}">
        <div style="background:var(--dark-surface); padding:15px; position:absolute; bottom:0; left:0; width:100%; border-top:1px solid rgba(255,255,255,0.05);">
          <span style="font-size:0.7rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; display:block;">${item.category}</span>
          <strong style="color:var(--white); font-size:1rem; display:block; margin-bottom:5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;" title="${item.title}">${item.title}</strong>
          <p style="font-size:0.75rem; color:var(--text-muted); margin-bottom:10px; height:32px; overflow:hidden; text-overflow:ellipsis;">${item.description || ''}</p>
          <div class="action-buttons">
            <button onclick="openEditServiceModal('${item.id}')" class="btn btn-dark" style="padding:6px 12px; font-size:0.75rem; flex:1;"><i data-lucide="edit-2" style="width:12px; display:inline-block; vertical-align:-1px;"></i> Edit</button>
            <button onclick="deleteServiceItem('${item.id}')" class="btn btn-outline" style="padding:6px 12px; font-size:0.75rem; flex:1; border-color:#dc3545; color:#dc3545;"><i data-lucide="trash-2" style="width:12px; display:inline-block; vertical-align:-1px;"></i> Delete</button>
          </div>
        </div>
      `;
      grid.appendChild(card);
    });

    if (window.lucide) window.lucide.createIcons();
  })
  .catch(err => console.error(err));
}

function triggerServiceFileInput() {
  const fileInput = document.getElementById('service-image-file');
  if (fileInput) fileInput.click();
}

function handleServiceFileSelected(input) {
  if (!input || !input.files || !input.files[0]) return;
  const file = input.files[0];
  const reader = new FileReader();
  reader.onload = function(evt) {
    const previewImg = document.getElementById('service-image-preview');
    const previewContainer = document.getElementById('service-image-preview-container');
    if (previewImg) previewImg.src = evt.target.result;
    if (previewContainer) previewContainer.style.display = 'block';
    if (window.lucide) window.lucide.createIcons();
  };
  reader.readAsDataURL(file);
}

function updateServicePreviewFromUrl(url) {
  const previewImg = document.getElementById('service-image-preview');
  const previewContainer = document.getElementById('service-image-preview-container');
  if (url && url.trim() !== '') {
    if (previewImg) previewImg.src = url;
    if (previewContainer) previewContainer.style.display = 'block';
  } else {
    const fileInput = document.getElementById('service-image-file');
    if (!fileInput || !fileInput.files || !fileInput.files[0]) {
      if (previewContainer) previewContainer.style.display = 'none';
    }
  }
}

function removeServiceImagePreview() {
  const fileInput = document.getElementById('service-image-file');
  const imageUrlInput = document.getElementById('service-image-url');
  const previewImg = document.getElementById('service-image-preview');
  const previewContainer = document.getElementById('service-image-preview-container');

  if (fileInput) fileInput.value = '';
  if (imageUrlInput) imageUrlInput.value = '';
  if (previewImg) previewImg.src = '';
  if (previewContainer) previewContainer.style.display = 'none';
}

function openAddServiceModal() {
  document.getElementById('modal-service-title').textContent = 'Add Premium Service';
  document.getElementById('modal-service-id').value = '';
  document.getElementById('modal-service-form').reset();
  removeServiceImagePreview();
  openModal('modal-service');
}

function openEditServiceModal(id) {
  fetch('/api/services?t=' + Date.now())
  .then(res => res.json())
  .then(services => {
    const item = services.find(s => s.id === id);
    if (!item) return;

    document.getElementById('modal-service-title').textContent = 'Edit Premium Service & Photo';
    document.getElementById('modal-service-id').value = item.id;
    document.getElementById('service-title').value = item.title;
    document.getElementById('service-category').value = item.category;
    document.getElementById('service-description').value = item.description || '';
    
    document.getElementById('service-image-file').value = '';
    document.getElementById('service-image-url').value = item.image || '';
    
    const previewImg = document.getElementById('service-image-preview');
    const previewContainer = document.getElementById('service-image-preview-container');

    if (item.image) {
      if (previewImg) previewImg.src = item.image;
      if (previewContainer) previewContainer.style.display = 'block';
    } else {
      if (previewContainer) previewContainer.style.display = 'none';
    }

    if (window.lucide) window.lucide.createIcons();

    openModal('modal-service');
  });
}

function handleSaveService(event) {
  event.preventDefault();
  const id = document.getElementById('modal-service-id').value;
  const title = document.getElementById('service-title').value;
  const category = document.getElementById('service-category').value;
  const description = document.getElementById('service-description').value;
  const imageUrl = document.getElementById('service-image-url').value;

  const fileInput = document.getElementById('service-image-file');
  const file = fileInput ? fileInput.files[0] : null;

  const saveServiceWithPayload = (payload) => {
    const method = id ? 'PUT' : 'POST';
    const url = id ? `/api/services/${id}` : '/api/services';

    const btn = event.target.querySelector('button[type="submit"]');
    const origBtnText = btn ? btn.innerHTML : '';
    if (btn) {
      btn.disabled = true;
      btn.textContent = 'Saving Service...';
    }

    fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origBtnText;
      }
      if (data.success || data.id || data.service) {
        closeModal('modal-service');
        alert(id ? 'Service updated successfully!' : 'Service added successfully!');
        fetchAdminServices();
      } else {
        alert('Error saving service: ' + (data.message || data.error || 'Unknown error'));
      }
    })
    .catch(err => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origBtnText;
      }
      console.error(err);
      alert('Network error saving service.');
    });
  };

  const payload = { title, category, description };

  if (file) {
    const reader = new FileReader();
    reader.onload = function(evt) {
      payload.imageFile = evt.target.result;
      payload.image = '';
      saveServiceWithPayload(payload);
    };
    reader.readAsDataURL(file);
  } else {
    payload.image = imageUrl;
    if (!imageUrl) {
      alert('Please select or upload a feature picture for this service.');
      return;
    }
    saveServiceWithPayload(payload);
  }
}

function deleteServiceItem(id) {
  showDeleteConfirmation(
    'Delete Premium Service?',
    'This service card and its photo will be permanently deleted from the client website homepage.',
    function() {
      fetch(`/api/services/${id}`, { method: 'DELETE' })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          fetchAdminServices();
        } else {
          alert('Error deleting: ' + data.message);
        }
      })
      .catch(err => console.error(err));
    }
  );
}

// ----------------------------------------------------
// TAB 5: OFFERS & DISCOUNTS SCHEDULER
// ----------------------------------------------------
function fetchAdminOffers() {
  fetch('/api/offers?t=' + Date.now())
  .then(res => res.json())
  .then(offers => {
    // Show newest first
    offers.reverse();
    const grid = document.getElementById('admin-offers-grid');
    grid.innerHTML = '';

    offers.forEach(o => {
      const card = document.createElement('div');
      card.className = 'gallery-card';
      card.style.height = '320px';
      card.style.cursor = 'default';
      card.innerHTML = `
        <div style="background:var(--dark-card); height:100%; border:1px solid rgba(255,255,255,0.05); border-radius:12px; padding:25px; display:flex; flex-direction:column; justify-content:space-between; position:relative;">
          <div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:15px;">
              <span class="offer-badge" style="margin:0;">${o.discountPercent}% OFF</span>
              <span class="status-badge ${o.active ? 'status-active' : 'status-inactive'}">${o.active ? 'Active' : 'Paused'}</span>
            </div>
            <h3 style="color:var(--white); font-family:var(--font-sans); font-size:1.15rem; margin-bottom:8px;">${o.title}</h3>
            <p style="font-size:0.82rem; color:var(--text-muted); line-height:1.4;">${o.description || 'Exclusive Loyal Club coupon.'}</p>
          </div>
          <div>
            <div style="font-size:0.75rem; color:var(--text-muted); margin-bottom:15px;"><i data-lucide="calendar" style="width:12px; display:inline-block; vertical-align:-1px; margin-right:4px;"></i> Expires: <strong>${o.expiryDate}</strong></div>
            <div class="action-buttons">
              <button onclick="openEditOfferModal('${o.id}')" class="btn btn-dark" style="padding:6px 12px; font-size:0.75rem; flex:1;"><i data-lucide="edit-2" style="width:12px; display:inline-block; vertical-align:-1px;"></i> Edit</button>
              <button onclick="deleteOffer('${o.id}')" class="btn btn-outline" style="padding:6px 12px; font-size:0.75rem; flex:1; border-color:#dc3545; color:#dc3545;"><i data-lucide="trash-2" style="width:12px; display:inline-block; vertical-align:-1px;"></i> Delete</button>
            </div>
          </div>
        </div>
      `;
      grid.appendChild(card);
    });

    if (window.lucide) window.lucide.createIcons();
  });
}

function openAddOfferModal() {
  document.getElementById('modal-offer-title').textContent = 'Create Discount Campaign Offer';
  document.getElementById('modal-offer-id').value = '';
  document.getElementById('modal-offer-form').reset();
  document.getElementById('offer-active').checked = true;
  openModal('modal-offer');
}

function openEditOfferModal(id) {
  fetch('/api/offers?t=' + Date.now())
  .then(res => res.json())
  .then(offers => {
    const offer = offers.find(o => o.id === id);
    if (!offer) return;

    document.getElementById('modal-offer-title').textContent = 'Edit Discount Offer';
    document.getElementById('modal-offer-id').value = offer.id;
    document.getElementById('offer-title').value = offer.title;
    document.getElementById('offer-percent').value = offer.discountPercent;
    document.getElementById('offer-expiry').value = offer.expiryDate;
    document.getElementById('offer-desc').value = offer.description || '';
    document.getElementById('offer-active').checked = offer.active;

    openModal('modal-offer');
  });
}

function handleSaveOffer(event) {
  event.preventDefault();
  const id = document.getElementById('modal-offer-id').value;
  const title = document.getElementById('offer-title').value;
  const discountPercent = document.getElementById('offer-percent').value;
  const expiryDate = document.getElementById('offer-expiry').value;
  const description = document.getElementById('offer-desc').value;
  const active = document.getElementById('offer-active').checked;

  const payload = { title, discountPercent, expiryDate, description, active };
  const method = id ? 'PUT' : 'POST';
  const url = id ? `/api/offers/${id}` : '/api/offers';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      closeModal('modal-offer');
      fetchAdminOffers();
      loadOverviewStats();
    } else {
      alert('Error saving offer: ' + data.message);
    }
  })
  .catch(err => console.error(err));
}

function deleteOffer(id) {
  showDeleteConfirmation(
    'Delete Campaign Offer?',
    'Are you sure you want to permanently delete this promotional discount campaign from the database?',
    function() {
      fetch(`/api/offers/${id}`, { method: 'DELETE' })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          fetchAdminOffers();
          loadOverviewStats();
        } else {
          alert('Error deleting offer: ' + data.message);
        }
      })
      .catch(err => console.error(err));
    }
  );
}

// ----------------------------------------------------
// TAB 6: BUSINESS DEMAND ANALYTICS
// ----------------------------------------------------
function loadAnalyticsCharts() {
  Promise.all([
    fetch('/api/members?t=' + Date.now()).then(r => r.json()),
    fetch('/api/sms-logs?t=' + Date.now()).then(r => r.json())
  ])
  .then(([members, logs]) => {
    // 1. Service popularity analytics
    const serviceCounts = { Nails: 0, Eyelashes: 0, Eyebrows: 0, Facials: 0, Makeup: 0, Piercing: 0 };
    members.forEach(m => {
      m.services.forEach(s => {
        if (serviceCounts[s] !== undefined) serviceCounts[s]++;
      });
    });

    const servicesLabels = Object.keys(serviceCounts);
    const servicesData = Object.values(serviceCounts);

    // Destroy existing Chart instances if any
    if (chartPopularServices) chartPopularServices.destroy();
    const ctxServices = document.getElementById('chart-popular-services').getContext('2d');
    chartPopularServices = new Chart(ctxServices, {
      type: 'bar',
      data: {
        labels: servicesLabels,
        datasets: [{
          label: 'Number of VIP Customers Subscribed',
          data: servicesData,
          backgroundColor: 'rgba(212, 175, 55, 0.6)',
          borderColor: 'rgba(212, 175, 55, 1)',
          borderWidth: 1.5
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            ticks: { color: '#888' },
            grid: { color: 'rgba(255,255,255,0.05)' }
          },
          x: {
            ticks: { color: '#888' },
            grid: { display: false }
          }
        },
        plugins: {
          legend: { labels: { color: '#fff' } }
        }
      }
    });

    // 2. Cumulative Growth Chart
    // Sort registrations by date
    const growthMap = {};
    members.forEach(m => {
      if (m.dateRegistered) {
        growthMap[m.dateRegistered] = (growthMap[m.dateRegistered] || 0) + 1;
      }
    });

    const dates = Object.keys(growthMap).sort();
    let cumulative = 0;
    const growthData = dates.map(d => {
      cumulative += growthMap[d];
      return cumulative;
    });

    if (chartCustomerGrowth) chartCustomerGrowth.destroy();
    const ctxGrowth = document.getElementById('chart-customer-growth').getContext('2d');
    chartCustomerGrowth = new Chart(ctxGrowth, {
      type: 'line',
      data: {
        labels: dates.map(d => new Date(d).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })),
        datasets: [{
          label: 'Total VIP Loyalty Customers',
          data: growthData,
          borderColor: '#FFB7C5',
          backgroundColor: 'rgba(255, 183, 197, 0.1)',
          fill: true,
          tension: 0.3,
          borderWidth: 2
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            ticks: { color: '#888' },
            grid: { color: 'rgba(255,255,255,0.05)' }
          },
          x: {
            ticks: { color: '#888' },
            grid: { display: false }
          }
        },
        plugins: {
          legend: { labels: { color: '#fff' } }
        }
      }
    });

    // 3. SMS Performance Metrics
    const smsCounts = { 'Welcome SMS': 0, 'Early Birthday SMS': 0, 'Birthday Greeting SMS': 0, '21-Day Reminder SMS': 0, 'Broadcasts/Other': 0 };
    logs.forEach(l => {
      if (smsCounts[l.campaign] !== undefined) {
        smsCounts[l.campaign]++;
      } else {
        smsCounts['Broadcasts/Other']++;
      }
    });

    if (chartSmsPerformance) chartSmsPerformance.destroy();
    const ctxSms = document.getElementById('chart-sms-performance').getContext('2d');
    chartSmsPerformance = new Chart(ctxSms, {
      type: 'doughnut',
      data: {
        labels: Object.keys(smsCounts),
        datasets: [{
          data: Object.values(smsCounts),
          backgroundColor: [
            'rgba(212, 175, 55, 0.7)',
            'rgba(255, 183, 197, 0.7)',
            'rgba(40, 167, 69, 0.7)',
            'rgba(0, 123, 255, 0.7)',
            'rgba(108, 117, 125, 0.7)'
          ],
          borderWidth: 0
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: 'right',
            labels: { color: '#fff' }
          }
        }
      }
    });
  });
}

// ----------------------------------------------------
// TAB 7: SETTINGS & MANUAL CAMPAIGN TESTING AUTOMATION
// ----------------------------------------------------
// ----------------------------------------------------
// TAB 7: LOYALTY MESSAGING CENTER & WHATSAPP INTEGRATION
// ----------------------------------------------------
let currentLoyaltySubTab = 'visits';

function switchLoyaltySubTab(subTab, event) {
  if (event) event.preventDefault();
  currentLoyaltySubTab = subTab;
  
  // Set tab buttons active state
  const buttons = document.querySelectorAll('.loyalty-tabs-nav .filter-btn');
  buttons.forEach(btn => {
    if (btn.id === `subtab-btn-${subTab}`) {
      btn.classList.add('active');
    } else {
      btn.classList.remove('active');
    }
  });

  // Toggle sections
  const sections = document.querySelectorAll('.loyalty-sub-section');
  sections.forEach(sec => {
    if (sec.id === `sub-sec-${subTab}`) {
      sec.style.display = 'block';
    } else {
      sec.style.display = 'none';
    }
  });
}

function fetchLoyaltyData() {
  const today = new Date();
  const todayStr = today.getFullYear() + '-' + String(today.getMonth() + 1).padStart(2, '0') + '-' + String(today.getDate()).padStart(2, '0');

  Promise.all([
    fetch('/api/members?t=' + Date.now()).then(r => r.json()),
    fetch(`/api/visits?date=${todayStr}&t=${Date.now()}`).then(r => r.json()),
    fetch('/api/settings?t=' + Date.now()).then(r => r.json())
  ])
  .then(([members, visits, settings]) => {
    loyaltySettings = settings;

    // 1. Render Today's Visits Table
    const visitsBody = document.getElementById('loyalty-visits-table').querySelector('tbody');
    visitsBody.innerHTML = '';
    if (visits.length === 0) {
      visitsBody.innerHTML = '<tr><td colspan="6" style="text-align:center; color:var(--text-muted);">No check-in visits logged today.</td></tr>';
    } else {
      visits.forEach(v => {
        const member = members.find(m => m.id === v.memberId) || {};
        const count = member.visitCount || 1;
        const displayCount = member.visitCount === 5 ? '5 (Eligible)' : (member.visitCount || 1);
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td>${v.time}</td>
          <td><strong>${v.fullName}</strong></td>
          <td>${v.phoneNumber}</td>
          <td>${v.services.map(s => `<span class="service-pill">${s}</span>`).join('')}</td>
          <td>Visit #${displayCount}</td>
          <td>
            <button onclick="sendWhatsAppNote('${v.fullName.replace(/'/g, "\\'")}', '${v.phoneNumber}', '${v.services.join(',')}', ${count})" class="btn btn-gold" style="padding:6px 12px; font-size:0.75rem;">
              <i data-lucide="message-square" style="width:12px; display:inline-block; vertical-align:-2px; margin-right:4px;"></i> Send Thank You Note
            </button>
          </td>
        `;
        visitsBody.appendChild(tr);
      });
    }

    // 2. Render Today's Birthdays
    const birthdaysBody = document.getElementById('loyalty-birthdays-today-table').querySelector('tbody');
    birthdaysBody.innerHTML = '';
    const bdaysToday = members.filter(m => {
      if (!m.birthday) return false;
      const bDate = new Date(m.birthday);
      return (bDate.getMonth() + 1) === (today.getMonth() + 1) && bDate.getDate() === today.getDate();
    });

    if (bdaysToday.length === 0) {
      birthdaysBody.innerHTML = '<tr><td colspan="5" style="text-align:center; color:var(--text-muted)">No member birthdays today.</td></tr>';
    } else {
      bdaysToday.forEach(m => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong style="color:var(--gold)">${m.id}</strong></td>
          <td><strong>${m.fullName}</strong></td>
          <td>${m.phoneNumber}</td>
          <td>${m.birthday}</td>
          <td>
            <button onclick="sendWhatsAppBirthday('${m.fullName.replace(/'/g, "\\'")}', '${m.phoneNumber}')" class="btn btn-gold" style="padding:6px 12px; font-size:0.75rem;">
              <i data-lucide="gift" style="width:12px; display:inline-block; vertical-align:-2px; margin-right:4px;"></i> Send Birthday Wish
            </button>
          </td>
        `;
        birthdaysBody.appendChild(tr);
      });
    }

    // 3. Render Tomorrow's Birthdays (Early wishes)
    const birthdaysTomorrowBody = document.getElementById('loyalty-birthdays-tomorrow-table').querySelector('tbody');
    birthdaysTomorrowBody.innerHTML = '';
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const bdaysTomorrow = members.filter(m => {
      if (!m.birthday) return false;
      const bDate = new Date(m.birthday);
      return (bDate.getMonth() + 1) === (tomorrow.getMonth() + 1) && bDate.getDate() === tomorrow.getDate();
    });

    if (bdaysTomorrow.length === 0) {
      birthdaysTomorrowBody.innerHTML = '<tr><td colspan="5" style="text-align:center; color:var(--text-muted)">No member birthdays tomorrow.</td></tr>';
    } else {
      bdaysTomorrow.forEach(m => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong style="color:var(--gold)">${m.id}</strong></td>
          <td><strong>${m.fullName}</strong></td>
          <td>${m.phoneNumber}</td>
          <td>${m.birthday}</td>
          <td>
            <button onclick="sendWhatsAppEarlyBirthday('${m.fullName.replace(/'/g, "\\'")}', '${m.phoneNumber}')" class="btn btn-gold" style="padding:6px 12px; font-size:0.75rem;">
              <i data-lucide="percent" style="width:12px; display:inline-block; vertical-align:-2px; margin-right:4px;"></i> Send Early Wish
            </button>
          </td>
        `;
        birthdaysTomorrowBody.appendChild(tr);
      });
    }

    // 4. Render 5% Discount Club (Eligible VIPs)
    const eligibleBody = document.getElementById('loyalty-eligible-table').querySelector('tbody');
    eligibleBody.innerHTML = '';
    const eligible = members.filter(m => m.visitCount === 5);

    if (eligible.length === 0) {
      eligibleBody.innerHTML = '<tr><td colspan="5" style="text-align:center; color:var(--text-muted);">No members eligible for the 5% discount yet (completed 5 visits).</td></tr>';
    } else {
      eligible.forEach(m => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong style="color:var(--gold)">${m.id}</strong></td>
          <td><strong>${m.fullName}</strong></td>
          <td>${m.phoneNumber}</td>
          <td><strong>Completed 5 visits</strong></td>
          <td>
            <button onclick="sendWhatsAppReward('${m.fullName.replace(/'/g, "\\'")}', '${m.phoneNumber}', 5)" class="btn btn-gold" style="padding:6px 12px; font-size:0.75rem;">
              <i data-lucide="award" style="width:12px; display:inline-block; vertical-align:-2px; margin-right:4px;"></i> Send 5% Offer
            </button>
          </td>
        `;
        eligibleBody.appendChild(tr);
      });
    }

    // 5. Populate Templates Form
    const tThankyou = document.getElementById('template-thankyou');
    const tBirthday = document.getElementById('template-birthday');
    const tEarlyBirthday = document.getElementById('template-early-birthday');
    const tReward = document.getElementById('template-reward-5pct');
    const tWelcome = document.getElementById('template-welcome');

    if (tThankyou) tThankyou.value = settings.thankYouTemplate || `Hi {Customer Name} Thank you for coming today to our shop we hope you had an amazing experience .Remember to always fill the Loyal Club form when you visit to be eligible for a 5% discount on your 5th visit.`;
    if (tBirthday) tBirthday.value = settings.birthdayTemplate || `Happy Birthday {Customer Name}! 🎉 The entire Joe's Nails Bar family wishes you a beautiful day filled with happiness, success and endless beauty. Thank you for being a Loyal Club member! 💖`;
    if (tEarlyBirthday) tEarlyBirthday.value = settings.earlyBirthdayTemplate || `Hello {Customer Name}! Early Birthday Wishes from Joe's Nails Bar! 🎂 As a special gift from us, enjoy a {Discount}% Birthday Discount on any service when you visit Joe's Nails Bar today or tomorrow. We look forward to celebrating with you! 💖`;
    if (tReward) tReward.value = settings.reward5pctTemplate || `Hello {Customer Name}! Congratulations! 🌟 You have visited Joe's Nails Bar {Visit Count} times and are now eligible for a 5% discount on your next visit! Thank you for your loyalty. Book your next appointment today to redeem your reward! 💖`;
    if (tWelcome) tWelcome.value = settings.welcomeSmsTemplate || `Welcome to Joe's Nails Bar Loyal Club, {Customer Name}! 🎉 We are thrilled to welcome you as a VIP Loyal Club member. Enjoy premium beauty services and automated rewards! 💖`;

    if (window.lucide) window.lucide.createIcons();
  })
  .catch(err => console.error('Failed to load loyalty metrics:', err));
}

function sendWhatsAppNote(fullName, phoneNumber, servicesCsv, visitCount) {
  const services = servicesCsv ? servicesCsv.split(',') : [];
  sendWhatsAppMessage('thankyou', { fullName, phoneNumber, services, visitCount });
}

function sendWhatsAppReward(fullName, phoneNumber, visitCount) {
  sendWhatsAppMessage('reward-5pct', { fullName, phoneNumber, visitCount });
}

function sendWhatsAppBirthday(fullName, phoneNumber) {
  sendWhatsAppMessage('birthday', { fullName, phoneNumber });
}

function sendWhatsAppEarlyBirthday(fullName, phoneNumber) {
  sendWhatsAppMessage('early-birthday', { fullName, phoneNumber });
}

function sendWhatsAppMessage(type, data) {
  const cleanPhone = cleanAndFormatPhone(data.phoneNumber);
  let message = '';
  
  if (type === 'welcome') {
    const template = loyaltySettings.welcomeSmsTemplate || `Welcome to Joe's Nails Bar Loyal Club, {Customer Name}! 🎉 We are thrilled to welcome you as a VIP Loyal Club member. Enjoy premium beauty services and automated rewards! 💖`;
    message = formatTemplate(template, data);
  } else if (type === 'thankyou') {
    const template = loyaltySettings.thankYouTemplate || `Hi {Customer Name} Thank you for coming today to our shop we hope you had an amazing experience .Remember to always fill the Loyal Club form when you visit to be eligible for a 5% discount on your 5th visit.`;
    message = formatTemplate(template, data);
  } else if (type === 'birthday') {
    const template = loyaltySettings.birthdayTemplate || `Happy Birthday {Customer Name}! 🎉 The entire Joe's Nails Bar family wishes you a beautiful day filled with happiness, success and endless beauty. Thank you for being a Loyal Club member! 💖`;
    message = formatTemplate(template, data);
  } else if (type === 'early-birthday') {
    const template = loyaltySettings.earlyBirthdayTemplate || `Hello {Customer Name}! Early Birthday Wishes from Joe's Nails Bar! 🎂 As a special gift from us, enjoy a {Discount}% Birthday Discount on any service when you visit Joe's Nails Bar today or tomorrow. We look forward to celebrating with you! 💖`;
    message = formatTemplate(template, data);
  } else if (type === 'reward-5pct') {
    const template = loyaltySettings.reward5pctTemplate || `Hello {Customer Name}! Congratulations! 🌟 You have visited Joe's Nails Bar {Visit Count} times and are now eligible for a 5% discount on your next visit! Thank you for your loyalty. Book your next appointment today to redeem your reward! 💖`;
    message = formatTemplate(template, data);
  } else if (type === 'booking-confirm') {
    const formattedDate = new Date(data.bookingDate).toLocaleString();
    message = `Hello ${data.fullName}! 💅 We have confirmed your booking at Joe's Nails Bar for ${formattedDate}. We look forward to pampering you! ✨`;
  } else if (type === 'booking-cancel') {
    const formattedDate = new Date(data.bookingDate).toLocaleString();
    message = `Hello ${data.fullName}. We are sorry to inform you that your booking request at Joe's Nails Bar for ${formattedDate} has been cancelled. Please let us know if you would like to reschedule.`;
  }

  const url = `https://api.whatsapp.com/send?phone=${cleanPhone}&text=${encodeURIComponent(message)}`;
  window.open(url, '_blank');
}

function cleanAndFormatPhone(phone) {
  let cleaned = phone.replace(/\D/g, '');
  if (cleaned.startsWith('0')) {
    cleaned = '254' + cleaned.substring(1);
  }
  if (!cleaned.startsWith('254') && cleaned.length === 9) {
    cleaned = '254' + cleaned;
  }
  return cleaned;
}

// Log visit modal handlers
function openLogVisitModal(id, name) {
  document.getElementById('log-visit-member-id').value = id;
  document.getElementById('log-visit-member-name').textContent = name;
  
  // Reset checkboxes
  const checkboxes = document.getElementsByName('log-visit-services');
  checkboxes.forEach(cb => cb.checked = false);
  
  openModal('modal-log-visit');
}

function handleSaveLogVisit(event) {
  event.preventDefault();
  const memberId = document.getElementById('log-visit-member-id').value;
  
  const checkboxes = document.getElementsByName('log-visit-services');
  const services = [];
  checkboxes.forEach(cb => {
    if (cb.checked) services.push(cb.value);
  });

  if (services.length === 0) {
    alert('Please select at least one beauty service.');
    return;
  }

  fetch('/api/visits', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ memberId, services })
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      closeModal('modal-log-visit');
      alert(`Visit successfully recorded! Visit #${data.member.visitCount} logged.`);
      fetchMembers();
      loadOverviewStats();
    } else {
      alert('Error recording visit: ' + data.message);
    }
  })
  .catch(err => {
    console.error(err);
    alert('Network error recording visit.');
  });
}

// ----------------------------------------------------
// MODAL GENERAL UTILS
// ----------------------------------------------------
function openModal(modalId) {
  document.getElementById(modalId).style.display = 'flex';
}

function closeModal(modalId) {
  document.getElementById(modalId).style.display = 'none';
}

// ----------------------------------------------------
// TAB 9: LEGEND K ACADEMY MANAGEMENT (STUDENTS, COURSES & GALLERY)
// ----------------------------------------------------
let academyStudentsList = [];
let academyCoursesList = [];
let academyGalleryList = [];
let academyCourseImageBase64 = null;
let academyGalleryImageBase64 = null;
let academyHeroImageBase64 = null;
let academyKitImageBase64 = null;
let academyHomeImageBase64 = null;

function switchAcademySubTab(subTab, event) {
  if (event) event.preventDefault();
  const btnStudents = document.getElementById('subtab-btn-acad-students');
  const btnCourses = document.getElementById('subtab-btn-acad-courses');
  const btnGallery = document.getElementById('subtab-btn-acad-gallery');
  const btnMedia = document.getElementById('subtab-btn-acad-media');
  const viewStudents = document.getElementById('acad-subview-students');
  const viewCourses = document.getElementById('acad-subview-courses');
  const viewGallery = document.getElementById('acad-subview-gallery');
  const viewMedia = document.getElementById('acad-subview-media');

  // Reset all
  if (btnStudents) btnStudents.classList.remove('active');
  if (btnCourses) btnCourses.classList.remove('active');
  if (btnGallery) btnGallery.classList.remove('active');
  if (btnMedia) btnMedia.classList.remove('active');
  if (viewStudents) viewStudents.style.display = 'none';
  if (viewCourses) viewCourses.style.display = 'none';
  if (viewGallery) viewGallery.style.display = 'none';
  if (viewMedia) viewMedia.style.display = 'none';

  if (subTab === 'students') {
    if (btnStudents) btnStudents.classList.add('active');
    if (viewStudents) viewStudents.style.display = 'block';
    fetchAcademyStudents();
  } else if (subTab === 'courses') {
    if (btnCourses) btnCourses.classList.add('active');
    if (viewCourses) viewCourses.style.display = 'block';
    fetchAcademyCourses();
  } else if (subTab === 'gallery') {
    if (btnGallery) btnGallery.classList.add('active');
    if (viewGallery) viewGallery.style.display = 'block';
    fetchAcademyGallery();
  } else if (subTab === 'media') {
    if (btnMedia) btnMedia.classList.add('active');
    if (viewMedia) viewMedia.style.display = 'block';
    fetchAcademyMedia();
  }
  if (window.lucide) window.lucide.createIcons();
}

function fetchAcademyData() {
  fetchAcademyStudents();
  fetchAcademyCourses();
  fetchAcademyGallery();
  fetchAcademyMedia();
}

// ----------------------------------------------------
// STUDENTS APPLYING MANAGEMENT
// ----------------------------------------------------
function fetchAcademyStudents() {
  fetch('/api/students?t=' + Date.now())
    .then(res => res.json())
    .then(students => {
      academyStudentsList = students || [];
      const badge = document.getElementById('acad-students-badge');
      if (badge) badge.textContent = academyStudentsList.length;
      filterAcademyStudents();
    })
    .catch(err => console.error('Failed to fetch academy students:', err));
}

function filterAcademyStudents() {
  const searchInput = document.getElementById('acad-students-search');
  const courseFilter = document.getElementById('acad-students-course-filter');
  const statusFilter = document.getElementById('acad-students-status-filter');

  const query = searchInput ? searchInput.value.trim().toLowerCase() : '';
  const selectedCourse = courseFilter ? courseFilter.value.trim().toLowerCase() : '';
  const selectedStatus = statusFilter ? statusFilter.value.trim() : '';

  let filtered = [...academyStudentsList];

  if (query) {
    filtered = filtered.filter(s => 
      (s.fullName && s.fullName.toLowerCase().includes(query)) ||
      (s.phoneNumber && s.phoneNumber.toLowerCase().includes(query)) ||
      (s.id && s.id.toLowerCase().includes(query)) ||
      (s.course && s.course.toLowerCase().includes(query))
    );
  }

  if (selectedCourse) {
    filtered = filtered.filter(s => s.course && s.course.toLowerCase().includes(selectedCourse));
  }

  if (selectedStatus) {
    filtered = filtered.filter(s => s.status === selectedStatus);
  }

  // Update Stats Counters
  const statTotal = document.getElementById('stat-students-total');
  const statPending = document.getElementById('stat-students-pending');
  const statContacted = document.getElementById('stat-students-contacted');
  const statAdmitted = document.getElementById('stat-students-admitted');

  if (statTotal) statTotal.textContent = academyStudentsList.length;
  if (statPending) statPending.textContent = academyStudentsList.filter(s => (s.status || 'Pending') === 'Pending').length;
  if (statContacted) statContacted.textContent = academyStudentsList.filter(s => s.status === 'Contacted').length;
  if (statAdmitted) statAdmitted.textContent = academyStudentsList.filter(s => s.status === 'Admitted' || s.status === 'Enrolled').length;

  renderAdminAcademyStudents(filtered);
}

function renderAdminAcademyStudents(students) {
  const tbody = document.getElementById('academy-students-tbody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (!students || students.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="9" style="text-align:center; padding: 40px; color:var(--text-muted);">
          <i data-lucide="inbox" style="width:32px; height:32px; display:block; margin:0 auto 10px auto; opacity:0.5;"></i>
          No student applications found matching your criteria.
        </td>
      </tr>
    `;
    if (window.lucide) window.lucide.createIcons();
    return;
  }

  students.forEach(s => {
    const tr = document.createElement('tr');
    
    // WhatsApp format
    let cleanPhone = (s.phoneNumber || '').replace(/\D/g, '');
    if (cleanPhone.startsWith('0')) {
      cleanPhone = '254' + cleanPhone.substring(1);
    } else if (cleanPhone.startsWith('7') || cleanPhone.startsWith('1')) {
      cleanPhone = '254' + cleanPhone;
    }
    const whatsappMsg = encodeURIComponent(`Hello ${s.fullName}! 🎓\n\nThis is Legend K Beauty Academy following up on your application for ${s.course}.\n\nWe have received your registration details (ID: ${s.id}). Are you available to discuss your upcoming intake schedule and admission onboarding?`);
    const whatsappUrl = `https://api.whatsapp.com/send?phone=${cleanPhone}&text=${whatsappMsg}`;

    tr.innerHTML = `
      <td><strong style="color:var(--gold); font-family:monospace; font-size:0.85rem;">${s.id}</strong></td>
      <td><strong style="color:var(--text-dark);">${s.fullName}</strong></td>
      <td>
        <span style="font-family:monospace;">${s.phoneNumber}</span>
        <a href="${whatsappUrl}" target="_blank" rel="noopener noreferrer" class="btn" style="padding:2px 7px; font-size:0.7rem; background:rgba(37,211,102,0.12); color:#25D366; border:1px solid rgba(37,211,102,0.3); border-radius:12px; margin-left:6px; display:inline-flex; align-items:center; gap:3px;" title="Chat directly on WhatsApp">
          <i data-lucide="message-square" style="width:11px; height:11px;"></i> WA
        </a>
      </td>
      <td>
        <span class="service-pill" style="background:rgba(212,175,55,0.12); color:var(--gold); border:1px solid rgba(212,175,55,0.3); font-size:0.75rem; font-weight:600; padding:3px 8px; border-radius:4px;">
          ${s.course}
        </span>
      </td>
      <td style="font-size:0.8rem; color:var(--text-muted);">${s.preferredBatch || 'Standard Batch'}</td>
      <td style="font-size:0.8rem; color:var(--text-muted);">${s.experienceLevel || 'Beginner'}</td>
      <td style="font-size:0.8rem; color:var(--text-muted);">${s.dateRegistered || 'Recent'}</td>
      <td>
        <select onchange="updateStudentStatus('${s.id}', this.value)" class="form-input" style="padding:4px 8px; font-size:0.75rem; border-radius:6px; font-weight:700; width:115px; cursor:pointer;" title="Change Application Status">
          <option value="Pending" ${s.status === 'Pending' ? 'selected' : ''}>⏳ Pending</option>
          <option value="Contacted" ${s.status === 'Contacted' ? 'selected' : ''}>📞 Contacted</option>
          <option value="Admitted" ${s.status === 'Admitted' ? 'selected' : ''}>✅ Admitted</option>
          <option value="Enrolled" ${s.status === 'Enrolled' ? 'selected' : ''}>🎓 Enrolled</option>
          <option value="Completed" ${s.status === 'Completed' ? 'selected' : ''}>🏆 Completed</option>
          <option value="Declined" ${s.status === 'Declined' ? 'selected' : ''}>❌ Declined</option>
        </select>
      </td>
      <td>
        <div class="action-buttons" style="display:flex; gap:6px;">
          <a href="${whatsappUrl}" target="_blank" class="action-btn" title="Send WhatsApp Message" style="background:rgba(37,211,102,0.15); color:#25D366; width:28px; height:28px; display:inline-flex; align-items:center; justify-content:center; border-radius:4px;">
            <i data-lucide="message-square" style="width:13px; height:13px;"></i>
          </a>
          <button onclick="openEditAcademyStudentModal('${s.id}')" class="action-btn btn-edit" title="Edit Student Application" style="width:28px; height:28px; display:inline-flex; align-items:center; justify-content:center;">
            <i data-lucide="edit-2" style="width:13px; height:13px;"></i>
          </button>
          <button onclick="deleteAcademyStudent('${s.id}')" class="action-btn" title="Delete Application" style="background:rgba(220,53,69,0.15); color:#dc3545; width:28px; height:28px; display:inline-flex; align-items:center; justify-content:center; border-radius:4px; border:none; cursor:pointer;">
            <i data-lucide="trash-2" style="width:13px; height:13px;"></i>
          </button>
        </div>
      </td>
    `;
    tbody.appendChild(tr);
  });

  if (window.lucide) window.lucide.createIcons();
}

function updateStudentStatus(id, newStatus) {
  fetch(`/api/students/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: newStatus })
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      const student = academyStudentsList.find(s => s.id === id);
      if (student) student.status = newStatus;
      filterAcademyStudents();
    } else {
      alert('Could not update student status: ' + (data.message || 'Error'));
    }
  })
  .catch(err => {
    console.error('Failed to update student status:', err);
    alert('Network error updating student status.');
  });
}

function deleteAcademyStudent(id) {
  if (!confirm(`Are you sure you want to delete application ${id}? This cannot be undone.`)) return;

  fetch(`/api/students/${id}`, { method: 'DELETE' })
    .then(res => res.json())
    .then(data => {
      if (data.success) {
        academyStudentsList = academyStudentsList.filter(s => s.id !== id);
        const badge = document.getElementById('acad-students-badge');
        if (badge) badge.textContent = academyStudentsList.length;
        filterAcademyStudents();
      } else {
        alert('Could not delete student application: ' + (data.message || 'Error'));
      }
    })
    .catch(err => {
      console.error('Failed to delete student:', err);
      alert('Network error deleting student.');
    });
}

function openAddAcademyStudentModal() {
  document.getElementById('modal-acad-student-title').textContent = 'Register Walk-In Student';
  document.getElementById('modal-acad-student-id').value = '';
  document.getElementById('modal-acad-student-name').value = '';
  document.getElementById('modal-acad-student-phone').value = '';
  document.getElementById('modal-acad-student-course').value = '';
  document.getElementById('modal-acad-student-batch').value = 'Morning Batch';
  document.getElementById('modal-acad-student-level').value = 'Complete Beginner';
  document.getElementById('modal-acad-student-status').value = 'Pending';
  openModal('modal-academy-student');
}

function openEditAcademyStudentModal(id) {
  const student = academyStudentsList.find(s => s.id === id);
  if (!student) return;

  document.getElementById('modal-acad-student-title').textContent = `Edit Application: ${student.id}`;
  document.getElementById('modal-acad-student-id').value = student.id;
  document.getElementById('modal-acad-student-name').value = student.fullName || '';
  document.getElementById('modal-acad-student-phone').value = student.phoneNumber || '';
  
  // Set course dropdown
  const courseEl = document.getElementById('modal-acad-student-course');
  if (courseEl) {
    let matched = false;
    for (let opt of courseEl.options) {
      if (opt.value === student.course || student.course.includes(opt.value) || opt.value.includes(student.course)) {
        courseEl.value = opt.value;
        matched = true;
        break;
      }
    }
    if (!matched) courseEl.value = student.course || '';
  }

  document.getElementById('modal-acad-student-batch').value = student.preferredBatch || 'Morning Batch';
  document.getElementById('modal-acad-student-level').value = student.experienceLevel || 'Complete Beginner';
  document.getElementById('modal-acad-student-status').value = student.status || 'Pending';
  openModal('modal-academy-student');
}

function handleSaveAcademyStudent(event) {
  event.preventDefault();
  const id = document.getElementById('modal-acad-student-id').value;
  const fullName = document.getElementById('modal-acad-student-name').value.trim();
  const phoneNumber = document.getElementById('modal-acad-student-phone').value.trim();
  const course = document.getElementById('modal-acad-student-course').value;
  const preferredBatch = document.getElementById('modal-acad-student-batch').value;
  const experienceLevel = document.getElementById('modal-acad-student-level').value;
  const status = document.getElementById('modal-acad-student-status').value;

  if (!fullName || !phoneNumber || !course) {
    alert('Please fill in student name, phone number, and course.');
    return;
  }

  const payload = { fullName, phoneNumber, course, preferredBatch, experienceLevel, status };
  const url = id ? `/api/students/${id}` : '/api/students';
  const method = id ? 'PUT' : 'POST';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      closeModal('modal-academy-student');
      fetchAcademyStudents();
    } else {
      alert('Error saving student application: ' + (data.message || 'Failed'));
    }
  })
  .catch(err => {
    console.error('Error saving student:', err);
    alert('Network error saving student application.');
  });
}

function exportAcademyStudentsCSV() {
  if (!academyStudentsList || academyStudentsList.length === 0) {
    alert('No student applications available to export.');
    return;
  }

  let csv = 'Student ID,Full Name,Phone Number,Course Applied,Preferred Batch,Experience Level,Date Applied,Status\n';
  academyStudentsList.forEach(s => {
    const cleanName = `"${(s.fullName || '').replace(/"/g, '""')}"`;
    const cleanCourse = `"${(s.course || '').replace(/"/g, '""')}"`;
    const cleanBatch = `"${(s.preferredBatch || '').replace(/"/g, '""')}"`;
    const cleanLevel = `"${(s.experienceLevel || '').replace(/"/g, '""')}"`;
    csv += `${s.id},${cleanName},${s.phoneNumber},${cleanCourse},${cleanBatch},${cleanLevel},${s.dateRegistered || ''},${s.status || 'Pending'}\n`;
  });

  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.setAttribute('href', url);
  link.setAttribute('download', `legend_k_students_applications_${Date.now()}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

// ----------------------------------------------------
// ACADEMY COURSES MANAGEMENT
// ----------------------------------------------------
function fetchAcademyCourses() {
  fetch('/api/academy/courses?t=' + Date.now())
    .then(res => res.json())
    .then(courses => {
      academyCoursesList = courses;
      renderAdminAcademyCourses(courses);
    })
    .catch(err => console.error('Failed to fetch academy courses:', err));
}

function renderAdminAcademyCourses(courses) {
  const grid = document.getElementById('admin-acad-courses-grid');
  if (!grid) return;
  grid.innerHTML = '';

  if (!courses || courses.length === 0) {
    grid.innerHTML = '<div style="grid-column: 1/-1; text-align:center; padding: 40px; color:var(--text-muted)">No academy courses found. Click "+ Add New Course" to create one.</div>';
    return;
  }

  courses.forEach(c => {
    const card = document.createElement('div');
    card.className = 'gallery-card';
    card.style.height = 'auto';
    card.style.minHeight = '390px';
    card.style.display = 'flex';
    card.style.flexDirection = 'column';
    card.style.background = 'var(--dark-surface)';
    card.style.border = '1px solid rgba(255,255,255,0.08)';

    const ribbonHtml = c.ribbon ? `<span style="position:absolute; top:12px; right:12px; background:var(--gold); color:#000; font-size:0.7rem; font-weight:700; padding:4px 10px; border-radius:20px; z-index:2; text-transform:uppercase;">${c.ribbon}</span>` : '';

    card.innerHTML = `
      <div style="position:relative; height:180px; width:100%; overflow:hidden;">
        ${ribbonHtml}
        <img src="${c.image || '/assets/academy_hands_on_training.jpg'}" alt="${c.name}" style="width:100%; height:100%; object-fit:cover;">
      </div>
      <div style="padding:16px; display:flex; flex-direction:column; flex:1;">
        <span style="font-size:0.72rem; color:var(--gold); text-transform:uppercase; letter-spacing:0.8px; font-weight:600; margin-bottom:4px;">${c.category || 'Masterclass'}</span>
        <h4 style="font-size:1.05rem; color:var(--white); margin:0 0 8px 0; font-family:var(--font-serif);">${c.name}</h4>
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
          <span style="font-size:0.8rem; color:var(--text-muted);"><i data-lucide="clock" style="width:13px; display:inline-block; vertical-align:-1px;"></i> ${c.duration || '4 Weeks'}</span>
          <span style="font-size:1.15rem; color:var(--gold); font-weight:700; font-family:var(--font-serif);">KSh ${(c.fee || 0).toLocaleString()}</span>
        </div>
        <p style="font-size:0.8rem; color:var(--text-muted); margin:0 0 12px 0; line-height:1.4; flex:1; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;">
          ${c.overview || 'Comprehensive professional training curriculum.'}
        </p>
        <div style="font-size:0.75rem; color:rgba(255,255,255,0.7); margin-bottom:12px; background:rgba(255,255,255,0.03); padding:6px 10px; border-radius:4px; border:1px solid rgba(255,255,255,0.06);">
          <i data-lucide="sparkles" style="width:12px; display:inline-block; vertical-align:-1px; color:var(--gold);"></i> ${c.kitIncluded || 'All Studio Training Equipment Provided in Class'}
        </div>
        <div class="action-buttons" style="display:flex; gap:8px;">
          <button onclick="openEditAcademyCourseModal('${c.id}')" class="btn btn-dark" style="padding:7px 12px; font-size:0.75rem; flex:1;"><i data-lucide="edit-2" style="width:13px; display:inline-block; vertical-align:-1px; margin-right:4px;"></i> Edit</button>
          <button onclick="deleteAcademyCourse('${c.id}')" class="btn btn-outline" style="padding:7px 12px; font-size:0.75rem; flex:1; border-color:#dc3545; color:#dc3545;"><i data-lucide="trash-2" style="width:13px; display:inline-block; vertical-align:-1px; margin-right:4px;"></i> Delete</button>
        </div>
      </div>
    `;
    grid.appendChild(card);
  });

  if (window.lucide) window.lucide.createIcons();
}

function openAddAcademyCourseModal() {
  document.getElementById('modal-acad-course-title').textContent = 'Add Academy Course';
  document.getElementById('modal-acad-course-id').value = '';
  document.getElementById('modal-acad-course-name').value = '';
  document.getElementById('modal-acad-course-category').value = 'Specialized Masterclass';
  document.getElementById('modal-acad-course-ribbon').value = '';
  document.getElementById('modal-acad-course-fee').value = '';
  document.getElementById('modal-acad-course-duration').value = '4 Weeks';
  document.getElementById('modal-acad-course-class-size').value = 'Max 8 Students/Batch';
  document.getElementById('modal-acad-course-overview').value = '';
  document.getElementById('modal-acad-course-modules').value = '';
  document.getElementById('modal-acad-course-kit').value = 'All Studio Training Equipment Provided in Class';
  document.getElementById('modal-acad-course-file').value = '';
  document.getElementById('modal-acad-course-preview').style.display = 'none';
  academyCourseImageBase64 = null;
  openModal('modal-academy-course');
}

function openEditAcademyCourseModal(id) {
  const course = academyCoursesList.find(c => c.id === id);
  if (!course) return;

  document.getElementById('modal-acad-course-title').textContent = 'Edit Academy Course';
  document.getElementById('modal-acad-course-id').value = course.id;
  document.getElementById('modal-acad-course-name').value = course.name || '';
  document.getElementById('modal-acad-course-category').value = course.category || '';
  document.getElementById('modal-acad-course-ribbon').value = course.ribbon || '';
  document.getElementById('modal-acad-course-fee').value = course.fee || '';
  document.getElementById('modal-acad-course-duration').value = course.duration || '';
  document.getElementById('modal-acad-course-class-size').value = course.classSize || '';
  document.getElementById('modal-acad-course-overview').value = course.overview || '';
  document.getElementById('modal-acad-course-modules').value = Array.isArray(course.modules) ? course.modules.join('\n') : (course.modules || '');
  document.getElementById('modal-acad-course-kit').value = course.kitIncluded || '';
  document.getElementById('modal-acad-course-file').value = '';
  
  const preview = document.getElementById('modal-acad-course-preview');
  if (course.image) {
    preview.querySelector('img').src = course.image;
    preview.style.display = 'block';
  } else {
    preview.style.display = 'none';
  }
  academyCourseImageBase64 = null;
  openModal('modal-academy-course');
}

function previewAcademyImage(input, previewId) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = function(e) {
      const preview = document.getElementById(previewId);
      if (preview) {
        const img = preview.querySelector('img');
        if (img) img.src = e.target.result;
        preview.style.display = 'block';
      }
      academyCourseImageBase64 = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function handleSaveAcademyCourse(event) {
  event.preventDefault();
  const id = document.getElementById('modal-acad-course-id').value;
  const name = document.getElementById('modal-acad-course-name').value.trim();
  const category = document.getElementById('modal-acad-course-category').value.trim();
  const ribbon = document.getElementById('modal-acad-course-ribbon').value.trim();
  const fee = Number(document.getElementById('modal-acad-course-fee').value);
  const duration = document.getElementById('modal-acad-course-duration').value.trim();
  const classSize = document.getElementById('modal-acad-course-class-size').value.trim();
  const overview = document.getElementById('modal-acad-course-overview').value.trim();
  const modules = document.getElementById('modal-acad-course-modules').value.split('\n').map(m => m.trim()).filter(Boolean);
  const kitIncluded = document.getElementById('modal-acad-course-kit').value.trim();

  const payload = {
    name,
    category,
    ribbon,
    fee,
    duration,
    classSize,
    overview,
    modules,
    kitIncluded
  };

  if (academyCourseImageBase64) {
    payload.imageBase64 = academyCourseImageBase64;
  }

  const method = id ? 'PUT' : 'POST';
  const url = id ? `/api/academy/courses/${id}` : '/api/academy/courses';

  const btn = event.target.querySelector('button[type="submit"]');
  const origBtnText = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.textContent = 'Saving Course...';
  }

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
    .then(res => res.json())
    .then(data => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origBtnText;
      }
      if (data.success || data.id || data.course) {
        closeModal('modal-academy-course');
        alert(id ? 'Course updated successfully!' : 'Course added successfully!');
        academyCourseImageBase64 = null;
        fetchAcademyCourses();
      } else {
        alert('Error saving course: ' + (data.message || data.error || 'Unknown error'));
      }
    })
    .catch(err => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origBtnText;
      }
      console.error(err);
      alert('Network error saving course.');
    });
}

function deleteAcademyCourse(id) {
  showDeleteConfirmation(
    'Delete Academy Course?',
    `Are you sure you want to delete this course from the academy curriculum?`,
    function() {
      fetch(`/api/academy/courses/${id}`, { method: 'DELETE' })
        .then(res => res.json())
        .then(data => {
          if (data.success) {
            fetchAcademyCourses();
          } else {
            alert('Error deleting course: ' + data.message);
          }
        })
        .catch(err => console.error(err));
    }
  );
}

// ACADEMY GALLERY CAROUSEL LOGIC
function fetchAcademyGallery() {
  fetch('/api/academy/gallery?t=' + Date.now())
    .then(res => res.json())
    .then(gallery => {
      academyGalleryList = Array.isArray(gallery) ? gallery : [];
      renderAdminAcademyGallery(academyGalleryList);
    })
    .catch(err => console.error('Failed to fetch academy gallery:', err));
}

function renderAdminAcademyGallery(items) {
  const grid = document.getElementById('admin-acad-gallery-grid');
  if (!grid) return;
  grid.innerHTML = '';

  if (!items || items.length === 0) {
    grid.innerHTML = '<div style="grid-column: 1/-1; text-align:center; padding: 40px; color:var(--text-muted)">No carousel photos found. Click "+ Add Gallery Photo" to add one.</div>';
    return;
  }

  items.forEach(item => {
    const card = document.createElement('div');
    card.className = 'gallery-card';
    card.style.height = 'auto';
    card.style.minHeight = '320px';
    card.style.display = 'flex';
    card.style.flexDirection = 'column';
    card.style.background = 'var(--dark-surface)';
    card.style.border = '1px solid rgba(255,255,255,0.08)';
    card.style.borderRadius = '10px';
    card.style.overflow = 'hidden';

    const catLabel = item.categoryLabel || (
      item.category === 'nails' ? 'Nail Technology' :
      item.category === 'lashes' ? 'Lash Artistry' :
      item.category === 'pmu' ? 'Semi-Permanent PMU' :
      item.category === 'makeup' ? 'Glam Makeup' : 'Campus Life'
    );

    card.innerHTML = `
      <div style="position:relative; height:190px; width:100%; overflow:hidden; background:#0f0f0f;">
        <img src="${item.image || '/assets/academy_hands_on_training.jpg'}" alt="${item.title || 'Academy Photo'}" style="width:100%; height:100%; object-fit:cover;">
        <span style="position:absolute; top:10px; right:10px; background:linear-gradient(135deg, var(--gold), #b8860b); color:#000; font-size:0.7rem; font-weight:700; padding:4px 10px; border-radius:15px; text-transform:uppercase; letter-spacing:0.5px; box-shadow:0 2px 8px rgba(0,0,0,0.5);">
          ${catLabel}
        </span>
        <div style="position:absolute; bottom:0; left:0; right:0; background:linear-gradient(to top, rgba(0,0,0,0.92) 0%, rgba(0,0,0,0.6) 70%, transparent 100%); padding:20px 12px 10px 12px;">
          <span style="display:inline-block; font-size:0.65rem; text-transform:uppercase; letter-spacing:1px; color:var(--gold); font-weight:700; margin-bottom:2px;">Ribbon Title</span>
          <h4 style="font-size:0.95rem; color:#fff; margin:0; font-family:var(--font-serif); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
            ${item.title || 'Untitled Photo'}
          </h4>
        </div>
      </div>
      <div style="padding:14px 16px; display:flex; flex-direction:column; flex:1; justify-content:space-between; gap:12px;">
        <div style="font-size:0.8rem; color:var(--text-muted); line-height:1.4;">
          ${item.description ? `<p style="margin:0 0 4px 0; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;">${item.description}</p>` : `<em style="color:rgba(255,255,255,0.3);">No additional notes</em>`}
        </div>
        <div class="action-buttons" style="display:flex; gap:8px;">
          <button type="button" onclick="openEditAcademyGalleryModal('${item.id}')" class="btn btn-dark" style="padding:8px 12px; font-size:0.75rem; flex:1; display:inline-flex; align-items:center; justify-content:center; gap:5px;">
            <i data-lucide="edit-2" style="width:13px;"></i> Edit
          </button>
          <button type="button" onclick="deleteAcademyGallery('${item.id}')" class="btn btn-outline" style="padding:8px 12px; font-size:0.75rem; flex:1; border-color:#dc3545; color:#dc3545; display:inline-flex; align-items:center; justify-content:center; gap:5px;">
            <i data-lucide="trash-2" style="width:13px;"></i> Delete
          </button>
        </div>
      </div>
    `;
    grid.appendChild(card);
  });

  if (window.lucide) window.lucide.createIcons();
}

function handleAcadCategoryChange(val) {
  const labelInput = document.getElementById('modal-acad-gallery-category-label');
  if (!labelInput) return;
  const map = {
    nails: 'Nail Technology',
    lashes: 'Lash Artistry',
    pmu: 'Semi-Permanent PMU',
    makeup: 'Glam Makeup',
    campus: 'Campus Life'
  };
  labelInput.value = map[val] || 'Campus Life';
}

function handleAcademyGalleryFileSelected(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = function(e) {
      academyGalleryImageBase64 = e.target.result;
      const preview = document.getElementById('modal-acad-gallery-preview');
      if (preview) {
        const img = preview.querySelector('img');
        if (img) img.src = e.target.result;
        preview.style.display = 'block';
      }
      const urlInput = document.getElementById('modal-acad-gallery-url');
      if (urlInput) urlInput.value = '';
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function updateAcademyGalleryPreviewFromUrl(url) {
  const trimmed = (url || '').trim();
  const preview = document.getElementById('modal-acad-gallery-preview');
  if (!preview) return;
  if (trimmed) {
    academyGalleryImageBase64 = null;
    const fileInput = document.getElementById('modal-acad-gallery-file');
    if (fileInput) fileInput.value = '';
    const img = preview.querySelector('img');
    if (img) img.src = trimmed;
    preview.style.display = 'block';
  } else if (!academyGalleryImageBase64) {
    preview.style.display = 'none';
  }
}

function removeAcademyGalleryPreview() {
  academyGalleryImageBase64 = null;
  const fileInput = document.getElementById('modal-acad-gallery-file');
  if (fileInput) fileInput.value = '';
  const urlInput = document.getElementById('modal-acad-gallery-url');
  if (urlInput) urlInput.value = '';
  const preview = document.getElementById('modal-acad-gallery-preview');
  if (preview) {
    const img = preview.querySelector('img');
    if (img) img.src = '';
    preview.style.display = 'none';
  }
}

function openAddAcademyGalleryModal() {
  const modalTitle = document.getElementById('modal-acad-gallery-title');
  if (modalTitle) modalTitle.textContent = 'Add Academy Gallery Photo';

  const idInput = document.getElementById('modal-acad-gallery-id');
  if (idInput) idInput.value = '';

  const titleInput = document.getElementById('modal-acad-gallery-title-input');
  if (titleInput) titleInput.value = '';

  const catSelect = document.getElementById('modal-acad-gallery-category-select');
  if (catSelect) catSelect.value = 'nails';

  const catLabel = document.getElementById('modal-acad-gallery-category-label');
  if (catLabel) catLabel.value = 'Nail Technology';

  const urlInput = document.getElementById('modal-acad-gallery-url');
  if (urlInput) urlInput.value = '';

  const descInput = document.getElementById('modal-acad-gallery-desc');
  if (descInput) descInput.value = '';

  const fileInput = document.getElementById('modal-acad-gallery-file');
  if (fileInput) fileInput.value = '';

  const preview = document.getElementById('modal-acad-gallery-preview');
  if (preview) preview.style.display = 'none';

  academyGalleryImageBase64 = null;
  openModal('modal-academy-gallery');
  if (window.lucide) window.lucide.createIcons();
}

function openEditAcademyGalleryModal(id) {
  let item = academyGalleryList.find(i => String(i.id) === String(id));
  if (!item) {
    fetch('/api/academy/gallery?t=' + Date.now())
      .then(res => res.json())
      .then(gallery => {
        academyGalleryList = Array.isArray(gallery) ? gallery : [];
        const found = academyGalleryList.find(i => String(i.id) === String(id));
        if (found) {
          populateAndShowAcademyGalleryModal(found);
        } else {
          alert('Photo not found. Please refresh the page.');
        }
      })
      .catch(err => {
        console.error(err);
        alert('Could not load gallery item: ' + err.message);
      });
    return;
  }
  populateAndShowAcademyGalleryModal(item);
}

function populateAndShowAcademyGalleryModal(item) {
  const modalTitle = document.getElementById('modal-acad-gallery-title');
  if (modalTitle) modalTitle.textContent = 'Edit Academy Gallery Photo';

  const idInput = document.getElementById('modal-acad-gallery-id');
  if (idInput) idInput.value = item.id || '';

  const titleInput = document.getElementById('modal-acad-gallery-title-input');
  if (titleInput) titleInput.value = item.title || '';

  const catSelect = document.getElementById('modal-acad-gallery-category-select') || document.getElementById('modal-acad-gallery-category');
  if (catSelect) {
    catSelect.value = item.category || 'campus';
  }

  const catLabel = document.getElementById('modal-acad-gallery-category-label');
  if (catLabel) {
    catLabel.value = item.categoryLabel || (
      item.category === 'nails' ? 'Nail Technology' :
      item.category === 'lashes' ? 'Lash Artistry' :
      item.category === 'pmu' ? 'Semi-Permanent PMU' :
      item.category === 'makeup' ? 'Glam Makeup' : 'Campus Life'
    );
  }

  const urlInput = document.getElementById('modal-acad-gallery-url');
  if (urlInput) {
    urlInput.value = (item.image && !item.image.startsWith('data:')) ? item.image : '';
  }

  const descInput = document.getElementById('modal-acad-gallery-desc');
  if (descInput) descInput.value = item.description || '';

  const fileInput = document.getElementById('modal-acad-gallery-file');
  if (fileInput) fileInput.value = '';

  const preview = document.getElementById('modal-acad-gallery-preview');
  if (preview) {
    const img = preview.querySelector('img');
    if (item.image) {
      if (img) img.src = item.image;
      preview.style.display = 'block';
    } else {
      preview.style.display = 'none';
    }
  }

  academyGalleryImageBase64 = null;
  openModal('modal-academy-gallery');
  if (window.lucide) window.lucide.createIcons();
}

function handleSaveAcademyGallery(event) {
  event.preventDefault();
  const id = document.getElementById('modal-acad-gallery-id').value;
  const titleInput = document.getElementById('modal-acad-gallery-title-input');
  const title = titleInput ? titleInput.value.trim() : '';
  if (!title) {
    alert('Please enter a photo title / ribbon description.');
    return;
  }

  const categorySelect = document.getElementById('modal-acad-gallery-category-select');
  const category = categorySelect ? categorySelect.value : 'campus';
  const categoryLabelInput = document.getElementById('modal-acad-gallery-category-label');
  const categoryLabel = categoryLabelInput ? categoryLabelInput.value.trim() : '';
  const urlInput = document.getElementById('modal-acad-gallery-url');
  const imageUrl = urlInput ? urlInput.value.trim() : '';
  const descInput = document.getElementById('modal-acad-gallery-desc');
  const description = descInput ? descInput.value.trim() : '';

  const payload = {
    title,
    category,
    categoryLabel: categoryLabel || (
      category === 'nails' ? 'Nail Technology' :
      category === 'lashes' ? 'Lash Artistry' :
      category === 'pmu' ? 'Semi-Permanent PMU' :
      category === 'makeup' ? 'Glam Makeup' : 'Campus Life'
    ),
    description
  };

  if (academyGalleryImageBase64) {
    payload.imageBase64 = academyGalleryImageBase64;
  } else if (imageUrl) {
    payload.image = imageUrl;
  }

  const method = id ? 'PUT' : 'POST';
  const url = id ? `/api/academy/gallery/${encodeURIComponent(id)}` : '/api/academy/gallery';

  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
    .then(res => res.json())
    .then(data => {
      if (data.success) {
        closeModal('modal-academy-gallery');
        alert(id ? 'Academy gallery photo updated successfully!' : 'Academy gallery photo added successfully!');
        fetchAcademyGallery();
      } else {
        alert('Error saving gallery photo: ' + (data.message || 'Unknown error'));
      }
    })
    .catch(err => {
      console.error(err);
      alert('Network error saving gallery photo.');
    });
}

function deleteAcademyGallery(id) {
  showDeleteConfirmation(
    'Delete Carousel Photo?',
    'Are you sure you want to remove this photo from the Academy Gallery Carousel?',
    function() {
      fetch(`/api/academy/gallery/${encodeURIComponent(id)}`, { method: 'DELETE' })
        .then(res => res.json())
        .then(data => {
          if (data.success) {
            fetchAcademyGallery();
          } else {
            alert('Error deleting photo: ' + data.message);
          }
        })
        .catch(err => console.error(err));
    }
  );
}

function previewAcademyImage(input, previewContainerId) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = function(e) {
      const container = document.getElementById(previewContainerId);
      if (container) {
        const img = container.querySelector('img');
        if (img) img.src = e.target.result;
        container.style.display = 'block';
      }
      if (previewContainerId === 'modal-acad-course-preview') {
        academyCourseImageBase64 = e.target.result;
      } else if (previewContainerId === 'modal-acad-gallery-preview') {
        academyGalleryImageBase64 = e.target.result;
      }
    };
    reader.readAsDataURL(input.files[0]);
  }
}

// ----------------------------------------------------
// ACADEMY 1ST IMAGE & SITE MEDIA MANAGEMENT
// ----------------------------------------------------
function fetchAcademyMedia() {
  fetch('/api/academy/media?t=' + Date.now())
    .then(res => res.json())
    .then(media => {
      const homePreview = document.getElementById('acad-home-preview-img');
      const homeNoImgText = document.getElementById('acad-home-no-img-text');
      if (homePreview && media.homeImage && media.homeImage.trim() !== '' && !media.homeImage.includes('academy_nails_training')) {
        homePreview.src = media.homeImage;
        homePreview.style.display = 'block';
        if (homeNoImgText) homeNoImgText.style.display = 'none';
      } else {
        if (homePreview) {
          homePreview.src = '';
          homePreview.style.display = 'none';
        }
        if (homeNoImgText) homeNoImgText.style.display = 'block';
      }
      const heroPreview = document.getElementById('acad-hero-preview-img');
      if (heroPreview && media.heroImage) {
        heroPreview.src = media.heroImage;
      }
      const kitPreview = document.getElementById('acad-kit-preview-img');
      if (kitPreview && media.kitImage) {
        kitPreview.src = media.kitImage;
      }
      if (window.lucide) window.lucide.createIcons();
    })
    .catch(err => console.error('Failed to fetch academy media:', err));
}

function previewAcademyHomeImage(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = function(e) {
      const img = document.getElementById('acad-home-preview-img');
      const homeNoImgText = document.getElementById('acad-home-no-img-text');
      if (img) {
        img.src = e.target.result;
        img.style.display = 'block';
      }
      if (homeNoImgText) homeNoImgText.style.display = 'none';
      academyHomeImageBase64 = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function handleSaveAcademyHomeImage(event) {
  event.preventDefault();
  if (!academyHomeImageBase64) {
    alert('Please select an image file to upload as the Homepage Academy showcase image.');
    return;
  }

  const btn = document.getElementById('btn-save-acad-home');
  const origText = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span>Saving Homepage Image...</span>';

  fetch('/api/academy/media', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ homeImageBase64: academyHomeImageBase64 })
  })
    .then(res => res.json())
    .then(data => {
      btn.disabled = false;
      btn.innerHTML = origText;
      if (data.success) {
        alert('Homepage Legend K Academy image successfully updated!');
        academyHomeImageBase64 = null;
        const fileInput = document.getElementById('acad-home-file-input');
        if (fileInput) fileInput.value = '';
        fetchAcademyMedia();
      } else {
        alert('Error saving image: ' + (data.message || 'Unknown error'));
      }
    })
    .catch(err => {
      btn.disabled = false;
      btn.innerHTML = origText;
      console.error(err);
      alert('Network error saving homepage image.');
    });
}

function resetAcademyHomeToDefault() {
  showDeleteConfirmation(
    'Clear Homepage Academy Image?',
    'This will remove the current image in Section 2 on the homepage until you upload a new photo.',
    function() {
      fetch('/api/academy/media', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ homeImage: '' })
      })
        .then(res => res.json())
        .then(data => {
          if (data.success) {
            alert('Homepage Academy image cleared.');
            academyHomeImageBase64 = null;
            const fileInput = document.getElementById('acad-home-file-input');
            if (fileInput) fileInput.value = '';
            fetchAcademyMedia();
          } else {
            alert('Error clearing image.');
          }
        })
        .catch(err => console.error(err));
    }
  );
}

function previewAcademyHeroImage(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = function(e) {
      const img = document.getElementById('acad-hero-preview-img');
      if (img) img.src = e.target.result;
      academyHeroImageBase64 = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function handleSaveAcademyHeroImage(event) {
  event.preventDefault();
  if (!academyHeroImageBase64) {
    alert('Please select an image file to upload as the 1st Hero Studio image.');
    return;
  }

  const btn = document.getElementById('btn-save-acad-hero');
  const origText = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span>Saving 1st Image...</span>';

  fetch('/api/academy/media', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ heroImageBase64: academyHeroImageBase64 })
  })
    .then(res => res.json())
    .then(data => {
      btn.disabled = false;
      btn.innerHTML = origText;
      if (data.success) {
        alert('1st Image (Hero Training Studio) successfully updated on the Legend K Academy site!');
        academyHeroImageBase64 = null;
        document.getElementById('acad-hero-file-input').value = '';
        fetchAcademyMedia();
      } else {
        alert('Error saving image: ' + (data.message || 'Unknown error'));
      }
    })
    .catch(err => {
      btn.disabled = false;
      btn.innerHTML = origText;
      console.error(err);
      alert('Network error saving image.');
    });
}

function resetAcademyHeroToDefault() {
  showDeleteConfirmation(
    'Reset 1st Image to Default?',
    'This will revert the 1st image on the Legend K Academy site back to the original studio interior photo.',
    function() {
      fetch('/api/academy/media', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ heroImage: '/assets/legend_k_academy_interior.jpg' })
      })
        .then(res => res.json())
        .then(data => {
          if (data.success) {
            alert('1st Image successfully reset to default.');
            academyHeroImageBase64 = null;
            document.getElementById('acad-hero-file-input').value = '';
            fetchAcademyMedia();
          } else {
            alert('Error resetting image.');
          }
        })
        .catch(err => console.error(err));
    }
  );
}

function previewAcademyKitImage(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = function(e) {
      const img = document.getElementById('acad-kit-preview-img');
      if (img) img.src = e.target.result;
      academyKitImageBase64 = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  }
}

function handleSaveAcademyKitImage(event) {
  event.preventDefault();
  if (!academyKitImageBase64) {
    alert('Please select an image file to upload for the studio equipment photo.');
    return;
  }

  const btn = document.getElementById('btn-save-acad-kit');
  const origText = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span>Saving Equipment Image...</span>';

  fetch('/api/academy/media', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ kitImageBase64: academyKitImageBase64 })
  })
    .then(res => res.json())
    .then(data => {
      btn.disabled = false;
      btn.innerHTML = origText;
      if (data.success) {
        alert('Studio equipment image successfully updated on the Legend K Academy site!');
        academyKitImageBase64 = null;
        document.getElementById('acad-kit-file-input').value = '';
        fetchAcademyMedia();
      } else {
        alert('Error saving image: ' + (data.message || 'Unknown error'));
      }
    })
    .catch(err => {
      btn.disabled = false;
      btn.innerHTML = origText;
      console.error(err);
      alert('Network error saving equipment image.');
    });
}

function resetAcademyKitToDefault() {
  showDeleteConfirmation(
    'Reset Studio Equipment Image to Default?',
    'This will revert the studio equipment photo back to the default equipment image.',
    function() {
      fetch('/api/academy/media', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kitImage: '/assets/student_starter_kit.jpg' })
      })
        .then(res => res.json())
        .then(data => {
          if (data.success) {
            alert('Studio equipment image reset to default.');
            academyKitImageBase64 = null;
            document.getElementById('acad-kit-file-input').value = '';
            fetchAcademyMedia();
          } else {
            alert('Error resetting equipment image.');
          }
        })
        .catch(err => console.error(err));
    }
  );
}

// ----------------------------------------------------
// HOMEPAGE HERO (1ST SECTION) IMAGE MANAGEMENT
// ----------------------------------------------------
let mainHeroImageBase64 = null;
let currentMainHeroImage = '/assets/beauty_salon_hero.png';

function fetchMainHeroImage() {
  fetch('/api/homepage/hero?t=' + Date.now())
    .then(res => res.json())
    .then(data => {
      if (data && data.heroImage) {
        currentMainHeroImage = data.heroImage;
        updateMainHeroMockupDisplay(data.heroImage);
      }
      if (window.lucide) window.lucide.createIcons();
    })
    .catch(err => console.error('Failed to fetch homepage hero image:', err));
}

function updateMainHeroMockupDisplay(imageUrl) {
  const mockup = document.getElementById('main-hero-mockup-wrap');
  const pathLabel = document.getElementById('main-hero-current-path');
  if (mockup) {
    mockup.style.backgroundImage = `linear-gradient(rgba(255, 251, 251, 0.85), rgba(255, 251, 251, 0.92)), url('${imageUrl}')`;
  }
  if (pathLabel) {
    pathLabel.textContent = imageUrl;
    pathLabel.title = imageUrl;
  }
}

function previewMainHeroImage(input) {
  if (input.files && input.files[0]) {
    const file = input.files[0];
    const reader = new FileReader();
    reader.onload = function(e) {
      mainHeroImageBase64 = e.target.result;
      updateMainHeroMockupDisplay(e.target.result);

      const urlInput = document.getElementById('main-hero-url-input');
      if (urlInput) urlInput.value = '';

      const statusMsg = document.getElementById('main-hero-status-msg');
      if (statusMsg) {
        statusMsg.style.display = 'block';
        statusMsg.style.background = 'rgba(197,155,39,0.15)';
        statusMsg.style.color = 'var(--gold)';
        statusMsg.style.border = '1px solid var(--gold)';
        statusMsg.innerHTML = `<i data-lucide="check" style="width:14px; vertical-align:-2px;"></i> File "${file.name}" selected. Click <strong>"Save Hero Image"</strong> below to publish live to the website.`;
        if (window.lucide) window.lucide.createIcons();
      }
    };
    reader.readAsDataURL(file);
  }
}

function previewMainHeroUrl(url) {
  if (url && url.trim() !== '') {
    mainHeroImageBase64 = null;
    const fileInput = document.getElementById('main-hero-file-input');
    if (fileInput) fileInput.value = '';

    updateMainHeroMockupDisplay(url.trim());

    const statusMsg = document.getElementById('main-hero-status-msg');
    if (statusMsg) {
      statusMsg.style.display = 'block';
      statusMsg.style.background = 'rgba(197,155,39,0.15)';
      statusMsg.style.color = 'var(--gold)';
      statusMsg.style.border = '1px solid var(--gold)';
      statusMsg.innerHTML = `URL specified. Click <strong>"Save Hero Image"</strong> to apply.`;
    }
  } else {
    updateMainHeroMockupDisplay(currentMainHeroImage);
    const statusMsg = document.getElementById('main-hero-status-msg');
    if (statusMsg) statusMsg.style.display = 'none';
  }
}

function handleSaveMainHeroImage(event) {
  event.preventDefault();
  const urlInput = document.getElementById('main-hero-url-input');
  const urlValue = urlInput ? urlInput.value.trim() : '';

  if (!mainHeroImageBase64 && !urlValue) {
    alert('Please select an image file or enter an image URL to update the Homepage Hero banner.');
    return;
  }

  const btn = document.getElementById('btn-save-main-hero');
  const origHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span>Saving Hero Image...</span>';

  const payload = {};
  if (mainHeroImageBase64) {
    payload.heroImageBase64 = mainHeroImageBase64;
  } else if (urlValue) {
    payload.heroImage = urlValue;
  }

  fetch('/api/homepage/hero', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
    .then(res => res.json())
    .then(data => {
      btn.disabled = false;
      btn.innerHTML = origHtml;
      if (data.success) {
        alert("Homepage Hero Image successfully updated! It is now live on the 1st section of the website.");
        mainHeroImageBase64 = null;
        const fileInput = document.getElementById('main-hero-file-input');
        if (fileInput) fileInput.value = '';
        if (urlInput) urlInput.value = '';

        const statusMsg = document.getElementById('main-hero-status-msg');
        if (statusMsg) {
          statusMsg.style.display = 'block';
          statusMsg.style.background = 'rgba(40,167,69,0.15)';
          statusMsg.style.color = '#28a745';
          statusMsg.style.border = '1px solid #28a745';
          statusMsg.innerHTML = '✓ Live hero image saved successfully!';
          setTimeout(() => { statusMsg.style.display = 'none'; }, 4000);
        }

        fetchMainHeroImage();
      } else {
        alert('Error saving hero image: ' + (data.message || 'Unknown server error'));
      }
    })
    .catch(err => {
      btn.disabled = false;
      btn.innerHTML = origHtml;
      console.error(err);
      alert('Network error while saving hero image. Please try again.');
    });
}

function resetMainHeroToDefault() {
  showDeleteConfirmation(
    'Reset Homepage Hero Image?',
    'This will revert the 1st section of the homepage to the original default luxury salon image (/assets/beauty_salon_hero.png).',
    function() {
      fetch('/api/homepage/hero', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ heroImage: '/assets/beauty_salon_hero.png' })
      })
        .then(res => res.json())
        .then(data => {
          if (data.success) {
            alert('Homepage hero image has been reset to default.');
            mainHeroImageBase64 = null;
            const fileInput = document.getElementById('main-hero-file-input');
            if (fileInput) fileInput.value = '';
            const urlInput = document.getElementById('main-hero-url-input');
            if (urlInput) urlInput.value = '';
            const statusMsg = document.getElementById('main-hero-status-msg');
            if (statusMsg) statusMsg.style.display = 'none';
            fetchMainHeroImage();
          } else {
            alert('Error resetting hero image.');
          }
        })
        .catch(err => console.error(err));
    }
  );
}

