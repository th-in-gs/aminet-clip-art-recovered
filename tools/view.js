// Shows one picture at a chosen scale. view.xhtml?corrected-size/Borders2/circle_flowers.png
// Waits for the page itself, because XHTML documents ignore defer on script elements.
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  var match = /^(original-size|corrected-size|as-found|preview|vector)\/([\w-]+)\/([\w-]+)\.(png|svg)$/.exec(decodeURIComponent(location.search.slice(1)));
  var img = document.getElementById('picture');
  var info = document.getElementById('info');
  if (!match) { info.textContent = 'No picture chosen. Pick one from a contact sheet.'; return; }
  var path = match[0], folder = match[1], set = match[2], name = match[3];
  var scale = '1';

  document.title = name + ' (' + set + ')';
  document.getElementById('name').textContent = set + '/' + name;
  document.getElementById('back').href = set + '.xhtml#' + name;
  document.getElementById('file').href = '../' + path;

  var detail = (window.DETAILS || {})[set + '/' + name] || { about: '', changes: [] };
  document.getElementById('about').textContent = detail.about;
  var isEps = set.indexOf('eps-') === 0;
  document.getElementById('changes-title').hidden = isEps;
  if (!isEps) {
    (detail.changes.length ? detail.changes : ['Nothing. This picture is just as it was stored.']).forEach(function (text) {
      var li = document.createElementNS('http://www.w3.org/1999/xhtml', 'li');
      li.textContent = text;
      document.getElementById('changes').appendChild(li);
    });
  }

  var forms = document.getElementById('forms');
  if (!isEps) {
    [['original-size', 'Original size'], ['corrected-size', 'Corrected']].concat(detail.found ? [['as-found', 'As found']] : []).forEach(function (f) {
      var a = document.createElementNS('http://www.w3.org/1999/xhtml', 'a');
      a.textContent = f[1];
      a.href = 'view.xhtml?' + f[0] + '/' + set + '/' + name + '.png';
      if (f[0] === folder) { a.setAttribute('aria-current', 'page'); }
      forms.appendChild(a);
    });
  }

  function apply() {
    var fit = scale === 'fit';
    img.className = fit ? 'fit' : 'exact';
    img.style.width = fit ? '' : img.naturalWidth * Number(scale) + 'px';
    img.style.height = fit ? '' : img.naturalHeight * Number(scale) + 'px';
    Array.prototype.forEach.call(document.querySelectorAll('button[data-scale]'), function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-scale') === scale));
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll('button[data-scale]'), function (b) {
    b.addEventListener('click', function () { scale = b.getAttribute('data-scale'); apply(); });
  });
  img.addEventListener('load', function () {
    info.textContent = img.naturalWidth + '×' + img.naturalHeight + ' pixels';
    apply();
  });
  img.addEventListener('error', function () { info.textContent = 'This picture could not be loaded.'; });
  img.alt = name;
  img.src = '../' + path;
});
