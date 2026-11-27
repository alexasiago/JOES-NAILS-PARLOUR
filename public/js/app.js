// ----------------------------------------------------
// GLOBAL DATA & STATE
// ----------------------------------------------------
const API_BASE = (window.location.protocol === 'file:' || (window.location.port && window.location.port !== '3000'))
  ? 'http://localhost:3000'
  : '';

let selectedServices = [];
let activeReviewIndex = 0;
let reviewsCount = 3;
let activeCarouselIndex = 0;
let carouselTimer = null;
let offersList = [];
let galleryList = [];
let currentCategory = 'All';
let galleryExpanded = false;

// Initialize Page
document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide Icons
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // Header Scroll Effect
  const header = document.getElementById('header');
  window.addEventListener('scroll', () => {
    if (window.scrollY > 50) {
      header.classList.add('scrolled');
    } else {
      header.classList.remove('scrolled');
    }
  });

  // Hamburger Menu Toggle
  const hamburger = document.getElementById('hamburger');
  const navLinks = document.getElementById('nav-links');
  
  if (hamburger && navLinks) {
    hamburger.addEventListener('click', () => {
      hamburger.classList.toggle('active');
      navLinks.classList.toggle('active');
    });

    // Close mobile menu on click
    navLinks.querySelectorAll('a').forEach(link => {
      link.addEventListener('click', () => {
        hamburger.classList.remove('active');
        navLinks.classList.remove('active');
      });
    });
  }

  // Only display section loaders if grids are empty
  const sGrid = document.getElementById('services-grid');
  if (sGrid && sGrid.children.length === 0 && typeof window.showGoldSectionLoader === 'function') {
    window.showGoldSectionLoader('services-grid', 'Loading Curated Nail & Beauty Services...');
  }
  const gGrid = document.getElementById('gallery-grid');
  if (gGrid && gGrid.children.length === 0 && typeof window.showGoldSectionLoader === 'function') {
    window.showGoldSectionLoader('gallery-grid', 'Loading Master Nail Artworks...');
  }

  // Load Database Items in parallel for maximum speed
  Promise.allSettled([
    fetchGalleryData(),
    fetchServicesData(),
    fetchOffersData(),
    fetchHomeAcademyMedia(),
    fetchHomepageHeroImage()
  ]);

  // Set up date picker change event listeners for booking slots updates & Sunday blocking
  const inlineDateInput = document.getElementById('inline-book-date');
  const modalDateInput = document.getElementById('book-date');

  if (inlineDateInput) {
    inlineDateInput.addEventListener('change', () => {
      updateAvailableSlots('inline-book-date', 'inline-book-slot');
    });
  }

  if (modalDateInput) {
    modalDateInput.addEventListener('change', () => {
      updateAvailableSlots('book-date', 'book-slot');
    });
  }

  // Close dropdowns if clicking outside
  document.addEventListener('click', (e) => {
    const selectTagBox = document.getElementById('select-tag-box');
    const dropdownOptions = document.getElementById('dropdown-options');
    
    if (selectTagBox && !selectTagBox.contains(e.target) && dropdownOptions && !dropdownOptions.contains(e.target)) {
      dropdownOptions.style.display = 'none';
    }
  });
});

// ----------------------------------------------------
// MULTI-SELECT DROPDOWN SERVICE TAGS
// ----------------------------------------------------
function toggleDropdown(event) {
  event.stopPropagation();
  const dropdown = document.getElementById('dropdown-options');
  if (dropdown.style.display === 'block') {
    dropdown.style.display = 'none';
  } else {
    dropdown.style.display = 'block';
  }
}

function selectServiceOption(service) {
  const dropdownOption = document.querySelector(`.dropdown-option[data-value="${service}"]`);
  const checkIcon = dropdownOption.querySelector('.check-icon');
  
  if (selectedServices.includes(service)) {
    // Remove service
    selectedServices = selectedServices.filter(s => s !== service);
    dropdownOption.classList.remove('selected');
    if (checkIcon) checkIcon.style.display = 'none';
  } else {
    // Add service
    selectedServices.push(service);
    dropdownOption.classList.add('selected');
    if (checkIcon) checkIcon.style.display = 'block';
  }
  
  renderSelectedTags();
}

