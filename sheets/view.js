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
  var fileLink = document.getElementById('file');
  fileLink.href = '../' + path;

  var detail = (window.DETAILS || {})[set + '/' + name] || { about: '', changes: [], versions: [] };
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
    var labels = { 'original-size': 'Original size', 'corrected-size': 'Corrected', 'as-found': 'As found' };
    // with a single version there is nothing to switch between
    (detail.versions.length > 1 ? detail.versions : []).map(function (v) { return [v, labels[v]]; }).forEach(function (f) {
      var a = document.createElementNS('http://www.w3.org/1999/xhtml', 'a');
      a.textContent = f[1];
      a.href = 'view.xhtml?' + f[0] + '/' + set + '/' + name + '.png';
      if (f[0] === folder) { a.setAttribute('aria-current', 'page'); }
      a.addEventListener('click', function (event) {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) { return; }
        event.preventDefault();
        show(f[0], a);
      });
      forms.appendChild(a);
    });
  }

  // Swap to another version in place, keeping the zoom and the part of the picture in view.
  var latest = 0;
  function show(newFolder, link) {
    var newPath = newFolder + '/' + set + '/' + name + '.png';
    var ticket = ++latest;
    var next = new Image();
    next.onload = function () {
      if (ticket !== latest) { return; }
      var stage = img.parentNode;
      var x = (stage.scrollLeft + stage.clientWidth / 2) / stage.scrollWidth;
      var y = (stage.scrollTop + stage.clientHeight / 2) / stage.scrollHeight;
      img.addEventListener('load', function () {
        stage.scrollLeft = x * stage.scrollWidth - stage.clientWidth / 2;
        stage.scrollTop = y * stage.scrollHeight - stage.clientHeight / 2;
      }, { once: true });
      img.src = '../' + newPath;
      fileLink.href = '../' + newPath;
      Array.prototype.forEach.call(forms.children, function (a) { a.removeAttribute('aria-current'); });
      link.setAttribute('aria-current', 'page');
      try { history.replaceState(null, '', 'view.xhtml?' + newPath); } catch (e) { /* not allowed on pages opened from disk */ }
    };
    next.onerror = function () { if (ticket === latest) { info.textContent = 'This picture could not be loaded.'; } };
    next.src = '../' + newPath;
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
