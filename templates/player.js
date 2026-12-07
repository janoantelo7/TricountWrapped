/* ==========================================================================
   Tricount Wrapped — Reusable Offline Story Player Engine
   Vanilla ES5-compatible IIFE exposing window.TricountPlayer.
   Owns JSON parsing, GSAP bootstrap, animation lifecycle, progress bars,
   chapter drawer, touch/pointer/keyboard navigation, and theme registration.
   ========================================================================== */

(function () {
  "use strict";

  var DEFAULT_SLIDE_DURATION_MS = 6000;
  var SVG_NS = "http://www.w3.org/2000/svg";

  /* ------------------------------------------------------------------------
     Data Payload Parsing
     ------------------------------------------------------------------------ */

  var dataEl = document.getElementById("wrapped-data");
  var report = {};
  var hasValidData = false;

  if (dataEl) {
    try {
      report = JSON.parse(dataEl.textContent || "{}");
      hasValidData = true;
    } catch (err) {
      console.error("Failed to parse #wrapped-data JSON:", err);
    }
  }

  var meta = report.meta || {};
  var totals = report.totals || {};
  var rivalry = report.rivalry || {};
  var balances = report.balances || {};
  var monthly = report.monthly || {};
  var categories = report.categories || {};
  var epicExpenses = Array.isArray(report.epic_expenses) ? report.epic_expenses : [];
  var smallestExpense = report.smallest_expense || null;
  var habits = report.habits || {};
  var summary = report.summary || {};

  /* ------------------------------------------------------------------------
     DOM References
     ------------------------------------------------------------------------ */

  var playerEl = document.getElementById("story-player");
  var progressBarsEl = document.getElementById("progress-bars");
  var slidesStageEl = document.getElementById("slides-stage");
  var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
  var btnPrev = document.getElementById("btn-prev");
  var btnNext = document.getElementById("btn-next");
  var btnPause = document.getElementById("btn-pause");
  var btnChapters = document.getElementById("btn-chapters");
  var btnCloseChapters = document.getElementById("btn-close-chapters");
  var chapterDrawerEl = document.getElementById("chapter-drawer");
  var chapterDrawerKickerEl = document.getElementById("chapter-drawer-kicker");
  var chapterListEl = document.getElementById("chapter-list");
  var iconPause = document.getElementById("icon-pause");
  var iconPlay = document.getElementById("icon-play");
  var storyFooterEl = document.getElementById("story-footer");
  var footerDownloadWrap = document.getElementById("footer-download-wrap");
  var btnDownload = document.getElementById("btn-download-png");
  var btnDownloadLabel = document.getElementById("btn-download-label");
  var btnReplay = document.getElementById("btn-replay");

  var elements = {
    player: playerEl,
    progressBars: progressBarsEl,
    slidesStage: slidesStageEl,
    btnPrev: btnPrev,
    btnNext: btnNext,
    btnPause: btnPause,
    btnChapters: btnChapters,
    btnCloseChapters: btnCloseChapters,
    chapterDrawer: chapterDrawerEl,
    chapterDrawerKicker: chapterDrawerKickerEl,
    chapterList: chapterListEl,
    iconPause: iconPause,
    iconPlay: iconPlay,
    storyFooter: storyFooterEl,
    footerDownloadWrap: footerDownloadWrap,
    btnDownload: btnDownload,
    btnDownloadLabel: btnDownloadLabel,
    btnReplay: btnReplay
  };

  /* ------------------------------------------------------------------------
     GSAP Engine Bootstrap (Offline Vendored UMD + Editorial Custom Eases)
     ------------------------------------------------------------------------ */

  var gsapLib = window.gsap || null;
  var SplitTextPlugin = window.SplitText || null;
  var DrawSVGPluginRef = window.DrawSVGPlugin || null;
  var CustomEasePlugin = window.CustomEase || null;

  var EASE_EDITORIAL = "power4.out";
  var EASE_STAMP = "back.out(1.75)";
  var EASE_CARD_POP = "back.out(1.35)";

  if (gsapLib) {
    var pluginsToRegister = [];
    if (SplitTextPlugin) {
      pluginsToRegister.push(SplitTextPlugin);
    }
    if (DrawSVGPluginRef) {
      pluginsToRegister.push(DrawSVGPluginRef);
    }
    if (CustomEasePlugin) {
      pluginsToRegister.push(CustomEasePlugin);
    }
    if (pluginsToRegister.length > 0) {
      gsapLib.registerPlugin.apply(gsapLib, pluginsToRegister);
    }
    if (CustomEasePlugin && typeof CustomEasePlugin.create === "function") {
      EASE_EDITORIAL = CustomEasePlugin.create("editorialOut", "M0,0 C0.12,0.88 0.22,1 1,1");
      EASE_STAMP = CustomEasePlugin.create(
        "stampThud",
        "M0,0 C0.14,0.94 0.3,1.16 0.54,1.02 0.74,0.98 0.88,1 1,1"
      );
      EASE_CARD_POP = CustomEasePlugin.create(
        "cardPop",
        "M0,0 C0.16,0.92 0.34,1.07 0.62,1.01 0.82,0.99 0.92,1 1,1"
      );
    }
    if (playerEl) {
      playerEl.classList.add("has-gsap");
    }
  }

  var plugins = {
    SplitText: SplitTextPlugin,
    DrawSVGPlugin: DrawSVGPluginRef,
    CustomEase: CustomEasePlugin
  };

  var eases = {
    editorial: EASE_EDITORIAL,
    stamp: EASE_STAMP,
    cardPop: EASE_CARD_POP
  };

  /* ------------------------------------------------------------------------
     Shared Spanish Formatting & DOM Helpers
     ------------------------------------------------------------------------ */

  function isReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function formatSpanishNumber(value, decimals) {
    var num = Number(value);
    if (!isFinite(num)) {
      num = 0;
    }
    var dec = typeof decimals === "number" ? decimals : 0;
    var fixed = num.toFixed(dec);
    var parts = fixed.split(".");
    var intPart = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return dec > 0 ? intPart + "," + parts[1] : intPart;
  }

  function formatCurrency(value, symbol) {
    var sym = symbol || meta.currency_symbol || "€";
    return formatSpanishNumber(value, 2) + " " + sym;
  }

  function formatPct(value) {
    var num = Number(value);
    if (!isFinite(num)) {
      return "0%";
    }
    return formatSpanishNumber(num, num % 1 === 0 ? 0 : 1) + "%";
  }

  function getMonthKey(m) {
    if (!m) {
      return "";
    }
    if (m.key) {
      return String(m.key);
    }
    if (m.year != null && isFinite(Number(m.year))) {
      var mm = String(m.month != null ? m.month : 0);
      return String(m.year) + "-" + (mm.length < 2 ? "0" + mm : mm);
    }
    return String(m.month != null ? m.month : "");
  }

  function joinParticipants(list) {
    if (!Array.isArray(list) || list.length === 0) {
      return "El grupo";
    }
    if (list.length === 1) {
      return String(list[0]);
    }
    if (list.length === 2) {
      return String(list[0]) + " & " + String(list[1]);
    }
    return list.slice(0, -1).join(", ") + " y " + list[list.length - 1];
  }

  function slugifyPeriod(text) {
    return (
      String(text || "wrapped")
        .toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_+|_+$/g, "") || "wrapped"
    );
  }

  function createSvgElement(tag, attrs) {
    var el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        el.setAttribute(key, String(attrs[key]));
      });
    }
    return el;
  }

  var helpers = {
    formatSpanishNumber: formatSpanishNumber,
    formatCurrency: formatCurrency,
    formatPct: formatPct,
    getMonthKey: getMonthKey,
    isReducedMotion: isReducedMotion,
    joinParticipants: joinParticipants,
    slugifyPeriod: slugifyPeriod,
    createSvgElement: createSvgElement
  };

  /* ------------------------------------------------------------------------
     Player State & Animation Lifecycle
     ------------------------------------------------------------------------ */

  var state = {
    currentIndex: 0,
    elapsedMs: 0,
    lastFrameTs: 0,
    manualPaused: false,
    holdPaused: false,
    drawerOpen: false,
    lastDirection: "next",
    activeRafIds: [],
    activeTimerIds: [],
    activeTimeline: null,
    activeSubAnimations: [],
    activeSplits: [],
    progressFills: []
  };

  var activeTheme = null;
  var slideDefs = [];
  var totalSlides = 0;
  var hasEnteredSlide = false;
  var interactionsBound = false;
  var tickStarted = false;
  var themeRegistered = false;
  var sharedContext = null;

  function padTwo(num) {
    return num < 10 ? "0" + num : String(num);
  }

  function isPlaybackPaused() {
    return Boolean(state.manualPaused || state.holdPaused || state.drawerOpen || document.hidden);
  }

  function getSlideDurationMs(index) {
    var def = slideDefs[index];
    if (def && typeof def.durationMs === "number" && def.durationMs > 0) {
      return def.durationMs;
    }
    if (activeTheme && typeof activeTheme.defaultDurationMs === "number" && activeTheme.defaultDurationMs > 0) {
      return activeTheme.defaultDurationMs;
    }
    return DEFAULT_SLIDE_DURATION_MS;
  }

  function trackRaf(rafId) {
    if (rafId != null) {
      state.activeRafIds.push(rafId);
    }
    return rafId;
  }

  function trackTimer(timerId) {
    if (timerId != null) {
      state.activeTimerIds.push(timerId);
    }
    return timerId;
  }

  function scheduleTimeout(fn, delayMs) {
    var id = setTimeout(function () {
      state.activeTimerIds = state.activeTimerIds.filter(function (item) {
        return item !== id;
      });
      fn();
    }, delayMs);
    trackTimer(id);
    return id;
  }

  function registerSplit(el, vars) {
    if (!SplitTextPlugin || !el) {
      return null;
    }
    var split = SplitTextPlugin.create(el, vars);
    state.activeSplits.push(split);
    return split;
  }

  function syncSlideTimelinePause() {
    var paused = isPlaybackPaused();
    if (state.activeTimeline) {
      state.activeTimeline.paused(paused);
    }
    state.activeSubAnimations.forEach(function (anim) {
      if (anim && typeof anim.paused === "function") {
        anim.paused(paused);
      }
    });
  }

  function setActiveTimeline(tl) {
    if (state.activeTimeline && state.activeTimeline !== tl) {
      state.activeTimeline.kill();
    }
    state.activeTimeline = tl || null;
    syncSlideTimelinePause();
    return state.activeTimeline;
  }

  function trackSubAnimation(anim) {
    if (anim) {
      state.activeSubAnimations.push(anim);
      if (typeof anim.paused === "function") {
        anim.paused(isPlaybackPaused());
      }
    }
    return anim;
  }

  function cancelSlideAnimations() {
    state.activeRafIds.forEach(function (rafId) {
      cancelAnimationFrame(rafId);
    });
    state.activeRafIds = [];

    state.activeTimerIds.forEach(function (timerId) {
      clearTimeout(timerId);
    });
    state.activeTimerIds = [];

    if (state.activeTimeline) {
      state.activeTimeline.kill();
      state.activeTimeline = null;
    }

    state.activeSubAnimations.forEach(function (anim) {
      if (anim && typeof anim.kill === "function") {
        anim.kill();
      }
    });
    state.activeSubAnimations = [];

    state.activeSplits.forEach(function (split) {
      if (split && typeof split.revert === "function") {
        split.revert();
      }
    });
    state.activeSplits = [];
  }

  function triggerBump(el) {
    if (!el || isReducedMotion()) {
      return;
    }
    el.classList.remove("number-bump");
    void el.offsetWidth;
    el.classList.add("number-bump");
  }

  function animateValue(opts) {
    var from = Number(opts.from || 0);
    var to = Number(opts.to || 0);
    var durationMs = Math.max(100, Number(opts.durationMs || 800));
    var delayMs = Math.max(0, Number(opts.delayMs || 0));
    var onUpdate = opts.onUpdate;
    var onDone = opts.onDone;

    if (isReducedMotion() || !isFinite(to)) {
      if (onUpdate) {
        onUpdate(to);
      }
      if (onDone) {
        onDone();
      }
      return;
    }

    if (onUpdate) {
      onUpdate(from);
    }

    function startRaf() {
      var startTs = performance.now();

      function step(now) {
        var progress = Math.min(1, (now - startTs) / durationMs);
        var eased = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
        var currentVal = from + (to - from) * eased;
        if (onUpdate) {
          onUpdate(currentVal);
        }
        if (progress < 1) {
          trackRaf(requestAnimationFrame(step));
        } else if (onDone) {
          onDone();
        }
      }

      trackRaf(requestAnimationFrame(step));
    }

    if (delayMs > 0) {
      scheduleTimeout(startRaf, delayMs);
    } else {
      startRaf();
    }
  }

  /* ------------------------------------------------------------------------
     Header, Progress Bars & Chapter Drawer
     ------------------------------------------------------------------------ */

  function getResolvedChapterName(item, idx) {
    var defaultName = (item && item.name) || "Historia " + (idx + 1);
    if (activeTheme && typeof activeTheme.getChapterName === "function") {
      return activeTheme.getChapterName(idx, defaultName, sharedContext);
    }
    return defaultName;
  }

  function renderHeader() {
    var titleEl = document.getElementById("header-title");
    if (titleEl) {
      var titleText = meta.title || "Tricount Wrapped";
      var periodText = meta.period_label ? " · " + meta.period_label : "";
      titleEl.textContent = titleText + periodText;
    }

    if (progressBarsEl) {
      progressBarsEl.style.setProperty("--slide-count", String(Math.max(1, totalSlides)));
      progressBarsEl.innerHTML = "";
    }
    if (playerEl) {
      playerEl.style.setProperty("--slide-count", String(Math.max(1, totalSlides)));
    }
    if (chapterDrawerKickerEl) {
      var countLabel = padTwo(totalSlides);
      chapterDrawerKickerEl.textContent =
        "ÍNDICE · " + countLabel + (totalSlides === 1 ? " HISTORIA" : " HISTORIAS");
    }

    state.progressFills = [];
    for (var i = 0; i < totalSlides; i++) {
      var track = document.createElement("div");
      track.className = "progress-track";
      var fill = document.createElement("div");
      fill.className = "progress-fill";
      track.appendChild(fill);
      if (progressBarsEl) {
        progressBarsEl.appendChild(track);
      }
      state.progressFills.push(fill);
    }

    renderChapterList();
  }

  function renderChapterList() {
    if (!chapterListEl) {
      return;
    }
    chapterListEl.innerHTML = "";
    slideDefs.forEach(function (item, idx) {
      var li = document.createElement("li");
      li.className = "chapter-item";

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chapter-item-btn" + (idx === state.currentIndex ? " is-current" : "");
      btn.setAttribute("data-chapter-idx", String(idx));

      var num = document.createElement("span");
      num.className = "chapter-num";
      num.textContent = item.num || padTwo(idx + 1);

      var name = document.createElement("span");
      name.className = "chapter-name";
      name.textContent = getResolvedChapterName(item, idx);

      var tone = document.createElement("span");
      tone.className = "chapter-tone";
      tone.textContent = idx === state.currentIndex ? "ACTUAL" : "IR →";

      btn.appendChild(num);
      btn.appendChild(name);
      btn.appendChild(tone);

      btn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        toggleChapterDrawer(false);
        goToSlide(idx, idx < state.currentIndex ? "prev" : "next");
      });

      li.appendChild(btn);
      chapterListEl.appendChild(li);
    });
  }

  function toggleChapterDrawer(open) {
    if (!chapterDrawerEl) {
      return;
    }
    var nextOpen = typeof open === "boolean" ? open : !state.drawerOpen;
    state.drawerOpen = nextOpen;
    chapterDrawerEl.classList.toggle("is-hidden", !nextOpen);
    if (btnChapters) {
      btnChapters.setAttribute("aria-expanded", nextOpen ? "true" : "false");
    }
    if (nextOpen) {
      renderChapterList();
      if (gsapLib && !isReducedMotion()) {
        var items = chapterDrawerEl.querySelectorAll(".chapter-item");
        gsapLib.killTweensOf(chapterDrawerEl);
        gsapLib.killTweensOf(items);
        gsapLib.fromTo(
          chapterDrawerEl,
          { opacity: 0, y: -12 },
          { opacity: 1, y: 0, duration: 0.24, ease: EASE_EDITORIAL, clearProps: "transform" }
        );
        if (items.length) {
          gsapLib.fromTo(
            items,
            { opacity: 0, x: -12 },
            {
              opacity: 1,
              x: 0,
              duration: 0.28,
              stagger: 0.03,
              ease: EASE_EDITORIAL,
              clearProps: "transform"
            }
          );
        }
      }
    }
    updatePauseUi();
  }

  /* ------------------------------------------------------------------------
     Story Navigation & Progress Engine
     ------------------------------------------------------------------------ */

  function updatePauseUi() {
    var isLast = totalSlides === 0 || state.currentIndex === totalSlides - 1;
    var effectivelyPaused =
      state.manualPaused || state.holdPaused || state.drawerOpen || document.hidden || isLast;
    if (btnPause) {
      btnPause.setAttribute("aria-pressed", state.manualPaused ? "true" : "false");
      btnPause.setAttribute(
        "aria-label",
        state.manualPaused ? "Reanudar reproducción" : "Pausar reproducción"
      );
    }
    if (iconPause && iconPlay) {
      iconPause.classList.toggle("is-hidden", effectivelyPaused);
      iconPlay.classList.toggle("is-hidden", !effectivelyPaused);
    }
    syncSlideTimelinePause();
  }

  function syncProgressBars() {
    if (totalSlides <= 0) {
      return;
    }
    var durationMs = getSlideDurationMs(state.currentIndex);
    state.progressFills.forEach(function (fill, idx) {
      if (idx < state.currentIndex) {
        fill.style.width = "100%";
      } else if (idx === state.currentIndex) {
        if (state.currentIndex === totalSlides - 1) {
          fill.style.width = "100%";
        } else {
          var pct = Math.max(0, Math.min(100, (state.elapsedMs / durationMs) * 100));
          fill.style.width = pct.toFixed(2) + "%";
        }
      } else {
        fill.style.width = "0%";
      }
    });
  }

  function goToSlide(index, direction) {
    if (totalSlides <= 0) {
      return;
    }

    var prevIndex = state.currentIndex;
    var prevDef = slideDefs[prevIndex];
    if (hasEnteredSlide && prevDef && typeof prevDef.onLeave === "function") {
      prevDef.onLeave(sharedContext);
    }

    cancelSlideAnimations();

    var clamped = Math.max(0, Math.min(totalSlides - 1, index));
    var dir = direction || (clamped < prevIndex ? "prev" : "next");

    state.lastDirection = dir;
    state.currentIndex = clamped;
    state.elapsedMs = 0;
    hasEnteredSlide = true;

    var currentDef = slideDefs[clamped];
    if (playerEl) {
      var isLight = Boolean(currentDef && currentDef.light);
      playerEl.setAttribute("data-active-slide", String(clamped));
      playerEl.classList.toggle("is-light-slide", isLight);
      playerEl.classList.toggle("is-dark-slide", !isLight);
    }

    slides.forEach(function (slideEl, idx) {
      slideEl.classList.remove("is-active");
      if (idx === clamped) {
        slideEl.setAttribute("data-dir", dir);
        slideEl.setAttribute("aria-hidden", "false");
        slideEl.scrollTop = 0;
        void slideEl.offsetWidth;
        slideEl.classList.add("is-active");
      } else {
        slideEl.removeAttribute("data-dir");
        slideEl.setAttribute("aria-hidden", "true");
      }
    });

    var isLast = clamped === totalSlides - 1;
    if (storyFooterEl) {
      storyFooterEl.classList.toggle("is-hidden", !isLast);
    }
    if (footerDownloadWrap) {
      footerDownloadWrap.classList.toggle("is-hidden", !isLast);
    }

    if (currentDef && typeof currentDef.onEnter === "function") {
      currentDef.onEnter(sharedContext);
    }

    syncProgressBars();
    updatePauseUi();
  }

  function nextSlide() {
    if (state.currentIndex < totalSlides - 1) {
      goToSlide(state.currentIndex + 1, "next");
    }
  }

  function prevSlide() {
    if (state.currentIndex > 0) {
      goToSlide(state.currentIndex - 1, "prev");
    } else {
      state.elapsedMs = 0;
      syncProgressBars();
    }
  }

  function tick(now) {
    if (!state.lastFrameTs) {
      state.lastFrameTs = now;
    }
    var delta = Math.min(100, now - state.lastFrameTs);
    state.lastFrameTs = now;

    var isLastSlide = totalSlides === 0 || state.currentIndex === totalSlides - 1;
    var isPaused =
      state.manualPaused || state.holdPaused || state.drawerOpen || isLastSlide || document.hidden;

    if (!isPaused) {
      state.elapsedMs += delta;
      if (state.elapsedMs >= getSlideDurationMs(state.currentIndex)) {
        nextSlide();
      } else {
        syncProgressBars();
      }
    }

    requestAnimationFrame(tick);
  }

  /* ------------------------------------------------------------------------
     Event Bindings: Tap 30/70, Hold-to-Pause, Swipe, Keyboard & Controls
     ------------------------------------------------------------------------ */

  function bindInteractions() {
    if (interactionsBound) {
      return;
    }
    interactionsBound = true;

    var pointerState = {
      active: false,
      pointerId: null,
      startX: 0,
      startY: 0,
      holdTimer: null,
      holdTriggered: false
    };

    function clearHoldTimer() {
      if (pointerState.holdTimer) {
        clearTimeout(pointerState.holdTimer);
        pointerState.holdTimer = null;
      }
    }

    if (playerEl) {
      playerEl.addEventListener("pointerdown", function (ev) {
        if (ev.pointerType === "mouse" && ev.button !== 0) {
          return;
        }
        if (state.drawerOpen) {
          return;
        }
        if (ev.target && ev.target.closest('[data-interactive="true"], button, a')) {
          return;
        }
        pointerState.active = true;
        pointerState.pointerId = ev.pointerId;
        pointerState.startX = ev.clientX;
        pointerState.startY = ev.clientY;
        pointerState.holdTriggered = false;

        clearHoldTimer();
        pointerState.holdTimer = setTimeout(function () {
          if (pointerState.active) {
            pointerState.holdTriggered = true;
            state.holdPaused = true;
            updatePauseUi();
          }
        }, 180);
      });

      playerEl.addEventListener("pointerup", function (ev) {
        if (!pointerState.active || ev.pointerId !== pointerState.pointerId) {
          return;
        }
        clearHoldTimer();
        var wasHold = pointerState.holdTriggered;
        pointerState.active = false;
        pointerState.pointerId = null;

        if (state.holdPaused) {
          state.holdPaused = false;
          updatePauseUi();
        }

        if (state.drawerOpen) {
          return;
        }
        if (ev.target && ev.target.closest('[data-interactive="true"], button, a')) {
          return;
        }

        var dx = ev.clientX - pointerState.startX;
        var dy = ev.clientY - pointerState.startY;

        if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.15) {
          if (dx < 0) {
            nextSlide();
          } else {
            prevSlide();
          }
          return;
        }

        if (!wasHold && Math.abs(dx) < 16 && Math.abs(dy) < 16) {
          var rect = playerEl.getBoundingClientRect();
          var relX = ev.clientX - rect.left;
          if (relX < rect.width * 0.3) {
            prevSlide();
          } else {
            nextSlide();
          }
        }
      });

      playerEl.addEventListener("pointercancel", function () {
        clearHoldTimer();
        pointerState.active = false;
        pointerState.pointerId = null;
        if (state.holdPaused) {
          state.holdPaused = false;
          updatePauseUi();
        }
      });
    }

    if (btnPrev) {
      btnPrev.addEventListener("click", function (ev) {
        ev.stopPropagation();
        prevSlide();
      });
    }

    if (btnNext) {
      btnNext.addEventListener("click", function (ev) {
        ev.stopPropagation();
        nextSlide();
      });
    }

    if (btnPause) {
      btnPause.addEventListener("click", function (ev) {
        ev.stopPropagation();
        state.manualPaused = !state.manualPaused;
        updatePauseUi();
      });
    }

    if (btnChapters) {
      btnChapters.addEventListener("click", function (ev) {
        ev.stopPropagation();
        toggleChapterDrawer();
      });
    }

    if (btnCloseChapters) {
      btnCloseChapters.addEventListener("click", function (ev) {
        ev.stopPropagation();
        toggleChapterDrawer(false);
      });
    }

    if (btnReplay) {
      btnReplay.addEventListener("click", function (ev) {
        ev.stopPropagation();
        state.manualPaused = false;
        goToSlide(0, "next");
      });
    }

    if (btnDownload) {
      btnDownload.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (activeTheme && typeof activeTheme.onExportPng === "function") {
          activeTheme.onExportPng(sharedContext);
        }
      });
    }

    document.addEventListener("visibilitychange", function () {
      state.lastFrameTs = 0;
      updatePauseUi();
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && state.drawerOpen) {
        ev.preventDefault();
        toggleChapterDrawer(false);
        return;
      }
      if (state.drawerOpen) {
        return;
      }
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        prevSlide();
      } else if (ev.key === "ArrowRight") {
        ev.preventDefault();
        nextSlide();
      } else if (ev.key === " " || ev.code === "Space") {
        var activeEl = document.activeElement;
        if (activeEl && activeEl.tagName === "BUTTON") {
          return;
        }
        ev.preventDefault();
        state.manualPaused = !state.manualPaused;
        updatePauseUi();
      }
    });
  }

  /* ------------------------------------------------------------------------
     Theme Registration & Public API
     ------------------------------------------------------------------------ */

  var playerController = {
    goToSlide: goToSlide,
    nextSlide: nextSlide,
    prevSlide: prevSlide,
    toggleChapterDrawer: toggleChapterDrawer,
    isPlaybackPaused: isPlaybackPaused,
    trackRaf: trackRaf,
    trackTimer: trackTimer,
    scheduleTimeout: scheduleTimeout,
    setActiveTimeline: setActiveTimeline,
    trackSubAnimation: trackSubAnimation,
    registerSplit: registerSplit,
    cancelSlideAnimations: cancelSlideAnimations,
    syncSlideTimelinePause: syncSlideTimelinePause,
    updatePauseUi: updatePauseUi,
    animateValue: animateValue,
    triggerBump: triggerBump,
    getSlideCount: function () {
      return totalSlides;
    },
    getCurrentIndex: function () {
      return state.currentIndex;
    }
  };

  function buildContext() {
    return {
      report: report,
      meta: meta,
      totals: totals,
      rivalry: rivalry,
      balances: balances,
      monthly: monthly,
      categories: categories,
      epicExpenses: epicExpenses,
      smallestExpense: smallestExpense,
      habits: habits,
      summary: summary,
      player: playerController,
      helpers: helpers,
      gsap: gsapLib,
      plugins: plugins,
      eases: eases,
      elements: elements,
      slides: slides,
      state: state
    };
  }

  function discoverSlidesFromDom() {
    return slides.map(function (el, idx) {
      return {
        id: el.getAttribute("data-slide-id") || "slide-" + idx,
        num: padTwo(idx + 1),
        name: el.getAttribute("data-chapter-name") || "Historia " + (idx + 1),
        light: el.classList.contains("slide-theme-light")
      };
    });
  }

  function registerTheme(themeDef) {
    if (!hasValidData) {
      return null;
    }

    themeRegistered = true;
    activeTheme = themeDef || {};
    slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));

    if (Array.isArray(activeTheme.slides) && activeTheme.slides.length > 0) {
      slideDefs = activeTheme.slides.slice();
    } else {
      slideDefs = discoverSlidesFromDom();
    }

    totalSlides = slideDefs.length;
    hasEnteredSlide = false;
    sharedContext = buildContext();

    if (btnDownload) {
      var hasExport = typeof activeTheme.onExportPng === "function";
      btnDownload.classList.toggle("is-hidden", !hasExport);
    }

    renderHeader();

    if (typeof activeTheme.mount === "function") {
      activeTheme.mount(sharedContext);
    }

    bindInteractions();

    if (totalSlides > 0) {
      goToSlide(0, "next");
    }

    if (!tickStarted) {
      tickStarted = true;
      requestAnimationFrame(tick);
    }

    return sharedContext;
  }

  window.TricountPlayer = {
    registerTheme: registerTheme,
    helpers: helpers,
    getContext: function () {
      return sharedContext;
    }
  };

  /* Graceful auto-boot if a minimal theme defines slides without custom theme.js */
  document.addEventListener("DOMContentLoaded", function () {
    if (!themeRegistered && hasValidData) {
      registerTheme({});
    }
  });
})();
