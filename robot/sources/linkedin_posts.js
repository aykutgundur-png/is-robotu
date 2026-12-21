// LinkedIn gonderi aramasi ("#hiring") sayfasini okur. Hirepair'in scripts/linkedin_posts.js
// betiginden uyarlanmistir (Turkce arayuz: "1 hafta ·", "3 gün ·" vb.).
// Kullanim: /search/results/content/?keywords=<kelimeler>&sortBy=%22date_posted%22 sayfasinda,
// sayfa yuklendikten sonra TEK javascript cagrisinda bu govdenin tamami calistirilir.
// Sonuc window.__irPosts icine JSON metin olarak yazilir; donus degeri ozet:
//   "okunan <N> saklanan <K> uzunluk <L>"  (=, ; icermez: arac bunlari cerez sanip engelliyor)
// JSON parca parca okunur: [0,1,2].map(i => window.__irPosts.slice(i*900, i*900+900)) -> ~2700 karakter/cagri
// Her kayit: {name, profile, days, emails, text}. Yalnizca MAX_DAYS gunden yeni gonderiler tutulur.
// Sadece okur: hicbir seye tiklamaz, begenmez, mesaj gondermez.
(async () => {
  const MAX_DAYS = 7;
  const TEXT_LEN = 500;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  await wait(6000);
  for (let i = 0; i < 2; i++) { window.scrollTo(0, document.body.scrollHeight); await wait(3000); }
  const low = s => (s || '').replace(/İ/g, 'i').replace(/I/g, 'ı').toLowerCase();
  // Turkce ve Ingilizce yas birimleri -> gun
  const UNIT = {
    'dk': 0, 'dakika': 0, 'sa': 0, 'saat': 0, 'g': 1, 'gün': 1, 'hf': 7, 'hafta': 7,
    'ay': 30, 'yıl': 365, 'y': 365, 'm': 0, 'h': 0, 'd': 1, 'w': 7, 'mo': 30, 'yr': 365,
  };
  const posts = [...document.querySelectorAll('[componentkey^="expanded"]')]
    .filter(e => /FeedType_/.test(e.getAttribute('componentkey')));
  const seen = new Set();
  const rows = [];
  for (const p of posts) {
    const text = (p.innerText || '').replace(/\s+/g, ' ').trim();
    const m = text.match(/(?:^|\s)(\d+)\s?(dakika|saat|gün|hafta|ay|yıl|dk|sa|hf|mo|yr|m|h|d|w|g|y)\s?[•·]/);
    const days = m && m[2] in UNIT ? Number(m[1]) * UNIT[m[2]] : -1;
    if (days > MAX_DAYS) continue;
    const a = p.querySelector('a[href*="/in/"], a[href*="/company/"]');
    const profile = a ? a.getAttribute('href').split('?')[0] : '';
    const name = (text.match(/gönderisi\s+(.+?)\s+·/) || text.match(/^(.+?)\s+·/) || [, ''])[1].slice(0, 80);
    const rest = m ? text.slice(m.index + m[0].length) : text;
    const body = rest.replace(/^\s*(Düzenlendi\s*[•·]|Edited\s*[•·])?\s*/i, '').trim();
    const key = low(body).replace(/[^a-zçğıöşü0-9]/g, '').slice(0, 120);
    if (!key || seen.has(key)) continue;
    seen.add(key);
    const emails = [...new Set(text.match(/[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g) || [])];
    rows.push({ name, profile, days, emails, text: body.slice(0, TEXT_LEN) });
  }
  window.__irPosts = JSON.stringify(rows);
  return 'okunan ' + posts.length + ' saklanan ' + rows.length + ' uzunluk ' + window.__irPosts.length;
})()