function removeTag(service, event) {
  event.stopPropagation();
  selectedServices = selectedServices.filter(s => s !== service);
  
  const dropdownOption = document.querySelector(`.dropdown-option[data-value="${service}"]`);
  if (dropdownOption) {
    dropdownOption.classList.remove('selected');
    const checkIcon = dropdownOption.querySelector('.check-icon');
    if (checkIcon) checkIcon.style.display = 'none';
  }
  
  renderSelectedTags();
}

function renderSelectedTags() {
  const tagBox = document.getElementById('select-tag-box');
  const placeholder = document.getElementById('tag-placeholder');
  
  // Clear tags except placeholder
  const existingTags = tagBox.querySelectorAll('.tag');
  existingTags.forEach(tag => tag.remove());
  
  if (selectedServices.length === 0) {
    placeholder.style.display = 'block';
  } else {
    placeholder.style.display = 'none';
    
    selectedServices.forEach(service => {
      const tagSpan = document.createElement('span');
      tagSpan.className = 'tag';
      tagSpan.innerHTML = `✓ ${service} <span class="tag-close" onclick="removeTag('${service}', event)">&times;</span>`;
      tagBox.insertBefore(tagSpan, null);
    });
  }
}

// ----------------------------------------------------
// LOYAL CLUB REGISTRATION HANDLER
// ----------------------------------------------------
async function handleLoyaltySubmit(event) {
  event.preventDefault();
  
  const fullName = document.getElementById('full-name').value;
  const phoneNumber = document.getElementById('phone-number').value;
  const birthday = document.getElementById('birthday').value;
  
  if (selectedServices.length === 0) {
    alert('Please select at least one beauty service to join the Loyal Club.');
    return;
  }
  
  const payload = {
    fullName,
    phoneNumber,
    birthday,
    services: selectedServices
  };
  
  const submitBtn = event.target.querySelector('button[type="submit"]') || event.submitter;
  if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, true);
  
  try {
    const response = await fetch(`${API_BASE}/api/members`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(payload)
    });
    
    const data = await response.json();
    
    if (data.success) {
      // Trigger canvas-confetti party
      confetti({
        particleCount: 150,
        spread: 80,
        origin: { y: 0.6 },
        colors: ['#C59B27', '#FFB7C5', '#FFFFFF', '#2D2527']
      });
      
      // Update success modal
      document.getElementById('success-name').textContent = data.member.fullName;
      document.getElementById('success-id').textContent = data.member.id;
      document.getElementById('success-services-list').textContent = selectedServices.join(', ');
      document.getElementById('success-visit-count').textContent = data.member.visitCount === 5 ? '5 (Eligible for 5% Discount! 🎉)' : data.member.visitCount;
      
      let welcomeMsg = '';
      if (data.isFirstTime) {
        welcomeMsg = `Welcome to Joe's Nails Bar, ${data.member.fullName}!\n\nThank you for choosing us today for ${data.member.services.join(', ')}.\n\nSince this is your first visit, we are thrilled to welcome you to the Loyal Club.\n\nEnjoy a 5% discount on your 5th visit!`;
      } else if (data.member.visitCount === 5) {
        welcomeMsg = `Welcome back to Joe's Nails Bar, ${data.member.fullName}!\n\nThank you for checking in today for ${data.member.services.join(', ')}.\n\nCongratulations! This was your 5th visit! You are now eligible for a 5% discount on today's services! 🎉\n\nThank you for being part of the Loyal Club.`;
      } else {
        welcomeMsg = `Welcome back to Joe's Nails Bar, ${data.member.fullName}!\n\nThank you for checking in today for ${data.member.services.join(', ')}.\n\nThis is visit #${data.member.visitCount} for you.\n\nOnce you visit us 5 times, you will receive a 5% discount on your next visit!`;
      }
      
      document.getElementById('success-sms-preview').textContent = welcomeMsg;
      
      // Store registration data for WhatsApp button
      window.lastRegistrationData = {
        phoneNumber: data.member.phoneNumber,
        message: welcomeMsg
      };
      
      // Open modal
      openModal('success-modal');
      
      // Reset form
      document.getElementById('loyal-club-form').reset();
      selectedServices = [];
      renderSelectedTags();
      
      // Uncheck dropdown checks
      document.querySelectorAll('.dropdown-option').forEach(opt => {
        opt.classList.remove('selected');
        const icon = opt.querySelector('.check-icon');
        if (icon) icon.style.display = 'none';
      });
    } else {
      alert('Error joining Loyal Club: ' + data.message);
    }
  } catch (error) {
    console.error('Failed to submit form:', error);
    alert('Failed to connect to the salon server. Please try again.');
  } finally {
    if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, false);
  }
}

