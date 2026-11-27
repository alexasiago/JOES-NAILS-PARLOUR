/**
 * Joe's Nails Bar & Legend K Beauty Academy
 * Pure Vanilla Node.js Web Server (Zero External Frameworks / Zero Dependencies)
 * Standard Library Only: http, fs, path, url, zlib
 */

const http = require('http');
const fs = require('fs');
const path = require('path');
const url = require('url');
const zlib = require('zlib');

const PORT = process.env.PORT || 3000;
const PUBLIC_DIR = path.join(__dirname, 'public');
const DB_PATH = path.join(__dirname, 'data', 'db.json');

// MIME types for static asset serving
const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm'
};

// ----------------------------------------------------
// DATABASE MANAGEMENT (In-memory cache + Debounced JSON persistence)
// ----------------------------------------------------
let dbCache = null;
let writeDebounceTimer = null;

function initDB() {
  try {
    if (fs.existsSync(DB_PATH)) {
      const data = fs.readFileSync(DB_PATH, 'utf8');
      dbCache = JSON.parse(data);
    } else {
      console.log('Database not found. Initializing seed database...');
      dbCache = {
        members: [],
        gallery: [],
        services: [],
        offers: [],
        settings: {},
        sms_logs: [],
        bookings: [],
        visits: [],
        students: [],
        academy_courses: [],
        academy_gallery: [],
        academy_media: {}
      };
      fs.mkdirSync(path.dirname(DB_PATH), { recursive: true });
      fs.writeFileSync(DB_PATH, JSON.stringify(dbCache, null, 2), 'utf8');
    }
  } catch (error) {
    console.error('Error initializing database:', error);
    dbCache = {
      members: [],
      gallery: [],
      services: [],
      offers: [],
      settings: {},
      sms_logs: [],
      bookings: [],
      visits: [],
      students: [],
      academy_courses: [],
      academy_gallery: [],
      academy_media: {}
    };
  }
}

initDB();

function readDB() {
  if (!dbCache) initDB();
  return dbCache;
}

function writeDB(data) {
  dbCache = data;
  if (writeDebounceTimer) clearTimeout(writeDebounceTimer);
  writeDebounceTimer = setTimeout(() => {
    fs.writeFile(DB_PATH, JSON.stringify(dbCache, null, 2), 'utf8', (err) => {
      if (err) console.error('Async write error to db.json:', err);
    });
  }, 100);
}

// ----------------------------------------------------
// BASE64 IMAGE DECODER & SAVER
// ----------------------------------------------------
function saveBase64Image(base64Str) {
  if (!base64Str || typeof base64Str !== 'string') return null;
  try {
    const matches = base64Str.match(/^data:image\/([A-Za-z0-9\-+\.]+);base64,([\s\S]+)$/);
    if (!matches) return null;

    let ext = matches[1].toLowerCase();
    if (ext === 'jpeg') ext = 'jpg';
    if (ext.includes('+')) ext = ext.split('+')[0];

    const dataBuffer = Buffer.from(matches[2].trim(), 'base64');
    const uploadsDir = path.join(PUBLIC_DIR, 'uploads');
    if (!fs.existsSync(uploadsDir)) {
      fs.mkdirSync(uploadsDir, { recursive: true });
    }

    const fileName = `upload-${Date.now()}-${Math.floor(Math.random() * 1000)}.${ext}`;
    const filePath = path.join(uploadsDir, fileName);

    fs.writeFileSync(filePath, dataBuffer);
    return `/uploads/${fileName}`;
  } catch (err) {
    console.error('Failed to save base64 image:', err);
    return null;
  }
}

// ----------------------------------------------------
// HTTP HELPERS
// ----------------------------------------------------
function sendJson(req, res, statusCode, data) {
  const jsonStr = JSON.stringify(data);
  const acceptEncoding = req.headers['accept-encoding'] || '';

  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, proxy-revalidate');
  res.setHeader('Pragma', 'no-cache');
  res.setHeader('Expires', '0');

  if (acceptEncoding.includes('gzip') && jsonStr.length > 1024) {
    zlib.gzip(Buffer.from(jsonStr), (err, compressed) => {
      if (!err) {
        res.writeHead(statusCode, { 'Content-Encoding': 'gzip' });
        res.end(compressed);
      } else {
        res.writeHead(statusCode, { 'Content-Length': Buffer.byteLength(jsonStr) });
        res.end(jsonStr);
      }
    });
  } else {
    res.writeHead(statusCode, { 'Content-Length': Buffer.byteLength(jsonStr) });
    res.end(jsonStr);
  }
}

