/* Films in the picture frames. The silent loop loads and runs only while it is on screen; it stays still for people who
   asked for less motion or less data. The button plays the whole film with sound, one film at a time. */
(function () {
  var still = matchMedia('(prefers-reduced-motion:reduce)').matches || (navigator.connection && navigator.connection.saveData);
  var boxes = [].slice.call(document.querySelectorAll('.film'));
  function run(v) { var p = v.play(); if (p) p.catch(function () {}); }
  function loop(box) {
    var v = box.querySelector('video');
    box.classList.remove('on'); v.controls = false; v.muted = true; v.loop = true; v.src = v.dataset.src;
    if (!still && box.seen) run(v);
  }
  var eye = 'IntersectionObserver' in window && new IntersectionObserver(function (list) {
    list.forEach(function (x) {
      var box = x.target, v = box.querySelector('video'); box.seen = x.isIntersecting;
      if (!box.seen) { v.pause(); return; }
      if (box.classList.contains('on') || still) return;
      if (!v.getAttribute('src')) v.src = v.dataset.src;
      run(v);
    });
  }, {threshold: .35});
  boxes.forEach(function (box) {
    var v = box.querySelector('video'), go = box.querySelector('.film-go');
    if (eye) eye.observe(box);
    go.addEventListener('click', function (ev) {
      ev.preventDefault();
      boxes.forEach(function (b) { if (b !== box && b.classList.contains('on')) loop(b); });
      box.classList.add('on'); v.loop = false; v.muted = false; v.controls = true; v.src = go.getAttribute('href');
      v.setAttribute('tabindex', '0'); v.focus({preventScroll: true}); run(v);
    });
    v.addEventListener('ended', function () { if (box.classList.contains('on')) { loop(box); go.focus({preventScroll: true}); } });
  });
})();