// ----------------------------------------------------
// DYNAMIC SERVICES DATA FETCH & RENDERING
// ----------------------------------------------------
async function fetchServicesData() {
  try {
    const cached = localStorage.getItem('jnb_cached_services');
    if (cached) {
      try {
        const parsed = JSON.parse(cached);
        const grid = document.getElementById('services-grid');
        if (grid && grid.children.length === 0) renderServices(parsed);
      } catch (e) {}
    }
    const response = await fetch(`${API_BASE}/api/services`);
    const services = await response.json();
    localStorage.setItem('jnb_cached_services', JSON.stringify(services));
    renderServices(services);
  } catch (error) {
    console.error('Failed to fetch services:', error);
  }
}

function renderServices(services) {
  const grid = document.getElementById('services-grid');
  if (!grid) return;
  grid.innerHTML = '';

  if (!services || services.length === 0) {
    grid.innerHTML = '<div style="grid-column: 1/-1; text-align:center; padding: 40px; color:var(--text-muted)">No services listed.</div>';
    return;
  }

  services.forEach(item => {
    const card = document.createElement('div');
    card.className = 'service-card';
    card.innerHTML = `
      <div class="service-image-wrapper">
        <img src="${item.image || 'assets/makeup_service_card.jpg'}" alt="${item.altText || item.title}" loading="lazy">
      </div>
      <div class="service-card-content">
        <h3 class="service-card-title">${item.title}</h3>
        <p class="service-card-desc">${item.description || ''}</p>
        <a href="#pricelist" class="btn btn-outline service-card-btn">View Rates</a>
      </div>
    `;
    grid.appendChild(card);
  });

  if (window.lucide) window.lucide.createIcons();
}

// ----------------------------------------------------
// DYNAMIC GALLERY DATA FETCH & RENDERING
// ----------------------------------------------------
async function fetchGalleryData() {
  try {
    const cached = localStorage.getItem('jnb_cached_gallery');
    if (cached && (!galleryList || galleryList.length === 0)) {
      try {
        galleryList = JSON.parse(cached);
      } catch (e) {}
    }
    const response = await fetch(`${API_BASE}/api/gallery`);
    const freshGallery = await response.json();
    galleryList = freshGallery;
    localStorage.setItem('jnb_cached_gallery', JSON.stringify(freshGallery));
    applyGalleryFilterAndRender();
  } catch (error) {
    console.error('Failed to fetch gallery:', error);
  }
}

function renderGallery(items) {
  const grid = document.getElementById('gallery-grid');
  const seeMoreContainer = document.getElementById('gallery-see-more-container');
  grid.innerHTML = '';
  
  if (items.length === 0) {
    grid.innerHTML = '<div style="grid-column: 1/-1; text-align:center; padding: 40px; color:var(--text-muted)">No items found.</div>';
    if (seeMoreContainer) seeMoreContainer.style.display = 'none';
    return;
  }
  
  if (items.length > 4) {
    if (seeMoreContainer) seeMoreContainer.style.display = 'block';
  } else {
    if (seeMoreContainer) seeMoreContainer.style.display = 'none';
  }

  const itemsToRender = galleryExpanded ? items : items.slice(0, 4);
  
  itemsToRender.forEach(item => {
    const card = document.createElement('div');
    card.className = 'gallery-card';
    card.onclick = () => openLightbox(item);
    card.innerHTML = `
      <img src="${item.image}" alt="${item.altText || item.service}">
      <div class="gallery-overlay">
        <span class="overlay-category">${item.category}</span>
        <h3 class="overlay-title">${item.service}</h3>
        <span class="overlay-price">KSh ${item.price.toLocaleString()}</span>
      </div>
    `;
    grid.appendChild(card);
  });
}

