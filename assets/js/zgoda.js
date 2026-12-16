/* Zgoda na pliki cookies i statystyki odwiedzin (Google Analytics 4).
   Google Analytics ładuje się dopiero po kliknięciu „Zgadzam się”. Przed zgodą i po odmowie strona nie łączy się z Google.
   Wybór zapisujemy w ciasteczku fi_zgoda ("tak" albo "nie") na 12 miesięcy. Link „Ustawienia cookies” w stopce
   otwiera baner ponownie, więc zgodę można w każdej chwili wycofać (polityka prywatności, pkt 7).
   Gdy GA_ID jest pusty, skrypt nic nie robi: bez banera i bez ciasteczek. */
(function () {
  'use strict';
  var GA_ID = 'G-WS6KYTRWQF';               // identyfikator pomiaru G-… z Google Analytics (konto funduszindex@knrkindex.pl)
  var NAZWA = 'fi_zgoda';
  var WAZNOSC = 365 * 24 * 60 * 60; // sekundy
  var zaladowane = false;

  function t(s) { return window.FI ? window.FI.t(s) : s; }

  function wybor() {
    var m = document.cookie.match(/(?:^|;\s*)fi_zgoda=(tak|nie)\b/);
    return m ? m[1] : null;
  }

  function zapisz(v) {
    document.cookie = NAZWA + '=' + v + '; Max-Age=' + WAZNOSC + '; Path=/; SameSite=Lax' +
      (location.protocol === 'https:' ? '; Secure' : '');
  }

  /* Usuwa ciasteczka Google Analytics (_ga i _ga_…) po wycofaniu zgody. */
  function usunCiasteczkaGA() {
    document.cookie.split(';').forEach(function (c) {
      var n = c.split('=')[0].trim();
      if (n === '_ga' || n.indexOf('_ga_') === 0) {
        ['', '; Domain=' + location.hostname].forEach(function (d) {
          document.cookie = n + '=; Max-Age=0; Path=/' + d;
        });
      }
    });
  }

  function wlaczGA() {
    if (zaladowane || !GA_ID) return;
    zaladowane = true;
    window['ga-disable-' + GA_ID] = false;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('consent', 'default', {
      ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: 'granted'
    });
    window.gtag('js', new Date());
    window.gtag('config', GA_ID, {
      cookie_domain: location.hostname,         // tylko fundusz.knrkindex.pl, nie cała domena koła
      allow_google_signals: false,
      allow_ad_personalization_signals: false
    });
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA_ID);
    document.head.appendChild(s);
  }

  function wylaczGA() {
    if (!GA_ID) return;
    window['ga-disable-' + GA_ID] = true;
    if (window.gtag) window.gtag('consent', 'update', { analytics_storage: 'denied' });
    usunCiasteczkaGA();
  }

  var baner = null;

  function pokazBaner() {
    if (baner) { baner.hidden = false; baner.querySelector('button').focus(); return; }
    var base = window.FI ? window.FI.base : '';
    baner = document.createElement('section');
    baner.className = 'zgoda';
    baner.setAttribute('aria-label', t('Pliki cookies'));
    baner.innerHTML =
      '<p><b>' + t('Statystyki odwiedzin') + '</b> ' +
      t('Chcemy wiedzieć, które analizy i artykuły czytacie i skąd do nas trafiacie. Jeśli się zgodzisz, użyjemy do tego Google Analytics i plików cookies. Bez zgody strona działa tak samo.') +
      ' <a href="' + base + 'polityka-prywatnosci.html#cookies">' + t('Więcej w polityce prywatności') + '</a></p>' +
      '<div class="zgoda-przyciski">' +
      '<button type="button" class="btn btn-ghost" data-zgoda="nie">' + t('Nie zgadzam się') + '</button>' +
      '<button type="button" class="btn btn-ghost" data-zgoda="tak">' + t('Zgadzam się') + '</button>' +
      '</div>';
    baner.addEventListener('click', function (e) {
      var b = e.target.closest('[data-zgoda]');
      if (!b) return;
      var v = b.getAttribute('data-zgoda');
      zapisz(v);
      if (v === 'tak') wlaczGA(); else wylaczGA();
      baner.hidden = true;
    });
    document.body.appendChild(baner);
  }

  function linkWStopce() {
    var miejsce = document.querySelector('.site-footer .legal-links');
    if (!miejsce) return;
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'link-button';
    b.textContent = t('Ustawienia cookies');
    b.addEventListener('click', pokazBaner);
    miejsce.insertBefore(b, miejsce.querySelector('a[href*="regulamin"]') || null);
  }

  if (!GA_ID) return;
  if (wybor() === 'tak') wlaczGA();
  document.addEventListener('DOMContentLoaded', function () {
    linkWStopce();
    if (!wybor()) pokazBaner();
  });
})();
