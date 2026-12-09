/* Strona Linki: dokłada na górze najnowszy artykuł z data/artykuly.json. */
(function () {
  'use strict';
  var FI = window.FI, esc = FI.esc;
  FI.json('artykuly.json').then(function (lista) {
    var a = lista.slice().sort(function (x, y) { return String(y.data).localeCompare(String(x.data)); })[0];
    if (!a || !a.link) return;
    var l = FI.lang === 'en' && a.link_en ? a.link_en : a.link;
    var adres = /^https?:/.test(l) ? l : FI.base + l;
    document.getElementById('najnowszy-lista').innerHTML =
      '<li><a class="link-row link-row-main" href="' + esc(adres) + '"><span><b>' + esc(FI.t(a.tytul)) + '</b><span>' +
      esc(a.autor || '') + ' · ' + FI.data(a.data) + '</span></span><i aria-hidden="true">→</i></a></li>';
    document.getElementById('najnowszy').hidden = false;
  });
})();