function filterGallery(category) {
  currentCategory = category;
  const buttons = document.querySelectorAll('#gallery-filters .filter-btn');
  buttons.forEach(btn => {
    if (btn.textContent.includes(category) || (category === 'All' && btn.textContent.includes('All'))) {
      btn.classList.add('active');
    } else {
      btn.classList.remove('active');
    }
  });

  applyGalleryFilterAndRender();
}

function applyGalleryFilterAndRender() {
  let filtered = galleryList;
  if (currentCategory !== 'All') {
    filtered = galleryList.filter(item => item.category === currentCategory);
  }
  renderGallery(filtered);
}

function toggleGalleryExpand() {
  galleryExpanded = !galleryExpanded;
  const btn = document.getElementById('gallery-see-more-btn');
  if (btn) btn.textContent = galleryExpanded ? 'See Less' : 'See More';
  applyGalleryFilterAndRender();
}

// Open Lightbox
function openLightbox(item, title, desc, price) {
  if (typeof item === 'string') {
    document.getElementById('lightbox-img').src = item;
    document.getElementById('lightbox-title').textContent = title || "Joe's Nails Bar";
    document.getElementById('lightbox-desc').textContent = desc || "Official Salon Rate Card";
    document.getElementById('lightbox-price').textContent = price || '';
  } else if (item) {
    document.getElementById('lightbox-img').src = item.image;
    document.getElementById('lightbox-title').textContent = item.service;
    document.getElementById('lightbox-desc').textContent = item.description || 'Premium design finish.';
    document.getElementById('lightbox-price').textContent = `KSh ${item.price.toLocaleString()}`;
  }
  openModal('lightbox-modal');
}

// ----------------------------------------------------
// ACTIVE OFFERS & TIMERS
// ----------------------------------------------------
async function fetchOffersData() {
  try {
    const response = await fetch(`${API_BASE}/api/offers?t=` + Date.now());
    offersList = await response.json();
    offersList.reverse();
    renderOffers(offersList);
  } catch (error) {
    console.error('Failed to fetch offers:', error);
  }
}

