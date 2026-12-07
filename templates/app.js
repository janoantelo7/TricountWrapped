/* ==========================================================================
   Tricount Wrapped — Editorial Op-Art & Retro Receipt
   100% offline vanilla JS with zero external dependencies.
   ========================================================================== */

(function () {
  "use strict";

  var TOTAL_SLIDES = 8;
  var SLIDE_DURATION_MS = 6000;
  var SUSPENSE_SLIDE_DURATION_MS = 7500;
  var RIVALRY_SUSPENSE_MS = 1450;
  var EPIC_SUSPENSE_MS = 1350;
  var SVG_NS = "http://www.w3.org/2000/svg";

  /* Alternating Light (even indices: 0, 2, 4, 6) and Dark (odd indices: 1, 3, 5, 7) */
  var SLIDE_META = [
    { num: "01", name: "Portada", light: true },
    { num: "02", name: "El gran total", light: false },
    { num: "03", name: "El gran duelo", light: true },
    { num: "04", name: "El capricho del año", light: false },
    { num: "05", name: "El micro-gasto", light: true },
    { num: "06", name: "Vuestro ADN de gastos", light: false },
    { num: "07", name: "Ritmo del año", light: true },
    { num: "08", name: "El ticket final", light: false }
  ];

  var ZINE_TILTS = ["-0.85deg", "0.55deg", "-0.45deg", "0.65deg", "-0.55deg"];

  var dataEl = document.getElementById("wrapped-data");
  if (!dataEl) {
    return;
  }

  var report = {};
  try {
    report = JSON.parse(dataEl.textContent || "{}");
  } catch (err) {
    console.error("Failed to parse #wrapped-data JSON:", err);
    return;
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

  var playerEl = document.getElementById("story-player");
  var progressBarsEl = document.getElementById("progress-bars");
  var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
  var btnPrev = document.getElementById("btn-prev");
  var btnNext = document.getElementById("btn-next");
  var btnPause = document.getElementById("btn-pause");
  var btnChapters = document.getElementById("btn-chapters");
  var btnCloseChapters = document.getElementById("btn-close-chapters");
  var chapterDrawerEl = document.getElementById("chapter-drawer");
  var chapterListEl = document.getElementById("chapter-list");
  var iconPause = document.getElementById("icon-pause");
  var iconPlay = document.getElementById("icon-play");
  var storyFooterEl = document.getElementById("story-footer");
  var footerDownloadWrap = document.getElementById("footer-download-wrap");
  var btnDownload = document.getElementById("btn-download-png");
  var btnDownloadLabel = document.getElementById("btn-download-label");
  var btnReplay = document.getElementById("btn-replay");

  var state = {
    currentIndex: 0,
    elapsedMs: 0,
    lastFrameTs: 0,
    manualPaused: false,
    holdPaused: false,
    drawerOpen: false,
    rivalryMode: "payers",
    categoriesMode: "frequency",
    lastDirection: "next",
    activeRafIds: [],
    activeTimerIds: [],
    activeTimeline: null,
    activeSubAnimations: [],
    activeSplits: [],
    progressFills: [],
    s7PeakCenterX: null
  };

  /* ------------------------------------------------------------------------
     GSAP Engine Bootstrap (Offline Vendored UMD + Editorial Custom Eases)
     ------------------------------------------------------------------------ */

  var gsapLib = window.gsap || null;
  var SplitTextPlugin = window.SplitText || null;
  var DrawSVG = window.DrawSVGPlugin || null;
  var CustomEasePlugin = window.CustomEase || null;

  var EASE_EDITORIAL = "power4.out";
  var EASE_STAMP = "back.out(1.75)";
  var EASE_CARD_POP = "back.out(1.35)";

  if (gsapLib) {
    var pluginsToRegister = [];
    if (SplitTextPlugin) {
      pluginsToRegister.push(SplitTextPlugin);
    }
    if (DrawSVG) {
      pluginsToRegister.push(DrawSVG);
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

  /* ------------------------------------------------------------------------
     Utility & Animation Lifecycle Helpers
     ------------------------------------------------------------------------ */

  function isReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function isPlaybackPaused() {
    return Boolean(state.manualPaused || state.holdPaused || state.drawerOpen || document.hidden);
  }

  function getSlideDurationMs(index) {
    return index === 2 || index === 3 ? SUSPENSE_SLIDE_DURATION_MS : SLIDE_DURATION_MS;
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

  function scheduleTimeout(fn, delayMs) {
    var id = setTimeout(function () {
      state.activeTimerIds = state.activeTimerIds.filter(function (item) {
        return item !== id;
      });
      fn();
    }, delayMs);
    state.activeTimerIds.push(id);
    return id;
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
      var rafId = null;

      function step(now) {
        var progress = Math.min(1, (now - startTs) / durationMs);
        var eased = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
        var currentVal = from + (to - from) * eased;
        if (onUpdate) {
          onUpdate(currentVal);
        }
        if (progress < 1) {
          rafId = requestAnimationFrame(step);
          state.activeRafIds.push(rafId);
        } else if (onDone) {
          onDone();
        }
      }

      rafId = requestAnimationFrame(step);
      state.activeRafIds.push(rafId);
    }

    if (delayMs > 0) {
      scheduleTimeout(startRaf, delayMs);
    } else {
      startRaf();
    }
  }

  function formatSpanishNumber(value, decimals) {
    var num = Number(value);
    if (!isFinite(num)) {
      num = 0;
    }
    var fixed = num.toFixed(decimals);
    var parts = fixed.split(".");
    var intPart = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return decimals > 0 ? intPart + "," + parts[1] : intPart;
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

  function getParticipantCopy() {
    var participantsList = Array.isArray(meta.participants) ? meta.participants : [];
    var count = participantsList.length;
    if (count === 1) {
      return {
        editionLabel: "EDICIÓN INDIVIDUAL",
        s2Kicker: "02 / EL GRAN TOTAL",
        s1Subtitle: meta.is_all_time
          ? "Todo tu historial en tickets, cafés y cuentas claras."
          : "Tu año en tickets, cafés y cuentas claras.",
        s2Lead: meta.is_all_time
          ? "En todo este tiempo registraste"
          : "Este año registraste",
        sealTop: "• TICKET OFICIAL •",
        sealCanvasTop: "TICKET",
        ticketHeader: "TICKET OFICIAL",
        footerTag: "HECHO CON ♥",
        canvasWatermark: "TRICOUNT WRAPPED"
      };
    }
    if (count === 2) {
      return {
        editionLabel: "EDICIÓN PAREJA",
        s2Kicker: "02 / ENTRE LOS DOS",
        s1Subtitle: meta.is_all_time
          ? "Todo vuestro historial en tickets, cafés compartidos y cuentas claras."
          : "Vuestro año en tickets, cafés compartidos y cuentas claras.",
        s2Lead: meta.is_all_time
          ? "En todo este tiempo movisteis juntos"
          : "Este año movisteis juntos",
        sealTop: "• PAREJA OFICIAL •",
        sealCanvasTop: "PAREJA",
        ticketHeader: "TICKET OFICIAL DE PAREJA",
        footerTag: "HECHO CON ♥ EN PAREJA",
        canvasWatermark: "TRICOUNT WRAPPED · EDICIÓN PAREJA"
      };
    }
    return {
      editionLabel: count > 2 ? "EDICIÓN GRUPO (" + count + ")" : "EDICIÓN GRUPO",
      s2Kicker: count > 2 ? "02 / ENTRE LOS " + count : "02 / ENTRE TODOS",
      s1Subtitle: meta.is_all_time
        ? "Todo vuestro historial en tickets, planes compartidos y cuentas claras."
        : "Vuestro año en tickets, planes compartidos y cuentas claras.",
      s2Lead: meta.is_all_time
        ? "En todo este tiempo movisteis juntos"
        : "Este año movisteis juntos",
      sealTop: "• GRUPO OFICIAL •",
      sealCanvasTop: "GRUPO",
      ticketHeader: "TICKET OFICIAL DE GRUPO",
      footerTag: "HECHO CON ♥ EN GRUPO",
      canvasWatermark: "TRICOUNT WRAPPED · EDICIÓN GRUPO"
    };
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

  /* ------------------------------------------------------------------------
     Header & Chapter Drawer
     ------------------------------------------------------------------------ */

  function renderHeader() {
    var titleEl = document.getElementById("header-title");
    if (titleEl) {
      var titleText = meta.title || "Tricount Wrapped";
      var periodText = meta.period_label ? " · " + meta.period_label : "";
      titleEl.textContent = titleText + periodText;
    }

    progressBarsEl.innerHTML = "";
    state.progressFills = [];
    for (var i = 0; i < TOTAL_SLIDES; i++) {
      var track = document.createElement("div");
      track.className = "progress-track";
      var fill = document.createElement("div");
      fill.className = "progress-fill";
      track.appendChild(fill);
      progressBarsEl.appendChild(track);
      state.progressFills.push(fill);
    }

    renderChapterList();
  }

  function getSlideChapterName(item, idx) {
    if (meta.is_all_time) {
      if (idx === 3) {
        return "El gran capricho";
      }
      if (idx === 6) {
        return "Ritmo mes a mes";
      }
    }
    return item.name;
  }

  function renderChapterList() {
    if (!chapterListEl) {
      return;
    }
    chapterListEl.innerHTML = "";
    SLIDE_META.forEach(function (item, idx) {
      var li = document.createElement("li");
      li.className = "chapter-item";

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chapter-item-btn" + (idx === state.currentIndex ? " is-current" : "");
      btn.setAttribute("data-chapter-idx", String(idx));

      var num = document.createElement("span");
      num.className = "chapter-num";
      num.textContent = item.num;

      var name = document.createElement("span");
      name.className = "chapter-name";
      name.textContent = getSlideChapterName(item, idx);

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
     Slide 1 (LIGHT): Editorial Cover
     ------------------------------------------------------------------------ */

  function renderSlide1Cover() {
    var periodEl = document.getElementById("s1-period");
    var editionEl = document.getElementById("s1-edition");
    var yearEl = document.getElementById("s1-year");
    var titleEl = document.getElementById("s1-title");
    var participantsEl = document.getElementById("s1-participants");
    var subtitleEl = document.getElementById("s1-subtitle");
    var copy = getParticipantCopy();

    if (periodEl) {
      periodEl.textContent = "TRICOUNT WRAPPED";
    }
    if (editionEl) {
      editionEl.textContent = copy.editionLabel;
    }
    if (yearEl) {
      if (meta.year) {
        yearEl.textContent = String(meta.year);
      } else if (meta.is_all_time) {
        yearEl.textContent = "TODO";
      } else {
        yearEl.textContent = String(meta.period_label || "2026");
      }
    }
    if (titleEl) {
      titleEl.textContent = meta.title || "Vuestro Tricount";
    }
    if (participantsEl) {
      participantsEl.innerHTML = "";
      var parts = Array.isArray(meta.participants) ? meta.participants : [];
      parts.forEach(function (name, idx) {
        if (parts.length === 2 && idx === 1) {
          var amp = document.createElement("span");
          amp.className = "partner-amp";
          amp.setAttribute("aria-hidden", "true");
          amp.textContent = "&";
          participantsEl.appendChild(amp);
        }
        var stamp = document.createElement("span");
        stamp.className = "partner-stamp" + (idx % 2 === 1 ? " partner-stamp-outline" : "");
        stamp.textContent = name;
        participantsEl.appendChild(stamp);
      });
    }
    if (subtitleEl) {
      subtitleEl.textContent = copy.s1Subtitle;
    }
  }

  function animateSlide1CoverGsap() {
    if (!gsapLib) {
      return;
    }

    var slideEl = slides[0];
    if (!slideEl) {
      return;
    }

    var topRects = slideEl.querySelectorAll(".art-checker-top rect");
    var bottomRects = slideEl.querySelectorAll(".art-checker-bottom rect");
    var inkPath = slideEl.querySelector(".art-cover-thread .ink-draw-path");
    var issueRow = slideEl.querySelector(".cover-issue-row");
    var yearEl = document.getElementById("s1-year");
    var titleEl = document.getElementById("s1-title");
    var stamps = slideEl.querySelectorAll(".partner-stamp");
    var ampEl = slideEl.querySelector(".partner-amp");
    var bottomBlock = slideEl.querySelector(".cover-bottom");
    var subtitleEl = document.getElementById("s1-subtitle");
    var cueEl = slideEl.querySelector(".cover-cue");
    var cueArrow = slideEl.querySelector(".cue-arrow");

    gsapLib.set(
      [issueRow, yearEl, titleEl, bottomBlock, subtitleEl, cueEl, cueArrow, inkPath, ampEl],
      { clearProps: "all" }
    );
    gsapLib.set(topRects, { clearProps: "all" });
    gsapLib.set(bottomRects, { clearProps: "all" });
    gsapLib.set(stamps, { clearProps: "all" });

    if (isReducedMotion()) {
      return;
    }

    var tl = gsapLib.timeline();

    if (topRects.length) {
      tl.from(
        topRects,
        {
          scaleY: 0,
          transformOrigin: "50% 0%",
          duration: 0.42,
          stagger: { each: 0.018, from: "start" },
          ease: EASE_EDITORIAL
        },
        0
      );
    }

    if (bottomRects.length) {
      tl.from(
        bottomRects,
        {
          scaleY: 0,
          transformOrigin: "50% 100%",
          duration: 0.42,
          stagger: { each: 0.018, from: "end" },
          ease: EASE_EDITORIAL
        },
        0.04
      );
    }

    if (issueRow) {
      tl.from(
        issueRow,
        {
          clipPath: "inset(0 100% 0 0)",
          opacity: 0,
          duration: 0.5,
          ease: EASE_EDITORIAL
        },
        0.06
      );
    }

    if (inkPath && DrawSVG) {
      tl.fromTo(
        inkPath,
        { drawSVG: "0%" },
        { drawSVG: "100%", duration: 1.35, ease: "power2.inOut" },
        0.1
      );
    }

    if (yearEl) {
      var yearSplit = registerSplit(yearEl, {
        type: "chars",
        mask: "chars",
        aria: "auto"
      });
      if (yearSplit && yearSplit.chars.length) {
        tl.from(
          yearSplit.chars,
          {
            yPercent: 118,
            rotation: -9,
            opacity: 0,
            duration: 0.62,
            stagger: 0.06,
            ease: EASE_STAMP
          },
          0.14
        );
      } else {
        tl.from(yearEl, { y: 24, opacity: 0, duration: 0.55, ease: EASE_STAMP }, 0.14);
      }
    }

    if (titleEl) {
      var titleSplit = registerSplit(titleEl, {
        type: "lines,words",
        mask: "lines",
        aria: "auto"
      });
      if (titleSplit && titleSplit.words.length) {
        tl.from(
          titleSplit.words,
          {
            yPercent: 115,
            opacity: 0,
            duration: 0.52,
            stagger: 0.06,
            ease: EASE_EDITORIAL
          },
          0.36
        );
      } else {
        tl.from(titleEl, { y: 18, opacity: 0, duration: 0.48, ease: EASE_EDITORIAL }, 0.36);
      }
    }

    if (stamps.length) {
      tl.from(
        stamps,
        {
          scale: 1.48,
          opacity: 0,
          rotation: function (idx) {
            return idx % 2 === 0 ? -6 : 5;
          },
          duration: 0.46,
          stagger: 0.1,
          ease: EASE_STAMP
        },
        0.56
      );
    }

    if (ampEl) {
      tl.from(
        ampEl,
        {
          scale: 0,
          rotation: -36,
          opacity: 0,
          duration: 0.44,
          ease: "back.out(2.2)"
        },
        0.62
      );
    }

    if (bottomBlock) {
      tl.from(
        bottomBlock,
        {
          y: 12,
          opacity: 0,
          duration: 0.42,
          ease: EASE_EDITORIAL
        },
        0.72
      );
    }

    if (subtitleEl) {
      var subSplit = registerSplit(subtitleEl, {
        type: "lines",
        mask: "lines",
        aria: "auto"
      });
      if (subSplit && subSplit.lines.length) {
        tl.from(
          subSplit.lines,
          {
            yPercent: 112,
            opacity: 0,
            duration: 0.48,
            stagger: 0.08,
            ease: EASE_EDITORIAL
          },
          0.78
        );
      }
    }

    if (cueEl) {
      tl.from(
        cueEl,
        {
          x: -14,
          opacity: 0,
          duration: 0.4,
          ease: EASE_EDITORIAL
        },
        0.96
      );
    }

    if (cueArrow) {
      var arrowTween = gsapLib.to(cueArrow, {
        x: 5,
        duration: 0.65,
        repeat: -1,
        yoyo: true,
        ease: "sine.inOut",
        delay: 1.15
      });
      state.activeSubAnimations.push(arrowTween);
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  /* ------------------------------------------------------------------------
     Slide 2 (DARK): The Grand Total
     ------------------------------------------------------------------------ */

  function renderSlide2Totals() {
    var kickerEl = document.getElementById("s2-kicker");
    var leadEl = document.getElementById("s2-lead");
    var counterEl = document.getElementById("s2-counter");
    var countEl = document.getElementById("s2-count");
    var avgEl = document.getElementById("s2-avg");
    var funPillEl = document.getElementById("s2-fun-pill");
    var copy = getParticipantCopy();

    if (kickerEl) {
      kickerEl.textContent = copy.s2Kicker;
    }
    if (leadEl) {
      leadEl.textContent = copy.s2Lead;
    }

    if (counterEl) {
      counterEl.textContent = totals.total_spent_formatted || formatCurrency(totals.total_spent || 0);
    }
    if (countEl) {
      countEl.textContent = formatSpanishNumber(totals.expense_count || 0, 0);
    }
    if (avgEl) {
      avgEl.textContent = totals.average_ticket_formatted || formatCurrency(totals.average_ticket || 0);
    }
    if (funPillEl) {
      funPillEl.innerHTML = "";
      var fun = totals.fun_comparison;
      if (fun && fun.label) {
        funPillEl.appendChild(document.createTextNode("Con esto daba para unos "));
        var strong = document.createElement("strong");
        strong.className = "tabular-nums";
        strong.textContent = formatSpanishNumber(fun.count || 0, 0) + " " + fun.label;
        funPillEl.appendChild(strong);
        funPillEl.appendChild(document.createTextNode("."));
      } else {
        funPillEl.textContent = "Cada euro cuenta una historia compartida.";
      }
    }
  }

  function animateSlide2TotalsGsap() {
    var slideEl = slides[1];
    if (!slideEl || !gsapLib) {
      return;
    }

    var arcsTr = slideEl.querySelectorAll(".art-arcs-tr circle");
    var arcsBl = slideEl.querySelectorAll(".art-arcs-bl circle");
    var kickerEl = document.getElementById("s2-kicker");
    var leadEl = document.getElementById("s2-lead");
    var counterBlock = slideEl.querySelector(".giant-counter-block");
    var counterEl = document.getElementById("s2-counter");
    var ledgerPair = slideEl.querySelector(".ledger-pair");
    var ledgerCells = slideEl.querySelectorAll(".ledger-cell");
    var countEl = document.getElementById("s2-count");
    var avgEl = document.getElementById("s2-avg");
    var footnote = slideEl.querySelector(".editorial-footnote");
    var footnoteMark = slideEl.querySelector(".footnote-mark");
    var funPillEl = document.getElementById("s2-fun-pill");
    var symbol = meta.currency_symbol || "€";

    gsapLib.set(
      [kickerEl, leadEl, counterBlock, counterEl, ledgerPair, footnote, footnoteMark, funPillEl],
      { clearProps: "all" }
    );
    gsapLib.set(arcsTr, { clearProps: "all" });
    gsapLib.set(arcsBl, { clearProps: "all" });
    gsapLib.set(ledgerCells, { clearProps: "all" });

    var targetTotal = Number(totals.total_spent || 0);
    var finalTotalFormatted = totals.total_spent_formatted || formatCurrency(targetTotal);
    var targetCount = Number(totals.expense_count || 0);
    var targetAvg = Number(totals.average_ticket || 0);
    var finalAvgFormatted = totals.average_ticket_formatted || formatCurrency(targetAvg);

    if (isReducedMotion()) {
      if (counterEl) {
        counterEl.textContent = finalTotalFormatted;
      }
      if (countEl) {
        countEl.textContent = formatSpanishNumber(targetCount, 0);
      }
      if (avgEl) {
        avgEl.textContent = finalAvgFormatted;
      }
      return;
    }

    if (counterEl) {
      counterEl.textContent = formatCurrency(0, symbol);
    }
    if (countEl) {
      countEl.textContent = "0";
    }
    if (avgEl) {
      avgEl.textContent = formatCurrency(0, symbol);
    }

    var tl = gsapLib.timeline();

    // Concentric op-art corner arcs ripple & draw cleanly
    if (arcsTr.length) {
      if (DrawSVG) {
        tl.fromTo(
          arcsTr,
          { drawSVG: "0%" },
          { drawSVG: "100%", duration: 0.95, stagger: 0.06, ease: "power2.out" },
          0
        );
      } else {
        tl.from(arcsTr, { scale: 0.65, opacity: 0, duration: 0.7, stagger: 0.06, ease: EASE_EDITORIAL }, 0);
      }
    }
    if (arcsBl.length) {
      if (DrawSVG) {
        tl.fromTo(
          arcsBl,
          { drawSVG: "0%" },
          { drawSVG: "100%", duration: 0.95, stagger: 0.06, ease: "power2.out" },
          0.12
        );
      } else {
        tl.from(arcsBl, { scale: 0.65, opacity: 0, duration: 0.7, stagger: 0.06, ease: EASE_EDITORIAL }, 0.12);
      }
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.42, ease: EASE_EDITORIAL },
        0.04
      );
    }

    if (leadEl) {
      var leadSplit = registerSplit(leadEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (leadSplit && leadSplit.words.length) {
        tl.from(
          leadSplit.words,
          { yPercent: 115, opacity: 0, duration: 0.48, stagger: 0.05, ease: EASE_EDITORIAL },
          0.1
        );
      } else {
        tl.from(leadEl, { y: 14, opacity: 0, duration: 0.44, ease: EASE_EDITORIAL }, 0.1);
      }
    }

    if (counterBlock) {
      tl.from(
        counterBlock,
        { y: 22, scale: 0.92, opacity: 0, duration: 0.52, ease: EASE_CARD_POP },
        0.18
      );
    }

    if (counterEl) {
      var totalProxy = { val: 0 };
      tl.to(
        totalProxy,
        {
          val: targetTotal,
          duration: 1.05,
          ease: EASE_EDITORIAL,
          onUpdate: function () {
            counterEl.textContent = formatCurrency(totalProxy.val, symbol);
          },
          onComplete: function () {
            counterEl.textContent = finalTotalFormatted;
          }
        },
        0.22
      );
      tl.fromTo(
        counterEl,
        { scale: 1 },
        {
          scale: 1.05,
          duration: 0.15,
          yoyo: true,
          repeat: 1,
          ease: "power2.out",
          transformOrigin: "0% 50%"
        },
        1.24
      );
    }

    if (ledgerPair) {
      tl.from(
        ledgerPair,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.48, ease: EASE_EDITORIAL },
        0.38
      );
    }

    if (ledgerCells.length) {
      tl.from(
        ledgerCells,
        { y: 14, opacity: 0, duration: 0.44, stagger: 0.1, ease: EASE_EDITORIAL },
        0.44
      );
    }

    if (countEl) {
      var countProxy = { val: 0 };
      tl.to(
        countProxy,
        {
          val: targetCount,
          duration: 0.72,
          ease: EASE_EDITORIAL,
          onUpdate: function () {
            countEl.textContent = formatSpanishNumber(Math.round(countProxy.val), 0);
          },
          onComplete: function () {
            countEl.textContent = formatSpanishNumber(targetCount, 0);
          }
        },
        0.48
      );
    }

    if (avgEl) {
      var avgProxy = { val: 0 };
      tl.to(
        avgProxy,
        {
          val: targetAvg,
          duration: 0.8,
          ease: EASE_EDITORIAL,
          onUpdate: function () {
            avgEl.textContent = formatCurrency(avgProxy.val, symbol);
          },
          onComplete: function () {
            avgEl.textContent = finalAvgFormatted;
          }
        },
        0.56
      );
    }

    if (footnote) {
      tl.from(footnote, { y: 14, opacity: 0, duration: 0.48, ease: EASE_EDITORIAL }, 0.72);
    }
    if (footnoteMark) {
      tl.from(
        footnoteMark,
        { scale: 0, rotation: -120, opacity: 0, duration: 0.46, ease: "back.out(2.2)" },
        0.76
      );
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  function animateSlide2Totals() {
    if (gsapLib) {
      animateSlide2TotalsGsap();
      return;
    }

    var counterEl = document.getElementById("s2-counter");
    var countEl = document.getElementById("s2-count");
    var avgEl = document.getElementById("s2-avg");
    var symbol = meta.currency_symbol || "€";

    if (counterEl) {
      var targetTotal = Number(totals.total_spent || 0);
      var finalTotalFormatted = totals.total_spent_formatted || formatCurrency(targetTotal);
      animateValue({
        from: 0,
        to: targetTotal,
        durationMs: 1050,
        delayMs: 140,
        onUpdate: function (val) {
          counterEl.textContent = formatCurrency(val, symbol);
        },
        onDone: function () {
          counterEl.textContent = finalTotalFormatted;
          triggerBump(counterEl);
        }
      });
    }

    if (countEl) {
      var targetCount = Number(totals.expense_count || 0);
      animateValue({
        from: 0,
        to: targetCount,
        durationMs: 700,
        delayMs: 320,
        onUpdate: function (val) {
          countEl.textContent = formatSpanishNumber(Math.round(val), 0);
        },
        onDone: function () {
          countEl.textContent = formatSpanishNumber(targetCount, 0);
        }
      });
    }

    if (avgEl) {
      var targetAvg = Number(totals.average_ticket || 0);
      var finalAvgFormatted = totals.average_ticket_formatted || formatCurrency(targetAvg);
      animateValue({
        from: 0,
        to: targetAvg,
        durationMs: 800,
        delayMs: 420,
        onUpdate: function (val) {
          avgEl.textContent = formatCurrency(val, symbol);
        },
        onDone: function () {
          avgEl.textContent = finalAvgFormatted;
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     Slide 3 (LIGHT): The Balance / Rivalry & Real Balances (Allocations)
     ------------------------------------------------------------------------ */

  function animateSlide3TabPanelGsap(mode) {
    if (!gsapLib || isReducedMotion()) {
      return;
    }

    var panelId = mode === "balances" ? "s3-balances-panel" : "s3-payers-panel";
    var panel = document.getElementById(panelId);
    if (!panel) {
      return;
    }

    var cards = panel.querySelectorAll(
      mode === "balances" ? ".balance-row-card, .settlements-box, .balances-note" : ".payer-card, .rivalry-verdict"
    );
    if (!cards.length) {
      return;
    }

    gsapLib.killTweensOf(cards);
    var tween = gsapLib.fromTo(
      cards,
      { y: 16, opacity: 0, scale: 0.97 },
      {
        y: 0,
        opacity: 1,
        scale: 1,
        duration: 0.38,
        stagger: 0.065,
        ease: EASE_CARD_POP,
        clearProps: "transform"
      }
    );
    state.activeSubAnimations.push(tween);
  }

  function setSlide3Mode(mode, shouldAnimate) {
    var hasBalances = Boolean(balances && balances.has_allocations);
    var nextMode = mode === "balances" && hasBalances ? "balances" : "payers";
    state.rivalryMode = nextMode;

    var tabPayers = document.getElementById("s3-tab-payers");
    var tabBalances = document.getElementById("s3-tab-balances");
    var payersPanel = document.getElementById("s3-payers-panel");
    var balancesPanel = document.getElementById("s3-balances-panel");

    if (tabPayers) {
      var isPayers = nextMode === "payers";
      tabPayers.classList.toggle("is-active", isPayers);
      tabPayers.setAttribute("aria-selected", isPayers ? "true" : "false");
    }
    if (tabBalances) {
      var isBalances = nextMode === "balances";
      tabBalances.classList.toggle("is-active", isBalances);
      tabBalances.setAttribute("aria-selected", isBalances ? "true" : "false");
    }
    if (payersPanel) {
      payersPanel.classList.toggle("is-hidden", nextMode !== "payers");
    }
    if (balancesPanel) {
      balancesPanel.classList.toggle("is-hidden", nextMode !== "balances");
    }
    if (shouldAnimate) {
      animateSlide3TabPanelGsap(nextMode);
    }
  }

  function renderSlide3Balances() {
    var tabsEl = document.getElementById("s3-tabs");
    var listEl = document.getElementById("s3-balances-list");
    var settlementsEl = document.getElementById("s3-settlements-box");
    var noteEl = document.getElementById("s3-balances-note");
    var hasBalances = Boolean(
      balances &&
      balances.has_allocations &&
      Array.isArray(balances.participants) &&
      balances.participants.length > 0
    );

    if (tabsEl) {
      tabsEl.classList.toggle("is-hidden", !hasBalances);
    }
    if (!hasBalances) {
      setSlide3Mode("payers");
      return;
    }

    if (listEl) {
      listEl.innerHTML = "";
      balances.participants.forEach(function (item, idx) {
        var card = document.createElement("div");
        card.className = "balance-row-card";
        card.style.setProperty("--card-delay", idx * 90 + "ms");

        var top = document.createElement("div");
        top.className = "balance-row-top";

        var nameEl = document.createElement("span");
        nameEl.className = "balance-row-name";
        nameEl.textContent = item.name || "Participante";

        var netVal = Number(item.net_balance || 0);
        var netEl = document.createElement("span");
        netEl.className =
          "balance-net tabular-nums" +
          (netVal > 0 ? " is-positive" : netVal < 0 ? " is-negative" : "");
        netEl.textContent = item.net_balance_formatted || "0,00 €";

        top.appendChild(nameEl);
        top.appendChild(netEl);
        card.appendChild(top);

        var metaRow = document.createElement("div");
        metaRow.className = "balance-row-meta tabular-nums";
        var paidSpan = document.createElement("span");
        paidSpan.textContent = "PAGÓ " + (item.paid_formatted || "0,00 €");
        var owedSpan = document.createElement("span");
        owedSpan.textContent = "SU PARTE " + (item.owed_formatted || "0,00 €");
        metaRow.appendChild(paidSpan);
        metaRow.appendChild(owedSpan);
        card.appendChild(metaRow);

        listEl.appendChild(card);
      });
    }

    if (settlementsEl) {
      settlementsEl.innerHTML = "";
      var titleEl = document.createElement("span");
      titleEl.className = "settlements-title";
      titleEl.textContent = "QUIÉN DEBE A QUIÉN";
      settlementsEl.appendChild(titleEl);

      var transfers = Array.isArray(balances.settlements) ? balances.settlements : [];
      if (transfers.length === 0) {
        var evenEl = document.createElement("p");
        evenEl.className = "settlements-even";
        evenEl.textContent = "¡Cuentas al día! Nadie debe nada en este periodo.";
        settlementsEl.appendChild(evenEl);
      } else {
        var ul = document.createElement("ul");
        ul.className = "settlements-list";
        transfers.forEach(function (tr) {
          var li = document.createElement("li");
          li.className = "settlement-row";

          var route = document.createElement("span");
          route.className = "settlement-route";
          route.textContent = (tr.from_name || "Participante") + " → " + (tr.to_name || "Participante");

          var leader = document.createElement("span");
          leader.className = "settlement-leader";
          leader.setAttribute("aria-hidden", "true");

          var amt = document.createElement("span");
          amt.className = "settlement-amount tabular-nums";
          amt.textContent = tr.amount_formatted || "0,00 €";

          li.appendChild(route);
          li.appendChild(leader);
          li.appendChild(amt);
          ul.appendChild(li);
        });
        settlementsEl.appendChild(ul);
      }
    }

    if (noteEl) {
      var covered = Number(balances.covered_expense_count || 0);
      var totalCount = Number(balances.total_expense_count || 0);
      if (totalCount > 0 && covered < totalCount) {
        noteEl.textContent =
          "Balance sobre " + covered + " de " + totalCount + " gastos con reparto (sin liquidaciones).";
      } else {
        noteEl.textContent =
          "Balance neto sobre los gastos del periodo (sin contar liquidaciones previas).";
      }
    }

    setSlide3Mode(state.rivalryMode);
  }

  function renderSlide3Rivalry() {
    var payersHost = document.getElementById("s3-payers");
    var taglineEl = document.getElementById("s3-tagline");
    if (!payersHost) {
      return;
    }

    payersHost.innerHTML = "";
    var payers = Array.isArray(rivalry.payers) ? rivalry.payers : [];
    var tones = ["tone-olive", "tone-periwinkle", "tone-vermilion"];
    payersHost.classList.toggle("is-compact", payers.length >= 3);

    var balanceById = {};
    if (balances && balances.has_allocations && Array.isArray(balances.participants)) {
      balances.participants.forEach(function (b) {
        if (b && b.id) {
          balanceById[b.id] = b;
        }
      });
    }

    payers.forEach(function (payer, idx) {
      var toneClass = tones[idx % tones.length];
      var card = document.createElement("div");
      card.className = "payer-card " + toneClass;
      card.style.setProperty("--card-delay", Math.min(idx, 5) * 110 + "ms");

      var top = document.createElement("div");
      top.className = "payer-top";

      var nameGroup = document.createElement("div");
      nameGroup.className = "payer-name-group";

      var nameEl = document.createElement("span");
      nameEl.className = "payer-name";
      nameEl.textContent = payer.name || "Participante";
      nameGroup.appendChild(nameEl);

      var badges = document.createElement("div");
      badges.className = "payer-badges";

      if (rivalry.top_by_amount_name && payer.name === rivalry.top_by_amount_name) {
        var bAmt = document.createElement("span");
        bAmt.className = "payer-stamp stamp-amount";
        bAmt.textContent = "Mayor importe";
        badges.appendChild(bAmt);
      }
      if (rivalry.top_by_count_name && payer.name === rivalry.top_by_count_name) {
        var bCnt = document.createElement("span");
        bCnt.className = "payer-stamp stamp-count";
        bCnt.textContent = "Más veces";
        badges.appendChild(bCnt);
      }
      nameGroup.appendChild(badges);

      var heroPct = document.createElement("span");
      heroPct.className = "payer-hero-pct tabular-nums js-payer-hero-pct";
      heroPct.setAttribute("data-target-pct", String(Number(payer.total_pct || 0)));
      heroPct.setAttribute("data-final-text", formatPct(payer.total_pct));
      heroPct.textContent = formatPct(payer.total_pct);

      top.appendChild(nameGroup);
      top.appendChild(heroPct);
      card.appendChild(top);

      /* Total amount bar */
      var amtMetric = document.createElement("div");
      amtMetric.className = "payer-metric";
      var amtHead = document.createElement("div");
      amtHead.className = "payer-metric-head";
      var amtLabel = document.createElement("span");
      amtLabel.textContent = "Total adelantado";
      var amtStrong = document.createElement("strong");
      amtStrong.className = "tabular-nums js-payer-amount";
      amtStrong.setAttribute("data-target-total", String(Number(payer.total || 0)));
      amtStrong.setAttribute("data-final-text", payer.total_formatted || "0,00 €");
      amtStrong.textContent = payer.total_formatted || "0,00 €";
      amtHead.appendChild(amtLabel);
      amtHead.appendChild(amtStrong);

      var amtTrack = document.createElement("div");
      amtTrack.className = "meter-track";
      var amtFill = document.createElement("div");
      amtFill.className = "meter-fill meter-fill-amount";
      var amtWidth = Number(payer.total_pct || 0) > 0 ? Math.max(4, Math.min(100, Number(payer.total_pct || 0))) : 0;
      amtFill.setAttribute("data-target-width", amtWidth + "%");
      amtFill.style.width = "0%";
      amtTrack.appendChild(amtFill);

      amtMetric.appendChild(amtHead);
      amtMetric.appendChild(amtTrack);
      card.appendChild(amtMetric);

      /* Frequency count bar */
      var cntMetric = document.createElement("div");
      cntMetric.className = "payer-metric";
      var cntHead = document.createElement("div");
      cntHead.className = "payer-metric-head";
      var cntLabel = document.createElement("span");
      cntLabel.textContent = "Veces que pagó";
      var cntStrong = document.createElement("strong");
      cntStrong.className = "tabular-nums js-payer-count";
      var countNum = Number(payer.count || 0);
      var countFinalText = countNum + (countNum === 1 ? " vez" : " veces") + " · " + formatPct(payer.count_pct);
      cntStrong.setAttribute("data-target-count", String(countNum));
      cntStrong.setAttribute("data-target-pct", String(Number(payer.count_pct || 0)));
      cntStrong.setAttribute("data-final-text", countFinalText);
      cntStrong.textContent = countFinalText;
      cntHead.appendChild(cntLabel);
      cntHead.appendChild(cntStrong);

      var cntTrack = document.createElement("div");
      cntTrack.className = "meter-track";
      var cntFill = document.createElement("div");
      cntFill.className = "meter-fill meter-fill-count";
      var cntWidth = Number(payer.count_pct || 0) > 0 ? Math.max(4, Math.min(100, Number(payer.count_pct || 0))) : 0;
      cntFill.setAttribute("data-target-width", cntWidth + "%");
      cntFill.style.width = "0%";
      cntTrack.appendChild(cntFill);

      cntMetric.appendChild(cntHead);
      cntMetric.appendChild(cntTrack);
      card.appendChild(cntMetric);

      var avgLine = document.createElement("div");
      avgLine.className = "payer-avg tabular-nums";
      var avgSpan = document.createElement("span");
      avgSpan.textContent = "TICKET MEDIO: " + (payer.avg_ticket_formatted || "0,00 €");
      avgLine.appendChild(avgSpan);

      var pBal = payer.id ? balanceById[payer.id] : null;
      if (pBal) {
        var netNum = Number(pBal.net_balance || 0);
        var balSpan = document.createElement("span");
        balSpan.className =
          "payer-balance-chip" +
          (netNum > 0 ? " is-positive" : netNum < 0 ? " is-negative" : "");
        balSpan.textContent = "BALANCE: " + (pBal.net_balance_formatted || "0,00 €");
        avgLine.appendChild(balSpan);
      }

      card.appendChild(avgLine);

      payersHost.appendChild(card);
    });

    if (taglineEl) {
      taglineEl.textContent = rivalry.tagline || "Un equipo financiero casi sincronizado.";
    }

    renderSlide3Balances();
  }

  function revealSlide3Results(instant) {
    var suspenseEl = document.getElementById("s3-suspense");
    var revealEl = document.getElementById("s3-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    suspenseEl.classList.add("is-done");
    suspenseEl.setAttribute("aria-hidden", "true");
    revealEl.classList.add("is-visible");
    revealEl.setAttribute("aria-hidden", "false");

    var fills = Array.prototype.slice.call(revealEl.querySelectorAll(".meter-fill"));
    var pctLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-hero-pct"));
    var amtLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-amount"));
    var cntLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-count"));
    var symbol = meta.currency_symbol || "€";

    if (instant) {
      fills.forEach(function (fill) {
        fill.style.width = fill.getAttribute("data-target-width") || "0%";
      });
      pctLabels.forEach(function (el) {
        el.textContent = el.getAttribute("data-final-text") || el.textContent;
      });
      amtLabels.forEach(function (el) {
        el.textContent = el.getAttribute("data-final-text") || el.textContent;
      });
      cntLabels.forEach(function (el) {
        el.textContent = el.getAttribute("data-final-text") || el.textContent;
      });
      return;
    }

    fills.forEach(function (fill) {
      fill.style.width = "0%";
    });

    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        fills.forEach(function (fill) {
          fill.style.width = fill.getAttribute("data-target-width") || "0%";
        });
      });
    });

    pctLabels.forEach(function (el, idx) {
      var targetPct = Number(el.getAttribute("data-target-pct") || 0);
      var finalText = el.getAttribute("data-final-text") || "";
      animateValue({
        from: 0,
        to: targetPct,
        durationMs: 650,
        delayMs: 60 + idx * 140,
        onUpdate: function (val) {
          el.textContent = formatPct(val);
        },
        onDone: function () {
          el.textContent = finalText;
        }
      });
    });

    amtLabels.forEach(function (el, idx) {
      var targetTotal = Number(el.getAttribute("data-target-total") || 0);
      var finalText = el.getAttribute("data-final-text") || "";
      animateValue({
        from: 0,
        to: targetTotal,
        durationMs: 650,
        delayMs: 80 + idx * 140,
        onUpdate: function (val) {
          el.textContent = formatCurrency(val, symbol);
        },
        onDone: function () {
          el.textContent = finalText;
        }
      });
    });

    cntLabels.forEach(function (el, idx) {
      var targetCount = Number(el.getAttribute("data-target-count") || 0);
      var targetPct = Number(el.getAttribute("data-target-pct") || 0);
      var finalText = el.getAttribute("data-final-text") || "";
      animateValue({
        from: 0,
        to: 1,
        durationMs: 650,
        delayMs: 120 + idx * 140,
        onUpdate: function (ratio) {
          var currentCount = Math.round(targetCount * ratio);
          el.textContent =
            currentCount + (currentCount === 1 ? " vez" : " veces") + " · " + formatPct(targetPct * ratio);
        },
        onDone: function () {
          el.textContent = finalText;
        }
      });
    });
  }

  function startSlide3SuspenseGsap() {
    var slideEl = slides[2];
    var suspenseEl = document.getElementById("s3-suspense");
    var revealEl = document.getElementById("s3-reveal");
    if (!slideEl || !suspenseEl || !revealEl || !gsapLib) {
      return;
    }

    setSlide3Mode("payers", false);

    var inkPath = slideEl.querySelector(".art-rivalry-lines .ink-draw-path");
    var crosshairs = slideEl.querySelector(".art-rivalry-lines g");
    var kickerEl = slideEl.querySelector(".slide-kicker");
    var headingEl = slideEl.querySelector(".slide-heading");
    var suspenseCard = suspenseEl.querySelector(".proof-suspense-card");
    var printerDots = suspenseEl.querySelectorAll(".printer-dots span");
    var tabsEl = document.getElementById("s3-tabs");
    var payerCards = Array.prototype.slice.call(revealEl.querySelectorAll(".payer-card"));
    var taglineEl = document.getElementById("s3-tagline");
    var symbol = meta.currency_symbol || "€";

    gsapLib.set(
      [inkPath, crosshairs, kickerEl, headingEl, suspenseCard, tabsEl, taglineEl],
      { clearProps: "all" }
    );
    gsapLib.set(printerDots, { clearProps: "all" });
    gsapLib.set(payerCards, { clearProps: "all" });
    gsapLib.set(revealEl.querySelectorAll(".payer-stamp, .js-payer-hero-pct, .meter-fill"), {
      clearProps: "all"
    });

    if (isReducedMotion()) {
      revealSlide3Results(true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    // Pre-zero reveal numbers & meters so the first reveal frame starts cleanly at 0.
    payerCards.forEach(function (card) {
      var amtFill = card.querySelector(".meter-fill-amount");
      var cntFill = card.querySelector(".meter-fill-count");
      var pctEl = card.querySelector(".js-payer-hero-pct");
      var amtEl = card.querySelector(".js-payer-amount");
      var cntEl = card.querySelector(".js-payer-count");
      if (amtFill) {
        amtFill.style.width = "0%";
      }
      if (cntFill) {
        cntFill.style.width = "0%";
      }
      if (pctEl) {
        pctEl.textContent = formatPct(0);
      }
      if (amtEl) {
        amtEl.textContent = formatCurrency(0, symbol);
      }
      if (cntEl) {
        cntEl.textContent = "0 veces · 0%";
      }
    });

    var tl = gsapLib.timeline();

    // Beat 1: Editorial ink line (DrawSVG), registration marks, kinetic SplitText heading.
    if (inkPath && DrawSVG) {
      tl.fromTo(
        inkPath,
        { drawSVG: "0%" },
        { drawSVG: "100%", duration: 1.05, ease: "power2.inOut" },
        0.02
      );
    }

    if (crosshairs) {
      tl.from(
        crosshairs,
        {
          opacity: 0,
          scale: 0.4,
          transformOrigin: "50% 50%",
          duration: 0.46,
          ease: "back.out(2.2)"
        },
        0.08
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        {
          clipPath: "inset(0 100% 0 0)",
          opacity: 0,
          duration: 0.4,
          ease: EASE_EDITORIAL
        },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          {
            yPercent: 118,
            opacity: 0,
            duration: 0.5,
            stagger: 0.055,
            ease: EASE_EDITORIAL
          },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: EASE_EDITORIAL }, 0.1);
      }
    }

    // Beat 2: Tactile proof suspense card & timeline-synced printer dots.
    if (suspenseCard) {
      tl.fromTo(
        suspenseCard,
        { opacity: 0, y: 24, scale: 0.91, rotation: -1.6 },
        { opacity: 1, y: 0, scale: 1, rotation: 0, duration: 0.48, ease: EASE_CARD_POP },
        0.24
      );
    }

    if (printerDots.length) {
      tl.fromTo(
        printerDots,
        { y: 0, opacity: 0.28, scale: 0.9 },
        {
          y: -6,
          opacity: 1,
          scale: 1.08,
          duration: 0.21,
          stagger: 0.1,
          repeat: 3,
          yoyo: true,
          ease: "sine.inOut"
        },
        0.38
      );
    }

    // Crisp peel-away exit of suspense card.
    if (suspenseCard) {
      tl.to(
        suspenseCard,
        {
          y: -26,
          scale: 0.93,
          rotation: 1.8,
          opacity: 0,
          duration: 0.26,
          ease: "power3.in"
        },
        1.34
      );
    }

    // Beat 3: Reveal swap + staggered card deal + synced bars, counters & ink stamps.
    tl.addLabel("reveal", 1.6);
    tl.call(
      function () {
        suspenseEl.classList.add("is-done");
        suspenseEl.setAttribute("aria-hidden", "true");
        revealEl.classList.add("is-visible");
        revealEl.setAttribute("aria-hidden", "false");
      },
      null,
      "reveal"
    );

    if (tabsEl && !tabsEl.classList.contains("is-hidden")) {
      tl.fromTo(
        tabsEl,
        { y: -10, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.34, ease: EASE_EDITORIAL },
        "reveal+=0.02"
      );
    }

    payerCards.forEach(function (card, idx) {
      var cardOffset = 0.06 + idx * 0.15;
      var cardPos = "reveal+=" + cardOffset.toFixed(2);
      var amtFill = card.querySelector(".meter-fill-amount");
      var cntFill = card.querySelector(".meter-fill-count");
      var pctEl = card.querySelector(".js-payer-hero-pct");
      var amtEl = card.querySelector(".js-payer-amount");
      var cntEl = card.querySelector(".js-payer-count");
      var stamps = card.querySelectorAll(".payer-stamp");

      tl.fromTo(
        card,
        {
          y: 28,
          scale: 0.95,
          rotation: idx % 2 === 0 ? -1.4 : 1.2,
          opacity: 0
        },
        {
          y: 0,
          scale: 1,
          rotation: 0,
          opacity: 1,
          duration: 0.48,
          ease: EASE_CARD_POP
        },
        cardPos
      );

      if (amtFill) {
        var targetAmtW = amtFill.getAttribute("data-target-width") || "0%";
        tl.fromTo(
          amtFill,
          { width: "0%" },
          { width: targetAmtW, duration: 0.78, ease: EASE_EDITORIAL },
          "reveal+=" + (cardOffset + 0.12).toFixed(2)
        );
      }

      if (cntFill) {
        var targetCntW = cntFill.getAttribute("data-target-width") || "0%";
        tl.fromTo(
          cntFill,
          { width: "0%" },
          { width: targetCntW, duration: 0.72, ease: EASE_EDITORIAL },
          "reveal+=" + (cardOffset + 0.2).toFixed(2)
        );
      }

      if (pctEl) {
        var targetPct = Number(pctEl.getAttribute("data-target-pct") || 0);
        var finalPctText = pctEl.getAttribute("data-final-text") || formatPct(targetPct);
        var pctProxy = { val: 0 };
        tl.to(
          pctProxy,
          {
            val: targetPct,
            duration: 0.74,
            ease: EASE_EDITORIAL,
            onUpdate: function () {
              pctEl.textContent = formatPct(pctProxy.val);
            },
            onComplete: function () {
              pctEl.textContent = finalPctText;
            }
          },
          "reveal+=" + (cardOffset + 0.1).toFixed(2)
        );

        tl.fromTo(
          pctEl,
          { scale: 1 },
          {
            scale: 1.09,
            duration: 0.14,
            yoyo: true,
            repeat: 1,
            ease: "power2.out",
            transformOrigin: "100% 50%"
          },
          "reveal+=" + (cardOffset + 0.78).toFixed(2)
        );
      }

      if (amtEl) {
        var targetTotal = Number(amtEl.getAttribute("data-target-total") || 0);
        var finalAmtText = amtEl.getAttribute("data-final-text") || formatCurrency(targetTotal, symbol);
        var amtProxy = { val: 0 };
        tl.to(
          amtProxy,
          {
            val: targetTotal,
            duration: 0.74,
            ease: EASE_EDITORIAL,
            onUpdate: function () {
              amtEl.textContent = formatCurrency(amtProxy.val, symbol);
            },
            onComplete: function () {
              amtEl.textContent = finalAmtText;
            }
          },
          "reveal+=" + (cardOffset + 0.12).toFixed(2)
        );
      }

      if (cntEl) {
        var targetCount = Number(cntEl.getAttribute("data-target-count") || 0);
        var targetCountPct = Number(cntEl.getAttribute("data-target-pct") || 0);
        var finalCntText = cntEl.getAttribute("data-final-text") || "";
        var cntProxy = { ratio: 0 };
        tl.to(
          cntProxy,
          {
            ratio: 1,
            duration: 0.7,
            ease: EASE_EDITORIAL,
            onUpdate: function () {
              var currentCount = Math.round(targetCount * cntProxy.ratio);
              cntEl.textContent =
                currentCount +
                (currentCount === 1 ? " vez" : " veces") +
                " · " +
                formatPct(targetCountPct * cntProxy.ratio);
            },
            onComplete: function () {
              cntEl.textContent = finalCntText;
            }
          },
          "reveal+=" + (cardOffset + 0.2).toFixed(2)
        );
      }

      if (stamps.length) {
        tl.fromTo(
          stamps,
          { scale: 1.85, rotation: -10, opacity: 0 },
          {
            scale: 1,
            rotation: 0,
            opacity: 1,
            duration: 0.42,
            stagger: 0.08,
            ease: EASE_STAMP
          },
          "reveal+=" + (cardOffset + 0.56).toFixed(2)
        );
      }
    });

    if (taglineEl) {
      var taglineOffset = 0.26 + Math.min(payerCards.length, 4) * 0.15;
      tl.fromTo(
        taglineEl,
        { y: 12, opacity: 0, clipPath: "inset(0 0 100% 0)" },
        { y: 0, opacity: 1, clipPath: "inset(0 0 0% 0)", duration: 0.46, ease: EASE_EDITORIAL },
        "reveal+=" + taglineOffset.toFixed(2)
      );
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  function startSlide3Suspense() {
    var suspenseEl = document.getElementById("s3-suspense");
    var revealEl = document.getElementById("s3-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    if (gsapLib) {
      startSlide3SuspenseGsap();
      return;
    }

    if (isReducedMotion()) {
      revealSlide3Results(true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    scheduleTimeout(function () {
      revealSlide3Results(false);
    }, RIVALRY_SUSPENSE_MS);
  }

  /* ------------------------------------------------------------------------
     Slide 4 (DARK): The Biggest Splurge (Hero Card + Runner-Ups #2 & #3)
     ------------------------------------------------------------------------ */

  function renderSlide4Epic() {
    var suspenseCopyEl = document.getElementById("s4-suspense-copy");
    var heroHost = document.getElementById("s4-hero-card");
    var runnersHost = document.getElementById("s4-runners");
    var top3 = epicExpenses.slice(0, 3);

    if (suspenseCopyEl) {
      suspenseCopyEl.textContent = meta.is_all_time
        ? "¿Dónde voló la cartera en todo este tiempo?"
        : "¿Dónde voló la cartera este año?";
    }

    if (heroHost) {
      heroHost.innerHTML = "";
      var winner = top3[0] || null;
      if (winner) {
        var topRow = document.createElement("div");
        topRow.className = "epic-hero-top";

        var rankSpan = document.createElement("span");
        rankSpan.className = "epic-hero-rank";
        rankSpan.textContent = "TICKET #01";

        var dateSpan = document.createElement("span");
        dateSpan.textContent = (winner.date_formatted || winner.date || "").toUpperCase();

        topRow.appendChild(rankSpan);
        topRow.appendChild(dateSpan);

        var amtEl = document.createElement("div");
        amtEl.className = "epic-hero-amount tabular-nums js-epic-winner-amount";
        amtEl.setAttribute("data-target-amount", String(Number(winner.amount || 0)));
        amtEl.setAttribute("data-final-text", winner.amount_formatted || "0,00 €");
        amtEl.textContent = winner.amount_formatted || "0,00 €";

        var descEl = document.createElement("div");
        descEl.className = "epic-hero-desc";
        descEl.textContent = winner.description || "Gasto destacado";

        var metaEl = document.createElement("div");
        metaEl.className = "epic-hero-meta";
        metaEl.textContent = "PAGÓ " + (winner.payer_name || "PARTICIPANTE");

        heroHost.appendChild(topRow);
        heroHost.appendChild(amtEl);
        heroHost.appendChild(descEl);
        heroHost.appendChild(metaEl);
      }
    }

    if (runnersHost) {
      runnersHost.innerHTML = "";
      var runners = top3.slice(1, 3);
      runners.forEach(function (item, idx) {
        var li = document.createElement("li");
        li.className = "epic-runner-row";
        li.style.setProperty("--pod-delay", (240 + idx * 120) + "ms");

        var left = document.createElement("div");
        left.className = "runner-left";

        var num = document.createElement("span");
        num.className = "runner-num";
        num.textContent = "0" + (item.rank || idx + 2);

        var info = document.createElement("div");
        info.className = "runner-info";

        var desc = document.createElement("span");
        desc.className = "runner-desc";
        desc.textContent = item.description || "Gasto";

        var mLine = document.createElement("span");
        mLine.className = "runner-meta";
        mLine.textContent = (item.date_formatted || item.date || "") + " · " + (item.payer_name || "");

        info.appendChild(desc);
        info.appendChild(mLine);
        left.appendChild(num);
        left.appendChild(info);

        var amt = document.createElement("span");
        amt.className = "runner-amount tabular-nums";
        amt.textContent = item.amount_formatted || "0,00 €";

        li.appendChild(left);
        li.appendChild(amt);
        runnersHost.appendChild(li);
      });
    }
  }

  function revealSlide4Epic(instant) {
    var suspenseEl = document.getElementById("s4-suspense");
    var revealEl = document.getElementById("s4-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    suspenseEl.classList.add("is-done");
    suspenseEl.setAttribute("aria-hidden", "true");
    revealEl.classList.add("is-visible");
    revealEl.setAttribute("aria-hidden", "false");

    var winnerAmountEl = revealEl.querySelector(".js-epic-winner-amount");
    if (!winnerAmountEl) {
      return;
    }

    var targetAmt = Number(winnerAmountEl.getAttribute("data-target-amount") || 0);
    var finalText = winnerAmountEl.getAttribute("data-final-text") || winnerAmountEl.textContent;
    var symbol = meta.currency_symbol || "€";

    if (instant || !isFinite(targetAmt) || targetAmt <= 0) {
      winnerAmountEl.textContent = finalText;
      return;
    }

    animateValue({
      from: 0,
      to: targetAmt,
      durationMs: 680,
      delayMs: 120,
      onUpdate: function (val) {
        winnerAmountEl.textContent = formatCurrency(val, symbol);
      },
      onDone: function () {
        winnerAmountEl.textContent = finalText;
        triggerBump(winnerAmountEl);
      }
    });
  }

  function startSlide4SuspenseGsap() {
    var slideEl = slides[3];
    var suspenseEl = document.getElementById("s4-suspense");
    var revealEl = document.getElementById("s4-reveal");
    if (!slideEl || !suspenseEl || !revealEl || !gsapLib) {
      return;
    }

    var stripes = slideEl.querySelectorAll(".art-warped-stripes path");
    var kickerEl = slideEl.querySelector(".slide-kicker");
    var headingEl = slideEl.querySelector(".slide-heading");
    var suspenseCard = suspenseEl.querySelector(".proof-suspense-card");
    var printerDots = suspenseEl.querySelectorAll(".printer-dots span");
    var heroCard = document.getElementById("s4-hero-card");
    var rankBadge = revealEl.querySelector(".epic-hero-rank");
    var winnerAmountEl = revealEl.querySelector(".js-epic-winner-amount");
    var heroDesc = revealEl.querySelector(".epic-hero-desc");
    var heroMeta = revealEl.querySelector(".epic-hero-meta");
    var runners = revealEl.querySelectorAll(".epic-runner-row");
    var symbol = meta.currency_symbol || "€";

    gsapLib.set([kickerEl, headingEl, suspenseCard, heroCard, rankBadge, winnerAmountEl, heroDesc, heroMeta], {
      clearProps: "all"
    });
    gsapLib.set(stripes, { clearProps: "all" });
    gsapLib.set(printerDots, { clearProps: "all" });
    gsapLib.set(runners, { clearProps: "all" });

    if (isReducedMotion()) {
      revealSlide4Epic(true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    if (winnerAmountEl) {
      winnerAmountEl.textContent = formatCurrency(0, symbol);
    }

    var tl = gsapLib.timeline();

    // Warped vertical print stripes unfurl smoothly
    if (stripes.length) {
      tl.from(
        stripes,
        {
          scaleY: 0,
          transformOrigin: "50% 0%",
          duration: 0.65,
          stagger: 0.04,
          ease: EASE_EDITORIAL
        },
        0
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: EASE_EDITORIAL },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: EASE_EDITORIAL },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: EASE_EDITORIAL }, 0.1);
      }
    }

    // Suspense card & timeline-synced dots
    if (suspenseCard) {
      tl.fromTo(
        suspenseCard,
        { opacity: 0, y: 24, scale: 0.91, rotation: 1.6 },
        { opacity: 1, y: 0, scale: 1, rotation: 0, duration: 0.48, ease: EASE_CARD_POP },
        0.24
      );
    }

    if (printerDots.length) {
      tl.fromTo(
        printerDots,
        { y: 0, opacity: 0.28, scale: 0.9 },
        {
          y: -6,
          opacity: 1,
          scale: 1.08,
          duration: 0.2,
          stagger: 0.1,
          repeat: 3,
          yoyo: true,
          ease: "sine.inOut"
        },
        0.38
      );
    }

    if (suspenseCard) {
      tl.to(
        suspenseCard,
        {
          y: -26,
          scale: 0.93,
          rotation: -1.8,
          opacity: 0,
          duration: 0.25,
          ease: "power3.in"
        },
        1.26
      );
    }

    // Reveal swap -> dramatic #01 hero card + counter + runner-ups
    tl.addLabel("reveal", 1.52);
    tl.call(
      function () {
        suspenseEl.classList.add("is-done");
        suspenseEl.setAttribute("aria-hidden", "true");
        revealEl.classList.add("is-visible");
        revealEl.setAttribute("aria-hidden", "false");
      },
      null,
      "reveal"
    );

    if (heroCard) {
      tl.fromTo(
        heroCard,
        { y: 30, scale: 0.9, rotation: -1.8, opacity: 0 },
        { y: 0, scale: 1, rotation: 0, opacity: 1, duration: 0.54, ease: EASE_STAMP },
        "reveal+=0.02"
      );
    }

    if (rankBadge) {
      tl.fromTo(
        rankBadge,
        { scale: 1.8, rotation: -10, opacity: 0 },
        { scale: 1, rotation: 0, opacity: 1, duration: 0.4, ease: EASE_STAMP },
        "reveal+=0.2"
      );
    }

    if (winnerAmountEl) {
      var targetAmt = Number(winnerAmountEl.getAttribute("data-target-amount") || 0);
      var finalAmtText = winnerAmountEl.getAttribute("data-final-text") || formatCurrency(targetAmt, symbol);
      if (isFinite(targetAmt) && targetAmt > 0) {
        var amtProxy = { val: 0 };
        tl.to(
          amtProxy,
          {
            val: targetAmt,
            duration: 0.78,
            ease: EASE_EDITORIAL,
            onUpdate: function () {
              winnerAmountEl.textContent = formatCurrency(amtProxy.val, symbol);
            },
            onComplete: function () {
              winnerAmountEl.textContent = finalAmtText;
            }
          },
          "reveal+=0.12"
        );
        tl.fromTo(
          winnerAmountEl,
          { scale: 1 },
          {
            scale: 1.07,
            duration: 0.14,
            yoyo: true,
            repeat: 1,
            ease: "power2.out",
            transformOrigin: "0% 50%"
          },
          "reveal+=0.86"
        );
      } else {
        winnerAmountEl.textContent = finalAmtText;
      }
    }

    if (heroDesc) {
      tl.fromTo(
        heroDesc,
        { y: 12, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.4, ease: EASE_EDITORIAL },
        "reveal+=0.28"
      );
    }

    if (heroMeta) {
      tl.fromTo(
        heroMeta,
        { y: 8, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.36, ease: EASE_EDITORIAL },
        "reveal+=0.38"
      );
    }

    if (runners.length) {
      tl.fromTo(
        runners,
        { x: -18, opacity: 0 },
        { x: 0, opacity: 1, duration: 0.42, stagger: 0.11, ease: EASE_EDITORIAL },
        "reveal+=0.46"
      );
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  function startSlide4Suspense() {
    var suspenseEl = document.getElementById("s4-suspense");
    var revealEl = document.getElementById("s4-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    if (gsapLib) {
      startSlide4SuspenseGsap();
      return;
    }

    if (isReducedMotion()) {
      revealSlide4Epic(true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    scheduleTimeout(function () {
      revealSlide4Epic(false);
    }, EPIC_SUSPENSE_MS);
  }

  /* ------------------------------------------------------------------------
     Slide 5 (LIGHT): The Most Ridiculous Expense (Dedicated Micro-Stat Slide)
     ------------------------------------------------------------------------ */

  function renderSlide5Micro() {
    var amountEl = document.getElementById("s5-micro-amount");
    var descEl = document.getElementById("s5-micro-desc");
    var metaEl = document.getElementById("s5-micro-meta");

    if (!smallestExpense) {
      if (amountEl) {
        amountEl.textContent = "0,00 €";
      }
      if (descEl) {
        descEl.textContent = "Sin micro-gastos";
      }
      if (metaEl) {
        metaEl.textContent = "";
      }
      return;
    }

    if (amountEl) {
      amountEl.textContent = smallestExpense.amount_formatted || formatCurrency(smallestExpense.amount || 0);
    }
    if (descEl) {
      descEl.textContent = "«" + (smallestExpense.description || "Gasto mínimo") + "»";
    }
    if (metaEl) {
      var parts = [];
      if (smallestExpense.payer_name) {
        parts.push("PAGÓ " + smallestExpense.payer_name);
      }
      if (smallestExpense.date_formatted || smallestExpense.date) {
        parts.push(smallestExpense.date_formatted || smallestExpense.date);
      }
      metaEl.textContent = parts.join(" · ");
    }
  }

  function animateSlide5MicroGsap() {
    var slideEl = slides[4];
    if (!slideEl || !gsapLib) {
      return;
    }

    var dots = slideEl.querySelectorAll(".art-polka-light circle");
    var kickerEl = slideEl.querySelector(".slide-kicker");
    var headingEl = slideEl.querySelector(".slide-heading");
    var amountEl = document.getElementById("s5-micro-amount");
    var circlePath = slideEl.querySelector(".hand-circle-path");
    var descEl = document.getElementById("s5-micro-desc");
    var punchlineEl = slideEl.querySelector(".micro-punchline");
    var metaEl = document.getElementById("s5-micro-meta");

    gsapLib.set([kickerEl, headingEl, amountEl, circlePath, descEl, punchlineEl, metaEl], {
      clearProps: "all"
    });
    gsapLib.set(dots, { clearProps: "all" });

    if (isReducedMotion()) {
      return;
    }

    var tl = gsapLib.timeline();

    // Matte black polka dots pop in organically across the corners
    if (dots.length) {
      tl.from(
        dots,
        {
          scale: 0,
          transformOrigin: "50% 50%",
          duration: 0.54,
          stagger: { each: 0.04, from: "random" },
          ease: "back.out(1.7)"
        },
        0
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: EASE_EDITORIAL },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: EASE_EDITORIAL },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: EASE_EDITORIAL }, 0.1);
      }
    }

    // Playful punch-in of tiny price
    if (amountEl) {
      tl.from(
        amountEl,
        { scale: 0.72, y: 16, rotation: -3.5, opacity: 0, duration: 0.54, ease: EASE_STAMP },
        0.24
      );
    }

    // Hand-drawn vermilion pen circle traced cleanly via DrawSVG
    if (circlePath && DrawSVG) {
      tl.fromTo(
        circlePath,
        { drawSVG: "0%" },
        { drawSVG: "100%", duration: 0.84, ease: "power2.inOut" },
        0.42
      );
    }

    // Zine paper cutout slaps onto the sheet while preserving -1.3deg static tilt
    if (descEl) {
      tl.fromTo(
        descEl,
        { scale: 1.24, y: 16, rotation: 3.2, opacity: 0 },
        { scale: 1, y: 0, rotation: -1.3, opacity: 1, duration: 0.48, ease: EASE_STAMP },
        0.58
      );
    }

    if (punchlineEl) {
      var punchSplit = registerSplit(punchlineEl, {
        type: "lines",
        mask: "lines",
        aria: "auto"
      });
      if (punchSplit && punchSplit.lines.length) {
        tl.from(
          punchSplit.lines,
          { yPercent: 115, opacity: 0, duration: 0.46, ease: EASE_EDITORIAL },
          0.78
        );
      } else {
        tl.from(punchlineEl, { y: 12, opacity: 0, duration: 0.42, ease: EASE_EDITORIAL }, 0.78);
      }
    }

    if (metaEl) {
      tl.from(metaEl, { y: 10, opacity: 0, duration: 0.4, ease: EASE_EDITORIAL }, 0.92);
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  /* ------------------------------------------------------------------------
     Slide 6 (DARK): Top 5 Categories Zine Cutout Labels
     ------------------------------------------------------------------------ */

  function renderSlide6Categories(baseDelayMs) {
    var listEl = document.getElementById("s6-list");
    var tabAmount = document.getElementById("s6-tab-amount");
    var tabFreq = document.getElementById("s6-tab-freq");
    var footEl = document.getElementById("s6-footnote");
    if (!listEl) {
      return;
    }

    var startDelay = typeof baseDelayMs === "number" ? baseDelayMs : 220;
    var isAmount = state.categoriesMode !== "frequency";
    if (tabAmount && tabFreq) {
      tabAmount.classList.toggle("is-active", isAmount);
      tabAmount.setAttribute("aria-selected", isAmount ? "true" : "false");
      tabFreq.classList.toggle("is-active", !isAmount);
      tabFreq.setAttribute("aria-selected", !isAmount ? "true" : "false");
    }

    var items = isAmount
      ? (Array.isArray(categories.by_amount) ? categories.by_amount : [])
      : (Array.isArray(categories.by_frequency) ? categories.by_frequency : []);
    var top5 = items.slice(0, 5);

    listEl.innerHTML = "";
    if (top5.length === 0) {
      var emptyLi = document.createElement("li");
      emptyLi.className = "zine-row";
      emptyLi.textContent = "No hay categorías registradas en este periodo.";
      listEl.appendChild(emptyLi);
      if (footEl) {
        footEl.textContent = "";
      }
      return;
    }

    top5.forEach(function (item, idx) {
      var li = document.createElement("li");
      li.className = "zine-row" + (idx === 0 ? " is-top" : "");
      li.style.setProperty("--row-delay", startDelay + idx * 75 + "ms");

      var indexEl = document.createElement("span");
      indexEl.className = "zine-index tabular-nums";
      indexEl.textContent = String(idx + 1);

      var cutout = document.createElement("div");
      cutout.className = "zine-cutout";
      cutout.style.setProperty("--tilt", ZINE_TILTS[idx % ZINE_TILTS.length]);

      var label = document.createElement("span");
      label.className = "zine-label";
      label.textContent = item.display_label || item.key || "Categoría";

      var stat = document.createElement("span");
      stat.className = "zine-stat tabular-nums";
      stat.textContent = isAmount
        ? (item.total_formatted || "0,00 €") + " · " + formatPct(item.total_pct)
        : (item.count || 0) + "× · " + (item.total_formatted || "0,00 €");

      cutout.appendChild(label);
      cutout.appendChild(stat);

      li.appendChild(indexEl);
      li.appendChild(cutout);
      listEl.appendChild(li);
    });

    if (footEl && top5.length > 0) {
      var lead = top5[0];
      footEl.textContent = isAmount
        ? "«" +
          lead.display_label +
          "» lidera el presupuesto con " +
          lead.total_formatted +
          " (" +
          formatPct(lead.total_pct) +
          " del total) en " +
          lead.count +
          (lead.count === 1 ? " gasto." : " gastos.")
        : "«" +
          lead.display_label +
          "» gana por goleada con " +
          lead.count +
          (lead.count === 1 ? " gasto registrado" : " gastos registrados") +
          " (" +
          lead.total_formatted +
          " en total).";
    }
  }

  function animateSlide6ListGsap() {
    if (!gsapLib || isReducedMotion()) {
      return;
    }

    var listEl = document.getElementById("s6-list");
    var footEl = document.getElementById("s6-footnote");
    if (!listEl) {
      return;
    }

    var rows = listEl.querySelectorAll(".zine-row");
    if (rows.length) {
      gsapLib.killTweensOf(rows);
      var rowsTween = gsapLib.fromTo(
        rows,
        { x: -22, y: 10, opacity: 0, scale: 0.96 },
        {
          x: 0,
          y: 0,
          opacity: 1,
          scale: 1,
          duration: 0.42,
          stagger: 0.065,
          ease: EASE_CARD_POP,
          clearProps: "transform"
        }
      );
      state.activeSubAnimations.push(rowsTween);
    }

    if (footEl) {
      gsapLib.killTweensOf(footEl);
      var footTween = gsapLib.fromTo(
        footEl,
        { y: 10, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.38, delay: 0.16, ease: EASE_EDITORIAL, clearProps: "transform" }
      );
      state.activeSubAnimations.push(footTween);
    }
  }

  function animateSlide6ClassicsGsap() {
    var slideEl = slides[5];
    if (!slideEl || !gsapLib) {
      return;
    }

    var dots = slideEl.querySelectorAll(".art-polka-dark circle");
    var kickerEl = slideEl.querySelector(".slide-kicker");
    var headingEl = slideEl.querySelector(".slide-heading");
    var tabsEl = slideEl.querySelector(".zine-tabs");
    var rows = slideEl.querySelectorAll(".zine-row");
    var topCutout = slideEl.querySelector(".zine-row.is-top .zine-cutout");
    var footEl = document.getElementById("s6-footnote");

    gsapLib.set([kickerEl, headingEl, tabsEl, footEl], { clearProps: "all" });
    gsapLib.set(dots, { clearProps: "all" });
    gsapLib.set(rows, { clearProps: "all" });

    if (isReducedMotion()) {
      return;
    }

    var tl = gsapLib.timeline();

    if (dots.length) {
      tl.from(
        dots,
        {
          scale: 0,
          transformOrigin: "50% 50%",
          duration: 0.6,
          stagger: { each: 0.05, from: "random" },
          ease: EASE_EDITORIAL
        },
        0
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: EASE_EDITORIAL },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: EASE_EDITORIAL },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: EASE_EDITORIAL }, 0.1);
      }
    }

    if (tabsEl) {
      tl.from(tabsEl, { y: -10, opacity: 0, duration: 0.36, ease: EASE_EDITORIAL }, 0.2);
    }

    if (rows.length) {
      tl.from(
        rows,
        {
          x: -26,
          y: 12,
          scale: 0.96,
          opacity: 0,
          duration: 0.46,
          stagger: 0.085,
          ease: EASE_CARD_POP
        },
        0.26
      );
    }

    if (topCutout) {
      tl.fromTo(
        topCutout,
        { scale: 1 },
        { scale: 1.03, duration: 0.16, yoyo: true, repeat: 1, ease: "power2.out" },
        0.64
      );
    }

    if (footEl) {
      tl.from(
        footEl,
        { y: 12, opacity: 0, clipPath: "inset(0 0 100% 0)", duration: 0.44, ease: EASE_EDITORIAL },
        0.66
      );
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  /* ------------------------------------------------------------------------
     Slide 7 (LIGHT): Peak Month, Monthly Editorial Chart, Streak & Weekday
     ------------------------------------------------------------------------ */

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

  function getMonthYear(m) {
    if (!m) {
      return null;
    }
    if (m.year != null && isFinite(Number(m.year))) {
      return Number(m.year);
    }
    if (m.key) {
      var match = /^(\d{4})-/.exec(String(m.key));
      if (match) {
        return Number(match[1]);
      }
    }
    return null;
  }

  function formatMonthLabel(m, isMultiYear) {
    if (!m) {
      return "";
    }
    var base = String(m.label || m.short_label || "");
    var yr = getMonthYear(m);
    if (isMultiYear && yr != null && base.indexOf(String(yr)) === -1) {
      return base ? base + " " + yr : String(yr);
    }
    return base;
  }

  function centerSlide7PeakBar() {
    var svgHost = document.getElementById("s7-svg-host");
    if (!svgHost || !svgHost.classList.contains("is-scrollable") || state.s7PeakCenterX == null) {
      return;
    }
    var viewW = svgHost.clientWidth;
    if (viewW > 0) {
      svgHost.scrollLeft = Math.max(0, Math.round(state.s7PeakCenterX - viewW / 2));
    }
  }

  function renderSlide7Rhythm() {
    var kickerEl = document.getElementById("s7-kicker");
    var headingEl = document.getElementById("s7-heading");
    var tooltipEl = document.getElementById("s7-tooltip");
    var scrollHintEl = document.getElementById("s7-scroll-hint");
    var svgHost = document.getElementById("s7-svg-host");
    var streakCell = document.getElementById("s7-streak-cell");
    var weekdayCell = document.getElementById("s7-weekday-cell");

    var months = Array.isArray(monthly.months) ? monthly.months : [];
    var peakMonth = monthly.peak_month || null;
    var quietMonth = monthly.quietest_month || null;

    var distinctYears = [];
    months.forEach(function (m) {
      var yr = getMonthYear(m);
      if (yr != null && distinctYears.indexOf(yr) === -1) {
        distinctYears.push(yr);
      }
    });
    var isMultiYear =
      Boolean(monthly.is_multi_year) || distinctYears.length > 1 || months.length > 12;

    if (kickerEl) {
      kickerEl.textContent = meta.is_all_time ? "07 / RITMO HISTÓRICO" : "07 / RITMO DEL AÑO";
    }

    var peakLabel = formatMonthLabel(peakMonth, isMultiYear);

    if (headingEl) {
      headingEl.textContent = "";
      if (peakMonth && peakLabel) {
        var accent = document.createElement("span");
        accent.className = "heading-vermilion";
        accent.textContent = peakLabel;
        headingEl.appendChild(accent);
        headingEl.appendChild(document.createTextNode(" fue imparable"));
      } else {
        headingEl.textContent = meta.is_all_time ? "Mes a mes" : "Ritmo del año";
      }
    }

    if (tooltipEl && peakMonth) {
      tooltipEl.textContent =
        "RÉCORD: " +
        peakLabel.toUpperCase() +
        " · " +
        peakMonth.total_formatted +
        " (" +
        peakMonth.count +
        (peakMonth.count === 1 ? " GASTO)" : " GASTOS)");
    }

    /* Interactive editorial SVG bar chart (12-month single-year or YYYY-MM multi-year) */
    state.s7PeakCenterX = null;
    if (svgHost && months.length > 0) {
      svgHost.innerHTML = "";
      var isScrollable = months.length > 14;
      var padLeft = 8;
      var padRight = 8;
      var padTop = 22;
      var padBottom = isMultiYear ? 36 : 24;
      var plotH = 130;
      var svgW = isScrollable ? padLeft + padRight + months.length * 24 : 340;
      var svgH = padTop + plotH + padBottom;
      var plotW = svgW - padLeft - padRight;

      svgHost.classList.toggle("is-scrollable", isScrollable);
      if (scrollHintEl) {
        scrollHintEl.classList.toggle("is-hidden", !isScrollable);
      }

      var maxTotal = months.reduce(function (acc, m) {
        return Math.max(acc, Number(m.total || 0));
      }, 0);
      if (maxTotal <= 0) {
        maxTotal = 1;
      }

      var svgAriaLabel = "Gráfico mensual de gastos de enero a diciembre";
      if (
        isMultiYear ||
        months.length !== 12 ||
        Number(months[0].month) !== 1 ||
        Number(months[months.length - 1].month) !== 12
      ) {
        if (months.length === 1) {
          svgAriaLabel = "Gráfico mensual de gastos de " + formatMonthLabel(months[0], isMultiYear);
        } else {
          svgAriaLabel =
            "Gráfico mensual de gastos de " +
            formatMonthLabel(months[0], isMultiYear) +
            " a " +
            formatMonthLabel(months[months.length - 1], isMultiYear);
        }
      }

      var svg = createSvgElement("svg", {
        viewBox: "0 0 " + svgW + " " + svgH,
        role: "img",
        "aria-label": svgAriaLabel
      });
      if (isScrollable) {
        svg.style.width = svgW + "px";
        svg.style.height = svgH + "px";
      }

      /* Horizontal reference hairlines */
      [0.5, 1].forEach(function (ratio) {
        var y = padTop + plotH * (1 - ratio);
        svg.appendChild(
          createSvgElement("line", {
            x1: padLeft,
            y1: y.toFixed(1),
            x2: svgW - padRight,
            y2: y.toFixed(1),
            stroke: "rgba(20, 20, 19, 0.14)",
            "stroke-dasharray": "2 3",
            "stroke-width": "1"
          })
        );
      });

      /* Crisp baseline */
      var baseY = padTop + plotH;
      svg.appendChild(
        createSvgElement("line", {
          x1: padLeft,
          y1: baseY,
          x2: svgW - padRight,
          y2: baseY,
          stroke: "#141413",
          "stroke-width": "1.3"
        })
      );

      var slotW = plotW / months.length;
      var barW = Math.min(18, slotW * 0.66);

      /* Multi-year dashed vertical year dividers and bottom year axis markers */
      if (isMultiYear) {
        var yearSpans = [];
        months.forEach(function (m, idx) {
          var yr = getMonthYear(m);
          if (yr == null) {
            return;
          }
          var prev = yearSpans.length > 0 ? yearSpans[yearSpans.length - 1] : null;
          if (!prev || prev.year !== yr) {
            yearSpans.push({ year: yr, startIdx: idx, endIdx: idx });
          } else {
            prev.endIdx = idx;
          }
        });

        var lastYearLabelRightX = -Infinity;
        yearSpans.forEach(function (span, spanIdx) {
          var spanStartX = padLeft + span.startIdx * slotW;
          var spanWidth = (span.endIdx - span.startIdx + 1) * slotW;
          if (spanIdx > 0) {
            svg.appendChild(
              createSvgElement("line", {
                x1: spanStartX.toFixed(1),
                y1: padTop,
                x2: spanStartX.toFixed(1),
                y2: svgH - 2,
                stroke: "rgba(20, 20, 19, 0.28)",
                "stroke-dasharray": "2 2",
                "stroke-width": "1"
              })
            );
          }

          var fullYearText = String(span.year);
          var labelX = spanStartX + 3;
          var canFitFull = spanWidth >= 28 && labelX >= lastYearLabelRightX + 3;
          var canFitShort = !canFitFull && spanWidth >= 14 && labelX >= lastYearLabelRightX + 2;
          if (canFitFull || canFitShort) {
            var shownText = canFitFull ? fullYearText : "'" + fullYearText.slice(-2);
            var usedW = canFitFull ? 22 : 16;
            if (labelX + usedW > svgW - padRight) {
              labelX = Math.max(lastYearLabelRightX + 2, svgW - padRight - usedW);
            }
            var yrLabel = createSvgElement("text", {
              x: labelX.toFixed(1),
              y: svgH - 5,
              "text-anchor": "start",
              fill: "#141413",
              "font-size": "8.5",
              "font-weight": "700",
              "font-family": "Courier, monospace"
            });
            yrLabel.textContent = shownText;
            svg.appendChild(yrLabel);
            lastYearLabelRightX = labelX + usedW;
          }
        });
      }

      var peakKey = peakMonth ? getMonthKey(peakMonth) : "";
      var quietKey = quietMonth ? getMonthKey(quietMonth) : "";
      var delayStep = months.length > 12 ? Math.max(8, Math.round(420 / months.length)) : 38;
      var allGroups = [];

      months.forEach(function (m, idx) {
        var val = Number(m.total || 0);
        var mKey = getMonthKey(m);
        var isPeak = Boolean(peakKey) && mKey === peakKey;
        var isQuiet = !isPeak && Boolean(quietKey) && mKey === quietKey;
        var barH = val > 0 ? Math.max(6, (val / maxTotal) * plotH) : 3;
        var x = padLeft + idx * slotW + (slotW - barW) / 2;
        var y = baseY - barH;
        var barDelay = 200 + idx * delayStep + "ms";
        var monthDisplayLabel = formatMonthLabel(m, isMultiYear);

        if (isPeak) {
          state.s7PeakCenterX = x + barW / 2;
        }

        var fillColor = "#141413";
        var strokeColor = "none";
        if (isPeak) {
          fillColor = "#DF3B19";
        } else if (val === 0) {
          fillColor = "transparent";
          strokeColor = "#141413";
        } else if (isQuiet) {
          fillColor = "#C8C1B2";
          strokeColor = "#141413";
        }

        var group = createSvgElement("g", {
          class: "monthly-bar-hit" + (isPeak ? " is-selected" : ""),
          tabindex: "0",
          role: "button",
          "aria-label": monthDisplayLabel + ": " + m.total_formatted
        });
        allGroups.push(group);

        /* Full-column touch target */
        group.appendChild(
          createSvgElement("rect", {
            x: (padLeft + idx * slotW).toFixed(1),
            y: padTop - 4,
            width: slotW.toFixed(1),
            height: plotH + padBottom + 2,
            fill: "transparent"
          })
        );

        var rectAttrs = {
          class: "svg-bar-anim",
          x: x.toFixed(1),
          y: y.toFixed(1),
          width: barW.toFixed(1),
          height: barH.toFixed(1),
          fill: fillColor,
          style: "--bar-delay: " + barDelay + ";"
        };
        if (strokeColor !== "none") {
          rectAttrs.stroke = strokeColor;
          rectAttrs["stroke-width"] = "1.1";
        }
        group.appendChild(createSvgElement("rect", rectAttrs));

        if (isPeak) {
          var topLabelX = Math.max(padLeft + 10, Math.min(svgW - padRight - 10, x + barW / 2));
          var peakTag = createSvgElement("text", {
            class: "svg-peak-tag",
            x: topLabelX.toFixed(1),
            y: Math.max(12, y - 5).toFixed(1),
            "text-anchor": "middle",
            fill: "#DF3B19",
            "font-size": "8.5",
            "font-weight": "700",
            "font-family": "Courier, monospace"
          });
          peakTag.textContent = "TOP";
          group.appendChild(peakTag);
        }

        var shortMonthToken = String(m.short_label || "").split(/\s+/)[0] || "";
        var mLabel = createSvgElement("text", {
          x: (x + barW / 2).toFixed(1),
          y: isMultiYear ? baseY + 13 : svgH - 7,
          "text-anchor": "middle",
          fill: isPeak ? "#DF3B19" : "#3F3B34",
          "font-size": "8.5",
          "font-weight": isPeak ? "700" : "600",
          "font-family": "Courier, monospace"
        });
        mLabel.textContent = shortMonthToken.slice(0, 3).toUpperCase();
        group.appendChild(mLabel);

        function showMonthDetail() {
          allGroups.forEach(function (g) {
            g.classList.remove("is-selected");
          });
          group.classList.add("is-selected");
          if (tooltipEl) {
            tooltipEl.textContent =
              monthDisplayLabel.toUpperCase() +
              ": " +
              m.total_formatted +
              " · " +
              m.count +
              (m.count === 1 ? " GASTO" : " GASTOS");
            if (gsapLib && !isReducedMotion()) {
              gsapLib.killTweensOf(tooltipEl);
              gsapLib.fromTo(
                tooltipEl,
                { x: -6, opacity: 0.45 },
                { x: 0, opacity: 1, duration: 0.24, ease: EASE_EDITORIAL, clearProps: "transform" }
              );
            } else {
              tooltipEl.classList.remove("readout-flash");
              void tooltipEl.offsetWidth;
              tooltipEl.classList.add("readout-flash");
            }
          }
        }

        group.addEventListener("click", function (ev) {
          ev.stopPropagation();
          showMonthDetail();
        });
        group.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            ev.stopPropagation();
            showMonthDetail();
          }
        });

        svg.appendChild(group);
      });

      svgHost.appendChild(svg);
      centerSlide7PeakBar();
    } else if (scrollHintEl) {
      scrollHintEl.classList.add("is-hidden");
    }

    /* Left ledger cell: Longest consecutive spending streak */
    if (streakCell) {
      streakCell.innerHTML = "";
      var streak = habits.longest_streak || null;
      var days = streak && streak.days ? Number(streak.days) : 0;

      var sTag = document.createElement("span");
      sTag.className = "rhythm-cell-tag";
      sTag.textContent = "RACHA RÉCORD";

      var sBig = document.createElement("strong");
      sBig.id = "s7-streak-days";
      sBig.className = "rhythm-cell-big is-accent tabular-nums";
      sBig.setAttribute("data-target-days", String(days));
      sBig.textContent = days + (days === 1 ? " día" : " días");

      var sSub = document.createElement("span");
      sSub.className = "rhythm-cell-sub";
      var sc = streak && streak.expense_count ? streak.expense_count : 0;
      var rangeTxt = streak && streak.range_formatted ? streak.range_formatted + " · " : "";
      sSub.textContent = rangeTxt + sc + (sc === 1 ? " gasto seguido" : " gastos seguidos");

      streakCell.appendChild(sTag);
      streakCell.appendChild(sBig);
      streakCell.appendChild(sSub);
    }

    /* Right ledger cell: Favorite weekday + compact 7-day SVG sparkline */
    if (weekdayCell) {
      weekdayCell.innerHTML = "";
      var fav = habits.favorite_weekday || null;
      var weekdays = Array.isArray(habits.weekdays) ? habits.weekdays : [];

      var wTag = document.createElement("span");
      wTag.className = "rhythm-cell-tag";
      wTag.textContent = "DÍA ESTRELLA";

      var wBig = document.createElement("strong");
      wBig.className = "rhythm-cell-big";
      wBig.textContent = fav && fav.label ? fav.label : "—";

      weekdayCell.appendChild(wTag);
      weekdayCell.appendChild(wBig);

      if (weekdays.length > 0) {
        var miniHost = document.createElement("div");
        miniHost.className = "mini-weekday-host";
        var mw = 140;
        var mh = 44;
        var mPlotH = 26;
        var mBaseY = 30;
        var maxW = weekdays.reduce(function (acc, d) {
          return Math.max(acc, Number(d.total || 0));
        }, 0);
        if (maxW <= 0) {
          maxW = 1;
        }
        var favNum = fav ? fav.weekday : -1;

        var mSvg = createSvgElement("svg", {
          viewBox: "0 0 " + mw + " " + mh,
          role: "img",
          "aria-label": "Gasto por día de la semana"
        });

        var wSlot = mw / weekdays.length;
        var wBar = Math.min(12, wSlot * 0.62);

        weekdays.forEach(function (d, idx) {
          var v = Number(d.total || 0);
          var isFav = d.weekday === favNum;
          var bh = v > 0 ? Math.max(3, (v / maxW) * mPlotH) : 2;
          var bx = idx * wSlot + (wSlot - wBar) / 2;
          var by = mBaseY - bh;

          mSvg.appendChild(
            createSvgElement("rect", {
              class: "svg-bar-anim",
              x: bx.toFixed(1),
              y: by.toFixed(1),
              width: wBar.toFixed(1),
              height: bh.toFixed(1),
              fill: isFav ? "#DF3B19" : "#141413",
              opacity: isFav ? "1" : "0.75",
              style: "--bar-delay: " + (380 + idx * 45) + "ms;"
            })
          );

          var dl = createSvgElement("text", {
            x: (bx + wBar / 2).toFixed(1),
            y: mh - 2,
            "text-anchor": "middle",
            fill: isFav ? "#DF3B19" : "#6C665C",
            "font-size": "8",
            "font-weight": "700",
            "font-family": "Courier, monospace"
          });
          dl.textContent = d.short_label || "";
          mSvg.appendChild(dl);
        });

        miniHost.appendChild(mSvg);
        weekdayCell.appendChild(miniHost);
      }
    }

    var quietNoteEl = document.getElementById("s7-quiet-note");
    if (quietNoteEl) {
      var qActive = monthly.quietest_active_month || null;
      if (months.length === 1 && peakMonth) {
        quietNoteEl.textContent =
          "Todos los gastos del periodo se concentraron en " +
          formatMonthLabel(peakMonth, isMultiYear) +
          ".";
      } else if (quietMonth && Number(quietMonth.count || 0) === 0 && qActive) {
        quietNoteEl.textContent =
          "Mes más tranquilo: " +
          formatMonthLabel(quietMonth, isMultiYear) +
          " (sin gastos) · Con movimiento, el más zen fue " +
          formatMonthLabel(qActive, isMultiYear) +
          " (" +
          qActive.total_formatted +
          ").";
      } else if (quietMonth) {
        quietNoteEl.textContent =
          "Mes más zen del periodo: " +
          formatMonthLabel(quietMonth, isMultiYear) +
          " con solo " +
          quietMonth.total_formatted +
          ".";
      }
    }
  }

  function animateSlide7RhythmGsap() {
    var slideEl = slides[6];
    if (!slideEl || !gsapLib) {
      return;
    }

    var cornerRings = slideEl.querySelectorAll(".art-rhythm-corner circle");
    var inkLoop = slideEl.querySelector(".art-rhythm-loop .ink-draw-path");
    var kickerEl = document.getElementById("s7-kicker");
    var headingEl = document.getElementById("s7-heading");
    var chartWrap = document.getElementById("s7-chart-wrap");
    var mainBars = slideEl.querySelectorAll("#s7-svg-host .svg-bar-anim");
    var peakTags = slideEl.querySelectorAll("#s7-svg-host .svg-peak-tag");
    var ledger = slideEl.querySelector(".rhythm-ledger");
    var cells = slideEl.querySelectorAll(".rhythm-cell");
    var streakEl = document.getElementById("s7-streak-days");
    var miniBars = slideEl.querySelectorAll(".mini-weekday-host .svg-bar-anim");
    var quietNote = document.getElementById("s7-quiet-note");

    gsapLib.set([inkLoop, kickerEl, headingEl, chartWrap, ledger, quietNote], { clearProps: "all" });
    gsapLib.set(cornerRings, { clearProps: "all" });
    gsapLib.set(mainBars, { clearProps: "all" });
    gsapLib.set(peakTags, { clearProps: "all" });
    gsapLib.set(cells, { clearProps: "all" });
    gsapLib.set(miniBars, { clearProps: "all" });

    var targetDays = streakEl ? Number(streakEl.getAttribute("data-target-days") || 0) : 0;

    if (isReducedMotion()) {
      if (streakEl) {
        streakEl.textContent = targetDays + (targetDays === 1 ? " día" : " días");
      }
      return;
    }

    if (streakEl && targetDays > 0) {
      streakEl.textContent = "0 días";
    }

    var tl = gsapLib.timeline();

    if (cornerRings.length) {
      if (DrawSVG) {
        tl.fromTo(
          cornerRings,
          { drawSVG: "0%" },
          { drawSVG: "100%", duration: 0.9, stagger: 0.07, ease: "power2.out" },
          0
        );
      } else {
        tl.from(cornerRings, { scale: 0.7, opacity: 0, duration: 0.65, stagger: 0.06, ease: EASE_EDITORIAL }, 0);
      }
    }

    if (inkLoop && DrawSVG) {
      tl.fromTo(
        inkLoop,
        { drawSVG: "0%" },
        { drawSVG: "100%", duration: 1.1, ease: "power2.inOut" },
        0.08
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: EASE_EDITORIAL },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: EASE_EDITORIAL },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: EASE_EDITORIAL }, 0.1);
      }
    }

    if (chartWrap) {
      tl.from(chartWrap, { y: 18, opacity: 0, duration: 0.46, ease: EASE_EDITORIAL }, 0.18);
    }

    if (mainBars.length) {
      var barStagger = mainBars.length > 14 ? Math.max(0.012, 0.45 / mainBars.length) : 0.036;
      tl.from(
        mainBars,
        {
          scaleY: 0,
          transformOrigin: "50% 100%",
          duration: 0.56,
          stagger: barStagger,
          ease: EASE_CARD_POP
        },
        0.26
      );
    }

    if (peakTags.length) {
      tl.from(
        peakTags,
        { y: 8, opacity: 0, scale: 0.7, transformOrigin: "50% 50%", duration: 0.36, ease: EASE_STAMP },
        0.74
      );
    }

    if (ledger) {
      tl.from(ledger, { y: 16, opacity: 0, duration: 0.44, ease: EASE_EDITORIAL }, 0.44);
    }

    if (cells.length) {
      tl.from(cells, { y: 10, opacity: 0, duration: 0.38, stagger: 0.1, ease: EASE_EDITORIAL }, 0.5);
    }

    if (streakEl && targetDays > 0) {
      var streakProxy = { val: 0 };
      tl.to(
        streakProxy,
        {
          val: targetDays,
          duration: 0.65,
          ease: EASE_EDITORIAL,
          onUpdate: function () {
            var cur = Math.round(streakProxy.val);
            streakEl.textContent = cur + (cur === 1 ? " día" : " días");
          },
          onComplete: function () {
            streakEl.textContent = targetDays + (targetDays === 1 ? " día" : " días");
          }
        },
        0.54
      );
    }

    if (miniBars.length) {
      tl.from(
        miniBars,
        {
          scaleY: 0,
          transformOrigin: "50% 100%",
          duration: 0.44,
          stagger: 0.045,
          ease: EASE_CARD_POP
        },
        0.58
      );
    }

    if (quietNote) {
      tl.from(quietNote, { y: 10, opacity: 0, duration: 0.42, ease: EASE_EDITORIAL }, 0.78);
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  /* ------------------------------------------------------------------------
     Slide 8 (DARK): Thermal Shopping Receipt & Retro Stamp
     ------------------------------------------------------------------------ */

  function renderSlide8Summary() {
    var periodEl = document.getElementById("s8-period");
    var titleEl = document.getElementById("s8-title");
    var participantsEl = document.getElementById("s8-participants");
    var sealTopEl = document.getElementById("s8-seal-top");
    var archTitleEl = document.getElementById("s8-archetype-title");
    var archSubEl = document.getElementById("s8-archetype-subtitle");
    var highlightsEl = document.getElementById("s8-highlights");
    var balanceNoteEl = document.getElementById("s8-balance-note");
    var generatedEl = document.getElementById("s8-generated");
    var footerTagEl = document.getElementById("s8-footer-tag");
    var copy = getParticipantCopy();

    if (periodEl) {
      periodEl.textContent = meta.period_label || "";
    }
    if (titleEl) {
      titleEl.textContent = meta.title || "Tricount Wrapped";
    }
    if (participantsEl) {
      participantsEl.textContent = joinParticipants(meta.participants);
    }
    if (sealTopEl) {
      sealTopEl.textContent = copy.sealTop;
    }
    if (archTitleEl) {
      archTitleEl.textContent = summary.archetype_title || "Equipo Imparable";
    }
    if (archSubEl) {
      archSubEl.textContent = summary.archetype_subtitle || "Cuentas claras y mil planes juntos.";
    }
    if (highlightsEl) {
      highlightsEl.innerHTML = "";
      var highlights = Array.isArray(summary.highlights) ? summary.highlights.slice(0, 4) : [];
      highlights.forEach(function (item, idx) {
        var row = document.createElement("div");
        row.className = "receipt-highlight-row";
        row.style.setProperty("--line-delay", 420 + idx * 80 + "ms");

        var dt = document.createElement("dt");
        dt.textContent = item.label || "";

        var leader = document.createElement("span");
        leader.className = "receipt-leader";
        leader.setAttribute("aria-hidden", "true");

        var dd = document.createElement("dd");
        dd.textContent = item.value || "";

        row.appendChild(dt);
        row.appendChild(leader);
        row.appendChild(dd);
        highlightsEl.appendChild(row);
      });
    }
    if (balanceNoteEl) {
      var transfers =
        balances && balances.has_allocations && Array.isArray(balances.settlements)
          ? balances.settlements
          : [];
      if (transfers.length > 0) {
        var topTransfer = transfers[0];
        var extraSuffix = transfers.length > 1 ? " (+" + (transfers.length - 1) + " más)" : "";
        balanceNoteEl.textContent =
          "BALANCE GASTOS: " +
          (topTransfer.from_name || "") +
          " → " +
          (topTransfer.to_name || "") +
          " " +
          (topTransfer.amount_formatted || "") +
          extraSuffix;
        balanceNoteEl.classList.remove("is-hidden");
      } else {
        balanceNoteEl.textContent = "";
        balanceNoteEl.classList.add("is-hidden");
      }
    }
    if (generatedEl) {
      generatedEl.textContent = meta.generated_at ? "GEN " + meta.generated_at : "TICKET OFICIAL";
    }
    if (footerTagEl) {
      footerTagEl.textContent = copy.footerTag;
    }
  }

  function animateSlide8SummaryGsap() {
    var slideEl = slides[7];
    if (!slideEl || !gsapLib) {
      return;
    }

    var radarRings = slideEl.querySelectorAll(".art-radar-rings circle");
    var receiptEl = document.getElementById("s8-receipt");
    var sealEl = slideEl.querySelector(".archetype-seal");
    var archCopyEl = slideEl.querySelector(".archetype-copy");
    var rows = slideEl.querySelectorAll(".receipt-highlight-row");
    var balanceNote = document.getElementById("s8-balance-note");
    var barcode = slideEl.querySelector(".receipt-barcode");
    var metaLine = slideEl.querySelector(".receipt-meta-line");

    gsapLib.set([receiptEl, sealEl, archCopyEl, balanceNote, barcode, metaLine, footerDownloadWrap], {
      clearProps: "all"
    });
    gsapLib.set(radarRings, { clearProps: "all" });
    gsapLib.set(rows, { clearProps: "all" });

    if (isReducedMotion()) {
      return;
    }

    var tl = gsapLib.timeline();

    // Concentric radar rings radiate behind the receipt
    if (radarRings.length) {
      tl.from(
        radarRings,
        {
          scale: 0.68,
          opacity: 0,
          transformOrigin: "50% 50%",
          duration: 0.85,
          stagger: 0.065,
          ease: EASE_EDITORIAL
        },
        0
      );
    }

    // Thermal printer paper feed from top slot
    if (receiptEl) {
      tl.fromTo(
        receiptEl,
        { y: -44, opacity: 0, clipPath: "inset(0 0 84% 0)" },
        { y: 0, opacity: 1, clipPath: "inset(0 0 0% 0)", duration: 0.76, ease: EASE_EDITORIAL },
        0.06
      );
    }

    // Retro red postmark archetype seal slams onto the thermal sheet (preserves -6deg & 0.92 opacity)
    if (sealEl) {
      tl.fromTo(
        sealEl,
        { scale: 2.15, rotation: -30, opacity: 0 },
        { scale: 1, rotation: -6, opacity: 0.92, duration: 0.52, ease: EASE_STAMP },
        0.48
      );
    }

    if (archCopyEl) {
      tl.from(archCopyEl, { x: -12, opacity: 0, duration: 0.42, ease: EASE_EDITORIAL }, 0.56);
    }

    // Receipt highlight lines print sequentially
    if (rows.length) {
      tl.from(
        rows,
        { y: 10, opacity: 0, duration: 0.36, stagger: 0.08, ease: EASE_EDITORIAL },
        0.64
      );
    }

    if (balanceNote && !balanceNote.classList.contains("is-hidden")) {
      tl.from(balanceNote, { y: 8, opacity: 0, duration: 0.34, ease: EASE_EDITORIAL }, 0.98);
    }

    if (barcode) {
      tl.from(
        barcode,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.48, ease: EASE_EDITORIAL },
        1.04
      );
    }

    if (metaLine) {
      tl.from(metaLine, { opacity: 0, duration: 0.34, ease: "power2.out" }, 1.18);
    }

    // Bottom PNG download + Replay CTA bar slides up cleanly
    if (footerDownloadWrap) {
      tl.fromTo(
        footerDownloadWrap,
        { y: 18, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.44, ease: EASE_CARD_POP, clearProps: "transform" },
        0.86
      );
    }

    state.activeTimeline = tl;
    syncSlideTimelinePause();
  }

  /* ------------------------------------------------------------------------
     Native HTML5 Canvas 2D PNG Poster Export (1080 x 1920 Editorial Receipt)
     ------------------------------------------------------------------------ */

  function wrapCanvasText(ctx, text, maxWidth) {
    var words = String(text || "").split(/\s+/).filter(Boolean);
    if (words.length === 0) {
      return [];
    }
    var lines = [];
    var currentLine = words[0];
    for (var i = 1; i < words.length; i++) {
      var candidate = currentLine + " " + words[i];
      if (ctx.measureText(candidate).width <= maxWidth) {
        currentLine = candidate;
      } else {
        lines.push(currentLine);
        currentLine = words[i];
      }
    }
    lines.push(currentLine);
    return lines;
  }

  function drawSerratedReceiptPath(ctx, x, y, w, h, toothW, toothH) {
    var teeth = Math.floor(w / toothW);
    var actualToothW = w / teeth;

    ctx.beginPath();
    ctx.moveTo(x, y + toothH);

    for (var i = 0; i < teeth; i++) {
      var tx = x + i * actualToothW;
      ctx.lineTo(tx + actualToothW / 2, y);
      ctx.lineTo(tx + actualToothW, y + toothH);
    }

    ctx.lineTo(x + w, y + h - toothH);

    for (var j = teeth - 1; j >= 0; j--) {
      var bx = x + j * actualToothW;
      ctx.lineTo(bx + actualToothW / 2, y + h);
      ctx.lineTo(bx, y + h - toothH);
    }

    ctx.closePath();
  }

  function exportPosterPng() {
    var width = 1080;
    var height = 1920;
    var canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    var ctx = canvas.getContext("2d");
    if (!ctx) {
      return;
    }

    var copy = getParticipantCopy();
    var displayFont = '"Arial Black", "Helvetica Neue", "Liberation Sans", Arial, sans-serif';
    var serifFont = 'italic 400 28px Georgia, "Liberation Serif", serif';
    var monoFont = '"Courier 10 Pitch", "Liberation Mono", "Courier New", monospace';

    /* Matte offset charcoal backdrop */
    ctx.fillStyle = "#141413";
    ctx.fillRect(0, 0, width, height);

    /* Thin concentric vinyl/radar rings radiating behind the receipt */
    ctx.save();
    ctx.strokeStyle = "rgba(242, 237, 226, 0.11)";
    ctx.lineWidth = 2;
    [390, 470, 550, 630, 710].forEach(function (radius) {
      ctx.beginPath();
      ctx.arc(width / 2, 920, radius, 0, Math.PI * 2);
      ctx.stroke();
    });
    ctx.restore();

    /* Editorial top stamp line */
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = "700 24px " + monoFont;
    ctx.fillStyle = "#F2EDE2";
    ctx.fillText(
      "TRICOUNT WRAPPED · " + String(meta.period_label || "").toUpperCase(),
      width / 2,
      138
    );

    /* Thermal receipt paper */
    var cardX = 116;
    var cardY = 212;
    var cardW = 848;
    var cardH = 1500;

    ctx.save();
    ctx.shadowColor = "rgba(0, 0, 0, 0.56)";
    ctx.shadowBlur = 48;
    ctx.shadowOffsetY = 24;
    drawSerratedReceiptPath(ctx, cardX, cardY, cardW, cardH, 24, 18);
    ctx.fillStyle = "#FAF4E4";
    ctx.fill();
    ctx.restore();

    var innerX = cardX + 66;
    var innerW = cardW - 132;
    var cursorY = cardY + 80;

    ctx.textBaseline = "alphabetic";
    ctx.font = "700 22px " + monoFont;
    ctx.fillStyle = "#635D52";
    ctx.textAlign = "left";
    ctx.fillText(copy.ticketHeader, innerX, cursorY);
    ctx.textAlign = "right";
    ctx.fillText(String(meta.period_label || ""), cardX + cardW - 66, cursorY);

    cursorY += 72;

    /* Title */
    ctx.font = "900 50px " + displayFont;
    ctx.fillStyle = "#1B1A17";
    ctx.textAlign = "center";
    var titleLines = wrapCanvasText(ctx, meta.title || "Tricount Wrapped", innerW).slice(0, 2);
    titleLines.forEach(function (line) {
      ctx.fillText(line, width / 2, cursorY);
      cursorY += 56;
    });

    /* Participants */
    ctx.font = "700 24px " + monoFont;
    ctx.fillStyle = "#635D52";
    var participantLines = wrapCanvasText(
      ctx,
      joinParticipants(meta.participants).toUpperCase(),
      innerW
    ).slice(0, 2);
    participantLines.forEach(function (line) {
      ctx.fillText(line, width / 2, cursorY + 8);
      cursorY += 34;
    });
    cursorY += 18;

    function drawDashedDivider(yPos) {
      ctx.save();
      ctx.beginPath();
      ctx.setLineDash([12, 10]);
      ctx.lineWidth = 3;
      ctx.strokeStyle = "rgba(27, 26, 23, 0.32)";
      ctx.moveTo(innerX, yPos);
      ctx.lineTo(cardX + cardW - 66, yPos);
      ctx.stroke();
      ctx.restore();
    }

    drawDashedDivider(cursorY);
    cursorY += 54;

    /* Retro circular rubber stamp on left + Archetype copy on right */
    var sealCx = innerX + 94;
    var sealCy = cursorY + 88;
    ctx.save();
    ctx.translate(sealCx, sealCy);
    ctx.rotate(-0.1);
    ctx.strokeStyle = "#C83517";
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.arc(0, 0, 82, 0, Math.PI * 2);
    ctx.stroke();

    ctx.setLineDash([6, 5]);
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(0, 0, 68, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(0, 0, 46, 0, Math.PI * 2);
    ctx.stroke();

    ctx.fillStyle = "#C83517";
    ctx.font = "700 14px " + monoFont;
    ctx.textAlign = "center";
    ctx.fillText(copy.sealCanvasTop, 0, -52);
    ctx.fillText("OFICIAL", 0, 62);
    ctx.font = "700 34px " + displayFont;
    ctx.fillText("♥", 0, 12);
    ctx.restore();

    var copyX = innerX + 210;
    var copyW = innerW - 210;
    ctx.textAlign = "left";
    ctx.font = "700 20px " + monoFont;
    ctx.fillStyle = "#C83517";
    ctx.fillText("VUESTRO ARQUETIPO", copyX, cursorY + 30);

    ctx.font = "900 38px " + displayFont;
    ctx.fillStyle = "#1B1A17";
    var archTitleLines = wrapCanvasText(ctx, summary.archetype_title || "Equipo Imparable", copyW).slice(0, 2);
    var archY = cursorY + 80;
    archTitleLines.forEach(function (line) {
      ctx.fillText(line, copyX, archY);
      archY += 44;
    });

    ctx.font = serifFont;
    ctx.fillStyle = "#635D52";
    var archSubLines = wrapCanvasText(ctx, summary.archetype_subtitle || "", copyW).slice(0, 2);
    var subY = archY + 6;
    archSubLines.forEach(function (line) {
      ctx.fillText(line, copyX, subY);
      subY += 34;
    });

    cursorY = Math.max(sealCy + 114, subY + 34);
    drawDashedDivider(cursorY);
    cursorY += 74;

    /* 4 Highlights with authentic receipt dotted leaders */
    var highlights = Array.isArray(summary.highlights) ? summary.highlights.slice(0, 4) : [];
    highlights.forEach(function (item) {
      var lbl = String(item.label || "").toUpperCase();
      var val = String(item.value || "");

      ctx.textAlign = "left";
      ctx.font = "700 23px " + monoFont;
      ctx.fillStyle = "#635D52";
      ctx.fillText(lbl, innerX, cursorY);

      ctx.textAlign = "right";
      ctx.font = "700 28px " + monoFont;
      ctx.fillStyle = "#1B1A17";
      if (ctx.measureText(val).width > innerW * 0.58) {
        ctx.font = "700 23px " + monoFont;
      }
      ctx.fillText(val, cardX + cardW - 66, cursorY);

      cursorY += 94;
    });

    var pngTransfers =
      balances && balances.has_allocations && Array.isArray(balances.settlements)
        ? balances.settlements
        : [];
    if (pngTransfers.length > 0) {
      var topTr = pngTransfers[0];
      var extraTxt = pngTransfers.length > 1 ? " (+" + (pngTransfers.length - 1) + " MÁS)" : "";
      ctx.textAlign = "center";
      ctx.font = "700 20px " + monoFont;
      ctx.fillStyle = "#C83517";
      ctx.fillText(
        "BALANCE: " +
          String(topTr.from_name || "").toUpperCase() +
          " → " +
          String(topTr.to_name || "").toUpperCase() +
          " " +
          String(topTr.amount_formatted || "") +
          extraTxt,
        width / 2,
        cursorY - 22
      );
      cursorY += 16;
    }

    drawDashedDivider(cursorY - 12);

    /* Barcode */
    var barcodeY = cardY + cardH - 188;
    var barcodeX = innerX + 54;
    var barcodeW = innerW - 108;
    var barCursor = barcodeX;
    var barWidths = [6, 3, 9, 4, 2, 7, 3, 5, 8, 3, 4, 6, 2, 9, 4, 5];
    var idx = 0;
    ctx.fillStyle = "#1B1A17";
    while (barCursor < barcodeX + barcodeW) {
      var bw = barWidths[idx % barWidths.length];
      var gap = barWidths[(idx + 3) % barWidths.length];
      if (barCursor + bw <= barcodeX + barcodeW) {
        ctx.fillRect(barCursor, barcodeY, bw, 68);
      }
      barCursor += bw + gap;
      idx++;
    }

    var footY = barcodeY + 106;
    var versionEl = document.getElementById("s8-version");
    var versionLabel = versionEl && versionEl.textContent ? versionEl.textContent.trim() : "";
    var generatedLabel = meta.generated_at ? "GEN " + meta.generated_at : "TRICOUNT WRAPPED";
    var leftFooterLabel = versionLabel ? generatedLabel + " · " + versionLabel : generatedLabel;
    ctx.font = "700 20px " + monoFont;
    ctx.fillStyle = "#635D52";
    ctx.textAlign = "left";
    ctx.fillText(leftFooterLabel, innerX, footY);
    ctx.textAlign = "right";
    ctx.fillText(copy.footerTag, cardX + cardW - 66, footY);

    ctx.textAlign = "center";
    ctx.font = "700 22px " + monoFont;
    ctx.fillStyle = "rgba(242, 237, 226, 0.45)";
    ctx.fillText(copy.canvasWatermark, width / 2, 1814);

    var periodSlug = meta.year ? String(meta.year) : slugifyPeriod(meta.period_label || "all");
    var fileName = "tricount_wrapped_" + periodSlug + ".png";

    function triggerLink(url, revokeAfter) {
      var link = document.createElement("a");
      link.download = fileName;
      link.href = url;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      if (revokeAfter) {
        setTimeout(function () {
          URL.revokeObjectURL(url);
        }, 1500);
      }
    }

    if (canvas.toBlob) {
      canvas.toBlob(function (blob) {
        if (!blob) {
          return;
        }
        var url = URL.createObjectURL(blob);
        triggerLink(url, true);
      }, "image/png");
    } else {
      triggerLink(canvas.toDataURL("image/png"), false);
    }

    if (btnDownloadLabel) {
      btnDownloadLabel.textContent = "¡Ticket guardado!";
      setTimeout(function () {
        btnDownloadLabel.textContent = "Guardar ticket PNG";
      }, 2200);
    }
  }

  /* ------------------------------------------------------------------------
     Story Navigation & Progress Engine
     ------------------------------------------------------------------------ */

  function updatePauseUi() {
    var effectivelyPaused =
      state.manualPaused || state.holdPaused || state.drawerOpen || state.currentIndex === TOTAL_SLIDES - 1;
    if (btnPause) {
      btnPause.setAttribute("aria-pressed", state.manualPaused ? "true" : "false");
      btnPause.setAttribute("aria-label", state.manualPaused ? "Reanudar reproducción" : "Pausar reproducción");
    }
    if (iconPause && iconPlay) {
      iconPause.classList.toggle("is-hidden", effectivelyPaused);
      iconPlay.classList.toggle("is-hidden", !effectivelyPaused);
    }
    syncSlideTimelinePause();
  }

  function syncProgressBars() {
    var durationMs = getSlideDurationMs(state.currentIndex);
    state.progressFills.forEach(function (fill, idx) {
      if (idx < state.currentIndex) {
        fill.style.width = "100%";
      } else if (idx === state.currentIndex) {
        if (state.currentIndex === TOTAL_SLIDES - 1) {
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
    cancelSlideAnimations();

    var prevIndex = state.currentIndex;
    var clamped = Math.max(0, Math.min(TOTAL_SLIDES - 1, index));
    var dir = direction || (clamped < prevIndex ? "prev" : "next");

    state.lastDirection = dir;
    state.currentIndex = clamped;
    state.elapsedMs = 0;

    if (playerEl) {
      var isLight = Boolean(SLIDE_META[clamped] && SLIDE_META[clamped].light);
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

    var isLast = clamped === TOTAL_SLIDES - 1;
    if (storyFooterEl) {
      storyFooterEl.classList.toggle("is-hidden", !isLast);
    }
    if (footerDownloadWrap) {
      footerDownloadWrap.classList.toggle("is-hidden", !isLast);
    }

    if (clamped === 0) {
      animateSlide1CoverGsap();
    } else if (clamped === 1) {
      animateSlide2Totals();
    } else if (clamped === 2) {
      startSlide3Suspense();
    } else if (clamped === 3) {
      startSlide4Suspense();
    } else if (clamped === 4) {
      animateSlide5MicroGsap();
    } else if (clamped === 5) {
      renderSlide6Categories(200);
      animateSlide6ClassicsGsap();
    } else if (clamped === 6) {
      var centerRafId = requestAnimationFrame(centerSlide7PeakBar);
      state.activeRafIds.push(centerRafId);
      animateSlide7RhythmGsap();
    } else if (clamped === 7) {
      animateSlide8SummaryGsap();
    }

    syncProgressBars();
    updatePauseUi();
  }

  function nextSlide() {
    if (state.currentIndex < TOTAL_SLIDES - 1) {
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

    var isLastSlide = state.currentIndex === TOTAL_SLIDES - 1;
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
        exportPosterPng();
      });
    }

    var tabPayers = document.getElementById("s3-tab-payers");
    var tabBalances = document.getElementById("s3-tab-balances");
    [tabPayers, tabBalances].forEach(function (tabBtn) {
      if (!tabBtn) {
        return;
      }
      tabBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var mode = tabBtn.getAttribute("data-mode");
        if (mode === "payers" || mode === "balances") {
          setSlide3Mode(mode, true);
          state.elapsedMs = 0;
          syncProgressBars();
        }
      });
    });

    document.addEventListener("visibilitychange", syncSlideTimelinePause);

    var tabFreq = document.getElementById("s6-tab-freq");
    var tabAmount = document.getElementById("s6-tab-amount");
    [tabFreq, tabAmount].forEach(function (tabBtn) {
      if (!tabBtn) {
        return;
      }
      tabBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var mode = tabBtn.getAttribute("data-mode");
        if (mode === "frequency" || mode === "amount") {
          state.categoriesMode = mode;
          state.elapsedMs = 0;
          renderSlide6Categories(30);
          animateSlide6ListGsap();
          syncProgressBars();
        }
      });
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
     Bootstrap
     ------------------------------------------------------------------------ */

  function init() {
    renderHeader();
    renderSlide1Cover();
    renderSlide2Totals();
    renderSlide3Rivalry();
    renderSlide4Epic();
    renderSlide5Micro();
    renderSlide6Categories(200);
    renderSlide7Rhythm();
    renderSlide8Summary();
    bindInteractions();
    goToSlide(0, "next");
    requestAnimationFrame(tick);
  }

  init();
})();
