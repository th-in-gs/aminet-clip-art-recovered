// Shows one picture at a chosen scale. view.xhtml?corrected-size/Borders2/circle_flowers.png
// Waits for the page itself, because XHTML documents ignore defer on script elements.
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  var XHTML = 'http://www.w3.org/1999/xhtml';
  var match = /^(original-size|corrected-size|as-found|pieces|preview|vector)\/([\w-]+)\/([\w-]+)\.(png|svg)$/.exec(decodeURIComponent(location.search.slice(1)));
  var img = document.getElementById('picture');
  var stage = img.parentNode;
  var info = document.getElementById('info');
  if (!match) { info.textContent = 'No picture chosen. Pick one from a contact sheet.'; return; }
  var path = match[0], folder = match[1], set = match[2], name = match[3], type = match[4];

  document.title = name + ' (' + set + ')';
  document.getElementById('name').textContent = set + '/' + name;
  var fileLink = document.getElementById('file');
  fileLink.href = '../' + path;

  var detail = (window.DETAILS || {})[set + '/' + name] || { about: '', changes: [], versions: [] };
  document.getElementById('about').textContent = detail.about;
  document.getElementById('back').href = detail.piece ? 'pieces.xhtml#' + detail.piece : set + '.xhtml#' + name;
  if (detail.link) {
    var related = document.getElementById('related');
    related.textContent = detail.link[0];
    related.href = detail.link[1];
    related.hidden = false;
  }
  // EPS pictures and cut-out pieces have no corrections to list
  var plain = set.indexOf('eps-') === 0 || Boolean(detail.piece);
  document.getElementById('changes-title').hidden = plain;
  if (!plain) {
    (detail.changes.length ? detail.changes : ['Nothing. The drawing is just as it was stored.']).forEach(function (text) {
      var li = document.createElementNS(XHTML, 'li');
      li.textContent = text;
      document.getElementById('changes').appendChild(li);
    });
  }

  // Each version is [label, folder, file type]. With only one there is nothing to switch between.
  var forms = document.getElementById('forms');
  (detail.versions.length > 1 ? detail.versions : []).forEach(function (v) {
    var a = document.createElementNS(XHTML, 'a');
    a.textContent = v[0];
    a.href = 'view.xhtml?' + v[1] + '/' + set + '/' + name + '.' + v[2];
    if (v[1] === folder && v[2] === type) { a.setAttribute('aria-current', 'page'); }
    a.addEventListener('click', function (event) {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) { return; }
      event.preventDefault();
      show(v[1], v[2], a);
    });
    forms.appendChild(a);
  });

  // Zoom. scale is screen pixels per picture pixel; while fit is on, it follows the size of the window.
  var scale = 1, fit = false;
  var zoomText = document.getElementById('zoom');

  function size() {
    // an EPS vector counts as being as large as its PNG version, so that switching between them keeps the zoom
    return type === 'svg' && detail.size ? detail.size : [img.naturalWidth || 1, img.naturalHeight || 1];
  }
  function fitted() {
    return Math.min((stage.clientWidth || 1) / size()[0], innerHeight * 0.8 / size()[1]);
  }
  function apply() {
    var s = size();
    if (fit) { scale = fitted(); }
    img.style.width = s[0] * scale + 'px';
    img.style.height = s[1] * scale + 'px';
    img.className = type === 'png' && scale >= 1 ? 'exact' : '';
    zoomText.textContent = Math.round(scale * 100) + '%';
    Array.prototype.forEach.call(document.querySelectorAll('button[data-scale]'), function (b) {
      var v = b.getAttribute('data-scale');
      b.setAttribute('aria-pressed', String(v === 'fit' ? fit : !fit && Number(v) === scale));
    });
  }
  // Zoom while keeping one point of the picture still: the pointer, or the middle of what is showing.
  function zoomTo(newScale, clientX, clientY) {
    var s = size(), box = stage.getBoundingClientRect();
    var x = clientX === undefined ? Math.min(stage.clientWidth, s[0] * scale) / 2 : clientX - box.left - stage.clientLeft;
    var y = clientY === undefined ? Math.min(stage.clientHeight, s[1] * scale) / 2 : clientY - box.top - stage.clientTop;
    var px = (stage.scrollLeft + x) / scale, py = (stage.scrollTop + y) / scale;
    fit = false;
    scale = Math.max(Math.min(0.1, fitted()), Math.min(newScale, 64, 30000 / Math.max(s[0], s[1])));
    apply();
    stage.scrollLeft = px * scale - x;
    stage.scrollTop = py * scale - y;
  }
  function step(direction, x, y) {
    // to the next power of the square root of two, so that the steps pass through 100%, 200% and 400%
    var n = Math.log(scale) / Math.log(Math.SQRT2);
    n = direction > 0 ? Math.floor(n + 1.01) : Math.ceil(n - 1.01);
    zoomTo(n % 2 ? Math.pow(Math.SQRT2, n) : Math.pow(2, n / 2), x, y);
  }
  function choose(value) {
    if (value === 'fit') { fit = true; apply(); } else { zoomTo(Number(value)); }
  }
  Array.prototype.forEach.call(document.querySelectorAll('button[data-scale]'), function (b) {
    b.addEventListener('click', function () { choose(b.getAttribute('data-scale')); });
  });
  document.getElementById('in').addEventListener('click', function () { step(1); });
  document.getElementById('out').addEventListener('click', function () { step(-1); });
  addEventListener('resize', function () { if (fit) { apply(); } });
  document.addEventListener('keydown', function (event) {
    if (event.metaKey || event.ctrlKey || event.altKey) { return; }
    if (event.key === '+' || event.key === '=') { step(1); } else if (event.key === '-') { step(-1); } else if (event.key === '0') { choose('fit'); } else if (event.key === '1') { choose('1'); } else { return; }
    event.preventDefault();
  });
  stage.addEventListener('dblclick', function (event) { step(event.shiftKey ? -1 : 1, event.clientX, event.clientY); event.preventDefault(); });

  // Pinching, at most one redraw per frame. Chrome and Firefox report a trackpad pinch as a wheel turn with ctrl held; Safari has gesture events.
  var target = 0, at = null;
  function soon(newScale, event) {
    if (!at) {
      requestAnimationFrame(function () { var p = at; at = null; zoomTo(target, p[0], p[1]); });
    }
    target = newScale;
    at = [event.clientX, event.clientY];
  }
  stage.addEventListener('wheel', function (event) {
    if (!event.ctrlKey && !event.metaKey) { return; }
    event.preventDefault();
    var turn = event.deltaY * (event.deltaMode === 1 ? 16 : 1);
    soon((at ? target : scale) * Math.exp(-Math.max(-50, Math.min(50, turn)) / 100), event);
  }, { passive: false });
  var before = 1;
  stage.addEventListener('gesturestart', function (event) { event.preventDefault(); before = scale; });
  stage.addEventListener('gesturechange', function (event) { event.preventDefault(); soon(before * event.scale, event); });

  // Drag with the mouse to move around. Touch screens scroll by themselves.
  var grab = null;
  function movable() { return stage.scrollWidth > stage.clientWidth || stage.scrollHeight > stage.clientHeight; }
  img.addEventListener('dragstart', function (event) { if (movable()) { event.preventDefault(); } });
  img.addEventListener('pointerdown', function (event) {
    if (event.pointerType !== 'mouse' || event.button !== 0 || event.ctrlKey || !movable()) { return; }
    grab = [event.clientX + stage.scrollLeft, event.clientY + stage.scrollTop];
    img.setPointerCapture(event.pointerId);
    stage.classList.add('moving');
  });
  img.addEventListener('pointermove', function (event) {
    if (!grab) { return; }
    stage.scrollLeft = grab[0] - event.clientX;
    stage.scrollTop = grab[1] - event.clientY;
  });
  ['pointerup', 'pointercancel'].forEach(function (kind) {
    img.addEventListener(kind, function () { grab = null; stage.classList.remove('moving'); });
  });

  // Swap to another version in place, keeping the zoom and the part of the picture in view.
  // Positions are fractions of the whole picture; the corrected version and its SVG may show only part of it.
  function region(f) {
    var c = detail.crop, s = size();
    return c && (f === 'corrected-size' || f === 'vector') ? [c[0] / c[2], c[1] / c[3], s[0] / c[2], s[1] / c[3]] : [0, 0, 1, 1];
  }
  var latest = 0;
  function show(newFolder, newType, link) {
    var newPath = newFolder + '/' + set + '/' + name + '.' + newType;
    var ticket = ++latest;
    var next = new Image();
    next.onload = function () {
      if (ticket !== latest) { return; }
      var a = region(folder);
      var x = a[0] + a[2] * (stage.scrollLeft + stage.clientWidth / 2) / stage.scrollWidth;
      var y = a[1] + a[3] * (stage.scrollTop + stage.clientHeight / 2) / stage.scrollHeight;
      img.addEventListener('load', function () {
        var b = region(folder);
        stage.scrollLeft = (x - b[0]) / b[2] * stage.scrollWidth - stage.clientWidth / 2;
        stage.scrollTop = (y - b[1]) / b[3] * stage.scrollHeight - stage.clientHeight / 2;
      }, { once: true });
      folder = newFolder;
      type = newType;
      img.src = '../' + newPath;
      fileLink.href = '../' + newPath;
      Array.prototype.forEach.call(forms.children, function (a) { a.removeAttribute('aria-current'); });
      link.setAttribute('aria-current', 'page');
      try { history.replaceState(null, '', 'view.xhtml?' + newPath); } catch (e) { /* not allowed on pages opened from disk */ }
    };
    next.onerror = function () { if (ticket === latest) { info.textContent = 'This picture could not be loaded.'; } };
    next.src = '../' + newPath;
  }

  img.addEventListener('load', function () {
    info.textContent = type === 'svg' ? 'Vector' : img.naturalWidth + '×' + img.naturalHeight + ' pixels';
    apply();
  });
  img.addEventListener('error', function () { info.textContent = 'This picture could not be loaded.'; });
  img.alt = name;
  img.src = '../' + path;
});