function parseBody(req) {
  return new Promise((resolve) => {
    const chunks = [];
    req.on('data', chunk => chunks.push(chunk));
    req.on('end', () => {
      const buffer = Buffer.concat(chunks);
      const str = buffer.toString('utf8');
      if (!str) return resolve({});
      try {
        resolve(JSON.parse(str));
      } catch (e) {
        resolve({});
      }
    });
    req.on('error', () => resolve({}));
  });
}

// ----------------------------------------------------
// STATIC FILE SERVING
// ----------------------------------------------------
function serveStaticFile(req, res, pathname) {
  let relativePath = pathname;

  if (relativePath === '/' || relativePath === '') {
    relativePath = '/index.html';
  } else if (relativePath === '/admin') {
    relativePath = '/admin.html';
  } else if (relativePath === '/academy') {
    relativePath = '/academy.html';
  }

  const safePath = path.normalize(decodeURIComponent(relativePath)).replace(/^(\.\.[\/\\])+/, '');
  const filePath = path.join(PUBLIC_DIR, safePath);

  // Prevent directory traversal
  if (!filePath.startsWith(PUBLIC_DIR)) {
    res.writeHead(403, { 'Content-Type': 'text/plain' });
    return res.end('Access Denied');
  }

  fs.stat(filePath, (err, stats) => {
    if (err || !stats.isFile()) {
      res.writeHead(404, { 'Content-Type': 'text/plain' });
      return res.end('File Not Found');
    }

    const ext = path.extname(filePath).toLowerCase();
    const contentType = MIME_TYPES[ext] || 'application/octet-stream';

    res.setHeader('Content-Type', contentType);
    res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, proxy-revalidate');
    res.setHeader('Pragma', 'no-cache');
    res.setHeader('Expires', '0');

    const stream = fs.createReadStream(filePath);
    res.writeHead(200);
    stream.pipe(res);
  });
}

