// Bộ đếm lượt truy cập chung (Google Analytics 4) cho mọi trang ở thanhpikachu-design.github.io. Sửa ở đây là mọi trang con theo.
//   Trang thường:     <script defer src="/dem.js"></script>
//   Trang chơi game:  <script defer src="/dem.js" data-cho="#tai"></script>   data-cho: đợi màn chờ này biến mất (nhiều nhất 10 giây) rồi mới nạp, để game mở nhanh như cũ.
//   Game báo việc:    window.dem?.('play_start')   window.dem?.('day_done', {day: 5})   Tên khác, chữ, thông số lạ đều bị bỏ.
// Không bao giờ dùng cho quảng cáo. Ở châu Âu, Anh, Thụy Sĩ, Việt Nam không đặt cookie. Không nạp gì khi trình duyệt bật Global Privacy Control hoặc Do Not Track,
// khi khách đã tắt ở trang chính sách, khi mở bằng máy thử tự động, hay ở địa chỉ khác (máy cục bộ, cổng game). Bị chặn hay mất mạng thì im lặng.
// Không đếm máy của mình: mở một trang bất kỳ kèm ?dem=0 trên máy đó. Đếm lại: ?dem=1.
(() => {
  'use strict';
  const MA = 'G-K13R406BMM';      // mã đo lường dạng G-XXXXXXXXXX của ứng dụng web "Studio Website". Để trống thì không nạp gì.
  const TRANG = 'thanhpikachu-design.github.io';
  const VIEC = new Map([['play_start', {}], ['day_done', {day: 'level'}]]);      // việc được gửi, và tên thông số bên Google. "level" có sẵn trong báo cáo, khỏi khai báo thêm.
  const KHONG_COOKIE = 'AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO GB CH VN AX GF GP MF MQ RE YT'.split(' ');
  const D = document, the = D.currentScript, N = navigator;
  const doc = () => { try { return localStorage.getItem('dem'); } catch { return null; } };
  const ghi = v => { try { v === '0' ? localStorage.setItem('dem', v) : localStorage.removeItem('dem'); } catch { /* trình duyệt không cho lưu */ } };
  let tat = false;
  window.dem = () => {};

  /** Tắt ngay trong trang đang mở và xóa cookie đếm. */
  function tatDem() {
    tat = true; if (MA) window['ga-disable-' + MA] = true;
    for (const c of D.cookie.split(';')) { const k = c.split('=')[0].trim(); if (/^_ga(_|$)/.test(k)) for (const m of ['', ';domain=' + location.hostname]) D.cookie = k + '=;path=/;max-age=0' + m; }
  }
  const hoi = new URLSearchParams(location.search).get('dem');
  if (hoi === '0' || hoi === '1') ghi(hoi);
  if (hoi === '0' || doc() === '0') tatDem();

  /** Liên kết "tắt đếm" trên trang chính sách: <a data-dem href="?dem=0">. Có dấu ✓ là đang tắt, bấm lần nữa thì bật lại từ trang mở sau. */
  const nutTat = () => { for (const a of D.querySelectorAll('a[data-dem]')) {
    const chu = a.textContent, ve = () => { a.textContent = chu + (tat ? ' ✓' : ''); a.setAttribute('aria-pressed', tat); }; a.setAttribute('role', 'button'); ve();
    a.addEventListener('click', e => { e.preventDefault(); if (tat) { tat = false; ghi('1'); } else { ghi('0'); tatDem(); } ve(); });
  } };
  D.readyState === 'loading' ? D.addEventListener('DOMContentLoaded', nutTat, {once: true}) : nutTat();

  const tuChoi = N.globalPrivacyControl === true || [N.doNotTrack, window.doNotTrack].some(x => x === '1' || x === 'yes');
  if (!MA || tat || tuChoi || N.webdriver || location.protocol !== 'https:' || location.hostname !== TRANG) return;

  /** Địa chỉ gửi đi chỉ giữ các thông số utm_, bỏ mọi thứ khác sau dấu hỏi. */
  const sach = (u, utm) => { try { const x = new URL(u), g = new URLSearchParams(); if (utm) for (const [k, v] of x.searchParams) if (/^utm_[a-z_]{2,20}$/.test(k) && !v.includes('@')) g.set(k, v.slice(0, 100)); x.search = g; x.hash = ''; return x.href; } catch { return ''; } };
  /** Trang nhiều thứ tiếng tự chuyển sang tiếng của khách, lúc đó trang giới thiệu khách tới bị mất: trang đầu cất lại ở dem_tu. */
  let tu = D.referrer; try { const cat = sessionStorage.getItem('dem_tu'); sessionStorage.removeItem('dem_tu'); if (cat !== null && (!tu || new URL(tu).origin === location.origin)) tu = cat; } catch { /* không có kho phiên */ }

  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  const khong = {ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied'};
  gtag('consent', 'default', {...khong, analytics_storage: 'granted'});
  gtag('consent', 'default', {...khong, analytics_storage: 'denied', region: KHONG_COOKIE});
  gtag('set', 'ads_data_redaction', true);
  gtag('js', new Date());
  gtag('config', MA, {allow_google_signals: false, allow_ad_personalization_signals: false, cookie_domain: 'none', cookie_expires: 34128000 /* 13 tháng */, cookie_flags: 'SameSite=Lax;Secure', page_location: sach(location.href, true), page_referrer: sach(tu, false)});
  window.dem = (ten, so) => {
    const k = VIEC.get(ten); if (!k || tat) return; const g = {};
    for (const [a, b] of Object.entries(k)) { const v = Math.trunc(Number(so?.[a])); if (v >= 0 && v < 1e6) g[b] = v; }
    gtag('event', ten, g);
  };

  const nap = () => { if (tat) return; const s = D.createElement('script'); s.async = true; s.src = 'https://www.googletagmanager.com/gtag/js?id=' + MA; s.onerror = () => s.remove(); D.head.append(s); };
  const ranh = () => window.requestIdleCallback ? requestIdleCallback(nap, {timeout: 3000}) : setTimeout(nap, 300);
  const sau = () => {
    const cho = the?.dataset.cho, han = Date.now() + 10000; if (!cho) return ranh();
    const h = setInterval(() => { if (D.querySelector(cho) && Date.now() < han) return; clearInterval(h); ranh(); }, 250);
  };
  D.readyState === 'complete' ? sau() : addEventListener('load', sau, {once: true});
})();
