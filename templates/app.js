/* ==========================================================================
   Tricount Wrapped — Couple Edition Interactive Player & Canvas PNG Exporter
   100% offline vanilla JS with zero external dependencies.
   ========================================================================== */

(function () {
  "use strict";

  var TOTAL_SLIDES = 8;
  var SLIDE_DURATION_MS = 6000;
  var SUSPENSE_SLIDE_DURATION_MS = 7500;
  var RIVALRY_SUSPENSE_MS = 1500;
  var EPIC_SUSPENSE_MS = 1350;
  var SVG_NS = "http://www.w3.org/2000/svg";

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
  var monthly = report.monthly || {};
  var classics = report.classics || {};
  var epicExpenses = Array.isArray(report.epic_expenses) ? report.epic_expenses : [];
  var smallestExpense = report.smallest_expense || null;
  var habits = report.habits || {};
  var summary = report.summary || {};

  var playerEl = document.getElementById("story-player");
  var burstLayerEl = document.getElementById("burst-layer");
  var progressBarsEl = document.getElementById("progress-bars");
  var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
  var btnPrev = document.getElementById("btn-prev");
  var btnNext = document.getElementById("btn-next");
  var btnPause = document.getElementById("btn-pause");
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
    classicsMode: "frequency",
    lastDirection: "next",
    activeRafIds: [],
    activeTimerIds: [],
    progressFills: []
  };

  /* ------------------------------------------------------------------------
     Utility & Animation Lifecycle Helpers
     ------------------------------------------------------------------------ */

  function isReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function getSlideDurationMs(index) {
    return index === 2 || index === 5 ? SUSPENSE_SLIDE_DURATION_MS : SLIDE_DURATION_MS;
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

    if (burstLayerEl) {
      burstLayerEl.innerHTML = "";
    }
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
        } else {
          if (onDone) {
            onDone();
          }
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

  function spawnConfettiBurst(originXRatio, originYRatio, count) {
    if (!burstLayerEl || isReducedMotion()) {
      return;
    }

    var colors = ["#C8FF00", "#FF5A5F", "#9D4EDD", "#00E5FF", "#FFF8E7"];
    var totalPieces = count || 16;
    var rect = burstLayerEl.getBoundingClientRect();
    var baseX = (rect.width || 380) * (originXRatio || 0.5);
    var baseY = (rect.height || 680) * (originYRatio || 0.35);

    for (var i = 0; i < totalPieces; i++) {
      var piece = document.createElement("span");
      piece.className = "burst-piece";

      var angle = (Math.PI * 2 * i) / totalPieces + (Math.random() - 0.5) * 0.45;
      var distance = 65 + Math.random() * 115;
      var tx = Math.cos(angle) * distance;
      var ty = Math.sin(angle) * distance + 36;
      var rot = (Math.random() > 0.5 ? 1 : -1) * (120 + Math.round(Math.random() * 240));
      var size = 5 + Math.round(Math.random() * 5);
      var dur = 850 + Math.round(Math.random() * 450);

      piece.style.left = baseX + "px";
      piece.style.top = baseY + "px";
      piece.style.width = size + "px";
      piece.style.height = Math.max(4, Math.round(size * 0.65)) + "px";
      piece.style.background = colors[i % colors.length];
      piece.style.setProperty("--tx", tx.toFixed(1) + "px");
      piece.style.setProperty("--ty", ty.toFixed(1) + "px");
      piece.style.setProperty("--rot", rot + "deg");
      piece.style.setProperty("--dur", dur + "ms");

      burstLayerEl.appendChild(piece);
      (function (el, ttl) {
        scheduleTimeout(function () {
          if (el.parentNode) {
            el.parentNode.removeChild(el);
          }
        }, ttl);
      })(piece, dur + 120);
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
      return "Vosotros dos";
    }
    if (list.length === 1) {
      return String(list[0]);
    }
    if (list.length === 2) {
      return String(list[0]) + " & " + String(list[1]);
    }
    return list.slice(0, -1).join(", ") + " y " + list[list.length - 1];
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
    return String(text || "wrapped")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "") || "wrapped";
  }

  /* ------------------------------------------------------------------------
     Slide rendering
     ------------------------------------------------------------------------ */

  function renderHeader() {
    var emojiEl = document.getElementById("header-emoji");
    var titleEl = document.getElementById("header-title");
    if (emojiEl) {
      emojiEl.textContent = meta.emoji || "✨";
    }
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
  }

  function renderSlide1Cover() {
    var periodEl = document.getElementById("s1-period");
    var emojiEl = document.getElementById("s1-emoji");
    var titleEl = document.getElementById("s1-title");
    var participantsEl = document.getElementById("s1-participants");
    var subtitleEl = document.getElementById("s1-subtitle");

    if (periodEl) {
      periodEl.textContent = "TRICOUNT WRAPPED · " + (meta.period_label || "");
    }
    if (emojiEl) {
      emojiEl.textContent = meta.emoji || "✨";
    }
    if (titleEl) {
      titleEl.textContent = meta.title || "Vuestro Tricount";
    }
    if (participantsEl) {
      participantsEl.innerHTML = "";
      var parts = Array.isArray(meta.participants) ? meta.participants : [];
      parts.forEach(function (name, idx) {
        if (parts.length === 2 && idx === 1) {
          var heart = document.createElement("span");
          heart.className = "participant-amp";
          heart.setAttribute("aria-hidden", "true");
          heart.textContent = "♥";
          participantsEl.appendChild(heart);
        }
        var chip = document.createElement("span");
        chip.className = "participant-chip " + (idx % 2 === 0 ? "anim-slide-l" : "anim-slide-r");
        chip.style.setProperty("--delay", (380 + idx * 90) + "ms");
        chip.textContent = name;
        participantsEl.appendChild(chip);
      });
    }
    if (subtitleEl) {
      subtitleEl.textContent = meta.is_all_time
        ? "Todo vuestro historial en tickets, cafés compartidos y cuentas claras."
        : "Vuestro año en tickets, cafés compartidos y cuentas claras.";
    }
  }

  function renderSlide2Totals() {
    var counterEl = document.getElementById("s2-counter");
    var countEl = document.getElementById("s2-count");
    var avgEl = document.getElementById("s2-avg");
    var funPillEl = document.getElementById("s2-fun-pill");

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
        funPillEl.appendChild(document.createTextNode("Equivale aproximadamente a "));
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

  function animateSlide2Totals() {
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
        durationMs: 1150,
        delayMs: 160,
        onUpdate: function (val) {
          counterEl.textContent = formatCurrency(val, symbol);
        },
        onDone: function () {
          counterEl.textContent = finalTotalFormatted;
          triggerBump(counterEl);
          spawnConfettiBurst(0.5, 0.34, 14);
        }
      });
    }

    if (countEl) {
      var targetCount = Number(totals.expense_count || 0);
      animateValue({
        from: 0,
        to: targetCount,
        durationMs: 750,
        delayMs: 360,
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
        durationMs: 850,
        delayMs: 480,
        onUpdate: function (val) {
          avgEl.textContent = formatCurrency(val, symbol);
        },
        onDone: function () {
          avgEl.textContent = finalAvgFormatted;
        }
      });
    }
  }

  function renderSlide3Rivalry() {
    var payersHost = document.getElementById("s3-payers");
    var taglineEl = document.getElementById("s3-tagline");
    if (!payersHost) {
      return;
    }

    payersHost.innerHTML = "";
    var payers = Array.isArray(rivalry.payers) ? rivalry.payers : [];
    var displayedPayers = payers.slice(0, 3);

    displayedPayers.forEach(function (payer, idx) {
      var card = document.createElement("div");
      card.className = "payer-card" + (idx === 0 ? " is-leader" : "");
      card.style.setProperty("--card-delay", (idx * 150) + "ms");

      var top = document.createElement("div");
      top.className = "payer-top";

      var nameEl = document.createElement("span");
      nameEl.className = "payer-name";
      nameEl.textContent = payer.name || "Participante";
      top.appendChild(nameEl);

      var badges = document.createElement("div");
      badges.className = "payer-badges";

      if (rivalry.top_by_amount_name && payer.name === rivalry.top_by_amount_name) {
        var bAmt = document.createElement("span");
        bAmt.className = "payer-badge badge-amount";
        bAmt.textContent = "Mayor importe";
        badges.appendChild(bAmt);
      }
      if (rivalry.top_by_count_name && payer.name === rivalry.top_by_count_name) {
        var bCnt = document.createElement("span");
        bCnt.className = "payer-badge badge-count";
        bCnt.textContent = "Más veces";
        badges.appendChild(bCnt);
      }
      top.appendChild(badges);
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
      amtStrong.setAttribute("data-target-pct", String(Number(payer.total_pct || 0)));
      amtStrong.setAttribute("data-final-text", (payer.total_formatted || "0,00 €") + " (" + formatPct(payer.total_pct) + ")");
      amtStrong.textContent = (payer.total_formatted || "0,00 €") + " (" + formatPct(payer.total_pct) + ")";
      amtHead.appendChild(amtLabel);
      amtHead.appendChild(amtStrong);

      var amtTrack = document.createElement("div");
      amtTrack.className = "meter-track";
      var amtFill = document.createElement("div");
      amtFill.className = "meter-fill meter-fill-amount";
      var targetAmtWidth = Math.max(4, Math.min(100, Number(payer.total_pct || 0))) + "%";
      amtFill.setAttribute("data-target-width", targetAmtWidth);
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
      var countFinalText = countNum + (countNum === 1 ? " vez" : " veces") + " (" + formatPct(payer.count_pct) + ")";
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
      var targetCntWidth = Math.max(4, Math.min(100, Number(payer.count_pct || 0))) + "%";
      cntFill.setAttribute("data-target-width", targetCntWidth);
      cntFill.style.width = "0%";
      cntTrack.appendChild(cntFill);

      cntMetric.appendChild(cntHead);
      cntMetric.appendChild(cntTrack);
      card.appendChild(cntMetric);

      var avgLine = document.createElement("div");
      avgLine.className = "payer-avg tabular-nums";
      avgLine.textContent = "Ticket medio: " + (payer.avg_ticket_formatted || "0,00 €");
      card.appendChild(avgLine);

      payersHost.appendChild(card);
    });

    if (taglineEl) {
      taglineEl.textContent = rivalry.tagline || "Un equipo financiero casi sincronizado.";
    }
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
    var amtLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-amount"));
    var cntLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-count"));
    var symbol = meta.currency_symbol || "€";

    if (instant) {
      fills.forEach(function (fill) {
        fill.style.width = fill.getAttribute("data-target-width") || "0%";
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

    amtLabels.forEach(function (el, idx) {
      var targetTotal = Number(el.getAttribute("data-target-total") || 0);
      var targetPct = Number(el.getAttribute("data-target-pct") || 0);
      var finalText = el.getAttribute("data-final-text") || "";
      animateValue({
        from: 0,
        to: 1,
        durationMs: 650,
        delayMs: 80 + idx * 140,
        onUpdate: function (ratio) {
          el.textContent = formatCurrency(targetTotal * ratio, symbol) + " (" + formatPct(targetPct * ratio) + ")";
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
            currentCount + (currentCount === 1 ? " vez" : " veces") + " (" + formatPct(targetPct * ratio) + ")";
        },
        onDone: function () {
          el.textContent = finalText;
        }
      });
    });

    spawnConfettiBurst(0.5, 0.35, 16);
  }

  function startSlide3Suspense() {
    var suspenseEl = document.getElementById("s3-suspense");
    var revealEl = document.getElementById("s3-reveal");
    if (!suspenseEl || !revealEl) {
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

    var fills = Array.prototype.slice.call(revealEl.querySelectorAll(".meter-fill"));
    fills.forEach(function (fill) {
      fill.style.width = "0%";
    });

    scheduleTimeout(function () {
      revealSlide3Results(false);
    }, RIVALRY_SUSPENSE_MS);
  }

  function renderSlide4Monthly() {
    var svgHost = document.getElementById("s4-svg-host");
    var tooltipEl = document.getElementById("s4-tooltip");
    var peakLabelEl = document.getElementById("s4-peak-label");
    var peakValueEl = document.getElementById("s4-peak-value");
    var quietLabelEl = document.getElementById("s4-quiet-label");
    var quietValueEl = document.getElementById("s4-quiet-value");

    var months = Array.isArray(monthly.months) ? monthly.months : [];
    var peakMonth = monthly.peak_month || null;
    var quietMonth = monthly.quietest_month || null;

    if (peakLabelEl) {
      peakLabelEl.textContent = peakMonth ? peakMonth.label : "-";
    }
    if (peakValueEl && peakMonth) {
      peakValueEl.textContent =
        peakMonth.total_formatted + " · " + peakMonth.count + (peakMonth.count === 1 ? " gasto" : " gastos");
    }
    if (quietLabelEl) {
      quietLabelEl.textContent = quietMonth ? quietMonth.label : "-";
    }
    if (quietValueEl && quietMonth) {
      quietValueEl.textContent =
        quietMonth.total_formatted + " · " + quietMonth.count + (quietMonth.count === 1 ? " gasto" : " gastos");
    }

    if (!svgHost || months.length === 0) {
      return;
    }

    svgHost.innerHTML = "";
    var svgW = 340;
    var svgH = 196;
    var padLeft = 10;
    var padRight = 10;
    var padTop = 24;
    var padBottom = 26;
    var plotW = svgW - padLeft - padRight;
    var plotH = svgH - padTop - padBottom;

    var maxTotal = months.reduce(function (acc, m) {
      return Math.max(acc, Number(m.total || 0));
    }, 0);
    if (maxTotal <= 0) {
      maxTotal = 1;
    }

    var svg = createSvgElement("svg", {
      viewBox: "0 0 " + svgW + " " + svgH,
      role: "img",
      "aria-label": "Gráfico mensual de gastos de enero a diciembre"
    });

    /* Subtle reference gridlines */
    [0.5, 1].forEach(function (ratio) {
      var y = padTop + plotH * (1 - ratio);
      svg.appendChild(createSvgElement("line", {
        x1: padLeft,
        y1: y.toFixed(1),
        x2: svgW - padRight,
        y2: y.toFixed(1),
        stroke: "rgba(255,255,255,0.08)",
        "stroke-dasharray": "3 4",
        "stroke-width": "1"
      }));
    });

    /* Baseline */
    var baseY = padTop + plotH;
    svg.appendChild(createSvgElement("line", {
      x1: padLeft,
      y1: baseY,
      x2: svgW - padRight,
      y2: baseY,
      stroke: "rgba(255,255,255,0.22)",
      "stroke-width": "1"
    }));

    var slotW = plotW / months.length;
    var barW = Math.min(18, slotW * 0.64);
    var peakNum = peakMonth ? peakMonth.month : -1;
    var quietNum = quietMonth ? quietMonth.month : -1;
    var allGroups = [];

    months.forEach(function (m, idx) {
      var val = Number(m.total || 0);
      var isPeak = m.month === peakNum;
      var isQuiet = m.month === quietNum;
      var barHeight = val > 0 ? Math.max(6, (val / maxTotal) * plotH) : 3;
      var x = padLeft + idx * slotW + (slotW - barW) / 2;
      var y = baseY - barHeight;
      var barDelay = (260 + idx * 45) + "ms";

      var fillColor = "rgba(157, 78, 221, 0.85)";
      var strokeColor = "none";
      if (isPeak) {
        fillColor = "#C8FF00";
      } else if (isQuiet) {
        fillColor = val > 0 ? "#00E5FF" : "rgba(0, 229, 255, 0.32)";
        strokeColor = "#00E5FF";
      } else if (val === 0) {
        fillColor = "rgba(255, 255, 255, 0.22)";
      }

      var group = createSvgElement("g", {
        class: "monthly-bar-hit",
        tabindex: "0",
        role: "button",
        "aria-label": m.label + ": " + m.total_formatted
      });
      allGroups.push(group);

      /* Invisible full-column touch target */
      group.appendChild(createSvgElement("rect", {
        x: (padLeft + idx * slotW).toFixed(1),
        y: padTop - 6,
        width: slotW.toFixed(1),
        height: plotH + 28,
        fill: "transparent"
      }));

      var rectAttrs = {
        class: isPeak ? "svg-bar-anim svg-bar-peak" : "svg-bar-anim",
        x: x.toFixed(1),
        y: y.toFixed(1),
        width: barW.toFixed(1),
        height: barHeight.toFixed(1),
        rx: val > 0 ? "4" : "1.5",
        fill: fillColor,
        style: "--bar-delay: " + barDelay + ";"
      };
      if (strokeColor !== "none") {
        rectAttrs.stroke = strokeColor;
        rectAttrs["stroke-width"] = "1.2";
      }
      group.appendChild(createSvgElement("rect", rectAttrs));

      if (isPeak) {
        var crown = createSvgElement("text", {
          class: "svg-label-anim",
          x: (x + barW / 2).toFixed(1),
          y: Math.max(12, y - 6).toFixed(1),
          "text-anchor": "middle",
          fill: "#C8FF00",
          "font-size": "9.5",
          "font-weight": "800",
          "font-family": "ui-monospace, monospace",
          style: "--bar-delay: " + (480 + idx * 45) + "ms;"
        });
        crown.textContent = "TOP";
        group.appendChild(crown);
      } else if (isQuiet) {
        var zen = createSvgElement("text", {
          class: "svg-label-anim",
          x: (x + barW / 2).toFixed(1),
          y: Math.max(12, y - 6).toFixed(1),
          "text-anchor": "middle",
          fill: "#00E5FF",
          "font-size": "8.5",
          "font-weight": "700",
          "font-family": "ui-monospace, monospace",
          style: "--bar-delay: " + (480 + idx * 45) + "ms;"
        });
        zen.textContent = "ZEN";
        group.appendChild(zen);
      }

      var label = createSvgElement("text", {
        x: (x + barW / 2).toFixed(1),
        y: svgH - 8,
        "text-anchor": "middle",
        fill: isPeak ? "#C8FF00" : isQuiet ? "#00E5FF" : "rgba(255,255,255,0.68)",
        "font-size": "9",
        "font-weight": isPeak || isQuiet ? "800" : "600",
        "font-family": "ui-monospace, monospace"
      });
      label.textContent = (m.short_label || "").slice(0, 3);
      group.appendChild(label);

      function showMonthTooltip() {
        allGroups.forEach(function (g) {
          g.classList.remove("is-selected");
        });
        group.classList.add("is-selected");
        if (tooltipEl) {
          tooltipEl.textContent =
            m.label + ": " + m.total_formatted + " · " + m.count + (m.count === 1 ? " gasto" : " gastos");
          tooltipEl.classList.remove("tooltip-pop");
          void tooltipEl.offsetWidth;
          tooltipEl.classList.add("tooltip-pop");
        }
      }

      group.addEventListener("click", function (ev) {
        ev.stopPropagation();
        showMonthTooltip();
      });
      group.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          ev.stopPropagation();
          showMonthTooltip();
        }
      });

      svg.appendChild(group);
    });

    svgHost.appendChild(svg);
  }

  function renderSlide5Classics(baseDelayMs) {
    var listEl = document.getElementById("s5-list");
    var tabFreq = document.getElementById("s5-tab-freq");
    var tabAmount = document.getElementById("s5-tab-amount");
    if (!listEl) {
      return;
    }

    var startDelay = typeof baseDelayMs === "number" ? baseDelayMs : 260;
    var isFreq = state.classicsMode === "frequency";
    if (tabFreq && tabAmount) {
      tabFreq.classList.toggle("is-active", isFreq);
      tabFreq.setAttribute("aria-selected", isFreq ? "true" : "false");
      tabAmount.classList.toggle("is-active", !isFreq);
      tabAmount.setAttribute("aria-selected", !isFreq ? "true" : "false");
    }

    var items = isFreq
      ? (Array.isArray(classics.by_frequency) ? classics.by_frequency : [])
      : (Array.isArray(classics.by_amount) ? classics.by_amount : []);
    var top5 = items.slice(0, 5);

    listEl.innerHTML = "";
    if (top5.length === 0) {
      var emptyLi = document.createElement("li");
      emptyLi.className = "classic-item";
      emptyLi.style.setProperty("--row-delay", startDelay + "ms");
      emptyLi.textContent = "No hay conceptos repetidos en este periodo.";
      listEl.appendChild(emptyLi);
      return;
    }

    var maxMetric = top5.reduce(function (acc, item) {
      var v = isFreq ? Number(item.count || 0) : Number(item.total || 0);
      return Math.max(acc, v);
    }, 0);
    if (maxMetric <= 0) {
      maxMetric = 1;
    }

    top5.forEach(function (item, idx) {
      var rowDelay = startDelay + idx * 80;
      var li = document.createElement("li");
      li.className = "classic-item";
      li.style.setProperty("--row-delay", rowDelay + "ms");

      var row = document.createElement("div");
      row.className = "classic-row";

      var left = document.createElement("div");
      left.className = "classic-left";

      var rank = document.createElement("span");
      rank.className = "classic-rank";
      rank.textContent = "#" + (idx + 1);

      var label = document.createElement("span");
      label.className = "classic-label";
      label.textContent = item.display_label || item.concept || "Gasto";

      left.appendChild(rank);
      left.appendChild(label);

      var stats = document.createElement("div");
      stats.className = "classic-stats";
      var cnt = document.createElement("span");
      cnt.className = "classic-count tabular-nums";
      cnt.textContent = (item.count || 0) + "x";
      var tot = document.createElement("span");
      tot.className = "classic-total tabular-nums";
      tot.textContent = item.total_formatted || "0,00 €";

      if (isFreq) {
        stats.appendChild(cnt);
        stats.appendChild(tot);
      } else {
        stats.appendChild(tot);
        stats.appendChild(cnt);
      }

      row.appendChild(left);
      row.appendChild(stats);

      var track = document.createElement("div");
      track.className = "classic-bar-track";
      var fill = document.createElement("div");
      fill.className = "classic-bar-fill";
      fill.style.setProperty("--bar-delay", (rowDelay + 140) + "ms");
      var metricVal = isFreq ? Number(item.count || 0) : Number(item.total || 0);
      var pct = Math.max(6, Math.round((metricVal / maxMetric) * 100));
      fill.style.width = pct + "%";
      track.appendChild(fill);

      li.appendChild(row);
      li.appendChild(track);
      listEl.appendChild(li);
    });
  }

  function renderSlide6Epic() {
    var listEl = document.getElementById("s6-list");
    var smallestEl = document.getElementById("s6-smallest");

    if (listEl) {
      listEl.innerHTML = "";
      var top3 = epicExpenses.slice(0, 3);
      top3.forEach(function (item, idx) {
        var li = document.createElement("li");
        var rankNum = item.rank || idx + 1;
        var podDelay = rankNum === 1 ? 460 : rankNum === 2 ? 260 : 80;

        li.className = "epic-card" + (rankNum === 1 ? " is-rank-1" : "");
        li.style.setProperty("--pod-delay", podDelay + "ms");

        var left = document.createElement("div");
        left.className = "epic-left";

        var rankBadge = document.createElement("span");
        rankBadge.className = "epic-rank";
        rankBadge.textContent = "#" + rankNum;

        var info = document.createElement("div");
        info.className = "epic-info";

        var desc = document.createElement("span");
        desc.className = "epic-desc";
        desc.textContent = item.description || "Gasto destacado";

        var metaLine = document.createElement("span");
        metaLine.className = "epic-meta";
        metaLine.textContent = (item.date_formatted || item.date || "") + " · " + (item.payer_name || "");

        info.appendChild(desc);
        info.appendChild(metaLine);
        left.appendChild(rankBadge);
        left.appendChild(info);

        var amount = document.createElement("span");
        amount.className = "epic-amount tabular-nums" + (rankNum === 1 ? " js-epic-winner-amount" : "");
        amount.textContent = item.amount_formatted || "0,00 €";
        if (rankNum === 1) {
          amount.setAttribute("data-target-amount", String(Number(item.amount || 0)));
          amount.setAttribute("data-final-text", item.amount_formatted || "0,00 €");
        }

        li.appendChild(left);
        li.appendChild(amount);
        listEl.appendChild(li);
      });
    }

    if (smallestEl) {
      smallestEl.innerHTML = "";
      if (smallestExpense && smallestExpense.description) {
        smallestEl.classList.remove("is-hidden");
        var tag = document.createElement("span");
        tag.className = "smallest-tag";
        tag.textContent = "El micro-gasto más tierno";

        var line = document.createElement("p");
        line.className = "smallest-line";
        var amtStrong = document.createElement("strong");
        amtStrong.className = "tabular-nums";
        amtStrong.textContent = smallestExpense.amount_formatted || "0,00 €";
        line.appendChild(amtStrong);
        line.appendChild(document.createTextNode(" por «" + smallestExpense.description + "»"));

        var metaSmall = document.createElement("span");
        metaSmall.className = "smallest-meta";
        metaSmall.textContent =
          (smallestExpense.payer_name || "") +
          " · " +
          (smallestExpense.date_formatted || smallestExpense.date || "") +
          " · La confianza ante todo";

        smallestEl.appendChild(tag);
        smallestEl.appendChild(line);
        smallestEl.appendChild(metaSmall);
      } else {
        smallestEl.classList.add("is-hidden");
      }
    }
  }

  function revealSlide6Podium(instant) {
    var suspenseEl = document.getElementById("s6-suspense");
    var revealEl = document.getElementById("s6-reveal");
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
      durationMs: 600,
      delayMs: 480,
      onUpdate: function (val) {
        winnerAmountEl.textContent = formatCurrency(val, symbol);
      },
      onDone: function () {
        winnerAmountEl.textContent = finalText;
        triggerBump(winnerAmountEl);
        spawnConfettiBurst(0.5, 0.32, 18);
      }
    });
  }

  function startSlide6Suspense() {
    var suspenseEl = document.getElementById("s6-suspense");
    var revealEl = document.getElementById("s6-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    if (isReducedMotion()) {
      revealSlide6Podium(true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    scheduleTimeout(function () {
      revealSlide6Podium(false);
    }, EPIC_SUSPENSE_MS);
  }

  function renderSlide7Habits() {
    var headingEl = document.getElementById("s7-heading");
    var svgHost = document.getElementById("s7-svg-host");
    var streakEl = document.getElementById("s7-streak");

    var weekdays = Array.isArray(habits.weekdays) ? habits.weekdays : [];
    var fav = habits.favorite_weekday || null;

    if (headingEl) {
      headingEl.textContent = "";
      if (fav && fav.label) {
        headingEl.appendChild(document.createTextNode("Vuestro día estrella: "));
        var accent = document.createElement("span");
        accent.className = "heading-accent";
        accent.textContent = fav.label;
        headingEl.appendChild(accent);
      } else {
        headingEl.textContent = "Vuestros hábitos";
      }
    }

    if (svgHost && weekdays.length > 0) {
      svgHost.innerHTML = "";
      var svgW = 340;
      var svgH = 162;
      var padLeft = 12;
      var padRight = 12;
      var padTop = 26;
      var padBottom = 30;
      var plotW = svgW - padLeft - padRight;
      var plotH = svgH - padTop - padBottom;

      var maxTotal = weekdays.reduce(function (acc, d) {
        return Math.max(acc, Number(d.total || 0));
      }, 0);
      if (maxTotal <= 0) {
        maxTotal = 1;
      }

      var svg = createSvgElement("svg", {
        viewBox: "0 0 " + svgW + " " + svgH,
        role: "img",
        "aria-label": "Gasto por día de la semana de lunes a domingo"
      });

      var baseY = padTop + plotH;
      svg.appendChild(createSvgElement("line", {
        x1: padLeft,
        y1: baseY,
        x2: svgW - padRight,
        y2: baseY,
        stroke: "rgba(255,255,255,0.22)",
        "stroke-width": "1"
      }));

      var slotW = plotW / weekdays.length;
      var barW = Math.min(28, slotW * 0.56);
      var favDayNum = fav ? fav.weekday : -1;

      weekdays.forEach(function (d, idx) {
        var val = Number(d.total || 0);
        var isFav = d.weekday === favDayNum;
        var barH = val > 0 ? Math.max(6, (val / maxTotal) * plotH) : 3;
        var x = padLeft + idx * slotW + (slotW - barW) / 2;
        var y = baseY - barH;
        var barDelay = (240 + idx * 65) + "ms";

        svg.appendChild(createSvgElement("rect", {
          class: isFav ? "svg-bar-anim svg-bar-peak" : "svg-bar-anim",
          x: x.toFixed(1),
          y: y.toFixed(1),
          width: barW.toFixed(1),
          height: barH.toFixed(1),
          rx: val > 0 ? "5" : "1.5",
          fill: isFav ? "#C8FF00" : val > 0 ? "rgba(0, 229, 255, 0.55)" : "rgba(255, 255, 255, 0.2)",
          style: "--bar-delay: " + barDelay + ";"
        }));

        if (isFav) {
          var topAmt = createSvgElement("text", {
            class: "svg-label-anim",
            x: (x + barW / 2).toFixed(1),
            y: Math.max(13, y - 6).toFixed(1),
            "text-anchor": "middle",
            fill: "#C8FF00",
            "font-size": "9.5",
            "font-weight": "800",
            "font-family": "ui-monospace, monospace",
            style: "--bar-delay: " + (460 + idx * 65) + "ms;"
          });
          topAmt.textContent = d.total_formatted || "";
          svg.appendChild(topAmt);
        }

        var dayLabel = createSvgElement("text", {
          x: (x + barW / 2).toFixed(1),
          y: svgH - 12,
          "text-anchor": "middle",
          fill: isFav ? "#C8FF00" : "#FFFFFF",
          "font-size": "11",
          "font-weight": isFav ? "900" : "700",
          "font-family": "ui-sans-serif, system-ui, sans-serif"
        });
        dayLabel.textContent = d.short_label || "";
        svg.appendChild(dayLabel);

        var countLabel = createSvgElement("text", {
          x: (x + barW / 2).toFixed(1),
          y: svgH - 1,
          "text-anchor": "middle",
          fill: "rgba(255,255,255,0.52)",
          "font-size": "8.5",
          "font-family": "ui-monospace, monospace"
        });
        countLabel.textContent = (d.count || 0) + "x";
        svg.appendChild(countLabel);
      });

      svgHost.appendChild(svg);
    }

    if (streakEl) {
      streakEl.innerHTML = "";
      var streak = habits.longest_streak || null;
      var days = streak && streak.days ? Number(streak.days) : 0;

      var badge = document.createElement("div");
      badge.className = "streak-badge";
      var daysNum = document.createElement("span");
      daysNum.id = "s7-streak-days";
      daysNum.className = "streak-days tabular-nums";
      daysNum.textContent = String(days);
      var unit = document.createElement("span");
      unit.className = "streak-unit";
      unit.textContent = days === 1 ? "día" : "días";
      badge.appendChild(daysNum);
      badge.appendChild(unit);

      var copy = document.createElement("div");
      copy.className = "streak-copy";

      var title = document.createElement("strong");
      title.className = "streak-title";
      title.textContent = "Racha récord sin soltar la tarjeta";
      copy.appendChild(title);

      if (streak && streak.range_formatted) {
        var range = document.createElement("span");
        range.className = "streak-range";
        range.textContent = streak.range_formatted;
        copy.appendChild(range);
      }

      var countTxt = document.createElement("span");
      countTxt.className = "streak-count tabular-nums";
      var sc = streak && streak.expense_count ? streak.expense_count : 0;
      countTxt.textContent = sc + (sc === 1 ? " gasto" : " gastos") + " en días consecutivos";
      copy.appendChild(countTxt);

      streakEl.appendChild(badge);
      streakEl.appendChild(copy);
    }
  }

  function animateSlide7Habits() {
    var daysEl = document.getElementById("s7-streak-days");
    if (!daysEl) {
      return;
    }
    var streak = habits.longest_streak || null;
    var days = streak && streak.days ? Number(streak.days) : 0;

    animateValue({
      from: 0,
      to: days,
      durationMs: 650,
      delayMs: 820,
      onUpdate: function (val) {
        daysEl.textContent = String(Math.round(val));
      },
      onDone: function () {
        daysEl.textContent = String(days);
        triggerBump(daysEl);
      }
    });
  }

  function renderSlide8Summary() {
    var periodEl = document.getElementById("s8-period");
    var titleEl = document.getElementById("s8-title");
    var participantsEl = document.getElementById("s8-participants");
    var archTitleEl = document.getElementById("s8-archetype-title");
    var archSubEl = document.getElementById("s8-archetype-subtitle");
    var highlightsEl = document.getElementById("s8-highlights");
    var generatedEl = document.getElementById("s8-generated");

    if (periodEl) {
      periodEl.textContent = meta.period_label || "";
    }
    if (titleEl) {
      var emojiPrefix = meta.emoji ? meta.emoji + " " : "";
      titleEl.textContent = emojiPrefix + (meta.title || "Tricount Wrapped");
    }
    if (participantsEl) {
      participantsEl.textContent = joinParticipants(meta.participants);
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
        row.style.setProperty("--line-delay", (560 + idx * 90) + "ms");
        var dt = document.createElement("dt");
        dt.textContent = item.label || "";
        var dd = document.createElement("dd");
        dd.textContent = item.value || "";
        row.appendChild(dt);
        row.appendChild(dd);
        highlightsEl.appendChild(row);
      });
    }
    if (generatedEl) {
      generatedEl.textContent = meta.generated_at ? "GEN " + meta.generated_at : "";
    }
  }

  function animateSlide8Summary() {
    scheduleTimeout(function () {
      spawnConfettiBurst(0.5, 0.28, 16);
    }, 520);
  }

  /* ------------------------------------------------------------------------
     Native HTML5 Canvas 2D PNG Poster Export (1080 x 1920)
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

    /* Top serrated edge */
    for (var i = 0; i < teeth; i++) {
      var tx = x + i * actualToothW;
      ctx.lineTo(tx + actualToothW / 2, y);
      ctx.lineTo(tx + actualToothW, y + toothH);
    }

    /* Right side */
    ctx.lineTo(x + w, y + h - toothH);

    /* Bottom serrated edge */
    for (var j = teeth - 1; j >= 0; j--) {
      var bx = x + j * actualToothW;
      ctx.lineTo(bx + actualToothW / 2, y + h);
      ctx.lineTo(bx, y + h - toothH);
    }

    ctx.closePath();
  }

  function drawRoundedRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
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

    var sansFont = 'system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif';
    var monoFont = 'ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace';

    /* Background */
    ctx.fillStyle = "#0E0E10";
    ctx.fillRect(0, 0, width, height);

    /* Ambient neon radial glows */
    var gradA = ctx.createRadialGradient(180, 260, 40, 180, 260, 560);
    gradA.addColorStop(0, "rgba(157, 78, 221, 0.48)");
    gradA.addColorStop(1, "rgba(14, 14, 16, 0)");
    ctx.fillStyle = gradA;
    ctx.fillRect(0, 0, width, height);

    var gradB = ctx.createRadialGradient(900, 1620, 40, 900, 1620, 620);
    gradB.addColorStop(0, "rgba(200, 255, 0, 0.30)");
    gradB.addColorStop(1, "rgba(14, 14, 16, 0)");
    ctx.fillStyle = gradB;
    ctx.fillRect(0, 0, width, height);

    var gradC = ctx.createRadialGradient(880, 320, 30, 880, 320, 460);
    gradC.addColorStop(0, "rgba(0, 229, 255, 0.22)");
    gradC.addColorStop(1, "rgba(14, 14, 16, 0)");
    ctx.fillStyle = gradC;
    ctx.fillRect(0, 0, width, height);

    /* Top badge pill */
    var topBadgeText = "TRICOUNT WRAPPED · " + String(meta.period_label || "").toUpperCase();
    ctx.font = "700 26px " + monoFont;
    var badgeW = Math.min(820, ctx.measureText(topBadgeText).width + 72);
    var badgeX = (width - badgeW) / 2;
    var badgeY = 120;
    drawRoundedRect(ctx, badgeX, badgeY, badgeW, 56, 28);
    ctx.fillStyle = "rgba(200, 255, 0, 0.14)";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = "rgba(200, 255, 0, 0.55)";
    ctx.stroke();

    ctx.fillStyle = "#C8FF00";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(topBadgeText, width / 2, badgeY + 29);

    /* Thermal receipt card */
    var cardX = 110;
    var cardY = 230;
    var cardW = 860;
    var cardH = 1480;

    ctx.save();
    ctx.shadowColor = "rgba(0, 0, 0, 0.55)";
    ctx.shadowBlur = 50;
    ctx.shadowOffsetY = 24;
    drawSerratedReceiptPath(ctx, cardX, cardY, cardW, cardH, 24, 18);
    ctx.fillStyle = "#FFF8E7";
    ctx.fill();
    ctx.restore();

    var innerX = cardX + 64;
    var innerW = cardW - 128;
    var cursorY = cardY + 76;

    /* Receipt stamp header */
    ctx.textBaseline = "alphabetic";
    ctx.font = "700 22px " + monoFont;
    ctx.fillStyle = "#52525B";
    ctx.textAlign = "left";
    ctx.fillText("TICKET OFICIAL DE PAREJA", innerX, cursorY);
    ctx.textAlign = "right";
    ctx.fillText(String(meta.period_label || ""), cardX + cardW - 64, cursorY);

    cursorY += 72;

    /* Title & emoji */
    var fullTitle = (meta.emoji ? meta.emoji + " " : "") + (meta.title || "Tricount Wrapped");
    ctx.font = "900 50px " + sansFont;
    ctx.fillStyle = "#18181B";
    ctx.textAlign = "center";
    var titleLines = wrapCanvasText(ctx, fullTitle, innerW).slice(0, 2);
    titleLines.forEach(function (line) {
      ctx.fillText(line, width / 2, cursorY);
      cursorY += 58;
    });

    /* Participants */
    ctx.font = "700 28px " + monoFont;
    ctx.fillStyle = "#52525B";
    ctx.fillText(joinParticipants(meta.participants), width / 2, cursorY + 8);
    cursorY += 52;

    /* Dashed divider */
    function drawDashedDivider(yPos) {
      ctx.save();
      ctx.beginPath();
      ctx.setLineDash([12, 10]);
      ctx.lineWidth = 3;
      ctx.strokeStyle = "rgba(24, 24, 27, 0.25)";
      ctx.moveTo(innerX, yPos);
      ctx.lineTo(cardX + cardW - 64, yPos);
      ctx.stroke();
      ctx.restore();
    }

    drawDashedDivider(cursorY);
    cursorY += 44;

    /* Archetype box */
    var archBoxH = 220;
    drawRoundedRect(ctx, innerX, cursorY, innerW, archBoxH, 20);
    ctx.fillStyle = "rgba(24, 24, 27, 0.06)";
    ctx.fill();

    ctx.textAlign = "center";
    ctx.font = "700 21px " + monoFont;
    ctx.fillStyle = "#52525B";
    ctx.fillText("VUESTRO ARQUETIPO", width / 2, cursorY + 46);

    ctx.font = "900 42px " + sansFont;
    ctx.fillStyle = "#18181B";
    var archTitleLines = wrapCanvasText(ctx, summary.archetype_title || "Equipo Imparable", innerW - 48).slice(0, 2);
    var archY = cursorY + 102;
    archTitleLines.forEach(function (line) {
      ctx.fillText(line, width / 2, archY);
      archY += 46;
    });

    ctx.font = "500 25px " + sansFont;
    ctx.fillStyle = "#3F3F46";
    var archSubLines = wrapCanvasText(ctx, summary.archetype_subtitle || "", innerW - 48).slice(0, 2);
    var subY = archY + 4;
    archSubLines.forEach(function (line) {
      ctx.fillText(line, width / 2, subY);
      subY += 32;
    });

    cursorY += archBoxH + 46;
    drawDashedDivider(cursorY);
    cursorY += 68;

    /* 4 Highlights */
    var highlights = Array.isArray(summary.highlights) ? summary.highlights.slice(0, 4) : [];
    highlights.forEach(function (item) {
      ctx.textAlign = "left";
      ctx.font = "700 23px " + monoFont;
      ctx.fillStyle = "#52525B";
      ctx.fillText(String(item.label || "").toUpperCase(), innerX, cursorY);

      ctx.textAlign = "right";
      ctx.font = "800 30px " + monoFont;
      ctx.fillStyle = "#18181B";
      var valText = String(item.value || "");
      if (ctx.measureText(valText).width > innerW * 0.62) {
        ctx.font = "800 24px " + monoFont;
      }
      ctx.fillText(valText, cardX + cardW - 64, cursorY);

      cursorY += 96;
    });

    drawDashedDivider(cursorY - 20);

    /* Barcode */
    var barcodeY = cardY + cardH - 185;
    var barcodeX = innerX + 60;
    var barcodeW = innerW - 120;
    var barCursor = barcodeX;
    var barWidths = [6, 3, 9, 4, 2, 7, 3, 5, 8, 3, 4, 6, 2, 9, 4, 5];
    var idx = 0;
    ctx.fillStyle = "#18181B";
    while (barCursor < barcodeX + barcodeW) {
      var bw = barWidths[idx % barWidths.length];
      var gap = barWidths[(idx + 3) % barWidths.length];
      if (barCursor + bw <= barcodeX + barcodeW) {
        ctx.fillRect(barCursor, barcodeY, bw, 68);
      }
      barCursor += bw + gap;
      idx++;
    }

    /* Receipt footer meta */
    var footY = barcodeY + 106;
    ctx.font = "600 21px " + monoFont;
    ctx.fillStyle = "#52525B";
    ctx.textAlign = "left";
    ctx.fillText(meta.generated_at ? "GEN " + meta.generated_at : "TRICOUNT WRAPPED", innerX, footY);
    ctx.textAlign = "right";
    ctx.fillText("HECHO CON ♥ EN PAREJA", cardX + cardW - 64, footY);

    /* Poster bottom watermark */
    ctx.textAlign = "center";
    ctx.font = "700 24px " + monoFont;
    ctx.fillStyle = "rgba(255, 255, 255, 0.45)";
    ctx.fillText("TRICOUNT WRAPPED · EDICIÓN PAREJA", width / 2, 1810);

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
      btnDownloadLabel.textContent = "¡Tarjeta descargada!";
      setTimeout(function () {
        btnDownloadLabel.textContent = "Descargar tarjeta PNG";
      }, 2200);
    }
  }

  /* ------------------------------------------------------------------------
     Story navigation & progress engine
     ------------------------------------------------------------------------ */

  function updatePauseUi() {
    var effectivelyPaused = state.manualPaused || state.holdPaused || state.currentIndex === TOTAL_SLIDES - 1;
    if (btnPause) {
      btnPause.setAttribute("aria-pressed", state.manualPaused ? "true" : "false");
      btnPause.setAttribute("aria-label", state.manualPaused ? "Reanudar reproducción" : "Pausar reproducción");
    }
    if (iconPause && iconPlay) {
      iconPause.classList.toggle("is-hidden", effectivelyPaused);
      iconPlay.classList.toggle("is-hidden", !effectivelyPaused);
    }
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
      playerEl.setAttribute("data-active-slide", String(clamped));
    }

    slides.forEach(function (slideEl, idx) {
      slideEl.classList.remove("is-active");
      if (idx === clamped) {
        slideEl.setAttribute("data-dir", dir);
        slideEl.setAttribute("aria-hidden", "false");
        slideEl.scrollTop = 0;
        /* Force reflow so staggered CSS entrance animations replay cleanly */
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

    if (clamped === 1) {
      animateSlide2Totals();
    } else if (clamped === 2) {
      startSlide3Suspense();
    } else if (clamped === 4) {
      renderSlide5Classics(260);
    } else if (clamped === 5) {
      startSlide6Suspense();
    } else if (clamped === 6) {
      animateSlide7Habits();
    } else if (clamped === 7) {
      animateSlide8Summary();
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
    var isPaused = state.manualPaused || state.holdPaused || isLastSlide || document.hidden;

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
     Event bindings: tap 30/70, hold-to-pause, swipe, keyboard, and controls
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

        if (ev.target && ev.target.closest('[data-interactive="true"], button, a')) {
          return;
        }

        var dx = ev.clientX - pointerState.startX;
        var dy = ev.clientY - pointerState.startY;

        /* Horizontal swipe detection */
        if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.15) {
          if (dx < 0) {
            nextSlide();
          } else {
            prevSlide();
          }
          return;
        }

        /* Tap left 30% vs right 70% */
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

    var tabFreq = document.getElementById("s5-tab-freq");
    var tabAmount = document.getElementById("s5-tab-amount");
    [tabFreq, tabAmount].forEach(function (tabBtn) {
      if (!tabBtn) {
        return;
      }
      tabBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var mode = tabBtn.getAttribute("data-mode");
        if (mode === "frequency" || mode === "amount") {
          state.classicsMode = mode;
          state.elapsedMs = 0;
          renderSlide5Classics(40);
          syncProgressBars();
        }
      });
    });

    document.addEventListener("keydown", function (ev) {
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
    renderSlide4Monthly();
    renderSlide5Classics(260);
    renderSlide6Epic();
    renderSlide7Habits();
    renderSlide8Summary();
    bindInteractions();
    goToSlide(0, "next");
    requestAnimationFrame(tick);
  }

  init();
})();