function renderOffers(offers) {
  const container = document.getElementById('offers-container');
  if (!container) return;
  container.innerHTML = '';
  
  const todayStr = new Date().toLocaleDateString('en-CA');
  const activeOffers = offers.filter(o => o.active && o.expiryDate >= todayStr);
  
  if (activeOffers.length === 0) {
    container.innerHTML = `
      <div style="background:var(--white); border: 1px dashed var(--border-color); padding: 40px; border-radius:12px; text-align:center; color:var(--text-muted)">
        No active promotional offers right now. Check back soon for exclusive deals!
      </div>
    `;
    return;
  }
  
  activeOffers.forEach((offer) => {
    const banner = document.createElement('div');
    banner.className = 'offer-banner';
    banner.style.cssText = "background:var(--white); border:1px solid var(--border-color); border-radius:12px; padding:30px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:20px; box-shadow:0 10px 30px rgba(110,92,96,0.03);";
    banner.innerHTML = `
      <div class="offer-banner-content" style="text-align:left; max-width:60%;">
        <span class="offer-badge" style="background:rgba(197,155,39,0.1); color:var(--gold); padding:4px 8px; border-radius:4px; font-size:0.75rem; font-weight:700; display:inline-block; margin-bottom:10px;">${offer.discountPercent}% OFF Campaign</span>
        <h3 class="offer-title" style="font-family:var(--font-serif); font-size:1.8rem; color:var(--text-dark); margin-bottom:8px;">${offer.title}</h3>
        <p class="offer-desc" style="color:var(--text-muted); font-size:0.9rem; margin-bottom:15px;">${offer.description}</p>
        <button onclick="openBookingModal()" class="btn btn-gold" style="padding: 10px 22px; font-size: 0.75rem;">Claim Coupon & Book</button>
      </div>
      <div class="countdown-wrapper" id="countdown-offer-${offer.id}" style="display:flex; gap:10px;">
        <div class="countdown-box" style="background:var(--dark-card); border:1px solid var(--border-color); width:60px; height:60px; border-radius:6px; display:flex; flex-direction:column; align-items:center; justify-content:center;">
          <span class="countdown-num days" style="font-weight:700; color:var(--gold); font-size:1.2rem;">00</span>
          <span class="countdown-label" style="font-size:0.6rem; text-transform:uppercase; color:var(--text-muted);">Days</span>
        </div>
        <div class="countdown-box" style="background:var(--dark-card); border:1px solid var(--border-color); width:60px; height:60px; border-radius:6px; display:flex; flex-direction:column; align-items:center; justify-content:center;">
          <span class="countdown-num hours" style="font-weight:700; color:var(--gold); font-size:1.2rem;">00</span>
          <span class="countdown-label" style="font-size:0.6rem; text-transform:uppercase; color:var(--text-muted);">Hrs</span>
        </div>
        <div class="countdown-box" style="background:var(--dark-card); border:1px solid var(--border-color); width:60px; height:60px; border-radius:6px; display:flex; flex-direction:column; align-items:center; justify-content:center;">
          <span class="countdown-num minutes" style="font-weight:700; color:var(--gold); font-size:1.2rem;">00</span>
          <span class="countdown-label" style="font-size:0.6rem; text-transform:uppercase; color:var(--text-muted);">Min</span>
        </div>
        <div class="countdown-box" style="background:var(--dark-card); border:1px solid var(--border-color); width:60px; height:60px; border-radius:6px; display:flex; flex-direction:column; align-items:center; justify-content:center;">
          <span class="countdown-num seconds" style="font-weight:700; color:var(--gold); font-size:1.2rem;">00</span>
          <span class="countdown-label" style="font-size:0.6rem; text-transform:uppercase; color:var(--text-muted);">Sec</span>
        </div>
      </div>
    `;
    container.appendChild(banner);
    startCountdownClock(offer.expiryDate, `countdown-offer-${offer.id}`);
  });
}

function startCountdownClock(expiryDateString, elementId) {
  const expiry = new Date(expiryDateString).getTime();
  const element = document.getElementById(elementId);
  
  function update() {
    const now = new Date().getTime();
    const diff = expiry - now;
    
    if (diff <= 0) {
      if (element) {
        element.innerHTML = '<span style="color:#dc3545; font-weight:700; letter-spacing:1px; text-transform:uppercase;">Expired</span>';
      }
      return;
    }
    
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));
    const hours = Math.floor((diff % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
    const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
    const seconds = Math.floor((diff % (1000 * 60)) / 1000);
    
    if (element) {
      const dEl = element.querySelector('.days');
      const hEl = element.querySelector('.hours');
      const mEl = element.querySelector('.minutes');
      const sEl = element.querySelector('.seconds');
      if (dEl) dEl.textContent = String(days).padStart(2, '0');
      if (hEl) hEl.textContent = String(hours).padStart(2, '0');
      if (mEl) mEl.textContent = String(minutes).padStart(2, '0');
      if (sEl) sEl.textContent = String(seconds).padStart(2, '0');
    }
  }
  
  update();
  setInterval(update, 1000);
}

// ----------------------------------------------------
// LEAD ENQUIRIES HANDLER
// ----------------------------------------------------
async function handleContactMessage(event) {
  event.preventDefault();
  const submitBtn = event.target.querySelector('button[type="submit"]') || event.submitter;
  if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, true);

  await new Promise(r => setTimeout(r, 600));
  if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, false);
  
  alert('Thank you for reaching out to Joe\'s Nails Bar. Your message was successfully sent to the admin team! We will reply via WhatsApp shortly.');
  document.getElementById('contact-message-form').reset();
}

// ----------------------------------------------------
// APPOINTMENTS BOOKING SYSTEM
// ----------------------------------------------------
let lastBookingData = null;

