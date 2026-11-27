# Joe's Nails Bar & Legend K Beauty Academy

> Premium Luxury Beauty Salon & Professional Academy Web Application
> **Tech Stack:** 100% Pure Vanilla HTML, CSS & JavaScript (Zero Frameworks, Native Node.js Standard Library).

---

## 🌟 Architecture Overview

- **Backend:** Native Node.js HTTP Server (`server.js`)
  - Built strictly using Node.js built-in standard library modules (`http`, `fs`, `path`, `url`, `zlib`).
  - **Zero external packages or dependencies** — no Express, no Django, no body-parser, no external frameworks.
  - Native JSON body parsing up to 50MB for smooth base64 image uploads.
  - Full REST API with native CORS preflight, error handling, and GZIP compression.
  - Serves static assets (`.html`, `.css`, `.js`, images, fonts, uploads) with secure path normalization and appropriate MIME headers.
- **Frontend:** Pure Semantic HTML5, Vanilla CSS3, and Modern Vanilla JavaScript:
  - `public/index.html`: Salon Homepage (VIP Loyal Club, Services, Pricelist, Client Gallery, Offers, Booking, Contact).
  - `public/academy.html`: Legend K Beauty Academy (Programs, Starter Kits, Student Experience Carousel, Online Enrollment).
  - `public/admin.html`: Staff Administration Portal (Bookings, VIPs, Services, Gallery Carousel Photos, SMS Campaigns, Analytics).
  - `public/css/`: Vanilla CSS stylesheets (`style.css`, `academy-style.css`, `admin-style.css`, `spinner.css`).
  - `public/js/`: High-performance AJAX client (`ajax-client.js`), app logic (`app.js`), and admin logic (`admin.js`).
- **Database:** JSON-based persistence engine (`data/db.json`) with in-memory caching and debounced asynchronous disk writes.
- **Media Storage:** User-uploaded media saved as binary files directly to `public/uploads/`.

---

## 🚀 How to Run the Website

### Prerequisites
- Node.js installed (any LTS or modern version).

### Starting the Server
Run either of the following commands in the workspace root:

```bash
npm start
```
or
```bash
node server.js
```

### Accessing the Web Pages
- **Joe's Nails Bar (Main Salon):** [http://localhost:3000/](http://localhost:3000/)
- **Legend K Beauty Academy:** [http://localhost:3000/academy.html](http://localhost:3000/academy.html)
- **Staff Administration Portal:** [http://localhost:3000/admin.html](http://localhost:3000/admin.html)
  - **Default Login:** `info@joesnailsparlour.co.ke` / `admin123`
