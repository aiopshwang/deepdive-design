/* deck engine — one file, no dependencies, works from file:// with no network.
   Keys: → Space PageDown next · ← PageUp previous · Home End · number+Enter go to · F fullscreen · O overview
         S presenter window (script, next slide, clocks) · B blank · C hide progress · T reset clock
   URLs: file.html#7 opens slide 7 · ?presenter · ?script (the talk as a page) · ?print (all slides, for PDF)
         ?check (measures every slide and writes the result into the page for a tool to read) */
(function () {
  "use strict";
  var doc = document, root = doc.documentElement, body = doc.body;
  var params = new URLSearchParams(location.search);
  var stage = doc.querySelector(".deck-stage");
  if (!stage) {
    stage = doc.createElement("main");
    stage.className = "deck-stage";
    Array.prototype.slice.call(doc.querySelectorAll("body > .slide")).forEach(function (s) { stage.appendChild(s); });
    body.insertBefore(stage, body.firstChild);
  }
  var slides = Array.prototype.slice.call(stage.querySelectorAll(".slide"));
  if (!slides.length) { return; }
  var css = getComputedStyle(root);
  var W = parseFloat(css.getPropertyValue("--deck-w")) || 1920, H = parseFloat(css.getPropertyValue("--deck-h")) || 1080;
  var mode = params.has("presenter") ? "presenter" : params.has("script") ? "script" : params.has("print") ? "print" : params.has("check") ? "check" : "show";
  var index = 0, step = 0, peer = null, channel = null, typed = "", startedAt = 0, overview = null, view = null;
  root.classList.add("deck-on");
  if (params.has("clean")) { root.classList.add("deck-clean"); }

  slides.forEach(function (s, i) {
    s.setAttribute("role", "group");
    s.setAttribute("aria-roledescription", "slide");
    s.setAttribute("aria-label", (i + 1) + " / " + slides.length);
  });

  function stepsOf(slide) {
    var list = Array.prototype.slice.call(slide.querySelectorAll(".step"));
    return list.map(function (el, i) { return { el: el, order: parseFloat(el.getAttribute("data-step")) || 0, i: i }; })
      .sort(function (a, b) { return (a.order - b.order) || (a.i - b.i); }).map(function (x) { return x.el; });
  }
  function titleOf(slide) {
    var t = slide.getAttribute("data-title");
    if (t) { return t; }
    var h = slide.querySelector("h1, h2, h3, .title");
    return h ? h.textContent.replace(/\s+/g, " ").trim() : "";
  }
  function notesOf(slide) {
    var n = slide.querySelector(".notes");
    /* stage directions in brackets ([쉼] · [화면을 가리키며]) are shown apart, so nobody reads them aloud */
    return n ? n.innerHTML.replace(/\[([^\[\]<>]{1,30})\]/g, '<span class="deck-cue">[$1]</span>') : "";
  }
  function secondsOf(slide) { return parseFloat(slide.getAttribute("data-seconds")) || 0; }
  function plannedUntil(i) { var t = 0; for (var k = 0; k <= i; k++) { t += secondsOf(slides[k]); } return t; }
  function clock(sec) {
    sec = Math.max(0, Math.round(sec));
    var m = Math.floor(sec / 60), s = sec % 60;
    return m + ":" + (s < 10 ? "0" : "") + s;
  }

  function fit() {
    if (mode !== "show") { return; }
    var k = Math.min(innerWidth / W, innerHeight / H);
    stage.style.transform = "translate(" + ((innerWidth - W * k) / 2) + "px," + ((innerHeight - H * k) / 2) + "px) scale(" + k + ")";
  }

  function paint() {
    slides.forEach(function (s, i) {
      var on = i === index;
      s.classList.toggle("is-current", on);
      s.setAttribute("aria-hidden", on ? "false" : "true");
    });
    stepsOf(slides[index]).forEach(function (el, i) { el.classList.toggle("is-shown", i < step); });
    if (bar) { bar.firstChild.style.width = (slides.length > 1 ? (index / (slides.length - 1)) * 100 : 100) + "%"; }
    if (count) { count.textContent = (index + 1) + " / " + slides.length; }
    var hash = "#" + (index + 1) + (step ? "." + step : "");
    if (location.hash !== hash) { try { history.replaceState(null, "", hash); } catch (e) { location.hash = hash; } }
    if (overview) { markOverview(); }
    if (view) { paintPresenter(); }
  }

  function tell() {
    var msg = { deck: 1, type: "state", index: index, step: step };
    try { if (peer && !peer.closed) { peer.postMessage(msg, "*"); } } catch (e) {}
    try { if (window.opener && !window.opener.closed) { window.opener.postMessage(msg, "*"); } } catch (e) {}
    try { if (channel) { channel.postMessage(msg); } } catch (e) {}
  }

  function show(i, s, quiet) {
    i = Math.max(0, Math.min(slides.length - 1, i));
    var max = stepsOf(slides[i]).length;
    s = Math.max(0, Math.min(max, s == null ? 0 : s));
    index = i; step = s;
    paint();
    if (!quiet) { tell(); }
  }
  function next() {
    if (step < stepsOf(slides[index]).length) { show(index, step + 1); }
    else if (index < slides.length - 1) { show(index + 1, 0); }
  }
  function prev() {
    if (step > 0) { show(index, step - 1); }
    else if (index > 0) { show(index - 1, stepsOf(slides[index - 1]).length); }
  }
  function fromHash() {
    var m = /^#(\d+)(?:\.(\d+))?$/.exec(location.hash);
    if (m) { show(parseInt(m[1], 10) - 1, m[2] ? parseInt(m[2], 10) : 0, true); }
    else { show(0, 0, true); }
  }

  function clone(slide) {
    var c = slide.cloneNode(true);
    c.removeAttribute("id");
    Array.prototype.forEach.call(c.querySelectorAll("[id]"), function (n) { n.removeAttribute("id"); });
    c.classList.add("is-current");
    return c;
  }

  /* overview */
  function markOverview() {
    Array.prototype.forEach.call(overview.children, function (t, i) { t.classList.toggle("is-current", i === index); });
  }
  function toggleOverview() {
    if (overview) { overview.remove(); overview = null; return; }
    overview = doc.createElement("div");
    overview.className = "deck-overview";
    slides.forEach(function (s, i) {
      var t = doc.createElement("div"), f = doc.createElement("div"), cap = doc.createElement("div");
      t.className = "deck-thumb"; f.className = "deck-frame"; cap.className = "deck-cap";
      f.appendChild(clone(s));
      cap.innerHTML = "<b>" + (i + 1) + "</b>";
      cap.appendChild(doc.createTextNode(titleOf(s)));
      t.appendChild(f); t.appendChild(cap);
      t.addEventListener("click", function () { toggleOverview(); show(i, 0); });
      overview.appendChild(t);
    });
    body.appendChild(overview);
    markOverview();
    var cur = overview.children[index];
    if (cur && cur.scrollIntoView) { cur.scrollIntoView({ block: "center" }); }
  }

  /* presenter view */
  function scaleFrames() {
    Array.prototype.forEach.call(view.querySelectorAll(".deck-now, .deck-next"), function (box) {
      var inner = box.querySelector(".deck-frame-in");
      if (inner) { inner.style.transform = "scale(" + (box.clientWidth / W) + ")"; }
    });
  }
  function paintPresenter() {
    var now = view.querySelector(".deck-now .deck-frame-in"), nxt = view.querySelector(".deck-next .deck-frame-in");
    now.innerHTML = ""; nxt.innerHTML = "";
    var c = clone(slides[index]);
    stepsOf(c).forEach(function (el, i) { el.classList.toggle("is-shown", i < step); });
    now.appendChild(c);
    if (slides[index + 1]) { nxt.appendChild(clone(slides[index + 1])); }
    view.querySelector(".deck-talk").innerHTML = notesOf(slides[index]) || "<p style='opacity:.5'>(이 슬라이드에는 발표 스크립트가 없습니다)</p>";
    view.querySelector(".deck-where").textContent = (index + 1) + " / " + slides.length + "  " + titleOf(slides[index]);
    scaleFrames();
    tick();
  }
  function tick() {
    if (!view) { return; }
    var elapsed = startedAt ? (Date.now() - startedAt) / 1000 : 0;
    var plan = plannedUntil(index), total = plannedUntil(slides.length - 1);
    view.querySelector(".deck-elapsed").textContent = clock(elapsed);
    var d = new Date();
    view.querySelector(".deck-wall").textContent = d.getHours() + ":" + (d.getMinutes() < 10 ? "0" : "") + d.getMinutes();
    var pace = view.querySelector(".deck-pace");
    if (total) {
      var before = plan - secondsOf(slides[index]);
      var late = elapsed - plan, early = before - elapsed;
      pace.className = "deck-pace" + (late > 10 ? " deck-late" : early > 10 ? " deck-early" : "");
      pace.textContent = "계획 " + clock(before) + "–" + clock(plan) + " / " + clock(total) + (late > 10 ? "  +" + clock(late) + " 늦음" : early > 10 ? "  " + clock(early) + " 빠름" : "");
    } else { pace.textContent = ""; }
  }
  function buildPresenter() {
    /* the clock runs from the moment this view opens (T sets it back to zero when the talk really starts),
       so the time spent on the first slide counts like every other slide's */
    startedAt = Date.now();
    root.classList.add("deck-presenter");
    stage.style.display = "none";
    view = doc.createElement("div");
    view.className = "deck-presenter-view";
    view.innerHTML =
      "<div class='deck-now'><div class='deck-frame-in'></div></div>" +
      "<div class='deck-side'><div class='deck-label'>다음</div><div class='deck-next'><div class='deck-frame-in'></div></div><div class='deck-label deck-where'></div></div>" +
      "<div class='deck-talk'></div>" +
      "<div class='deck-clocks'><b class='deck-elapsed'>0:00</b><span class='deck-pace'></span><span class='deck-wall'></span><span>시작할 때 T 로 시계를 0 에 · ← → 넘기기</span></div>";
    body.appendChild(view);
    setInterval(tick, 500);
    addEventListener("resize", scaleFrames);
  }
  function openPresenter() {
    var url = location.pathname + "?presenter" + location.hash;
    peer = window.open(url, "deck-presenter", "width=1280,height=800");
  }

  /* the talk as a page */
  function buildScript() {
    root.classList.add("deck-script");
    stage.style.display = "none";
    var page = doc.createElement("div"), total = 0;
    page.className = "deck-script-view";
    var h = doc.createElement("h1");
    h.textContent = doc.title;
    page.appendChild(h);
    slides.forEach(function (s, i) {
      var row = doc.createElement("div"), f = doc.createElement("div"), text = doc.createElement("div");
      row.className = "deck-row"; f.className = "deck-frame";
      f.appendChild(clone(s));
      var sec = secondsOf(s);
      total += sec;
      text.innerHTML = "<h2>" + (i + 1) + ". </h2><div class='deck-time'>" + (sec ? clock(sec) + " · 누적 " + clock(total) : "") + "</div>" + notesOf(s);
      text.querySelector("h2").appendChild(doc.createTextNode(titleOf(s)));
      row.appendChild(f); row.appendChild(text);
      page.appendChild(row);
    });
    body.appendChild(page);
  }

  /* ?check: measure every slide where it is laid out, and leave the result in the page */
  function check() {
    var minFont = parseFloat(body.getAttribute("data-min-font")) || 24;
    var out = { deck: 1, slides: slides.length, width: W, height: H, minFont: minFont, perSlide: [] };
    slides.forEach(function (s, i) {
      var r = s.getBoundingClientRect(), k = (r.width / W) || 1;
      var over = [], small = [], smallest = null, broken = 0;
      Array.prototype.forEach.call(s.querySelectorAll("*"), function (el) {
        if (el.closest(".notes") || el.closest("[data-bleed]")) { return; }
        var b = el.getBoundingClientRect();
        if (!b.width && !b.height) { return; }
        var tol = 2 * k;
        if (b.right > r.right + tol || b.bottom > r.bottom + tol || b.left < r.left - tol || b.top < r.top - tol) {
          if (over.length < 5) { over.push(el.tagName.toLowerCase() + (el.className && typeof el.className === "string" ? "." + el.className.split(/\s+/)[0] : "")); }
          else { over.push(""); }
        }
        var own = Array.prototype.some.call(el.childNodes, function (n) { return n.nodeType === 3 && n.nodeValue.trim().length > 1; });
        if (own) {
          var fs = parseFloat(getComputedStyle(el).fontSize);
          if (smallest === null || fs < smallest) { smallest = fs; }
          if (fs < minFont) { small.push(Math.round(fs)); }
        }
        if (el.tagName === "IMG" && el.complete && el.naturalWidth === 0) { broken++; }
      });
      var n = s.querySelector(".notes");
      out.perSlide.push({
        n: i + 1, title: titleOf(s), overflow: over.length, overflowAt: over.filter(Boolean),
        smallText: small.length, smallest: smallest === null ? null : Math.round(smallest), brokenImages: broken,
        notes: !!(n && n.textContent.trim()), steps: stepsOf(s).length
      });
    });
    window.__deckCheck = out;
    var pre = doc.createElement("pre");
    pre.id = "deck-check";
    pre.style.display = "none";
    pre.textContent = JSON.stringify(out);
    body.appendChild(pre);
    root.setAttribute("data-deck-check", "done");
  }

  /* chrome */
  var bar = null, count = null;
  if (mode === "show") {
    bar = doc.createElement("div"); bar.className = "deck-bar"; bar.appendChild(doc.createElement("i"));
    count = doc.createElement("div"); count.className = "deck-count";
    body.appendChild(bar); body.appendChild(count);
  }

  function key(e) {
    if (e.metaKey || e.ctrlKey || e.altKey) { return; }
    var t = e.target && e.target.tagName;
    if (t === "INPUT" || t === "TEXTAREA" || t === "SELECT" || (e.target && e.target.isContentEditable)) { return; }
    var k = e.key;
    if (/^\d$/.test(k)) { typed += k; return; }
    if (k === "Enter" && typed) { show(parseInt(typed, 10) - 1, 0); typed = ""; e.preventDefault(); return; }
    typed = "";
    if (k === "ArrowRight" || k === "PageDown" || k === " " || k === "Enter" || k === "ArrowDown" || k === "n") { next(); }
    else if (k === "ArrowLeft" || k === "PageUp" || k === "Backspace" || k === "ArrowUp" || k === "p") { prev(); }
    else if (k === "Home") { show(0, 0); }
    else if (k === "End") { show(slides.length - 1, 0); }
    else if (k === "t" || k === "T") { startedAt = Date.now(); tick(); }
    else if (mode !== "show") { return; }
    else if (k === "f" || k === "F") { if (doc.fullscreenElement) { doc.exitFullscreen(); } else if (root.requestFullscreen) { root.requestFullscreen(); } }
    else if (k === "o" || k === "O" || (k === "Escape" && overview)) { toggleOverview(); }
    else if (k === "s" || k === "S") { openPresenter(); }
    else if (k === "b" || k === "B" || k === ".") { root.classList.toggle("deck-blank"); }
    else if (k === "c" || k === "C") { root.classList.toggle("deck-clean"); }
    else { return; }
    e.preventDefault();
  }

  function listen() {
    addEventListener("keydown", key);
    addEventListener("hashchange", fromHash);
    addEventListener("message", function (e) {
      var m = e.data;
      if (m && m.deck === 1 && m.type === "state" && (m.index !== index || m.step !== step)) { show(m.index, m.step, true); }
    });
    try {
      channel = new BroadcastChannel("deck:" + location.pathname);
      channel.onmessage = function (e) {
        var m = e.data;
        if (m && m.deck === 1 && m.type === "state" && (m.index !== index || m.step !== step)) { show(m.index, m.step, true); }
      };
    } catch (e) { channel = null; }
  }

  if (mode === "print" || mode === "check") {
    root.classList.add("deck-print", "deck-all-steps");
    if (mode === "check") {
      var run = function () { setTimeout(check, 60); };
      var ready = doc.fonts && doc.fonts.ready ? doc.fonts.ready : null;
      if (doc.readyState === "complete") { ready ? ready.then(run, run) : run(); }
      else { addEventListener("load", function () { ready ? ready.then(run, run) : run(); }); }
    }
  } else if (mode === "script") {
    buildScript();
  } else {
    if (mode === "presenter") { buildPresenter(); }
    listen();
    fromHash();
    if (mode === "show") {
      fit();
      addEventListener("resize", fit);
      stage.addEventListener("click", function (e) {
        if (e.target.closest("a, button, input, textarea, select, video, audio, [data-no-advance]")) { return; }
        next();
      });
      var x0 = null;
      stage.addEventListener("touchstart", function (e) { x0 = e.changedTouches[0].clientX; }, { passive: true });
      stage.addEventListener("touchend", function (e) {
        if (x0 === null) { return; }
        var dx = e.changedTouches[0].clientX - x0;
        x0 = null;
        if (dx < -40) { next(); } else if (dx > 40) { prev(); }
      }, { passive: true });
    }
  }
  window.deck = { next: next, prev: prev, show: show, state: function () { return { index: index, step: step, slides: slides.length }; } };
})();