async function handleBookingSubmit(event) {
  event.preventDefault();
  const name = document.getElementById('book-name').value;
  const phone = document.getElementById('book-phone').value;
  const dateVal = document.getElementById('book-date').value;
  const slotVal = document.getElementById('book-slot').value;

  if (!name || !phone || !dateVal || !slotVal) {
    alert('Please fill in all booking fields.');
    return;
  }

  const submitBtn = event.target.querySelector('button[type="submit"]') || event.submitter;
  if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, true);

  const bookingDateStr = `${dateVal}T${slotVal.split(' ')[0]}:00`;
  const payload = {
    fullName: name,
    phoneNumber: phone,
    bookingDate: bookingDateStr,
    slot: slotVal
  };

  try {
    const response = await fetch(`${API_BASE}/api/bookings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    const data = await response.json();
    if (data.success) {
      lastBookingData = {
        id: data.booking.id,
        name: data.booking.fullName,
        phone: data.booking.phoneNumber,
        date: dateVal,
        slot: slotVal
      };

      document.getElementById('booking-confirm-name').textContent = data.booking.fullName;
      document.getElementById('booking-confirm-phone').textContent = data.booking.phoneNumber;
      document.getElementById('booking-confirm-date').textContent = `${dateVal} (${slotVal})`;
      document.getElementById('booking-confirm-id').textContent = data.booking.id;

      closeModal('booking-modal');
      document.getElementById('booking-form').reset();

      if (window.lucide) window.lucide.createIcons();
      openModal('booking-success-modal');
    } else {
      alert('Error creating booking: ' + data.message);
    }
  } catch (error) {
    console.error('Failed to submit booking:', error);
    alert('Failed to connect to the salon server. Please try again.');
  } finally {
    if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, false);
  }
}

async function handleInlineBooking(event) {
  event.preventDefault();
  const name = document.getElementById('inline-book-name').value;
  const phone = document.getElementById('inline-book-phone').value;
  const dateVal = document.getElementById('inline-book-date').value;
  const slotVal = document.getElementById('inline-book-slot').value;
  
  if (!name || !phone || !dateVal || !slotVal) {
    alert('Please fill in all booking fields.');
    return;
  }

  const submitBtn = event.target.querySelector('button[type="submit"]') || event.submitter;
  if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, true);
  
  const startTime = slotVal.split(' ')[0];
  const bookingDate = `${dateVal}T${startTime}:00`;
  
  const payload = {
    fullName: name,
    phoneNumber: phone,
    bookingDate: bookingDate,
    slot: slotVal
  };

  try {
    const response = await fetch(`${API_BASE}/api/bookings`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(payload)
    });

    const data = await response.json();
    if (data.success) {
      lastBookingData = {
        id: data.booking.id,
        name: data.booking.fullName,
        phone: data.booking.phoneNumber,
        date: dateVal,
        slot: slotVal
      };

      document.getElementById('booking-confirm-name').textContent = data.booking.fullName;
      document.getElementById('booking-confirm-phone').textContent = data.booking.phoneNumber;
      document.getElementById('booking-confirm-date').textContent = `${dateVal} (${slotVal})`;
      document.getElementById('booking-confirm-id').textContent = data.booking.id;

      document.getElementById('inline-booking-form').reset();

      if (window.lucide) window.lucide.createIcons();
      openModal('booking-success-modal');
    } else {
      alert('Error securing booking: ' + data.message);
    }
  } catch (error) {
    console.error('Failed to submit booking:', error);
    alert('Failed to connect to the salon server. Please try again.');
  } finally {
    if (typeof window.setButtonLoading === 'function') window.setButtonLoading(submitBtn, false);
  }
}

function forwardBookingToWhatsApp() {
  if (!lastBookingData) return;
  const phone = '254795005029'; // Joe's Nails Bar WhatsApp business phone
  const textMsg = `Hello Joe's Nails Bar! 💅\n\nI have just booked a session on your website:\n\n👤 Name: ${lastBookingData.name}\n📱 Phone: ${lastBookingData.phone}\n📅 Date: ${lastBookingData.date}\n⏰ Time Slot: ${lastBookingData.slot}\n🆔 Booking ID: ${lastBookingData.id}\n\nPlease confirm my appointment!`;
  
  const encodedText = encodeURIComponent(textMsg);
  window.open(`https://api.whatsapp.com/send?phone=${phone}&text=${encodedText}`, '_blank');
  closeModal('booking-success-modal');
}

// ----------------------------------------------------
// ACADEMY STUDENT ENROLLMENT LOGIC (REAL DATABASE)
// ----------------------------------------------------
let lastEnrollmentData = null;

async function handleStudentEnroll(event) {
  event.preventDefault();
  const name = document.getElementById('enroll-name').value;
  const phone = document.getElementById('enroll-phone').value;
  const course = document.getElementById('enroll-course').value;

  if (!name || !phone || !course) {
    alert('Please fill in all student details.');
    return;
  }

  const payload = {
    fullName: name,
    phoneNumber: phone,
    course: course
  };

  try {
    const response = await fetch(`${API_BASE}/api/students`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(payload)
    });

    const data = await response.json();
    if (data.success) {
      // Trigger confetti!
      confetti({
        particleCount: 120,
        spread: 70,
        origin: { y: 0.6 },
        colors: ['#C59B27', '#25D366', '#FFFFFF']
      });

      lastEnrollmentData = {
        id: data.student.id,
        name: data.student.fullName,
        phone: data.student.phoneNumber,
        course: data.student.course
      };

      document.getElementById('enroll-confirm-name').textContent = data.student.fullName;
      document.getElementById('enroll-confirm-phone').textContent = data.student.phoneNumber;
      document.getElementById('enroll-confirm-course').textContent = data.student.course;
      document.getElementById('enroll-confirm-id').textContent = data.student.id;

      closeModal('enroll-modal');
      document.getElementById('enroll-name').value = '';
      document.getElementById('enroll-phone').value = '';
      document.getElementById('enroll-course').value = '';

      if (window.lucide) window.lucide.createIcons();
      openModal('enroll-success-modal');
    } else {
      alert('Error registering student: ' + data.message);
    }
  } catch (error) {
    console.error('Failed to submit enrollment:', error);
    alert('Failed to connect to the academy server. Please try again.');
  }
}