// ----------------------------------------------------
// NATIVE HTTP SERVER & ROUTING ENGINE
// ----------------------------------------------------
const server = http.createServer(async (req, res) => {
  // Global CORS headers
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Requested-With');

  // Handle CORS preflight
  if (req.method === 'OPTIONS') {
    res.writeHead(204);
    return res.end();
  }

  const parsedUrl = url.parse(req.url, true);
  const pathname = parsedUrl.pathname.replace(/\/+$/, '') || '/';
  const query = parsedUrl.query;
  const method = req.method.toUpperCase();


  // If request is not an API route, serve static file from public/
  if (!pathname.startsWith('/api')) {
    return serveStaticFile(req, res, parsedUrl.pathname);
  }

  // Parse body for write methods
  let body = {};
  if (['POST', 'PUT', 'PATCH'].includes(method)) {
    body = await parseBody(req);
  }

  const db = readDB();

  // --------------------------------------------------
  // AUTHENTICATION API
  // --------------------------------------------------
  if (pathname === '/api/login' && method === 'POST') {
    const email = (body.email || '').trim().toLowerCase();
    const password = body.password || '';
    const allowed = ['info@joesnailsparlour.co.ke', 'admin@joenailsbar.co.ke', 'admin@joenailsparlour.co.ke'];
    if (allowed.includes(email) && password === 'admin123') {
      return sendJson(req, res, 200, { success: true, token: 'token-admin-joe-nails-bar-2026' });
    }
    return sendJson(req, res, 401, { success: false, message: 'Invalid email or password' });
  }

  // --------------------------------------------------
  // SETTINGS API
  // --------------------------------------------------
  if (pathname === '/api/settings') {
    if (method === 'GET') {
      return sendJson(req, res, 200, db.settings || {});
    }
    if (method === 'PUT') {
      if (body.mainHeroImageBase64) {
        const saved = saveBase64Image(body.mainHeroImageBase64);
        if (saved) body.mainHeroImage = saved;
        delete body.mainHeroImageBase64;
      }
      db.settings = { ...db.settings, ...body };
      writeDB(db);
      return sendJson(req, res, 200, { success: true, settings: db.settings, ...db.settings });
    }
  }

  // --------------------------------------------------
  // HOMEPAGE HERO (1ST SECTION) IMAGE API
  // --------------------------------------------------
  if (pathname === '/api/homepage/hero') {
    const defaultHeroImage = '/assets/beauty_salon_hero.png';
    if (method === 'GET') {
      const heroImage = (db.settings && db.settings.mainHeroImage) ? db.settings.mainHeroImage : defaultHeroImage;
      return sendJson(req, res, 200, { success: true, heroImage });
    }
    if (method === 'PUT') {
      let finalImage = body.heroImage;
      const b64 = body.heroImageBase64 || body.imageFile;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) finalImage = saved;
      }
      db.settings = db.settings || {};
      db.settings.mainHeroImage = finalImage !== undefined ? finalImage : defaultHeroImage;
      writeDB(db);
      return sendJson(req, res, 200, { success: true, heroImage: db.settings.mainHeroImage });
    }
  }

  // --------------------------------------------------
  // SMS CAMPAIGN & LOGS API
  // --------------------------------------------------
  if (pathname === '/api/sms-logs' && method === 'GET') {
    const sortedLogs = [...(db.sms_logs || [])].sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));
    return sendJson(req, res, 200, sortedLogs);
  }

  if (pathname === '/api/send-sms' && method === 'POST') {
    const recipients = body.recipients || [];
    const message = body.message || '';
    db.sms_logs = db.sms_logs || [];
    recipients.forEach(rec => {
      db.sms_logs.push({
        id: `sms-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
        recipientName: rec.fullName || 'Client',
        phoneNumber: rec.phoneNumber || '',
        message,
        timestamp: new Date().toISOString(),
        status: 'delivered'
      });
    });
    writeDB(db);
    return sendJson(req, res, 200, { success: true, count: recipients.length });
  }

  // --------------------------------------------------
  // MEMBERS (LOYALTY CLUB) API
  // --------------------------------------------------
  if (pathname === '/api/members') {
    if (method === 'GET') {
      let result = [...(db.members || [])];
      const { search, service, birthdayMonth, date } = query;
      if (search) {
        const q = search.toLowerCase();
        result = result.filter(m =>
          (m.fullName && m.fullName.toLowerCase().includes(q)) ||
          (m.phoneNumber && m.phoneNumber.includes(q)) ||
          (m.id && m.id.toLowerCase().includes(q))
        );
      }
      if (service) {
        result = result.filter(m => m.services && m.services.includes(service));
      }
      if (birthdayMonth) {
        result = result.filter(m => {
          if (!m.birthday) return false;
          const bDate = new Date(m.birthday);
          return (bDate.getMonth() + 1) === parseInt(birthdayMonth);
        });
      }
      if (date) {
        result = result.filter(m => m.dateRegistered === date);
      }
      return sendJson(req, res, 200, result);
    }

    if (method === 'POST') {
      const { fullName, phoneNumber, birthday, services } = body;
      if (!fullName || !phoneNumber || !services || services.length === 0) {
        return sendJson(req, res, 400, { success: false, message: 'Required fields missing' });
      }

      const cleanPhone = (phone) => String(phone).replace(/\D/g, '');
      const reqCleanedPhone = cleanPhone(phoneNumber);
      const existingMember = (db.members || []).find(m => cleanPhone(m.phoneNumber) === reqCleanedPhone);

      const now = new Date();
      const dateRegistered = now.toISOString().split('T')[0];
      const timeRegistered = now.toTimeString().split(' ')[0];

      if (existingMember) {
        let previousCount = existingMember.visitCount || 0;
        let newCount = previousCount >= 5 ? 1 : previousCount + 1;
        existingMember.visitCount = newCount;
        existingMember.services = Array.from(new Set([...(existingMember.services || []), ...services]));
        if (birthday && !existingMember.birthday) {
          existingMember.birthday = birthday;
          const bDate = new Date(birthday);
          if (!isNaN(bDate.getTime())) existingMember.birthdayMonth = bDate.getMonth() + 1;
        }
        existingMember.lastSmsSent = `Visit logged on ${dateRegistered}`;

        const newVisit = {
          id: `visit-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
          memberId: existingMember.id,
          fullName: existingMember.fullName,
          phoneNumber: existingMember.phoneNumber,
          services,
          date: dateRegistered,
          time: timeRegistered
        };
        db.visits = db.visits || [];
        db.visits.push(newVisit);
        writeDB(db);
        return sendJson(req, res, 200, { success: true, member: existingMember, isFirstTime: false });
      }

      // Generate ID
      db.members = db.members || [];
      const lastMember = db.members[db.members.length - 1];
      let newIdNum = 1001;
      if (lastMember && lastMember.id) {
        const num = parseInt(lastMember.id.split('-')[1]);
        if (!isNaN(num)) newIdNum = num + 1;
      }
      const id = `JNP-${newIdNum}`;

      let bMonth = null;
      if (birthday) {
        const bDate = new Date(birthday);
        if (!isNaN(bDate.getTime())) bMonth = bDate.getMonth() + 1;
      }

      const newMember = {
        id,
        fullName,
        phoneNumber,
        birthday: birthday || '',
        birthdayMonth: bMonth,
        services,
        dateRegistered,
        timeRegistered,
        lastSmsSent: `Welcome to Loyal Club on ${dateRegistered}`,
        reminderStatus: 'Pending',
        membershipStatus: 'Active',
        earlyBirthdaySmsSent: false,
        birthdaySmsSent: false,
        birthdayDiscountRedeemed: false,
        lastBirthdayContactDate: '',
        visitCount: 1
      };

      db.members.push(newMember);
      const newVisit = {
        id: `visit-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
        memberId: id,
        fullName,
        phoneNumber,
        services,
        date: dateRegistered,
        time: timeRegistered
      };
      db.visits = db.visits || [];
      db.visits.push(newVisit);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, member: newMember, isFirstTime: true });
    }
  }

  // Member details /api/members/:id
  const memberMatch = pathname.match(/^\/api\/members\/([^\/]+)$/);
  if (memberMatch) {
    const mId = memberMatch[1];
    db.members = db.members || [];
    const index = db.members.findIndex(m => String(m.id) === mId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Member not found' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.members[index]);
    }
    if (method === 'PUT') {
      const updated = { ...db.members[index], ...body };
      if (body.birthday) {
        const bDate = new Date(body.birthday);
        if (!isNaN(bDate.getTime())) updated.birthdayMonth = bDate.getMonth() + 1;
      } else if (body.birthday === '') {
        updated.birthdayMonth = null;
      }
      db.members[index] = updated;
      writeDB(db);
      return sendJson(req, res, 200, { success: true, member: updated, id: updated.id, ...updated });
    }
    if (method === 'DELETE') {
      const deleted = db.members.splice(index, 1)[0];
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Member deleted successfully', deleted });
    }
  }

  // --------------------------------------------------
  // VISITS API
  // --------------------------------------------------
  if (pathname === '/api/visits') {
    if (method === 'GET') {
      let result = db.visits || [];
      if (query.date) {
        result = result.filter(v => v.date === query.date);
      }
      result = [...result].sort((a, b) => new Date(b.date + 'T' + (b.time || '00:00:00')) - new Date(a.date + 'T' + (a.time || '00:00:00')));
      return sendJson(req, res, 200, result);
    }

    if (method === 'POST') {
      const { memberId, services } = body;
      if (!memberId || !services || services.length === 0) {
        return sendJson(req, res, 400, { success: false, message: 'Required fields missing' });
      }

      const member = (db.members || []).find(m => m.id === memberId);
      if (!member) {
        return sendJson(req, res, 404, { success: false, message: 'Member not found' });
      }

      const now = new Date();
      const dateStr = now.toISOString().split('T')[0];
      const timeStr = now.toTimeString().split(' ')[0];

      let previousCount = member.visitCount || 0;
      let newCount = previousCount >= 5 ? 1 : previousCount + 1;
      member.visitCount = newCount;
      member.services = Array.from(new Set([...(member.services || []), ...services]));
      member.lastSmsSent = `Visit logged on ${dateStr}`;

      const newVisit = {
        id: `visit-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
        memberId: member.id,
        fullName: member.fullName,
        phoneNumber: member.phoneNumber,
        services,
        date: dateStr,
        time: timeStr
      };

      db.visits = db.visits || [];
      db.visits.push(newVisit);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, visit: newVisit, member });
    }
  }

  // --------------------------------------------------
  // SERVICES API
  // --------------------------------------------------
  if (pathname === '/api/services') {
    if (method === 'GET') {
      const cleaned = (db.services || []).map(s => {
        const { imageFile, imageBase64, ...rest } = s;
        return rest;
      });
      return sendJson(req, res, 200, cleaned);
    }

    if (method === 'POST') {
      db.services = db.services || [];
      const { title, category, description, image, imageFile, imageBase64 } = body;
      if (!title || !category) {
        return sendJson(req, res, 400, { success: false, message: 'Title and category are required.' });
      }

      let finalImage = image || '';
      const b64 = imageFile || imageBase64;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) finalImage = saved;
      }

      const newService = {
        id: `srv-${Date.now()}`,
        title,
        category,
        description: description || '',
        image: finalImage
      };

      db.services.push(newService);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, service: newService, id: newService.id, ...newService });
    }
  }

  const serviceMatch = pathname.match(/^\/api\/services\/([^\/]+)$/);
  if (serviceMatch) {
    const sId = serviceMatch[1];
    db.services = db.services || [];
    const index = db.services.findIndex(s => String(s.id) === sId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Service not found.' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.services[index]);
    }

    if (method === 'PUT') {
      const { title, category, description, image, imageFile, imageBase64 } = body;
      let finalImage = image !== undefined ? image : db.services[index].image;
      const b64 = imageFile || imageBase64;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) finalImage = saved;
      }

      const updated = {
        ...db.services[index],
        title: title !== undefined ? title : db.services[index].title,
        category: category !== undefined ? category : db.services[index].category,
        description: description !== undefined ? description : db.services[index].description,
        image: finalImage
      };

      db.services[index] = updated;
      writeDB(db);
      return sendJson(req, res, 200, { success: true, service: updated, id: updated.id, ...updated });
    }

    if (method === 'DELETE') {
      const service = db.services[index];
      if (service && service.image && service.image.startsWith('/uploads/')) {
        const filePath = path.join(PUBLIC_DIR, service.image);
        if (fs.existsSync(filePath)) {
          try { fs.unlinkSync(filePath); } catch (err) {}
        }
      }
      db.services.splice(index, 1);
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Service deleted successfully' });
    }
  }

  // --------------------------------------------------
  // GALLERY API
  // --------------------------------------------------
  if (pathname === '/api/gallery') {
    if (method === 'GET') {
      const cleaned = (db.gallery || []).map(g => {
        const { imageFile, imageBase64, ...rest } = g;
        return rest;
      });
      return sendJson(req, res, 200, cleaned);
    }

    if (method === 'POST') {
      db.gallery = db.gallery || [];
      const { service, title, price, description, category, image, imageFile, imageBase64, featured } = body;
      const svcName = service || title;
      if (!svcName || price === undefined || !category) {
        return sendJson(req, res, 400, { success: false, message: 'Required fields missing' });
      }

      let finalImage = image || '/assets/gel_x_nails.jpg';
      const b64 = imageFile || imageBase64;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) finalImage = saved;
      }

      const newPhoto = {
        id: `gal-${Date.now()}`,
        service: svcName,
        title: svcName,
        price: parseFloat(price) || 0,
        description: description || '',
        category,
        image: finalImage,
        featured: !!featured
      };

      db.gallery.push(newPhoto);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, photo: newPhoto, item: newPhoto, id: newPhoto.id, ...newPhoto });
    }
  }

  const galleryMatch = pathname.match(/^\/api\/gallery\/([^\/]+)$/);
  if (galleryMatch) {
    const gId = galleryMatch[1];
    db.gallery = db.gallery || [];
    const index = db.gallery.findIndex(g => String(g.id) === gId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Photo not found' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.gallery[index]);
    }

    if (method === 'PUT') {
      const { service, title, price, description, category, image, imageFile, imageBase64, featured } = body;
      let finalImage = image !== undefined ? image : db.gallery[index].image;
      const b64 = imageFile || imageBase64;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) finalImage = saved;
      }

      const svcName = service || title || db.gallery[index].service;
      const updated = {
        ...db.gallery[index],
        service: svcName,
        title: svcName,
        price: price !== undefined ? parseFloat(price) || 0 : db.gallery[index].price,
        description: description !== undefined ? description : db.gallery[index].description,
        category: category !== undefined ? category : db.gallery[index].category,
        featured: featured !== undefined ? !!featured : db.gallery[index].featured,
        image: finalImage
      };

      db.gallery[index] = updated;
      writeDB(db);
      return sendJson(req, res, 200, { success: true, photo: updated, item: updated, id: updated.id, ...updated });
    }

    if (method === 'DELETE') {
      const photo = db.gallery[index];
      if (photo && photo.image && photo.image.startsWith('/uploads/')) {
        const filePath = path.join(PUBLIC_DIR, photo.image);
        if (fs.existsSync(filePath)) {
          try { fs.unlinkSync(filePath); } catch (err) {}
        }
      }
      db.gallery.splice(index, 1);
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Photo deleted successfully' });
    }
  }

  // --------------------------------------------------
  // OFFERS API
  // --------------------------------------------------
  if (pathname === '/api/offers') {
    if (method === 'GET') {
      return sendJson(req, res, 200, db.offers || []);
    }

    if (method === 'POST') {
      db.offers = db.offers || [];
      const { title, description, discountPercent, expiryDate, active, category, deal, originalPrice, dealPrice } = body;
      if (!title) {
        return sendJson(req, res, 400, { success: false, message: 'Title is required' });
      }

      const newOffer = {
        id: `off-${Date.now()}`,
        title,
        category: category || 'Special Offer',
        description: description || '',
        deal: deal || '',
        discountPercent: discountPercent !== undefined ? parseInt(discountPercent) : 0,
        originalPrice: originalPrice !== undefined ? parseFloat(originalPrice) : 0,
        dealPrice: dealPrice !== undefined ? parseFloat(dealPrice) : 0,
        expiryDate: expiryDate || '',
        active: active !== undefined ? active : true
      };

      db.offers.push(newOffer);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, offer: newOffer, id: newOffer.id, ...newOffer });
    }
  }

  const offerMatch = pathname.match(/^\/api\/offers\/([^\/]+)$/);
  if (offerMatch) {
    const oId = offerMatch[1];
    db.offers = db.offers || [];
    const index = db.offers.findIndex(o => String(o.id) === oId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Offer not found' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.offers[index]);
    }

    if (method === 'PUT') {
      const updated = { ...db.offers[index], ...body };
      if (body.discountPercent !== undefined) updated.discountPercent = parseInt(body.discountPercent);
      if (body.originalPrice !== undefined) updated.originalPrice = parseFloat(body.originalPrice);
      if (body.dealPrice !== undefined) updated.dealPrice = parseFloat(body.dealPrice);

      db.offers[index] = updated;
      writeDB(db);
      return sendJson(req, res, 200, { success: true, offer: updated, id: updated.id, ...updated });
    }

    if (method === 'DELETE') {
      db.offers.splice(index, 1);
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Offer deleted successfully' });
    }
  }

  // --------------------------------------------------
  // BOOKINGS API
  // --------------------------------------------------
  if (pathname === '/api/bookings') {
    if (method === 'GET') {
      const bookings = db.bookings || [];
      const sorted = [...bookings].sort((a, b) => new Date(b.createdDate || b.createdAt || 0) - new Date(a.createdDate || a.createdAt || 0));
      return sendJson(req, res, 200, sorted);
    }

    if (method === 'POST') {
      const { fullName, phoneNumber, bookingDate, slot } = body;
      if (!fullName || !phoneNumber || !bookingDate) {
        return sendJson(req, res, 400, { success: false, message: 'Required fields missing' });
      }

      db.bookings = db.bookings || [];
      const isBooked = db.bookings.some(b =>
        b.bookingDate && b.bookingDate.split('T')[0] === bookingDate.split('T')[0] &&
        (b.slot || '').toLowerCase() === (slot || '').toLowerCase() &&
        b.status !== 'Cancelled'
      );

      if (isBooked) {
        return sendJson(req, res, 400, { success: false, message: 'This slot has already been booked. Please choose another date or time.' });
      }

      const newBooking = {
        id: `bk-${Date.now()}`,
        fullName,
        phoneNumber,
        bookingDate,
        slot: slot || '',
        status: 'Pending',
        createdDate: new Date().toISOString()
      };

      db.bookings.push(newBooking);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, booking: newBooking, id: newBooking.id, ...newBooking });
    }
  }

  const bookingMatch = pathname.match(/^\/api\/bookings\/([^\/]+)$/);
  if (bookingMatch) {
    const bId = bookingMatch[1];
    db.bookings = db.bookings || [];
    const index = db.bookings.findIndex(b => String(b.id) === bId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Booking not found' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.bookings[index]);
    }

    if (method === 'PUT') {
      db.bookings[index] = { ...db.bookings[index], ...body };
      writeDB(db);
      return sendJson(req, res, 200, { success: true, booking: db.bookings[index], id: db.bookings[index].id, ...db.bookings[index] });
    }

    if (method === 'DELETE') {
      db.bookings.splice(index, 1);
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Booking deleted successfully' });
    }
  }

  // --------------------------------------------------
  // STUDENTS ACADEMY ENROLLMENT API
  // --------------------------------------------------
  if (pathname === '/api/students') {
    if (method === 'GET') {
      const students = db.students || [];
      const sorted = [...students].sort((a, b) => new Date(b.dateRegistered || b.enrollmentDate || 0) - new Date(a.dateRegistered || a.enrollmentDate || 0));
      return sendJson(req, res, 200, sorted);
    }

    if (method === 'POST') {
      const { fullName, phoneNumber, course, preferredBatch, experienceLevel } = body;
      if (!fullName || !phoneNumber || !course) {
        return sendJson(req, res, 400, { success: false, message: 'Required student fields missing' });
      }

      db.students = db.students || [];
      let newIdNum = 1001;
      if (db.students.length > 0) {
        const lastStudent = db.students[db.students.length - 1];
        if (lastStudent && lastStudent.id) {
          const num = parseInt(lastStudent.id.split('-')[1]);
          if (!isNaN(num)) newIdNum = num + 1;
        }
      }

      const id = `STU-${newIdNum}`;
      const newStudent = {
        id,
        fullName,
        phoneNumber,
        course,
        preferredBatch: preferredBatch || 'Morning Batch',
        experienceLevel: experienceLevel || 'Beginner',
        dateRegistered: new Date().toISOString().split('T')[0],
        status: 'Pending'
      };

      db.students.push(newStudent);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, student: newStudent, id: newStudent.id, ...newStudent });
    }
  }

  const studentMatch = pathname.match(/^\/api\/students\/([^\/]+)$/);
  if (studentMatch) {
    const sId = studentMatch[1];
    db.students = db.students || [];
    const index = db.students.findIndex(s => String(s.id) === sId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Student not found' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.students[index]);
    }

    if (method === 'PUT') {
      db.students[index] = { ...db.students[index], ...body };
      writeDB(db);
      return sendJson(req, res, 200, { success: true, student: db.students[index], id: db.students[index].id, ...db.students[index] });
    }

    if (method === 'DELETE') {
      db.students.splice(index, 1);
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Student deleted successfully' });
    }
  }

  // --------------------------------------------------
  // LEGEND K ACADEMY: COURSES MANAGEMENT API
  // --------------------------------------------------
  if (pathname === '/api/academy/courses') {
    if (method === 'GET') {
      return sendJson(req, res, 200, db.academy_courses || []);
    }

    if (method === 'POST') {
      db.academy_courses = db.academy_courses || [];
      let imageUrl = body.image || '/assets/academy_students_practical.jpg';
      const b64 = body.imageBase64 || body.imageFile;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) imageUrl = saved;
      }

      let modules = body.modules || [];
      if (typeof modules === 'string') {
        modules = modules.split('\n').map(m => m.trim()).filter(Boolean);
      }

      let feeNum = 0;
      try {
        feeNum = parseFloat(body.fee) || 0;
      } catch (e) {
        feeNum = 0;
      }

      const newCourse = {
        id: `crs-${Date.now()}`,
        name: body.name || 'Untitled Course',
        category: body.category || 'Specialized Masterclass',
        ribbon: body.ribbon || '',
        duration: body.duration || '1 Month',
        classSize: body.classSize || 'Max 8 Students/Batch',
        overview: body.overview || '',
        modules,
        kitIncluded: body.kitIncluded || 'Starter Kit Included',
        fee: feeNum,
        image: imageUrl
      };

      db.academy_courses.push(newCourse);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, course: newCourse, id: newCourse.id, ...newCourse });
    }
  }

  const courseMatch = pathname.match(/^\/api\/academy\/courses\/([^\/]+)$/);
  if (courseMatch) {
    const cId = courseMatch[1];
    db.academy_courses = db.academy_courses || [];
    const index = db.academy_courses.findIndex(c => String(c.id) === cId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Course not found' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.academy_courses[index]);
    }

    if (method === 'PUT') {
      let imageUrl = body.image !== undefined ? body.image : db.academy_courses[index].image;
      const b64 = body.imageBase64 || body.imageFile;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) imageUrl = saved;
      }

      let modules = db.academy_courses[index].modules;
      if (body.modules !== undefined) {
        modules = Array.isArray(body.modules)
          ? body.modules
          : body.modules.split('\n').map(m => m.trim()).filter(Boolean);
      }

      let feeNum = db.academy_courses[index].fee;
      if (body.fee !== undefined) {
        feeNum = parseFloat(body.fee) || 0;
      }

      db.academy_courses[index] = {
        ...db.academy_courses[index],
        name: body.name !== undefined ? body.name : db.academy_courses[index].name,
        category: body.category !== undefined ? body.category : db.academy_courses[index].category,
        ribbon: body.ribbon !== undefined ? body.ribbon : db.academy_courses[index].ribbon,
        duration: body.duration !== undefined ? body.duration : db.academy_courses[index].duration,
        classSize: body.classSize !== undefined ? body.classSize : db.academy_courses[index].classSize,
        overview: body.overview !== undefined ? body.overview : db.academy_courses[index].overview,
        modules,
        kitIncluded: body.kitIncluded !== undefined ? body.kitIncluded : db.academy_courses[index].kitIncluded,
        fee: feeNum,
        image: imageUrl
      };

      writeDB(db);
      return sendJson(req, res, 200, { success: true, course: db.academy_courses[index], id: db.academy_courses[index].id, ...db.academy_courses[index] });
    }

    if (method === 'DELETE') {
      db.academy_courses.splice(index, 1);
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Course deleted successfully' });
    }
  }

  // --------------------------------------------------
  // LEGEND K ACADEMY: CAMPUS GALLERY API
  // --------------------------------------------------
  if (pathname === '/api/academy/gallery') {
    if (method === 'GET') {
      return sendJson(req, res, 200, db.academy_gallery || []);
    }

    if (method === 'POST') {
      db.academy_gallery = db.academy_gallery || [];
      let imageUrl = body.image || '/assets/academy_students_practical.jpg';
      const b64 = body.imageBase64 || body.imageFile;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) imageUrl = saved;
      }

      const newItem = {
        id: `acad-${Date.now()}`,
        title: body.title || 'Academy Activity',
        category: body.category || 'campus',
        categoryLabel: body.categoryLabel || body.category || 'Campus Life',
        description: body.description || '',
        image: imageUrl,
        ribbonTitle: body.ribbonTitle || body.title || 'Practical Session'
      };

      db.academy_gallery.push(newItem);
      writeDB(db);
      return sendJson(req, res, 201, { success: true, item: newItem, id: newItem.id, ...newItem });
    }
  }

  const acadGalMatch = pathname.match(/^\/api\/academy\/gallery\/([^\/]+)$/);
  if (acadGalMatch) {
    const aId = acadGalMatch[1];
    db.academy_gallery = db.academy_gallery || [];
    const index = db.academy_gallery.findIndex(g => String(g.id) === aId);

    if (index === -1) {
      return sendJson(req, res, 404, { success: false, message: 'Academy gallery item not found' });
    }

    if (method === 'GET') {
      return sendJson(req, res, 200, db.academy_gallery[index]);
    }

    if (method === 'PUT') {
      let imageUrl = body.image !== undefined ? body.image : db.academy_gallery[index].image;
      const b64 = body.imageBase64 || body.imageFile;
      if (b64) {
        const saved = saveBase64Image(b64);
        if (saved) imageUrl = saved;
      }

      db.academy_gallery[index] = {
        ...db.academy_gallery[index],
        title: body.title !== undefined ? body.title : db.academy_gallery[index].title,
        category: body.category !== undefined ? body.category : db.academy_gallery[index].category,
        categoryLabel: body.categoryLabel !== undefined ? body.categoryLabel : db.academy_gallery[index].categoryLabel,
        description: body.description !== undefined ? body.description : db.academy_gallery[index].description,
        image: imageUrl
      };

      writeDB(db);
      return sendJson(req, res, 200, { success: true, item: db.academy_gallery[index], id: db.academy_gallery[index].id, ...db.academy_gallery[index] });
    }

    if (method === 'DELETE') {
      db.academy_gallery.splice(index, 1);
      writeDB(db);
      return sendJson(req, res, 200, { success: true, message: 'Academy gallery item deleted successfully' });
    }
  }

  // --------------------------------------------------
  // LEGEND K ACADEMY: HERO & SITE MEDIA MANAGEMENT API
  // --------------------------------------------------
  if (pathname === '/api/academy/media') {
    const defaultMedia = {
      heroImage: '/assets/legend_k_academy_interior.jpg',
      kitImage: '/assets/student_starter_kit.jpg',
      homeImage: ''
    };

    if (method === 'GET') {
      return sendJson(req, res, 200, db.academy_media || defaultMedia);
    }

    if (method === 'PUT') {
      db.academy_media = db.academy_media || defaultMedia;

      if (body.heroImage !== undefined) db.academy_media.heroImage = body.heroImage;
      if (body.heroImageBase64) {
        const saved = saveBase64Image(body.heroImageBase64);
        if (saved) db.academy_media.heroImage = saved;
      }

      if (body.kitImage !== undefined) db.academy_media.kitImage = body.kitImage;
      if (body.kitImageBase64) {
        const saved = saveBase64Image(body.kitImageBase64);
        if (saved) db.academy_media.kitImage = saved;
      }

      if (body.homeImage !== undefined) db.academy_media.homeImage = body.homeImage;
      if (body.homeImageBase64) {
        const saved = saveBase64Image(body.homeImageBase64);
        if (saved) db.academy_media.homeImage = saved;
      }

      writeDB(db);
      return sendJson(req, res, 200, { success: true, media: db.academy_media, ...db.academy_media });
    }
  }

  // Fallback 404 for unhandled API endpoints
  return sendJson(req, res, 404, { success: false, message: 'API Route Not Found' });
});

server.listen(PORT, '0.0.0.0', () => {
  console.log(`============================================================`);
  console.log(`⚡ Joe's Nails Bar & Legend K Beauty Academy`);
  console.log(`Pure Vanilla HTML/CSS/JS Stack (Zero Frameworks, Native Node.js)`);
  console.log(`Server listening on http://localhost:${PORT}`);
  console.log(`============================================================`);
});