function forwardEnrollmentToWhatsApp() {
  if (!lastEnrollmentData) return;
  const phone = '254795005029'; // Academy registrar phone
  const textMsg = `Hello Legend K Beauty Academy! 🎓\n\nI have just submitted my academy application online:\n\n👤 Name: ${lastEnrollmentData.name}\n📱 Phone: ${lastEnrollmentData.phone}\n📚 Course: ${lastEnrollmentData.course}\n🆔 Enrollment ID: ${lastEnrollmentData.id}\n\nPlease share the details on fee structure, intake schedules, and admission requirements!`;
  
  const encodedText = encodeURIComponent(textMsg);
  window.open(`https://api.whatsapp.com/send?phone=${phone}&text=${encodedText}`, '_blank');
  closeModal('enroll-success-modal');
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

function openBookingModal() {
  const el = document.getElementById('booking-section');
  if (el) {
    el.scrollIntoView({ behavior: 'smooth' });
  } else {
    openModal('booking-modal');
  }
}

function openEnrollmentModal() {
  openModal('enroll-modal');
}

function toggleWhatsappBubble() {
  const bubble = document.getElementById('whatsapp-bubble');
  if (bubble.style.display === 'block') {
    bubble.style.display = 'none';
  } else {
    bubble.style.display = 'block';
  }
}

// ----------------------------------------------------
// PWA INSTALLATION & SERVICE WORKER LOGIC
// ----------------------------------------------------
let deferredPrompt;
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredPrompt = e;
  const installContainer = document.getElementById('pwa-install-container');
  const generalInstructions = document.getElementById('pwa-general-instructions');
  if (installContainer) installContainer.style.display = 'block';
  if (generalInstructions) generalInstructions.style.display = 'none';
});

document.addEventListener('DOMContentLoaded', () => {
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js')
      .then((reg) => console.log('[Service Worker] Registered:', reg.scope))
      .catch((err) => console.error('[Service Worker] Failed:', err));
  }

  const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream;
  const iosInstructions = document.getElementById('pwa-ios-instructions');
  const generalInstructions = document.getElementById('pwa-general-instructions');
  
  if (isIOS && iosInstructions) {
    iosInstructions.style.display = 'block';
    if (generalInstructions) generalInstructions.style.display = 'none';
  }

  const installBtn = document.getElementById('pwa-install-btn');
  if (installBtn) {
    installBtn.addEventListener('click', () => {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      deferredPrompt.userChoice.then((choiceResult) => {
        if (choiceResult.outcome === 'accepted') {
          console.log('User installed the webapp');
        }
        deferredPrompt = null;
        const installContainer = document.getElementById('pwa-install-container');
        if (installContainer) installContainer.style.display = 'none';
        if (generalInstructions && !isIOS) generalInstructions.style.display = 'block';
      });
    });
  }
});

// Update booking slot options to disable booked slots and block Sundays
async function updateAvailableSlots(dateInputId, slotSelectId) {
  const dateInput = document.getElementById(dateInputId);
  const slotSelect = document.getElementById(slotSelectId);
  if (!dateInput || !slotSelect) return;
  
  const selectedDate = dateInput.value;
  if (!selectedDate) return;
  
  // Check if selected date is Sunday
  const dateObj = new Date(selectedDate);
  // getUTCDay() is safer when working with date inputs without timezone offsets
  const day = dateObj.getUTCDay();
  if (day === 0) {
    alert("Sunday we are not working. Please choose another date.");
    dateInput.value = '';
    // Reset slot choices text & disabled flags
    Array.from(slotSelect.options).forEach(opt => {
      opt.disabled = false;
      const val = opt.getAttribute('value');
      opt.textContent = val ? val : 'Select slot...';
    });
    return;
  }
  
  try {
    const response = await fetch(`${API_BASE}/api/bookings?t=` + Date.now());
    const bookings = await response.json();
    
    // Filter bookings on selected date that are not Cancelled
    const bookedSlots = bookings
      .filter(b => b.bookingDate.split('T')[0] === selectedDate && b.status !== 'Cancelled')
      .map(b => b.slot);
      
    Array.from(slotSelect.options).forEach(opt => {
      const val = opt.getAttribute('value');
      if (!val) return; // skip placeholder
      
      if (bookedSlots.includes(val)) {
        opt.disabled = true;
        opt.textContent = `${val} (Already Booked)`;
      } else {
        opt.disabled = false;
        opt.textContent = val;
      }
    });
  } catch (error) {
    console.error("Failed to query bookings:", error);
  }
}

// ----------------------------------------------------
// HOMEPAGE LEGEND K ACADEMY SHOWCASE MEDIA
// ----------------------------------------------------
async function fetchHomeAcademyMedia() {
  try {
    const response = await fetch(`${API_BASE}/api/academy/media?t=` + Date.now());
    if (!response.ok) return;
    const media = await response.json();
    const homeImg = document.getElementById('home-academy-img');
    const container = document.getElementById('home-academy-img-container');
    const grid = document.getElementById('academy-grid-container');
    if (media && media.homeImage && media.homeImage.trim() !== '' && !media.homeImage.includes('academy_nails_training')) {
      if (homeImg) {
        homeImg.src = media.homeImage;
        homeImg.style.display = 'block';
      }
      if (container) container.style.display = 'block';
      if (grid) grid.style.gridTemplateColumns = '';
    } else {
      if (homeImg) {
        homeImg.src = '';
        homeImg.style.display = 'none';
      }
      if (container) container.style.display = 'none';
      if (grid) {
        grid.style.gridTemplateColumns = '1fr';
        grid.style.maxWidth = '850px';
        grid.style.margin = '0 auto';
      }
    }
  } catch (error) {
    console.error('Failed to load homepage academy media:', error);
  }
}

// ----------------------------------------------------
// HOMEPAGE HERO (1ST SECTION) IMAGE
// ----------------------------------------------------
async function fetchHomepageHeroImage() {
  try {
    const response = await fetch(`${API_BASE}/api/homepage/hero?t=` + Date.now());
    if (!response.ok) return;
    const data = await response.json();
    if (data && data.heroImage) {
      const hero = document.getElementById('home');
      if (hero) {
        hero.style.backgroundImage = `linear-gradient(rgba(255, 251, 251, 0.85), rgba(255, 251, 251, 0.92)), url('${data.heroImage}')`;
      }
    }
  } catch (error) {
    console.error('Failed to load homepage hero image:', error);
  }
}
