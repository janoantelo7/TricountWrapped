/* ==========================================================================
   Tricount Wrapped — 2026 Theme (Editorial Op-Art & Retro Receipt)
   Registers the 11-slide 2026 experience onto window.TricountPlayer.
   100% offline vanilla ES5-compatible JS.
   ========================================================================== */

(function () {
  "use strict";

  if (!window.TricountPlayer || typeof window.TricountPlayer.registerTheme !== "function") {
    return;
  }

  var SLIDE_DURATION_MS = 6000;
  var FIRST_SLIDE_DURATION_MS = 7000;
  var SUSPENSE_SLIDE_DURATION_MS = 7500;
  var CALENDAR_SLIDE_DURATION_MS = 7800;
  var PERSONALITY_SLIDE_DURATION_MS = 7800;
  var RIVALRY_SUSPENSE_MS = 1450;
  var EPIC_SUSPENSE_MS = 1350;
  var ZINE_TILTS = ["-0.85deg", "0.55deg", "-0.45deg", "0.65deg", "-0.55deg"];
  var SHORT_WEEKDAYS = {
    es: ["DOM", "LUN", "MAR", "MIÉ", "JUE", "VIE", "SÁB"],
    en: ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
  };

  var COPY = {
    es: {
      editionSolo: "EDICIÓN INDIVIDUAL",
      editionCouple: "EDICIÓN PAREJA",
      editionGroup: "EDICIÓN GRUPO",
      s2KickerSolo: "03 / EL GRAN TOTAL",
      s2KickerCouple: "03 / ENTRE LOS DOS",
      s2KickerGroup: "03 / ENTRE TODOS",
      s2KickerGroupPrefix: "03 / ENTRE LOS ",
      s1SubtitleSoloAll: "Todo tu historial en tickets, cafés y cuentas claras.",
      s1SubtitleSoloYear: "Tu año en tickets, cafés y cuentas claras.",
      s1SubtitleCoupleAll: "Todo vuestro historial en tickets, cafés compartidos y cuentas claras.",
      s1SubtitleCoupleYear: "Vuestro año en tickets, cafés compartidos y cuentas claras.",
      s1SubtitleGroupAll: "Todo vuestro historial en tickets, planes compartidos y cuentas claras.",
      s1SubtitleGroupYear: "Vuestro año en tickets, planes compartidos y cuentas claras.",
      s2LeadSoloAll: "En todo este tiempo registraste",
      s2LeadSoloYear: "Este año registraste",
      s2LeadGroupAll: "En todo este tiempo movisteis juntos",
      s2LeadGroupYear: "Este año movisteis juntos",
      archetypeKickerSolo: "TU ARQUETIPO",
      archetypeKickerGroup: "VUESTRO ARQUETIPO",
      sealTopSolo: "• TICKET OFICIAL •",
      sealTopCouple: "• PAREJA OFICIAL •",
      sealTopGroup: "• GRUPO OFICIAL •",
      sealBot: "CUENTAS CLARAS",
      sealCanvasTopSolo: "TICKET",
      sealCanvasTopCouple: "PAREJA",
      sealCanvasTopGroup: "GRUPO",
      sealCanvasOfficial: "OFICIAL",
      ticketHeaderSolo: "TICKET OFICIAL",
      ticketHeaderCouple: "TICKET OFICIAL DE PAREJA",
      ticketHeaderGroup: "TICKET OFICIAL DE GRUPO",
      footerTagSolo: "HECHO CON ♥",
      footerTagCouple: "HECHO CON ♥ EN PAREJA",
      footerTagGroup: "HECHO CON ♥ EN GRUPO",
      canvasWatermarkSolo: "TRICOUNT WRAPPED",
      canvasWatermarkCouple: "TRICOUNT WRAPPED · EDICIÓN PAREJA",
      canvasWatermarkGroup: "TRICOUNT WRAPPED · EDICIÓN GRUPO",
      allTimeYearLabel: "TODO",
      defaultTitle: "Vuestro Tricount",
      participantFallback: "Participante",
      paidByPrefix: "PAGÓ ",
      categoryFallbackUpper: "OTRO",
      categoryLabelFallback: "Categoría",
      firstEmptyDate: "El primer registro que abrió este periodo.",
      firstEmptyTag: "ARCHIVO #01",
      firstEmptyDesc: "Sin registro inaugural",
      firstEmptyFootnote: "Cuando registres el primer ticket, aparecerá aquí.",
      firstDefaultDesc: "Primer gasto del periodo",
      firstDateAllSoloPrefix: "El ",
      firstDateAllSoloSuffix: " abriste este historial.",
      firstDateAllGroupPrefix: "El ",
      firstDateAllGroupSuffix: " abristeis este historial.",
      firstDateYearPrefix: "El ",
      firstDateYearSuffix: " se estrenó el marcador.",
      dayTagPrefix: "DÍA #",
      splitBetweenPrefix: "Repartido entre ",
      splitAmongPrefix: "Repartido entre ",
      firstSoloFootnote: "Tu primer apunte registrado en este periodo.",
      firstGroupFootnote: "Un ticket inaugural que dio el pistoletazo de salida.",
      funPrefix: "Con esto daba para unos ",
      funEmptySolo: "Cada gasto cuenta tu historia.",
      funEmptyGroup: "Cada gasto cuenta una historia compartida.",
      badgeTopAmount: "Mayor importe",
      badgeTopCount: "Más veces",
      metricTotalPaid: "Total adelantado",
      metricTimesPaid: "Veces que pagó",
      timeSingular: "vez",
      timePlural: "veces",
      avgReceiptPrefix: "TICKET MEDIO: ",
      balancePrefix: "BALANCE: ",
      rivalryTaglineFallback: "Un equipo financiero casi sincronizado.",
      epicSuspenseAll: "¿Dónde voló la cartera en todo este tiempo?",
      epicSuspenseYear: "¿Dónde voló la cartera este año?",
      epicRankOne: "TICKET #01",
      epicDefaultDesc: "Gasto destacado",
      epicRunnerDescFallback: "Gasto",
      microEmpty: "Sin micro-gastos",
      microDefaultDesc: "Gasto mínimo",
      quoteOpen: "«",
      quoteClose: "»",
      classicsHeadingSolo: "Tu ADN de gastos",
      classicsHeadingGroup: "Vuestro ADN de gastos",
      classicsEmpty: "No hay categorías registradas en este periodo.",
      classicsFootVerb: " gana por goleada con ",
      classicsExpenseSingular: "gasto registrado",
      classicsExpensePlural: "gastos registrados",
      classicsTotalSuffix: " en total).",
      rhythmKickerAll: "08 / RITMO HISTÓRICO",
      rhythmKickerYear: "08 / RITMO DEL AÑO",
      rhythmPeakSuffix: " fue imparable",
      rhythmHeadingAll: "Mes a mes",
      rhythmHeadingYear: "Ritmo del año",
      rhythmTooltipRecordPrefix: "RÉCORD: ",
      rhythmExpenseSingular: "GASTO",
      rhythmExpensePlural: "GASTOS",
      rhythmChartAriaDefault: "Gráfico mensual de gastos de enero a diciembre",
      rhythmChartAriaSingle: "Gráfico mensual de gastos de ",
      rhythmChartAriaFrom: "Gráfico mensual de gastos de ",
      rhythmChartAriaTo: " a ",
      rhythmStreakTag: "RACHA RÉCORD",
      daySingular: "día",
      dayPlural: "días",
      streakExpenseSingular: "gasto seguido",
      streakExpensePlural: "gastos seguidos",
      rhythmWeekdayTag: "DÍA ESTRELLA",
      rhythmWeekdayAria: "Gasto por día de la semana",
      rhythmSingleMonthPrefix: "Todos los gastos del periodo se concentraron en ",
      rhythmQuietZeroPrefix: "Mes más tranquilo: ",
      rhythmQuietZeroMid: " (sin gastos) · Con movimiento, el más zen fue ",
      rhythmQuietStdPrefix: "Mes más zen del periodo: ",
      rhythmQuietStdMid: " con solo ",
      calHeadingSolo: "Tu mapa de actividad",
      calHeadingGroup: "Vuestro mapa de actividad",
      calEmpty: "Sin días registrados para mostrar el calendario.",
      calReadoutPeakPrefix: "PULSA UN DÍA · PICO: ",
      calReadoutFallback: "PULSA CUALQUIER DÍA CON COLOR PARA VER EL DETALLE.",
      personaKicker: "10 / PERSONALIDAD FINANCIERA",
      summaryTitleFallback: "Equipo Imparable",
      summarySubtitleFallback: "Cuentas claras y mil planes juntos.",
      balanceNotePrefix: "BALANCE GASTOS: ",
      canvasBalancePrefix: "BALANCE: ",
      moreLowerSuffix: " más",
      moreUpperSuffix: " MÁS",
      generatedFallback: "TICKET OFICIAL",
      printerReady: "LISTO",
      printerPrinting: "IMPRIMIENDO…",
      shareTextSolo: "Mi resumen de Tricount Wrapped",
      shareTextGroup: "Nuestro resumen de Tricount Wrapped",
      downloadSavedFlash: "¡Ticket guardado!",
      downloadDefaultFallback: "Guardar ticket PNG",
      shareDefaultFallback: "Compartir",
      shareSharedFlash: "¡Compartido!",
      shareCopiedFlash: "¡Copiado!",
      shareSavedFlash: "¡Guardado!",
      chapters: [
        "Portada",
        "El primer ticket",
        "El gran total",
        "El gran duelo",
        "El capricho del año",
        "El micro-gasto",
        "Vuestro ADN de gastos",
        "Ritmo del año",
        "Constancia diaria",
        "Personalidad financiera",
        "El ticket final"
      ],
      allTimeChapters: {
        4: "El gran capricho",
        7: "Ritmo mes a mes"
      }
    },
    en: {
      editionSolo: "SOLO EDITION",
      editionCouple: "COUPLE EDITION",
      editionGroup: "GROUP EDITION",
      s2KickerSolo: "03 / THE GRAND TOTAL",
      s2KickerCouple: "03 / BETWEEN THE TWO",
      s2KickerGroup: "03 / ALL TOGETHER",
      s2KickerGroupPrefix: "03 / AMONG ALL ",
      s1SubtitleSoloAll: "Your entire history in receipts, coffees, and clear tabs.",
      s1SubtitleSoloYear: "Your year in receipts, coffees, and clear tabs.",
      s1SubtitleCoupleAll: "Your entire shared history in receipts, coffees, and clear tabs.",
      s1SubtitleCoupleYear: "Your year in receipts, shared coffees, and clear tabs.",
      s1SubtitleGroupAll: "Your entire shared history in receipts, plans, and clear tabs.",
      s1SubtitleGroupYear: "Your year in receipts, shared plans, and clear tabs.",
      s2LeadSoloAll: "Over all this time, you logged",
      s2LeadSoloYear: "This year you logged",
      s2LeadGroupAll: "Over all this time, you spent together",
      s2LeadGroupYear: "This year you spent together",
      archetypeKickerSolo: "YOUR ARCHETYPE",
      archetypeKickerGroup: "YOUR ARCHETYPE",
      sealTopSolo: "• OFFICIAL •",
      sealTopCouple: "• COUPLE SEAL •",
      sealTopGroup: "• GROUP SEAL •",
      sealBot: "CLEAR TABS",
      sealCanvasTopSolo: "RECEIPT",
      sealCanvasTopCouple: "COUPLE",
      sealCanvasTopGroup: "GROUP",
      sealCanvasOfficial: "OFFICIAL",
      ticketHeaderSolo: "OFFICIAL RECEIPT",
      ticketHeaderCouple: "COUPLE RECEIPT",
      ticketHeaderGroup: "GROUP RECEIPT",
      footerTagSolo: "MADE WITH ♥",
      footerTagCouple: "MADE WITH ♥ · COUPLE",
      footerTagGroup: "MADE WITH ♥ · GROUP",
      canvasWatermarkSolo: "TRICOUNT WRAPPED",
      canvasWatermarkCouple: "TRICOUNT WRAPPED · COUPLE EDITION",
      canvasWatermarkGroup: "TRICOUNT WRAPPED · GROUP EDITION",
      allTimeYearLabel: "ALL",
      defaultTitle: "Your Tricount",
      participantFallback: "Participant",
      paidByPrefix: "PAID BY ",
      categoryFallbackUpper: "OTHER",
      categoryLabelFallback: "Category",
      firstEmptyDate: "The first entry that opened this period.",
      firstEmptyTag: "ARCHIVE #01",
      firstEmptyDesc: "No inaugural entry",
      firstEmptyFootnote: "Once you log your first receipt, it will show up here.",
      firstDefaultDesc: "First expense of the period",
      firstDateAllSoloPrefix: "On ",
      firstDateAllSoloSuffix: ", you started this history.",
      firstDateAllGroupPrefix: "On ",
      firstDateAllGroupSuffix: ", you started this history.",
      firstDateYearPrefix: "On ",
      firstDateYearSuffix: ", the scoreboard opened.",
      dayTagPrefix: "DAY #",
      splitBetweenPrefix: "Split between ",
      splitAmongPrefix: "Split among ",
      firstSoloFootnote: "Your first entry logged in this period.",
      firstGroupFootnote: "An opening receipt that kicked things off.",
      funPrefix: "That could have bought about ",
      funEmptySolo: "Every expense tells your story.",
      funEmptyGroup: "Every expense tells a shared story.",
      badgeTopAmount: "Biggest spend",
      badgeTopCount: "Most times",
      metricTotalPaid: "Total paid",
      metricTimesPaid: "Times paid",
      timeSingular: "time",
      timePlural: "times",
      avgReceiptPrefix: "AVG RECEIPT: ",
      balancePrefix: "BALANCE: ",
      rivalryTaglineFallback: "A nearly synchronized financial team.",
      epicSuspenseAll: "Where did the wallet fly all this time?",
      epicSuspenseYear: "Where did the wallet fly this year?",
      epicRankOne: "RECEIPT #01",
      epicDefaultDesc: "Featured expense",
      epicRunnerDescFallback: "Expense",
      microEmpty: "No micro-expenses",
      microDefaultDesc: "Smallest expense",
      quoteOpen: "“",
      quoteClose: "”",
      classicsHeadingSolo: "Your spending DNA",
      classicsHeadingGroup: "Your spending DNA",
      classicsEmpty: "No categories logged in this period.",
      classicsFootVerb: " takes the crown with ",
      classicsExpenseSingular: "logged expense",
      classicsExpensePlural: "logged expenses",
      classicsTotalSuffix: " total).",
      rhythmKickerAll: "08 / ALL-TIME RHYTHM",
      rhythmKickerYear: "08 / YEAR IN RHYTHM",
      rhythmPeakSuffix: " was unstoppable",
      rhythmHeadingAll: "Month by month",
      rhythmHeadingYear: "Year in rhythm",
      rhythmTooltipRecordPrefix: "RECORD: ",
      rhythmExpenseSingular: "EXPENSE",
      rhythmExpensePlural: "EXPENSES",
      rhythmChartAriaDefault: "Monthly expense chart from January to December",
      rhythmChartAriaSingle: "Monthly expense chart for ",
      rhythmChartAriaFrom: "Monthly expense chart from ",
      rhythmChartAriaTo: " to ",
      rhythmStreakTag: "RECORD STREAK",
      daySingular: "day",
      dayPlural: "days",
      streakExpenseSingular: "consecutive expense",
      streakExpensePlural: "consecutive expenses",
      rhythmWeekdayTag: "STAR DAY",
      rhythmWeekdayAria: "Spending by day of the week",
      rhythmSingleMonthPrefix: "All expenses in this period happened in ",
      rhythmQuietZeroPrefix: "Quietest month: ",
      rhythmQuietZeroMid: " (no expenses) · Among active months, the calmest was ",
      rhythmQuietStdPrefix: "Calmest month of the period: ",
      rhythmQuietStdMid: " with just ",
      calHeadingSolo: "Your activity map",
      calHeadingGroup: "Your activity map",
      calEmpty: "No logged days to display on the calendar.",
      calReadoutPeakPrefix: "TAP A DAY · PEAK: ",
      calReadoutFallback: "TAP ANY COLORED DAY FOR DETAILS.",
      personaKicker: "10 / FINANCIAL PERSONALITY",
      summaryTitleFallback: "Unstoppable Team",
      summarySubtitleFallback: "Clear tabs and a thousand plans together.",
      balanceNotePrefix: "EXPENSE BALANCE: ",
      canvasBalancePrefix: "BALANCE: ",
      moreLowerSuffix: " more",
      moreUpperSuffix: " MORE",
      generatedFallback: "OFFICIAL RECEIPT",
      printerReady: "READY",
      printerPrinting: "PRINTING…",
      shareTextSolo: "My Tricount Wrapped summary",
      shareTextGroup: "Our Tricount Wrapped summary",
      downloadSavedFlash: "Receipt saved!",
      downloadDefaultFallback: "Save receipt PNG",
      shareDefaultFallback: "Share",
      shareSharedFlash: "Shared!",
      shareCopiedFlash: "Copied!",
      shareSavedFlash: "Saved!",
      chapters: [
        "Cover",
        "The first receipt",
        "The grand total",
        "The big showdown",
        "Splurge of the year",
        "The micro-expense",
        "Your spending DNA",
        "Year in rhythm",
        "Daily consistency",
        "Financial personality",
        "The final receipt"
      ],
      allTimeChapters: {
        4: "The biggest splurge",
        7: "Month by month"
      }
    }
  };

  var s7PeakCenterX = null;
  var cachedDownloadDefaultLabel = null;

  /* ------------------------------------------------------------------------
     Theme-Specific Copy, Pluralization & Date Helpers
     ------------------------------------------------------------------------ */

  function getLang(ctx) {
    var raw =
      (ctx && ctx.lang) ||
      (ctx && ctx.meta && ctx.meta.lang) ||
      (document.documentElement && document.documentElement.getAttribute("lang")) ||
      "es";
    return String(raw).trim().toLowerCase() === "en" ? "en" : "es";
  }

  function getCopy(ctx) {
    return COPY[getLang(ctx)];
  }

  function formatNumberLocale(helpers, value, decimals, lang) {
    if (helpers && typeof helpers.formatNumber === "function") {
      return helpers.formatNumber(value, decimals, lang);
    }
    if (helpers && typeof helpers.formatSpanishNumber === "function") {
      return helpers.formatSpanishNumber(value, decimals);
    }
    return String(Math.round(Number(value || 0)));
  }

  function formatCurrencyLocale(helpers, value, symbol, lang) {
    if (helpers && typeof helpers.formatCurrency === "function") {
      return helpers.formatCurrency(value, symbol, lang);
    }
    return String(Number(value || 0).toFixed(2)) + " " + (symbol || "€");
  }

  function formatPctLocale(helpers, value, lang) {
    if (helpers && typeof helpers.formatPct === "function") {
      return helpers.formatPct(value, lang);
    }
    return String(Math.round(Number(value || 0))) + "%";
  }

  function formatTimesCount(count, copy) {
    return count + " " + (count === 1 ? copy.timeSingular : copy.timePlural);
  }

  function formatDaysCount(days, copy) {
    return days + " " + (days === 1 ? copy.daySingular : copy.dayPlural);
  }

  function formatExpenseCount(count, copy) {
    return count + " " + (count === 1 ? copy.rhythmExpenseSingular : copy.rhythmExpensePlural);
  }

  function formatStreakExpenses(count, copy) {
    return count + " " + (count === 1 ? copy.streakExpenseSingular : copy.streakExpensePlural);
  }

  function formatMoreSuffix(extraCount, copy, uppercase) {
    if (extraCount <= 0) {
      return "";
    }
    return " (+" + extraCount + (uppercase ? copy.moreUpperSuffix : copy.moreLowerSuffix) + ")";
  }

  function getParticipantCopy(meta, lang) {
    var safeMeta = meta || {};
    var resolvedLang = String(lang || safeMeta.lang || "es").trim().toLowerCase() === "en" ? "en" : "es";
    var dict = COPY[resolvedLang];
    var participantsList = Array.isArray(safeMeta.participants) ? safeMeta.participants : [];
    var count = participantsList.length;
    if (count === 1) {
      return {
        editionLabel: dict.editionSolo,
        s2Kicker: dict.s2KickerSolo,
        s1Subtitle: safeMeta.is_all_time ? dict.s1SubtitleSoloAll : dict.s1SubtitleSoloYear,
        s2Lead: safeMeta.is_all_time ? dict.s2LeadSoloAll : dict.s2LeadSoloYear,
        archetypeKicker: dict.archetypeKickerSolo,
        sealTop: dict.sealTopSolo,
        sealBot: dict.sealBot,
        sealCanvasTop: dict.sealCanvasTopSolo,
        sealCanvasOfficial: dict.sealCanvasOfficial,
        ticketHeader: dict.ticketHeaderSolo,
        footerTag: dict.footerTagSolo,
        canvasWatermark: dict.canvasWatermarkSolo,
        shareTextBase: dict.shareTextSolo
      };
    }
    if (count === 2) {
      return {
        editionLabel: dict.editionCouple,
        s2Kicker: dict.s2KickerCouple,
        s1Subtitle: safeMeta.is_all_time ? dict.s1SubtitleCoupleAll : dict.s1SubtitleCoupleYear,
        s2Lead: safeMeta.is_all_time ? dict.s2LeadGroupAll : dict.s2LeadGroupYear,
        archetypeKicker: dict.archetypeKickerGroup,
        sealTop: dict.sealTopCouple,
        sealBot: dict.sealBot,
        sealCanvasTop: dict.sealCanvasTopCouple,
        sealCanvasOfficial: dict.sealCanvasOfficial,
        ticketHeader: dict.ticketHeaderCouple,
        footerTag: dict.footerTagCouple,
        canvasWatermark: dict.canvasWatermarkCouple,
        shareTextBase: dict.shareTextGroup
      };
    }
    return {
      editionLabel: count > 2 ? dict.editionGroup + " (" + count + ")" : dict.editionGroup,
      s2Kicker: count > 2 ? dict.s2KickerGroupPrefix + count : dict.s2KickerGroup,
      s1Subtitle: safeMeta.is_all_time ? dict.s1SubtitleGroupAll : dict.s1SubtitleGroupYear,
      s2Lead: safeMeta.is_all_time ? dict.s2LeadGroupAll : dict.s2LeadGroupYear,
      archetypeKicker: dict.archetypeKickerGroup,
      sealTop: dict.sealTopGroup,
      sealBot: dict.sealBot,
      sealCanvasTop: dict.sealCanvasTopGroup,
      sealCanvasOfficial: dict.sealCanvasOfficial,
      ticketHeader: dict.ticketHeaderGroup,
      footerTag: dict.footerTagGroup,
      canvasWatermark: dict.canvasWatermarkGroup,
      shareTextBase: dict.shareTextGroup
    };
  }

  function getShortWeekday(isoDate, lang) {
    if (!isoDate) {
      return "";
    }
    var match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(isoDate));
    if (!match) {
      return "";
    }
    var dt = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
    if (isNaN(dt.getTime())) {
      return "";
    }
    var table = SHORT_WEEKDAYS[lang === "en" ? "en" : "es"];
    return table[dt.getDay()] || "";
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
    if (!svgHost || !svgHost.classList.contains("is-scrollable") || s7PeakCenterX == null) {
      return;
    }
    var viewW = svgHost.clientWidth;
    if (viewW > 0) {
      svgHost.scrollLeft = Math.max(0, Math.round(s7PeakCenterX - viewW / 2));
    }
  }

  /* ------------------------------------------------------------------------
     Slide 1 (LIGHT): Editorial Cover
     ------------------------------------------------------------------------ */

  function renderSlide1Cover(ctx) {
    var meta = ctx.meta;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var periodEl = document.getElementById("s1-period");
    var editionEl = document.getElementById("s1-edition");
    var yearEl = document.getElementById("s1-year");
    var titleEl = document.getElementById("s1-title");
    var participantsEl = document.getElementById("s1-participants");
    var subtitleEl = document.getElementById("s1-subtitle");
    var copy = getParticipantCopy(meta, lang);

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
        yearEl.textContent = dict.allTimeYearLabel;
      } else {
        yearEl.textContent = String(meta.period_label || "2026");
      }
    }
    if (titleEl) {
      titleEl.textContent = meta.title || dict.defaultTitle;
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

  function animateSlide1CoverGsap(ctx) {
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
    if (!gsapLib) {
      return;
    }

    var slideEl = ctx.slides[0];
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

    if (ctx.helpers.isReducedMotion()) {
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
          ease: ctx.eases.editorial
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
          ease: ctx.eases.editorial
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
          ease: ctx.eases.editorial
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
      var yearSplit = ctx.player.registerSplit(yearEl, {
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
            ease: ctx.eases.stamp
          },
          0.14
        );
      } else {
        tl.from(yearEl, { y: 24, opacity: 0, duration: 0.55, ease: ctx.eases.stamp }, 0.14);
      }
    }

    if (titleEl) {
      var titleSplit = ctx.player.registerSplit(titleEl, {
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
            ease: ctx.eases.editorial
          },
          0.36
        );
      } else {
        tl.from(titleEl, { y: 18, opacity: 0, duration: 0.48, ease: ctx.eases.editorial }, 0.36);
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
          ease: ctx.eases.stamp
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
          ease: ctx.eases.editorial
        },
        0.72
      );
    }

    if (subtitleEl) {
      var subSplit = ctx.player.registerSplit(subtitleEl, {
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
            ease: ctx.eases.editorial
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
          ease: ctx.eases.editorial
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
      ctx.player.trackSubAnimation(arrowTween);
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Slide 2 (DARK): The First Expense — Archival Typewriter Proof Slip
     ------------------------------------------------------------------------ */

  function renderSlideFirstExpense(ctx) {
    var first = ctx.firstExpense || null;
    var meta = ctx.meta || {};
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var participants = Array.isArray(meta.participants) ? meta.participants : [];
    var isSolo = participants.length <= 1;
    var symbol = meta.currency_symbol || "€";

    var dateEl = document.getElementById("s-first-date");
    var dayTagEl = document.getElementById("s-first-day-tag");
    var typedEl = document.getElementById("s-first-typed");
    var amountEl = document.getElementById("s-first-amount");
    var payerEl = document.getElementById("s-first-payer");
    var catEl = document.getElementById("s-first-category");
    var splitEl = document.getElementById("s-first-split-note");

    if (!first) {
      if (dateEl) {
        dateEl.textContent = dict.firstEmptyDate;
      }
      if (dayTagEl) {
        dayTagEl.textContent = dict.firstEmptyTag;
      }
      if (typedEl) {
        typedEl.textContent = dict.firstEmptyDesc;
      }
      if (amountEl) {
        amountEl.textContent = formatCurrencyLocale(helpers, 0, symbol, lang);
      }
      if (payerEl) {
        payerEl.textContent = "";
        payerEl.classList.add("is-hidden");
      }
      if (catEl) {
        catEl.textContent = "";
        catEl.classList.add("is-hidden");
      }
      if (splitEl) {
        splitEl.textContent = dict.firstEmptyFootnote;
      }
      return;
    }

    if (dateEl) {
      var longDate = first.date_long_formatted || first.date_formatted || first.date || "";
      if (meta.is_all_time) {
        dateEl.textContent = isSolo
          ? dict.firstDateAllSoloPrefix + longDate + dict.firstDateAllSoloSuffix
          : dict.firstDateAllGroupPrefix + longDate + dict.firstDateAllGroupSuffix;
      } else {
        dateEl.textContent = dict.firstDateYearPrefix + longDate + dict.firstDateYearSuffix;
      }
    }
    if (dayTagEl) {
      var weekday = getShortWeekday(first.date, lang);
      var dayNum = Number(first.days_into_year || 1);
      dayTagEl.textContent = (weekday ? weekday + " · " : "") + dict.dayTagPrefix + String(dayNum);
    }
    if (typedEl) {
      typedEl.textContent = first.description || dict.firstDefaultDesc;
    }
    if (amountEl) {
      amountEl.textContent =
        first.amount_formatted || formatCurrencyLocale(helpers, first.amount || 0, symbol, lang);
    }
    if (payerEl) {
      payerEl.classList.remove("is-hidden");
      payerEl.textContent = dict.paidByPrefix + (first.payer_name || dict.participantFallback.toUpperCase());
    }
    if (catEl) {
      catEl.classList.remove("is-hidden");
      catEl.textContent = first.category || dict.categoryFallbackUpper;
    }
    if (splitEl) {
      if (Array.isArray(first.participants) && first.participants.length >= 2) {
        var splitPrefix =
          first.participants.length === 2 ? dict.splitBetweenPrefix : dict.splitAmongPrefix;
        splitEl.textContent = splitPrefix + helpers.joinParticipants(first.participants, lang) + ".";
      } else if (isSolo) {
        splitEl.textContent = dict.firstSoloFootnote;
      } else {
        splitEl.textContent = dict.firstGroupFootnote;
      }
    }
  }

  function animateSlideFirstExpense(ctx) {
    var slideEl = ctx.slides[1];
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
    var dict = getCopy(ctx);
    var typedEl = document.getElementById("s-first-typed");
    var cursorEl = document.getElementById("s-first-cursor");
    var text =
      (ctx.firstExpense && ctx.firstExpense.description) ||
      (ctx.firstExpense ? dict.firstDefaultDesc : dict.firstEmptyDesc);

    if (!slideEl) {
      return;
    }

    if (!gsapLib) {
      if (ctx.patterns && typeof ctx.patterns.typewrite === "function") {
        ctx.patterns.typewrite(typedEl, {
          text: text,
          cursorEl: cursorEl,
          delayMs: 360,
          targetDurationMs: 1450,
          sound: true,
          soundEvery: 2
        });
      }
      return;
    }

    var inkPath = slideEl.querySelector(".art-first-lines .ink-draw-path");
    var marks = slideEl.querySelector(".art-first-marks");
    var kickerEl = document.getElementById("s-first-kicker");
    var headingEl = document.getElementById("s-first-heading");
    var dateEl = document.getElementById("s-first-date");
    var cardEl = document.getElementById("s-first-card");
    var stampEl = slideEl.querySelector(".first-slip-stamp");
    var ledgerEl = slideEl.querySelector(".first-slip-ledger");
    var footnoteEl = slideEl.querySelector(".first-footnote");

    gsapLib.set(
      [inkPath, marks, kickerEl, headingEl, dateEl, cardEl, stampEl, ledgerEl, footnoteEl],
      { clearProps: "all" }
    );

    if (ctx.helpers.isReducedMotion()) {
      if (ctx.patterns && typeof ctx.patterns.typewrite === "function") {
        ctx.patterns.typewrite(typedEl, {
          text: text,
          cursorEl: cursorEl,
          sound: false
        });
      }
      return;
    }

    var tl = gsapLib.timeline();

    if (inkPath && DrawSVG) {
      tl.fromTo(
        inkPath,
        { drawSVG: "0%" },
        { drawSVG: "100%", duration: 1.15, ease: "power2.inOut" },
        0.02
      );
    }

    if (marks) {
      tl.from(
        marks,
        { opacity: 0, scale: 0.5, transformOrigin: "50% 50%", duration: 0.44, ease: "back.out(2)" },
        0.08
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: ctx.eases.editorial },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = ctx.player.registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: ctx.eases.editorial },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: ctx.eases.editorial }, 0.1);
      }
    }

    if (dateEl) {
      tl.from(dateEl, { y: 10, opacity: 0, duration: 0.4, ease: ctx.eases.editorial }, 0.2);
    }

    if (cardEl) {
      tl.from(
        cardEl,
        { y: 24, scale: 0.94, rotation: -1.1, opacity: 0, duration: 0.5, ease: ctx.eases.cardPop },
        0.24
      );
    }

    if (stampEl) {
      tl.from(
        stampEl,
        { scale: 1.55, rotation: -8, opacity: 0, duration: 0.38, ease: ctx.eases.stamp },
        0.38
      );
    }

    if (ctx.patterns && typeof ctx.patterns.typewrite === "function") {
      ctx.patterns.typewrite(typedEl, {
        text: text,
        cursorEl: cursorEl,
        targetDurationMs: 1450,
        sound: true,
        soundEvery: 2,
        timeline: tl,
        position: 0.46
      });
    }

    if (ledgerEl) {
      tl.from(ledgerEl, { y: 12, opacity: 0, duration: 0.44, ease: ctx.eases.editorial }, 0.56);
    }

    if (footnoteEl) {
      tl.from(footnoteEl, { y: 12, opacity: 0, duration: 0.42, ease: ctx.eases.editorial }, 0.78);
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Slide 3 (DARK): The Grand Total
     ------------------------------------------------------------------------ */

  function renderSlide2Totals(ctx) {
    var totals = ctx.totals;
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var symbol = ctx.meta.currency_symbol || "€";
    var isSolo = Array.isArray(ctx.meta.participants) && ctx.meta.participants.length <= 1;
    var kickerEl = document.getElementById("s2-kicker");
    var leadEl = document.getElementById("s2-lead");
    var counterEl = document.getElementById("s2-counter");
    var countEl = document.getElementById("s2-count");
    var avgEl = document.getElementById("s2-avg");
    var funPillEl = document.getElementById("s2-fun-pill");
    var copy = getParticipantCopy(ctx.meta, lang);

    if (kickerEl) {
      kickerEl.textContent = copy.s2Kicker;
    }
    if (leadEl) {
      leadEl.textContent = copy.s2Lead;
    }
    if (counterEl) {
      counterEl.textContent =
        totals.total_spent_formatted ||
        formatCurrencyLocale(helpers, totals.total_spent || 0, symbol, lang);
    }
    if (countEl) {
      countEl.textContent = formatNumberLocale(helpers, totals.expense_count || 0, 0, lang);
    }
    if (avgEl) {
      avgEl.textContent =
        totals.average_ticket_formatted ||
        formatCurrencyLocale(helpers, totals.average_ticket || 0, symbol, lang);
    }
    if (funPillEl) {
      funPillEl.innerHTML = "";
      var fun = totals.fun_comparison;
      if (fun && fun.label) {
        funPillEl.appendChild(document.createTextNode(dict.funPrefix));
        var strong = document.createElement("strong");
        strong.className = "tabular-nums";
        strong.textContent = formatNumberLocale(helpers, fun.count || 0, 0, lang) + " " + fun.label;
        funPillEl.appendChild(strong);
        funPillEl.appendChild(document.createTextNode("."));
      } else {
        funPillEl.textContent = isSolo ? dict.funEmptySolo : dict.funEmptyGroup;
      }
    }
  }

  function animateSlide2TotalsGsap(ctx) {
    var slideEl = ctx.slides[2];
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
    var helpers = ctx.helpers;
    var totals = ctx.totals;
    var lang = getLang(ctx);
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
    var symbol = ctx.meta.currency_symbol || "€";

    gsapLib.set(
      [kickerEl, leadEl, counterBlock, counterEl, ledgerPair, footnote, footnoteMark, funPillEl],
      { clearProps: "all" }
    );
    gsapLib.set(arcsTr, { clearProps: "all" });
    gsapLib.set(arcsBl, { clearProps: "all" });
    gsapLib.set(ledgerCells, { clearProps: "all" });

    var targetTotal = Number(totals.total_spent || 0);
    var finalTotalFormatted =
      totals.total_spent_formatted || formatCurrencyLocale(helpers, targetTotal, symbol, lang);
    var targetCount = Number(totals.expense_count || 0);
    var targetAvg = Number(totals.average_ticket || 0);
    var finalAvgFormatted =
      totals.average_ticket_formatted || formatCurrencyLocale(helpers, targetAvg, symbol, lang);

    if (helpers.isReducedMotion()) {
      if (counterEl) {
        counterEl.textContent = finalTotalFormatted;
      }
      if (countEl) {
        countEl.textContent = formatNumberLocale(helpers, targetCount, 0, lang);
      }
      if (avgEl) {
        avgEl.textContent = finalAvgFormatted;
      }
      return;
    }

    if (counterEl) {
      counterEl.textContent = formatCurrencyLocale(helpers, 0, symbol, lang);
    }
    if (countEl) {
      countEl.textContent = "0";
    }
    if (avgEl) {
      avgEl.textContent = formatCurrencyLocale(helpers, 0, symbol, lang);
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
        tl.from(
          arcsTr,
          { scale: 0.65, opacity: 0, duration: 0.7, stagger: 0.06, ease: ctx.eases.editorial },
          0
        );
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
        tl.from(
          arcsBl,
          { scale: 0.65, opacity: 0, duration: 0.7, stagger: 0.06, ease: ctx.eases.editorial },
          0.12
        );
      }
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.42, ease: ctx.eases.editorial },
        0.04
      );
    }

    if (leadEl) {
      var leadSplit = ctx.player.registerSplit(leadEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (leadSplit && leadSplit.words.length) {
        tl.from(
          leadSplit.words,
          { yPercent: 115, opacity: 0, duration: 0.48, stagger: 0.05, ease: ctx.eases.editorial },
          0.1
        );
      } else {
        tl.from(leadEl, { y: 14, opacity: 0, duration: 0.44, ease: ctx.eases.editorial }, 0.1);
      }
    }

    if (counterBlock) {
      tl.from(
        counterBlock,
        { y: 22, scale: 0.92, opacity: 0, duration: 0.52, ease: ctx.eases.cardPop },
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
          ease: ctx.eases.editorial,
          onUpdate: function () {
            counterEl.textContent = formatCurrencyLocale(helpers, totalProxy.val, symbol, lang);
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
      tl.call(
        function () {
          if (ctx && ctx.audio && !helpers.isReducedMotion()) {
            ctx.audio.playCue("sparkle");
          }
        },
        null,
        1.24
      );
    }

    if (ledgerPair) {
      tl.from(
        ledgerPair,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.48, ease: ctx.eases.editorial },
        0.38
      );
    }

    if (ledgerCells.length) {
      tl.from(
        ledgerCells,
        { y: 14, opacity: 0, duration: 0.44, stagger: 0.1, ease: ctx.eases.editorial },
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
          ease: ctx.eases.editorial,
          onUpdate: function () {
            countEl.textContent = formatNumberLocale(helpers, Math.round(countProxy.val), 0, lang);
          },
          onComplete: function () {
            countEl.textContent = formatNumberLocale(helpers, targetCount, 0, lang);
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
          ease: ctx.eases.editorial,
          onUpdate: function () {
            avgEl.textContent = formatCurrencyLocale(helpers, avgProxy.val, symbol, lang);
          },
          onComplete: function () {
            avgEl.textContent = finalAvgFormatted;
          }
        },
        0.56
      );
    }

    if (footnote) {
      tl.from(footnote, { y: 14, opacity: 0, duration: 0.48, ease: ctx.eases.editorial }, 0.72);
    }
    if (footnoteMark) {
      tl.from(
        footnoteMark,
        { scale: 0, rotation: -120, opacity: 0, duration: 0.46, ease: "back.out(2.2)" },
        0.76
      );
    }

    ctx.player.setActiveTimeline(tl);
  }

  function animateSlide2Totals(ctx) {
    if (ctx.gsap) {
      animateSlide2TotalsGsap(ctx);
      return;
    }

    var helpers = ctx.helpers;
    var totals = ctx.totals;
    var lang = getLang(ctx);
    var counterEl = document.getElementById("s2-counter");
    var countEl = document.getElementById("s2-count");
    var avgEl = document.getElementById("s2-avg");
    var symbol = ctx.meta.currency_symbol || "€";

    if (counterEl) {
      var targetTotal = Number(totals.total_spent || 0);
      var finalTotalFormatted =
        totals.total_spent_formatted || formatCurrencyLocale(helpers, targetTotal, symbol, lang);
      ctx.player.animateValue({
        from: 0,
        to: targetTotal,
        durationMs: 1050,
        delayMs: 140,
        onUpdate: function (val) {
          counterEl.textContent = formatCurrencyLocale(helpers, val, symbol, lang);
        },
        onDone: function () {
          counterEl.textContent = finalTotalFormatted;
          ctx.player.triggerBump(counterEl);
          if (ctx && ctx.audio && !helpers.isReducedMotion()) {
            ctx.audio.playCue("sparkle");
          }
        }
      });
    }

    if (countEl) {
      var targetCount = Number(totals.expense_count || 0);
      ctx.player.animateValue({
        from: 0,
        to: targetCount,
        durationMs: 700,
        delayMs: 320,
        onUpdate: function (val) {
          countEl.textContent = formatNumberLocale(helpers, Math.round(val), 0, lang);
        },
        onDone: function () {
          countEl.textContent = formatNumberLocale(helpers, targetCount, 0, lang);
        }
      });
    }

    if (avgEl) {
      var targetAvg = Number(totals.average_ticket || 0);
      var finalAvgFormatted =
        totals.average_ticket_formatted || formatCurrencyLocale(helpers, targetAvg, symbol, lang);
      ctx.player.animateValue({
        from: 0,
        to: targetAvg,
        durationMs: 800,
        delayMs: 420,
        onUpdate: function (val) {
          avgEl.textContent = formatCurrencyLocale(helpers, val, symbol, lang);
        },
        onDone: function () {
          avgEl.textContent = finalAvgFormatted;
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     Slide 3 (LIGHT): The Balance / Rivalry
     ------------------------------------------------------------------------ */

  function renderSlide3Rivalry(ctx) {
    var rivalry = ctx.rivalry;
    var balances = ctx.balances;
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var symbol = ctx.meta.currency_symbol || "€";
    var zeroFormatted = formatCurrencyLocale(helpers, 0, symbol, lang);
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
      nameEl.textContent = payer.name || dict.participantFallback;
      nameGroup.appendChild(nameEl);

      var badges = document.createElement("div");
      badges.className = "payer-badges";

      var isTopAmount =
        rivalry.top_by_amount_id && payer.id
          ? payer.id === rivalry.top_by_amount_id
          : Boolean(rivalry.top_by_amount_name && payer.name === rivalry.top_by_amount_name);
      var isTopCount =
        rivalry.top_by_count_id && payer.id
          ? payer.id === rivalry.top_by_count_id
          : Boolean(rivalry.top_by_count_name && payer.name === rivalry.top_by_count_name);

      if (isTopAmount) {
        var bAmt = document.createElement("span");
        bAmt.className = "payer-stamp stamp-amount";
        bAmt.textContent = dict.badgeTopAmount;
        badges.appendChild(bAmt);
      }
      if (isTopCount) {
        var bCnt = document.createElement("span");
        bCnt.className = "payer-stamp stamp-count";
        bCnt.textContent = dict.badgeTopCount;
        badges.appendChild(bCnt);
      }
      nameGroup.appendChild(badges);

      var heroPct = document.createElement("span");
      heroPct.className = "payer-hero-pct tabular-nums js-payer-hero-pct";
      heroPct.setAttribute("data-target-pct", String(Number(payer.total_pct || 0)));
      heroPct.setAttribute("data-final-text", formatPctLocale(helpers, payer.total_pct, lang));
      heroPct.textContent = formatPctLocale(helpers, payer.total_pct, lang);

      top.appendChild(nameGroup);
      top.appendChild(heroPct);
      card.appendChild(top);

      /* Total amount bar */
      var amtMetric = document.createElement("div");
      amtMetric.className = "payer-metric";
      var amtHead = document.createElement("div");
      amtHead.className = "payer-metric-head";
      var amtLabel = document.createElement("span");
      amtLabel.textContent = dict.metricTotalPaid;
      var amtStrong = document.createElement("strong");
      amtStrong.className = "tabular-nums js-payer-amount";
      amtStrong.setAttribute("data-target-total", String(Number(payer.total || 0)));
      amtStrong.setAttribute("data-final-text", payer.total_formatted || zeroFormatted);
      amtStrong.textContent = payer.total_formatted || zeroFormatted;
      amtHead.appendChild(amtLabel);
      amtHead.appendChild(amtStrong);

      var amtTrack = document.createElement("div");
      amtTrack.className = "meter-track";
      var amtFill = document.createElement("div");
      amtFill.className = "meter-fill meter-fill-amount";
      var amtWidth =
        Number(payer.total_pct || 0) > 0
          ? Math.max(4, Math.min(100, Number(payer.total_pct || 0)))
          : 0;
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
      cntLabel.textContent = dict.metricTimesPaid;
      var cntStrong = document.createElement("strong");
      cntStrong.className = "tabular-nums js-payer-count";
      var countNum = Number(payer.count || 0);
      var countFinalText =
        formatTimesCount(countNum, dict) + " · " + formatPctLocale(helpers, payer.count_pct, lang);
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
      var cntWidth =
        Number(payer.count_pct || 0) > 0
          ? Math.max(4, Math.min(100, Number(payer.count_pct || 0)))
          : 0;
      cntFill.setAttribute("data-target-width", cntWidth + "%");
      cntFill.style.width = "0%";
      cntTrack.appendChild(cntFill);

      cntMetric.appendChild(cntHead);
      cntMetric.appendChild(cntTrack);
      card.appendChild(cntMetric);

      var avgLine = document.createElement("div");
      avgLine.className = "payer-avg tabular-nums";
      var avgSpan = document.createElement("span");
      avgSpan.textContent = dict.avgReceiptPrefix + (payer.avg_ticket_formatted || zeroFormatted);
      avgLine.appendChild(avgSpan);

      var pBal = payer.id ? balanceById[payer.id] : null;
      if (pBal) {
        var netNum = Number(pBal.net_balance || 0);
        var balSpan = document.createElement("span");
        balSpan.className =
          "payer-balance-chip" +
          (netNum > 0 ? " is-positive" : netNum < 0 ? " is-negative" : "");
        balSpan.textContent = dict.balancePrefix + (pBal.net_balance_formatted || zeroFormatted);
        avgLine.appendChild(balSpan);
      }

      card.appendChild(avgLine);
      payersHost.appendChild(card);
    });

    if (taglineEl) {
      taglineEl.textContent = rivalry.tagline || dict.rivalryTaglineFallback;
    }
  }

  function revealSlide3Results(ctx, instant) {
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var suspenseEl = document.getElementById("s3-suspense");
    var revealEl = document.getElementById("s3-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    suspenseEl.classList.add("is-done");
    suspenseEl.setAttribute("aria-hidden", "true");
    revealEl.classList.add("is-visible");
    revealEl.setAttribute("aria-hidden", "false");

    if (ctx && ctx.audio) {
      ctx.audio.setEnergy(3);
      if (!instant && !helpers.isReducedMotion()) {
        ctx.audio.playCue("impact");
      }
    }

    var fills = Array.prototype.slice.call(revealEl.querySelectorAll(".meter-fill"));
    var pctLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-hero-pct"));
    var amtLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-amount"));
    var cntLabels = Array.prototype.slice.call(revealEl.querySelectorAll(".js-payer-count"));
    var symbol = ctx.meta.currency_symbol || "€";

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

    ctx.player.trackRaf(
      requestAnimationFrame(function () {
        ctx.player.trackRaf(
          requestAnimationFrame(function () {
            fills.forEach(function (fill) {
              fill.style.width = fill.getAttribute("data-target-width") || "0%";
            });
          })
        );
      })
    );

    pctLabels.forEach(function (el, idx) {
      var targetPct = Number(el.getAttribute("data-target-pct") || 0);
      var finalText = el.getAttribute("data-final-text") || "";
      ctx.player.animateValue({
        from: 0,
        to: targetPct,
        durationMs: 650,
        delayMs: 60 + idx * 140,
        onUpdate: function (val) {
          el.textContent = formatPctLocale(helpers, val, lang);
        },
        onDone: function () {
          el.textContent = finalText;
        }
      });
    });

    amtLabels.forEach(function (el, idx) {
      var targetTotal = Number(el.getAttribute("data-target-total") || 0);
      var finalText = el.getAttribute("data-final-text") || "";
      ctx.player.animateValue({
        from: 0,
        to: targetTotal,
        durationMs: 650,
        delayMs: 80 + idx * 140,
        onUpdate: function (val) {
          el.textContent = formatCurrencyLocale(helpers, val, symbol, lang);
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
      ctx.player.animateValue({
        from: 0,
        to: 1,
        durationMs: 650,
        delayMs: 120 + idx * 140,
        onUpdate: function (ratio) {
          var currentCount = Math.round(targetCount * ratio);
          el.textContent =
            formatTimesCount(currentCount, dict) +
            " · " +
            formatPctLocale(helpers, targetPct * ratio, lang);
        },
        onDone: function () {
          el.textContent = finalText;
        }
      });
    });
  }

  function startSlide3SuspenseGsap(ctx) {
    var slideEl = ctx.slides[3];
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var suspenseEl = document.getElementById("s3-suspense");
    var revealEl = document.getElementById("s3-reveal");
    if (!slideEl || !suspenseEl || !revealEl || !gsapLib) {
      return;
    }

    var inkPath = slideEl.querySelector(".art-rivalry-lines .ink-draw-path");
    var crosshairs = slideEl.querySelector(".art-rivalry-lines g");
    var kickerEl = slideEl.querySelector(".slide-kicker");
    var headingEl = slideEl.querySelector(".slide-heading");
    var suspenseCard = suspenseEl.querySelector(".proof-suspense-card");
    var printerDots = suspenseEl.querySelectorAll(".printer-dots span");
    var payerCards = Array.prototype.slice.call(revealEl.querySelectorAll(".payer-card"));
    var taglineEl = document.getElementById("s3-tagline");
    var symbol = ctx.meta.currency_symbol || "€";

    gsapLib.set(
      [inkPath, crosshairs, kickerEl, headingEl, suspenseCard, taglineEl],
      { clearProps: "all" }
    );
    gsapLib.set(printerDots, { clearProps: "all" });
    gsapLib.set(payerCards, { clearProps: "all" });
    gsapLib.set(revealEl.querySelectorAll(".payer-stamp, .js-payer-hero-pct, .meter-fill"), {
      clearProps: "all"
    });

    if (helpers.isReducedMotion()) {
      revealSlide3Results(ctx, true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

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
        pctEl.textContent = formatPctLocale(helpers, 0, lang);
      }
      if (amtEl) {
        amtEl.textContent = formatCurrencyLocale(helpers, 0, symbol, lang);
      }
      if (cntEl) {
        cntEl.textContent = formatTimesCount(0, dict) + " · " + formatPctLocale(helpers, 0, lang);
      }
    });

    if (ctx && ctx.audio) {
      ctx.audio.playCue("riser", { duration: 1.45 });
    }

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
          ease: ctx.eases.editorial
        },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = ctx.player.registerSplit(headingEl, {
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
            ease: ctx.eases.editorial
          },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: ctx.eases.editorial }, 0.1);
      }
    }

    // Beat 2: Tactile proof suspense card & timeline-synced printer dots.
    if (suspenseCard) {
      tl.fromTo(
        suspenseCard,
        { opacity: 0, y: 24, scale: 0.91, rotation: -1.6 },
        { opacity: 1, y: 0, scale: 1, rotation: 0, duration: 0.48, ease: ctx.eases.cardPop },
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
        if (ctx && ctx.audio) {
          ctx.audio.setEnergy(3);
          if (!helpers.isReducedMotion()) {
            ctx.audio.playCue("impact");
          }
        }
      },
      null,
      "reveal"
    );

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
          ease: ctx.eases.cardPop
        },
        cardPos
      );

      if (amtFill) {
        var targetAmtW = amtFill.getAttribute("data-target-width") || "0%";
        tl.fromTo(
          amtFill,
          { width: "0%" },
          { width: targetAmtW, duration: 0.78, ease: ctx.eases.editorial },
          "reveal+=" + (cardOffset + 0.12).toFixed(2)
        );
      }

      if (cntFill) {
        var targetCntW = cntFill.getAttribute("data-target-width") || "0%";
        tl.fromTo(
          cntFill,
          { width: "0%" },
          { width: targetCntW, duration: 0.72, ease: ctx.eases.editorial },
          "reveal+=" + (cardOffset + 0.2).toFixed(2)
        );
      }

      if (pctEl) {
        var targetPct = Number(pctEl.getAttribute("data-target-pct") || 0);
        var finalPctText =
          pctEl.getAttribute("data-final-text") || formatPctLocale(helpers, targetPct, lang);
        var pctProxy = { val: 0 };
        tl.to(
          pctProxy,
          {
            val: targetPct,
            duration: 0.74,
            ease: ctx.eases.editorial,
            onUpdate: function () {
              pctEl.textContent = formatPctLocale(helpers, pctProxy.val, lang);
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
        var finalAmtText =
          amtEl.getAttribute("data-final-text") ||
          formatCurrencyLocale(helpers, targetTotal, symbol, lang);
        var amtProxy = { val: 0 };
        tl.to(
          amtProxy,
          {
            val: targetTotal,
            duration: 0.74,
            ease: ctx.eases.editorial,
            onUpdate: function () {
              amtEl.textContent = formatCurrencyLocale(helpers, amtProxy.val, symbol, lang);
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
            ease: ctx.eases.editorial,
            onUpdate: function () {
              var currentCount = Math.round(targetCount * cntProxy.ratio);
              cntEl.textContent =
                formatTimesCount(currentCount, dict) +
                " · " +
                formatPctLocale(helpers, targetCountPct * cntProxy.ratio, lang);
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
            ease: ctx.eases.stamp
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
        { y: 0, opacity: 1, clipPath: "inset(0 0 0% 0)", duration: 0.46, ease: ctx.eases.editorial },
        "reveal+=" + taglineOffset.toFixed(2)
      );
    }

    ctx.player.setActiveTimeline(tl);
  }

  function startSlide3Suspense(ctx) {
    var suspenseEl = document.getElementById("s3-suspense");
    var revealEl = document.getElementById("s3-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    if (ctx.gsap) {
      startSlide3SuspenseGsap(ctx);
      return;
    }

    if (ctx.helpers.isReducedMotion()) {
      revealSlide3Results(ctx, true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    if (ctx && ctx.audio) {
      ctx.audio.playCue("riser", { duration: 1.45 });
    }

    ctx.player.scheduleTimeout(function () {
      revealSlide3Results(ctx, false);
    }, RIVALRY_SUSPENSE_MS);
  }

  /* ------------------------------------------------------------------------
     Slide 4 (DARK): The Biggest Splurge (Hero Card + Runner-Ups #2 & #3)
     ------------------------------------------------------------------------ */

  function renderSlide4Epic(ctx) {
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var symbol = (ctx.meta && ctx.meta.currency_symbol) || "€";
    var zeroFormatted = formatCurrencyLocale(ctx.helpers, 0, symbol, lang);
    var suspenseCopyEl = document.getElementById("s4-suspense-copy");
    var heroHost = document.getElementById("s4-hero-card");
    var runnersHost = document.getElementById("s4-runners");
    var top3 = ctx.epicExpenses.slice(0, 3);

    if (suspenseCopyEl) {
      suspenseCopyEl.textContent = ctx.meta.is_all_time
        ? dict.epicSuspenseAll
        : dict.epicSuspenseYear;
    }

    if (heroHost) {
      heroHost.innerHTML = "";
      var winner = top3[0] || null;
      if (winner) {
        var topRow = document.createElement("div");
        topRow.className = "epic-hero-top";

        var rankSpan = document.createElement("span");
        rankSpan.className = "epic-hero-rank";
        rankSpan.textContent = dict.epicRankOne;

        var dateSpan = document.createElement("span");
        dateSpan.textContent = (winner.date_formatted || winner.date || "").toUpperCase();

        topRow.appendChild(rankSpan);
        topRow.appendChild(dateSpan);

        var amtEl = document.createElement("div");
        amtEl.className = "epic-hero-amount tabular-nums js-epic-winner-amount";
        amtEl.setAttribute("data-target-amount", String(Number(winner.amount || 0)));
        amtEl.setAttribute("data-final-text", winner.amount_formatted || zeroFormatted);
        amtEl.textContent = winner.amount_formatted || zeroFormatted;

        var descEl = document.createElement("div");
        descEl.className = "epic-hero-desc";
        descEl.textContent = winner.description || dict.epicDefaultDesc;

        var metaEl = document.createElement("div");
        metaEl.className = "epic-hero-meta";
        metaEl.textContent = dict.paidByPrefix + (winner.payer_name || dict.participantFallback.toUpperCase());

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
        li.style.setProperty("--pod-delay", 240 + idx * 120 + "ms");

        var left = document.createElement("div");
        left.className = "runner-left";

        var num = document.createElement("span");
        num.className = "runner-num";
        num.textContent = "0" + (item.rank || idx + 2);

        var info = document.createElement("div");
        info.className = "runner-info";

        var desc = document.createElement("span");
        desc.className = "runner-desc";
        desc.textContent = item.description || dict.epicRunnerDescFallback;

        var mLine = document.createElement("span");
        mLine.className = "runner-meta";
        mLine.textContent = (item.date_formatted || item.date || "") + " · " + (item.payer_name || "");

        info.appendChild(desc);
        info.appendChild(mLine);
        left.appendChild(num);
        left.appendChild(info);

        var amt = document.createElement("span");
        amt.className = "runner-amount tabular-nums";
        amt.textContent = item.amount_formatted || zeroFormatted;

        li.appendChild(left);
        li.appendChild(amt);
        runnersHost.appendChild(li);
      });
    }
  }

  function revealSlide4Epic(ctx, instant) {
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var suspenseEl = document.getElementById("s4-suspense");
    var revealEl = document.getElementById("s4-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    suspenseEl.classList.add("is-done");
    suspenseEl.setAttribute("aria-hidden", "true");
    revealEl.classList.add("is-visible");
    revealEl.setAttribute("aria-hidden", "false");

    if (ctx && ctx.audio) {
      ctx.audio.setEnergy(4);
      if (!instant && !helpers.isReducedMotion()) {
        ctx.audio.playCue("impact");
      }
    }

    var winnerAmountEl = revealEl.querySelector(".js-epic-winner-amount");
    if (!winnerAmountEl) {
      return;
    }

    var targetAmt = Number(winnerAmountEl.getAttribute("data-target-amount") || 0);
    var finalText = winnerAmountEl.getAttribute("data-final-text") || winnerAmountEl.textContent;
    var symbol = ctx.meta.currency_symbol || "€";

    if (instant || !isFinite(targetAmt) || targetAmt <= 0) {
      winnerAmountEl.textContent = finalText;
      return;
    }

    ctx.player.animateValue({
      from: 0,
      to: targetAmt,
      durationMs: 680,
      delayMs: 120,
      onUpdate: function (val) {
        winnerAmountEl.textContent = formatCurrencyLocale(helpers, val, symbol, lang);
      },
      onDone: function () {
        winnerAmountEl.textContent = finalText;
        ctx.player.triggerBump(winnerAmountEl);
      }
    });
  }

  function startSlide4SuspenseGsap(ctx) {
    var slideEl = ctx.slides[4];
    var gsapLib = ctx.gsap;
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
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
    var symbol = ctx.meta.currency_symbol || "€";

    gsapLib.set(
      [kickerEl, headingEl, suspenseCard, heroCard, rankBadge, winnerAmountEl, heroDesc, heroMeta],
      { clearProps: "all" }
    );
    gsapLib.set(stripes, { clearProps: "all" });
    gsapLib.set(printerDots, { clearProps: "all" });
    gsapLib.set(runners, { clearProps: "all" });

    if (helpers.isReducedMotion()) {
      revealSlide4Epic(ctx, true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    if (winnerAmountEl) {
      winnerAmountEl.textContent = formatCurrencyLocale(helpers, 0, symbol, lang);
    }

    if (ctx && ctx.audio) {
      ctx.audio.playCue("riser", { duration: 1.35 });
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
          ease: ctx.eases.editorial
        },
        0
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: ctx.eases.editorial },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = ctx.player.registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: ctx.eases.editorial },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: ctx.eases.editorial }, 0.1);
      }
    }

    // Suspense card & timeline-synced dots
    if (suspenseCard) {
      tl.fromTo(
        suspenseCard,
        { opacity: 0, y: 24, scale: 0.91, rotation: 1.6 },
        { opacity: 1, y: 0, scale: 1, rotation: 0, duration: 0.48, ease: ctx.eases.cardPop },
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
        if (ctx && ctx.audio) {
          ctx.audio.setEnergy(4);
          if (!helpers.isReducedMotion()) {
            ctx.audio.playCue("impact");
          }
        }
      },
      null,
      "reveal"
    );

    if (heroCard) {
      tl.fromTo(
        heroCard,
        { y: 30, scale: 0.9, rotation: -1.8, opacity: 0 },
        { y: 0, scale: 1, rotation: 0, opacity: 1, duration: 0.54, ease: ctx.eases.stamp },
        "reveal+=0.02"
      );
    }

    if (rankBadge) {
      tl.fromTo(
        rankBadge,
        { scale: 1.8, rotation: -10, opacity: 0 },
        { scale: 1, rotation: 0, opacity: 1, duration: 0.4, ease: ctx.eases.stamp },
        "reveal+=0.2"
      );
    }

    if (winnerAmountEl) {
      var targetAmt = Number(winnerAmountEl.getAttribute("data-target-amount") || 0);
      var finalAmtText =
        winnerAmountEl.getAttribute("data-final-text") ||
        formatCurrencyLocale(helpers, targetAmt, symbol, lang);
      if (isFinite(targetAmt) && targetAmt > 0) {
        var amtProxy = { val: 0 };
        tl.to(
          amtProxy,
          {
            val: targetAmt,
            duration: 0.78,
            ease: ctx.eases.editorial,
            onUpdate: function () {
              winnerAmountEl.textContent = formatCurrencyLocale(helpers, amtProxy.val, symbol, lang);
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
        { y: 0, opacity: 1, duration: 0.4, ease: ctx.eases.editorial },
        "reveal+=0.28"
      );
    }

    if (heroMeta) {
      tl.fromTo(
        heroMeta,
        { y: 8, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.36, ease: ctx.eases.editorial },
        "reveal+=0.38"
      );
    }

    if (runners.length) {
      tl.fromTo(
        runners,
        { x: -18, opacity: 0 },
        { x: 0, opacity: 1, duration: 0.42, stagger: 0.11, ease: ctx.eases.editorial },
        "reveal+=0.46"
      );
    }

    ctx.player.setActiveTimeline(tl);
  }

  function startSlide4Suspense(ctx) {
    var suspenseEl = document.getElementById("s4-suspense");
    var revealEl = document.getElementById("s4-reveal");
    if (!suspenseEl || !revealEl) {
      return;
    }

    if (ctx.gsap) {
      startSlide4SuspenseGsap(ctx);
      return;
    }

    if (ctx.helpers.isReducedMotion()) {
      revealSlide4Epic(ctx, true);
      return;
    }

    suspenseEl.classList.remove("is-done");
    suspenseEl.setAttribute("aria-hidden", "false");
    revealEl.classList.remove("is-visible");
    revealEl.setAttribute("aria-hidden", "true");

    if (ctx && ctx.audio) {
      ctx.audio.playCue("riser", { duration: 1.35 });
    }

    ctx.player.scheduleTimeout(function () {
      revealSlide4Epic(ctx, false);
    }, EPIC_SUSPENSE_MS);
  }

  /* ------------------------------------------------------------------------
     Slide 5 (LIGHT): The Most Ridiculous Expense (Dedicated Micro-Stat Slide)
     ------------------------------------------------------------------------ */

  function renderSlide5Micro(ctx) {
    var smallestExpense = ctx.smallestExpense;
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var symbol = (ctx.meta && ctx.meta.currency_symbol) || "€";
    var amountEl = document.getElementById("s5-micro-amount");
    var descEl = document.getElementById("s5-micro-desc");
    var metaEl = document.getElementById("s5-micro-meta");

    if (!smallestExpense) {
      if (amountEl) {
        amountEl.textContent = formatCurrencyLocale(helpers, 0, symbol, lang);
      }
      if (descEl) {
        descEl.textContent = dict.microEmpty;
      }
      if (metaEl) {
        metaEl.textContent = "";
      }
      return;
    }

    if (amountEl) {
      amountEl.textContent =
        smallestExpense.amount_formatted ||
        formatCurrencyLocale(helpers, smallestExpense.amount || 0, symbol, lang);
    }
    if (descEl) {
      descEl.textContent =
        dict.quoteOpen + (smallestExpense.description || dict.microDefaultDesc) + dict.quoteClose;
    }
    if (metaEl) {
      var parts = [];
      if (smallestExpense.payer_name) {
        parts.push(dict.paidByPrefix + smallestExpense.payer_name);
      }
      if (smallestExpense.date_formatted || smallestExpense.date) {
        parts.push(smallestExpense.date_formatted || smallestExpense.date);
      }
      metaEl.textContent = parts.join(" · ");
    }
  }

  function animateSlide5MicroGsap(ctx) {
    var slideEl = ctx.slides[5];
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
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

    if (ctx.helpers.isReducedMotion()) {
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
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: ctx.eases.editorial },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = ctx.player.registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: ctx.eases.editorial },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: ctx.eases.editorial }, 0.1);
      }
    }

    // Playful punch-in of tiny price
    if (amountEl) {
      tl.from(
        amountEl,
        { scale: 0.72, y: 16, rotation: -3.5, opacity: 0, duration: 0.54, ease: ctx.eases.stamp },
        0.24
      );
    }

    // Hand-drawn vermilion pen circle traced cleanly via DrawSVG
    if (circlePath && DrawSVG) {
      tl.fromTo(
        circlePath,
        { drawSVG: "0%" },
        {
          drawSVG: "100%",
          duration: 0.84,
          ease: "power2.inOut",
          onComplete: function () {
            if (ctx && ctx.audio && !ctx.helpers.isReducedMotion()) {
              ctx.audio.playCue("sparkle");
            }
          }
        },
        0.42
      );
    }

    // Zine paper cutout slaps onto the sheet while preserving -1.3deg static tilt
    if (descEl) {
      tl.fromTo(
        descEl,
        { scale: 1.24, y: 16, rotation: 3.2, opacity: 0 },
        { scale: 1, y: 0, rotation: -1.3, opacity: 1, duration: 0.48, ease: ctx.eases.stamp },
        0.58
      );
    }

    if (punchlineEl) {
      var punchSplit = ctx.player.registerSplit(punchlineEl, {
        type: "lines",
        mask: "lines",
        aria: "auto"
      });
      if (punchSplit && punchSplit.lines.length) {
        tl.from(
          punchSplit.lines,
          { yPercent: 115, opacity: 0, duration: 0.46, ease: ctx.eases.editorial },
          0.78
        );
      } else {
        tl.from(punchlineEl, { y: 12, opacity: 0, duration: 0.42, ease: ctx.eases.editorial }, 0.78);
      }
    }

    if (metaEl) {
      tl.from(metaEl, { y: 10, opacity: 0, duration: 0.4, ease: ctx.eases.editorial }, 0.92);
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Slide 6 (DARK): Top 5 Categories Zine Cutout Labels
     ------------------------------------------------------------------------ */

  function renderSlide6Categories(ctx, baseDelayMs) {
    var categories = ctx.categories;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var meta = ctx.meta || {};
    var isSolo = Array.isArray(meta.participants) && meta.participants.length <= 1;
    var symbol = meta.currency_symbol || "€";
    var zeroFormatted = formatCurrencyLocale(ctx.helpers, 0, symbol, lang);
    var headingEl = document.getElementById("s6-heading");
    var listEl = document.getElementById("s6-list");
    var footEl = document.getElementById("s6-footnote");
    if (headingEl) {
      headingEl.textContent = isSolo ? dict.classicsHeadingSolo : dict.classicsHeadingGroup;
    }
    if (!listEl) {
      return;
    }

    var startDelay = typeof baseDelayMs === "number" ? baseDelayMs : 220;
    var items = Array.isArray(categories.by_frequency) ? categories.by_frequency : [];
    var top5 = items.slice(0, 5);

    listEl.innerHTML = "";
    if (top5.length === 0) {
      var emptyLi = document.createElement("li");
      emptyLi.className = "zine-row";
      emptyLi.textContent = dict.classicsEmpty;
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
      label.textContent = item.display_label || item.key || dict.categoryLabelFallback;

      var stat = document.createElement("span");
      stat.className = "zine-stat tabular-nums";
      stat.textContent = (item.count || 0) + "× · " + (item.total_formatted || zeroFormatted);

      cutout.appendChild(label);
      cutout.appendChild(stat);

      li.appendChild(indexEl);
      li.appendChild(cutout);
      listEl.appendChild(li);
    });

    if (footEl && top5.length > 0) {
      var lead = top5[0];
      var expWord =
        lead.count === 1 ? dict.classicsExpenseSingular : dict.classicsExpensePlural;
      footEl.textContent =
        dict.quoteOpen +
        lead.display_label +
        dict.quoteClose +
        dict.classicsFootVerb +
        lead.count +
        " " +
        expWord +
        " (" +
        lead.total_formatted +
        dict.classicsTotalSuffix;
    }
  }

  function animateSlide6ClassicsGsap(ctx) {
    var slideEl = ctx.slides[6];
    var gsapLib = ctx.gsap;
    if (!slideEl || !gsapLib) {
      return;
    }

    var dots = slideEl.querySelectorAll(".art-polka-dark circle");
    var kickerEl = slideEl.querySelector(".slide-kicker");
    var headingEl = slideEl.querySelector(".slide-heading");
    var rows = slideEl.querySelectorAll(".zine-row");
    var topCutout = slideEl.querySelector(".zine-row.is-top .zine-cutout");
    var footEl = document.getElementById("s6-footnote");

    gsapLib.set([kickerEl, headingEl, footEl], { clearProps: "all" });
    gsapLib.set(dots, { clearProps: "all" });
    gsapLib.set(rows, { clearProps: "all" });

    if (ctx.helpers.isReducedMotion()) {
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
          ease: ctx.eases.editorial
        },
        0
      );
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: ctx.eases.editorial },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = ctx.player.registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: ctx.eases.editorial },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: ctx.eases.editorial }, 0.1);
      }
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
          ease: ctx.eases.cardPop
        },
        0.22
      );
    }

    if (topCutout) {
      tl.fromTo(
        topCutout,
        { scale: 1 },
        { scale: 1.03, duration: 0.16, yoyo: true, repeat: 1, ease: "power2.out" },
        0.6
      );
    }

    if (footEl) {
      tl.from(
        footEl,
        { y: 12, opacity: 0, clipPath: "inset(0 0 100% 0)", duration: 0.44, ease: ctx.eases.editorial },
        0.62
      );
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Slide 7 (LIGHT): Peak Month, Monthly Editorial Chart, Streak & Weekday
     ------------------------------------------------------------------------ */

  function renderSlide7Rhythm(ctx) {
    var monthly = ctx.monthly;
    var habits = ctx.habits;
    var meta = ctx.meta;
    var helpers = ctx.helpers;
    var gsapLib = ctx.gsap;
    var lang = getLang(ctx);
    var dict = COPY[lang];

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
      kickerEl.textContent = meta.is_all_time ? dict.rhythmKickerAll : dict.rhythmKickerYear;
    }

    var peakLabel = formatMonthLabel(peakMonth, isMultiYear);

    if (headingEl) {
      headingEl.textContent = "";
      if (peakMonth && peakLabel) {
        var accent = document.createElement("span");
        accent.className = "heading-vermilion";
        accent.textContent = peakLabel;
        headingEl.appendChild(accent);
        headingEl.appendChild(document.createTextNode(dict.rhythmPeakSuffix));
      } else {
        headingEl.textContent = meta.is_all_time ? dict.rhythmHeadingAll : dict.rhythmHeadingYear;
      }
    }

    if (tooltipEl && peakMonth) {
      tooltipEl.textContent =
        dict.rhythmTooltipRecordPrefix +
        peakLabel.toUpperCase() +
        " · " +
        peakMonth.total_formatted +
        " (" +
        formatExpenseCount(peakMonth.count, dict) +
        ")";
    }

    /* Interactive editorial SVG bar chart (12-month single-year or YYYY-MM multi-year) */
    s7PeakCenterX = null;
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

      var svgAriaLabel = dict.rhythmChartAriaDefault;
      if (
        isMultiYear ||
        months.length !== 12 ||
        Number(months[0].month) !== 1 ||
        Number(months[months.length - 1].month) !== 12
      ) {
        if (months.length === 1) {
          svgAriaLabel = dict.rhythmChartAriaSingle + formatMonthLabel(months[0], isMultiYear);
        } else {
          svgAriaLabel =
            dict.rhythmChartAriaFrom +
            formatMonthLabel(months[0], isMultiYear) +
            dict.rhythmChartAriaTo +
            formatMonthLabel(months[months.length - 1], isMultiYear);
        }
      }

      var svg = helpers.createSvgElement("svg", {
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
          helpers.createSvgElement("line", {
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
        helpers.createSvgElement("line", {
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
              helpers.createSvgElement("line", {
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
            var yrLabel = helpers.createSvgElement("text", {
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

      var peakKey = peakMonth ? helpers.getMonthKey(peakMonth) : "";
      var quietKey = quietMonth ? helpers.getMonthKey(quietMonth) : "";
      var delayStep = months.length > 12 ? Math.max(8, Math.round(420 / months.length)) : 38;
      var allGroups = [];

      months.forEach(function (m, idx) {
        var val = Number(m.total || 0);
        var mKey = helpers.getMonthKey(m);
        var isPeak = Boolean(peakKey) && mKey === peakKey;
        var isQuiet = !isPeak && Boolean(quietKey) && mKey === quietKey;
        var barH = val > 0 ? Math.max(6, (val / maxTotal) * plotH) : 3;
        var x = padLeft + idx * slotW + (slotW - barW) / 2;
        var y = baseY - barH;
        var barDelay = 200 + idx * delayStep + "ms";
        var monthDisplayLabel = formatMonthLabel(m, isMultiYear);

        if (isPeak) {
          s7PeakCenterX = x + barW / 2;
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

        var group = helpers.createSvgElement("g", {
          class: "monthly-bar-hit" + (isPeak ? " is-selected" : ""),
          tabindex: "0",
          role: "button",
          "aria-label": monthDisplayLabel + ": " + m.total_formatted
        });
        allGroups.push(group);

        /* Full-column touch target */
        group.appendChild(
          helpers.createSvgElement("rect", {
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
        group.appendChild(helpers.createSvgElement("rect", rectAttrs));

        if (isPeak) {
          var topLabelX = Math.max(padLeft + 10, Math.min(svgW - padRight - 10, x + barW / 2));
          var peakTag = helpers.createSvgElement("text", {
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
        var mLabel = helpers.createSvgElement("text", {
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
          if (ctx && ctx.audio) {
            ctx.audio.playCue("tap");
          }
          if (tooltipEl) {
            tooltipEl.textContent =
              monthDisplayLabel.toUpperCase() +
              ": " +
              m.total_formatted +
              " · " +
              formatExpenseCount(m.count, dict);
            if (gsapLib && !helpers.isReducedMotion()) {
              gsapLib.killTweensOf(tooltipEl);
              gsapLib.fromTo(
                tooltipEl,
                { x: -6, opacity: 0.45 },
                { x: 0, opacity: 1, duration: 0.24, ease: ctx.eases.editorial, clearProps: "transform" }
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
      sTag.textContent = dict.rhythmStreakTag;

      var sBig = document.createElement("strong");
      sBig.id = "s7-streak-days";
      sBig.className = "rhythm-cell-big is-accent tabular-nums";
      sBig.setAttribute("data-target-days", String(days));
      sBig.textContent = formatDaysCount(days, dict);

      var sSub = document.createElement("span");
      sSub.className = "rhythm-cell-sub";
      var sc = streak && streak.expense_count ? streak.expense_count : 0;
      var rangeTxt = streak && streak.range_formatted ? streak.range_formatted + " · " : "";
      sSub.textContent = rangeTxt + formatStreakExpenses(sc, dict);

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
      wTag.textContent = dict.rhythmWeekdayTag;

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

        var mSvg = helpers.createSvgElement("svg", {
          viewBox: "0 0 " + mw + " " + mh,
          role: "img",
          "aria-label": dict.rhythmWeekdayAria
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
            helpers.createSvgElement("rect", {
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

          var dl = helpers.createSvgElement("text", {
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
          dict.rhythmSingleMonthPrefix + formatMonthLabel(peakMonth, isMultiYear) + ".";
      } else if (quietMonth && Number(quietMonth.count || 0) === 0 && qActive) {
        quietNoteEl.textContent =
          dict.rhythmQuietZeroPrefix +
          formatMonthLabel(quietMonth, isMultiYear) +
          dict.rhythmQuietZeroMid +
          formatMonthLabel(qActive, isMultiYear) +
          " (" +
          qActive.total_formatted +
          ").";
      } else if (quietMonth) {
        quietNoteEl.textContent =
          dict.rhythmQuietStdPrefix +
          formatMonthLabel(quietMonth, isMultiYear) +
          dict.rhythmQuietStdMid +
          quietMonth.total_formatted +
          ".";
      }
    }
  }

  function animateSlide7RhythmGsap(ctx) {
    var slideEl = ctx.slides[7];
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
    var dict = getCopy(ctx);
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

    if (ctx.helpers.isReducedMotion()) {
      if (streakEl) {
        streakEl.textContent = formatDaysCount(targetDays, dict);
      }
      return;
    }

    if (streakEl && targetDays > 0) {
      streakEl.textContent = formatDaysCount(0, dict);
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
        tl.from(
          cornerRings,
          { scale: 0.7, opacity: 0, duration: 0.65, stagger: 0.06, ease: ctx.eases.editorial },
          0
        );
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
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: ctx.eases.editorial },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = ctx.player.registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.5, stagger: 0.055, ease: ctx.eases.editorial },
          0.1
        );
      } else {
        tl.from(headingEl, { y: 16, opacity: 0, duration: 0.45, ease: ctx.eases.editorial }, 0.1);
      }
    }

    if (chartWrap) {
      tl.from(chartWrap, { y: 18, opacity: 0, duration: 0.46, ease: ctx.eases.editorial }, 0.18);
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
          ease: ctx.eases.cardPop
        },
        0.26
      );
    }

    if (peakTags.length) {
      tl.from(
        peakTags,
        { y: 8, opacity: 0, scale: 0.7, transformOrigin: "50% 50%", duration: 0.36, ease: ctx.eases.stamp },
        0.74
      );
    }

    if (ledger) {
      tl.from(ledger, { y: 16, opacity: 0, duration: 0.44, ease: ctx.eases.editorial }, 0.44);
    }

    if (cells.length) {
      tl.from(cells, { y: 10, opacity: 0, duration: 0.38, stagger: 0.1, ease: ctx.eases.editorial }, 0.5);
    }

    if (streakEl && targetDays > 0) {
      var streakProxy = { val: 0 };
      tl.to(
        streakProxy,
        {
          val: targetDays,
          duration: 0.65,
          ease: ctx.eases.editorial,
          onUpdate: function () {
            var cur = Math.round(streakProxy.val);
            streakEl.textContent = formatDaysCount(cur, dict);
          },
          onComplete: function () {
            streakEl.textContent = formatDaysCount(targetDays, dict);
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
          ease: ctx.eases.cardPop
        },
        0.58
      );
    }

    if (quietNote) {
      tl.from(quietNote, { y: 10, opacity: 0, duration: 0.42, ease: ctx.eases.editorial }, 0.78);
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Slide 9 (DARK): Daily Consistency — 12 Cascading Mini-Calendars
     ------------------------------------------------------------------------ */

  function renderSlideCalendar(ctx) {
    var cal = ctx.calendar || null;
    var meta = ctx.meta || {};
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var isSolo = Array.isArray(meta.participants) && meta.participants.length <= 1;
    var headingEl = document.getElementById("s-cal-heading");
    var activeDaysEl = document.getElementById("s-cal-active-days");
    var streakDaysEl = document.getElementById("s-cal-streak-days");
    var mountEl = document.getElementById("s-cal-mount");
    var readoutEl = document.getElementById("s-cal-readout");

    if (headingEl) {
      headingEl.textContent = isSolo ? dict.calHeadingSolo : dict.calHeadingGroup;
    }

    if (!cal) {
      if (activeDaysEl) {
        activeDaysEl.textContent = "0";
      }
      if (streakDaysEl) {
        streakDaysEl.textContent = "0";
      }
      if (mountEl) {
        mountEl.innerHTML = "";
        var emptyNote = document.createElement("p");
        emptyNote.className = "cal-empty-note";
        emptyNote.textContent = dict.calEmpty;
        mountEl.appendChild(emptyNote);
      }
      if (readoutEl) {
        readoutEl.textContent = "";
      }
      return;
    }

    if (activeDaysEl) {
      var activeVal = Number(cal.display_year_active_days || cal.active_days || 0);
      activeDaysEl.setAttribute("data-count", String(activeVal));
      activeDaysEl.setAttribute("data-count-format", "number");
      activeDaysEl.setAttribute("data-count-duration", "820");
      activeDaysEl.setAttribute("data-count-delay", "180");
      activeDaysEl.textContent = formatNumberLocale(ctx.helpers, activeVal, 0, lang);
    }

    if (streakDaysEl) {
      var streakVal = Number((cal.longest_streak && cal.longest_streak.days) || 0);
      streakDaysEl.setAttribute("data-count", String(streakVal));
      streakDaysEl.setAttribute("data-count-format", "number");
      streakDaysEl.setAttribute("data-count-duration", "820");
      streakDaysEl.setAttribute("data-count-delay", "260");
      streakDaysEl.textContent = formatNumberLocale(ctx.helpers, streakVal, 0, lang);
    }

    if (readoutEl) {
      if (cal.busiest_day) {
        readoutEl.textContent =
          dict.calReadoutPeakPrefix +
          String(cal.busiest_day.date_formatted || "").toUpperCase() +
          " (" +
          String(cal.busiest_day.total_formatted || "") +
          ")";
      } else {
        readoutEl.textContent = dict.calReadoutFallback;
      }
    }

    if (mountEl && ctx.patterns && typeof ctx.patterns.renderMiniCalendars === "function") {
      ctx.patterns.renderMiniCalendars(mountEl, cal, {
        interactive: true,
        readoutEl: readoutEl,
        showCaption: true
      });
    }
  }

  function animateSlideCalendar(ctx) {
    var slideEl = ctx.slides[8];
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
    var mountEl = document.getElementById("s-cal-mount");
    if (!slideEl) {
      return;
    }

    if (!gsapLib) {
      if (mountEl && ctx.patterns && typeof ctx.patterns.animateMiniCalendars === "function") {
        ctx.patterns.animateMiniCalendars(mountEl);
      }
      return;
    }

    var cornerRings = slideEl.querySelectorAll(".art-cal-corner circle");
    var marks = slideEl.querySelector(".art-cal-marks");
    var kickerEl = document.getElementById("s-cal-kicker");
    var headingEl = document.getElementById("s-cal-heading");
    var kpiPair = slideEl.querySelector(".cal-kpi-pair");
    var frameEl = slideEl.querySelector(".cal-editorial-frame");
    var legendRow = slideEl.querySelector(".cal-legend-row");
    var readoutBox = slideEl.querySelector(".cal-readout-box");

    gsapLib.set([marks, kickerEl, headingEl, kpiPair, frameEl, legendRow, readoutBox], {
      clearProps: "all"
    });
    gsapLib.set(cornerRings, { clearProps: "all" });

    if (ctx.helpers.isReducedMotion()) {
      if (mountEl && ctx.patterns && typeof ctx.patterns.animateMiniCalendars === "function") {
        ctx.patterns.animateMiniCalendars(mountEl);
      }
      return;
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
        tl.from(
          cornerRings,
          { scale: 0.7, opacity: 0, duration: 0.65, stagger: 0.06, ease: ctx.eases.editorial },
          0
        );
      }
    }

    if (marks) {
      tl.from(marks, { opacity: 0, duration: 0.4, ease: ctx.eases.editorial }, 0.06);
    }

    if (kickerEl) {
      tl.from(
        kickerEl,
        { clipPath: "inset(0 100% 0 0)", opacity: 0, duration: 0.4, ease: ctx.eases.editorial },
        0.04
      );
    }

    if (headingEl) {
      var headingSplit = ctx.player.registerSplit(headingEl, {
        type: "words",
        mask: "words",
        aria: "auto"
      });
      if (headingSplit && headingSplit.words.length) {
        tl.from(
          headingSplit.words,
          { yPercent: 118, opacity: 0, duration: 0.46, stagger: 0.05, ease: ctx.eases.editorial },
          0.08
        );
      } else {
        tl.from(headingEl, { y: 14, opacity: 0, duration: 0.42, ease: ctx.eases.editorial }, 0.08);
      }
    }

    if (kpiPair) {
      tl.from(kpiPair, { y: 12, opacity: 0, duration: 0.42, ease: ctx.eases.editorial }, 0.14);
    }

    if (frameEl) {
      tl.from(frameEl, { y: 16, opacity: 0, duration: 0.44, ease: ctx.eases.editorial }, 0.18);
    }

    if (mountEl && ctx.patterns && typeof ctx.patterns.animateMiniCalendars === "function") {
      ctx.patterns.animateMiniCalendars(mountEl, {
        timeline: tl,
        position: 0.24,
        monthStagger: 0.06,
        dayStagger: 0.0038,
        pulseStreak: true
      });
    }

    if (legendRow) {
      tl.from(legendRow, { y: 8, opacity: 0, duration: 0.36, ease: ctx.eases.editorial }, 0.46);
    }

    if (readoutBox) {
      tl.from(readoutBox, { y: 8, opacity: 0, duration: 0.38, ease: ctx.eases.editorial }, 0.56);
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Slide 10 (LIGHT): Financial Personality — 2026 Editorial Op-Art Specimen
     ------------------------------------------------------------------------ */

  function renderSlidePersonality(ctx) {
    var mountEl = document.getElementById("s-persona-mount");
    var dict = getCopy(ctx);
    if (mountEl && ctx.patterns && typeof ctx.patterns.renderPersonality === "function") {
      ctx.patterns.renderPersonality(mountEl, ctx.personality, {
        kicker: dict.personaKicker
      });
    }
  }

  function animateSlidePersonality(ctx) {
    var slideEl = ctx.slides[9];
    var gsapLib = ctx.gsap;
    var DrawSVG = ctx.plugins.DrawSVGPlugin;
    var mountEl = document.getElementById("s-persona-mount");
    if (!slideEl) {
      return;
    }

    if (!gsapLib) {
      if (mountEl && ctx.patterns && typeof ctx.patterns.animatePersonality === "function") {
        ctx.patterns.animatePersonality(mountEl);
      }
      return;
    }

    var inkPath = slideEl.querySelector(".art-persona-lines .ink-draw-path");
    var marks = slideEl.querySelector(".art-persona-marks");
    var shellEl = mountEl ? mountEl.querySelector(".tw-persona-shell") : null;

    gsapLib.set([inkPath, marks, shellEl], { clearProps: "all" });

    if (ctx.helpers.isReducedMotion()) {
      if (mountEl && ctx.patterns && typeof ctx.patterns.animatePersonality === "function") {
        ctx.patterns.animatePersonality(mountEl);
      }
      return;
    }

    var tl = gsapLib.timeline();

    if (inkPath && DrawSVG) {
      tl.fromTo(
        inkPath,
        { drawSVG: "0%" },
        { drawSVG: "100%", duration: 1.05, ease: "power2.inOut" },
        0.02
      );
    }

    if (marks) {
      tl.from(
        marks,
        { opacity: 0, scale: 0.5, transformOrigin: "50% 50%", duration: 0.42, ease: "back.out(2)" },
        0.06
      );
    }

    if (shellEl) {
      tl.from(
        shellEl,
        { y: 18, scale: 0.96, opacity: 0, duration: 0.46, ease: ctx.eases.cardPop },
        0.08
      );
    }

    if (mountEl && ctx.patterns && typeof ctx.patterns.animatePersonality === "function") {
      ctx.patterns.animatePersonality(mountEl, {
        timeline: tl,
        position: 0.16
      });
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Slide 11 (DARK): Thermal Shopping Receipt & Retro Stamp
     ------------------------------------------------------------------------ */

  function renderSlide8Summary(ctx) {
    var meta = ctx.meta;
    var summary = ctx.summary;
    var balances = ctx.balances;
    var helpers = ctx.helpers;
    var lang = getLang(ctx);
    var dict = COPY[lang];
    var periodEl = document.getElementById("s8-period");
    var titleEl = document.getElementById("s8-title");
    var participantsEl = document.getElementById("s8-participants");
    var sealTopEl = document.getElementById("s8-seal-top");
    var sealBotEl = document.getElementById("s8-seal-bot");
    var archKickerEl = document.getElementById("s8-archetype-kicker");
    var archTitleEl = document.getElementById("s8-archetype-title");
    var archSubEl = document.getElementById("s8-archetype-subtitle");
    var highlightsEl = document.getElementById("s8-highlights");
    var balanceNoteEl = document.getElementById("s8-balance-note");
    var generatedEl = document.getElementById("s8-generated");
    var footerTagEl = document.getElementById("s8-footer-tag");
    var copy = getParticipantCopy(meta, lang);

    if (periodEl) {
      periodEl.textContent = meta.period_label || "";
    }
    if (titleEl) {
      titleEl.textContent = meta.title || "Tricount Wrapped";
    }
    if (participantsEl) {
      participantsEl.textContent = helpers.joinParticipants(meta.participants, lang);
    }
    if (sealTopEl) {
      sealTopEl.textContent = copy.sealTop;
    }
    if (sealBotEl) {
      sealBotEl.textContent = copy.sealBot;
    }
    if (archKickerEl) {
      var personaCode =
        ctx.personality && typeof ctx.personality.code === "string" && ctx.personality.code
          ? ctx.personality.code
          : "";
      archKickerEl.textContent = personaCode
        ? copy.archetypeKicker + " · " + personaCode
        : copy.archetypeKicker;
    }
    if (archTitleEl) {
      archTitleEl.textContent = summary.archetype_title || dict.summaryTitleFallback;
    }
    if (archSubEl) {
      archSubEl.textContent = summary.archetype_subtitle || dict.summarySubtitleFallback;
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
        var extraSuffix = formatMoreSuffix(transfers.length - 1, dict, false);
        balanceNoteEl.textContent =
          dict.balanceNotePrefix +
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
      generatedEl.textContent = meta.generated_at
        ? "GEN " + meta.generated_at
        : dict.generatedFallback;
    }
    if (footerTagEl) {
      footerTagEl.textContent = copy.footerTag;
    }
  }

  function animateSlide8SummaryGsap(ctx) {
    var slideEl = ctx.slides[10];
    var gsapLib = ctx.gsap;
    var dict = getCopy(ctx);
    var footerDownloadWrap = ctx.elements.footerDownloadWrap;
    if (!slideEl) {
      return;
    }

    var printerEl = document.getElementById("s8-printer");
    var printerStateEl = document.getElementById("s8-printer-state");

    if (!gsapLib) {
      if (printerEl) {
        printerEl.classList.remove("is-printing", "is-printed");
      }
      if (ctx.helpers.isReducedMotion()) {
        if (printerEl) {
          printerEl.classList.add("is-printed");
        }
        if (printerStateEl) {
          printerStateEl.textContent = dict.printerReady;
        }
        return;
      }
      if (printerEl) {
        printerEl.classList.add("is-printing");
      }
      if (printerStateEl) {
        printerStateEl.textContent = dict.printerPrinting;
      }
      ctx.player.scheduleTimeout(function () {
        if (printerEl) {
          printerEl.classList.remove("is-printing");
          printerEl.classList.add("is-printed");
        }
        if (printerStateEl) {
          printerStateEl.textContent = dict.printerReady;
        }
        if (ctx && ctx.audio && !ctx.helpers.isReducedMotion()) {
          ctx.audio.playCue("stamp");
        }
      }, 1360);
      return;
    }

    var radarRings = slideEl.querySelectorAll(".art-radar-rings circle");
    var printerHead = slideEl.querySelector(".printer-head");
    var receiptEl = document.getElementById("s8-receipt");
    var sealEl = slideEl.querySelector(".archetype-seal");
    var archCopyEl = slideEl.querySelector(".archetype-copy");
    var rows = slideEl.querySelectorAll(".receipt-highlight-row");
    var balanceNote = document.getElementById("s8-balance-note");
    var barcode = slideEl.querySelector(".receipt-barcode");
    var metaLine = slideEl.querySelector(".receipt-meta-line");

    gsapLib.set(
      [printerHead, receiptEl, sealEl, archCopyEl, balanceNote, barcode, metaLine, footerDownloadWrap],
      { clearProps: "all" }
    );
    gsapLib.set(radarRings, { clearProps: "all" });
    gsapLib.set(rows, { clearProps: "all" });

    if (printerEl) {
      printerEl.classList.remove("is-printing", "is-printed");
    }

    if (ctx.helpers.isReducedMotion()) {
      if (printerEl) {
        printerEl.classList.add("is-printed");
      }
      if (printerStateEl) {
        printerStateEl.textContent = dict.printerReady;
      }
      return;
    }

    var tl = gsapLib.timeline();

    // Concentric radar rings radiate behind the printer & receipt
    if (radarRings.length) {
      tl.from(
        radarRings,
        {
          scale: 0.68,
          opacity: 0,
          transformOrigin: "50% 50%",
          duration: 0.95,
          stagger: 0.065,
          ease: ctx.eases.editorial
        },
        0
      );
    }

    // Printer slot bezel snaps into place and activates printing indicator
    if (printerHead) {
      tl.from(
        printerHead,
        {
          y: -12,
          opacity: 0,
          duration: 0.28,
          ease: ctx.eases.editorial
        },
        0
      );
    }

    tl.call(
      function () {
        if (printerEl) {
          printerEl.classList.remove("is-printed");
          printerEl.classList.add("is-printing");
        }
        if (printerStateEl) {
          printerStateEl.textContent = dict.printerPrinting;
        }
      },
      null,
      0.04
    );

    // Mechanical stepper-motor thermal paper feed downward out of the top slot
    if (receiptEl) {
      var feedStops = [-87, -73, -59, -46, -34, -23, -13, -5, 0];
      var feedCursor = 0.1;

      gsapLib.set(receiptEl, { yPercent: -102, opacity: 1 });

      feedStops.forEach(function (stopPct, stepIdx) {
        var stepDur = stepIdx === feedStops.length - 1 ? 0.11 : 0.095;
        var dwell = stepIdx === feedStops.length - 1 ? 0 : 0.042;

        tl.to(
          receiptEl,
          {
            yPercent: stopPct,
            duration: stepDur,
            ease: "power2.out"
          },
          feedCursor
        );

        // Subtle mechanical stepper jitter on the printer housing during each feed burst
        if (printerHead) {
          tl.to(
            printerHead,
            {
              x: stepIdx % 2 === 0 ? 0.6 : -0.6,
              duration: 0.04,
              yoyo: true,
              repeat: 1,
              ease: "none"
            },
            feedCursor
          );
        }

        // Tactile thermal-printer feed tick cue on alternating bursts
        if (stepIdx % 2 === 0) {
          tl.call(
            function () {
              if (ctx && ctx.audio && !ctx.helpers.isReducedMotion()) {
                ctx.audio.playCue("type");
              }
            },
            null,
            feedCursor
          );
        }

        feedCursor += stepDur + dwell;
      });

      // Tiny paper tension settle right as the feed finishes
      tl.to(
        receiptEl,
        {
          y: 3,
          duration: 0.07,
          ease: "power1.out"
        },
        feedCursor
      );
      tl.to(
        receiptEl,
        {
          y: 0,
          duration: 0.16,
          ease: "power2.out",
          clearProps: "transform"
        },
        feedCursor + 0.07
      );

      // Flip printer LED from printing vermilion to ready olive
      tl.call(
        function () {
          if (printerEl) {
            printerEl.classList.remove("is-printing");
            printerEl.classList.add("is-printed");
          }
          if (printerStateEl) {
            printerStateEl.textContent = dict.printerReady;
          }
        },
        null,
        feedCursor + 0.04
      );
    }

    // Retro red postmark archetype seal slams onto the freshly printed thermal sheet
    // (preserves static -6deg rotation and 0.92 opacity)
    var stampAt = 1.44;
    if (sealEl) {
      tl.fromTo(
        sealEl,
        { scale: 2.15, rotation: -30, opacity: 0 },
        { scale: 1, rotation: -6, opacity: 0.92, duration: 0.5, ease: ctx.eases.stamp },
        stampAt
      );
      tl.call(
        function () {
          if (ctx && ctx.audio && !ctx.helpers.isReducedMotion()) {
            ctx.audio.playCue("stamp");
          }
        },
        null,
        stampAt
      );
    }

    // Bottom PNG download + Share + Replay CTA bar slides up cleanly as printing finishes
    if (footerDownloadWrap) {
      tl.fromTo(
        footerDownloadWrap,
        { y: 18, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.44, ease: ctx.eases.cardPop, clearProps: "transform" },
        1.32
      );
    }

    ctx.player.setActiveTimeline(tl);
  }

  /* ------------------------------------------------------------------------
     Native HTML5 Canvas 2D PNG Poster Export (1080 x 1920 Editorial Receipt)
     ------------------------------------------------------------------------ */

  function wrapCanvasText(canvasCtx, text, maxWidth) {
    var words = String(text || "").split(/\s+/).filter(Boolean);
    if (words.length === 0) {
      return [];
    }
    var lines = [];
    var currentLine = words[0];
    for (var i = 1; i < words.length; i++) {
      var candidate = currentLine + " " + words[i];
      if (canvasCtx.measureText(candidate).width <= maxWidth) {
        currentLine = candidate;
      } else {
        lines.push(currentLine);
        currentLine = words[i];
      }
    }
    lines.push(currentLine);
    return lines;
  }

  function truncateCanvasText(canvasCtx, text, maxWidth) {
    var str = String(text || "");
    if (!str || maxWidth <= 0) {
      return "";
    }
    if (canvasCtx.measureText(str).width <= maxWidth) {
      return str;
    }
    var ellipsis = "…";
    if (canvasCtx.measureText(ellipsis).width > maxWidth) {
      return "";
    }
    var lo = 0;
    var hi = str.length;
    while (lo < hi) {
      var mid = Math.ceil((lo + hi) / 2);
      var candidate = str.slice(0, mid).replace(/\s+$/, "") + ellipsis;
      if (canvasCtx.measureText(candidate).width <= maxWidth) {
        lo = mid;
      } else {
        hi = mid - 1;
      }
    }
    return str.slice(0, lo).replace(/\s+$/, "") + ellipsis;
  }

  function drawSerratedReceiptPath(canvasCtx, x, y, w, h, toothW, toothH) {
    var teeth = Math.floor(w / toothW);
    var actualToothW = w / teeth;

    canvasCtx.beginPath();
    canvasCtx.moveTo(x, y + toothH);

    for (var i = 0; i < teeth; i++) {
      var tx = x + i * actualToothW;
      canvasCtx.lineTo(tx + actualToothW / 2, y);
      canvasCtx.lineTo(tx + actualToothW, y + toothH);
    }

    canvasCtx.lineTo(x + w, y + h - toothH);

    for (var j = teeth - 1; j >= 0; j--) {
      var bx = x + j * actualToothW;
      canvasCtx.lineTo(bx + actualToothW / 2, y + h);
      canvasCtx.lineTo(bx, y + h - toothH);
    }

    canvasCtx.closePath();
  }

  var downloadLabelTimer = null;
  var shareLabelTimer = null;
  var shareDefaultLabel = null;

  function playSparkleCue(ctx) {
    if (ctx && ctx.audio && typeof ctx.audio.playCue === "function") {
      ctx.audio.playCue("sparkle");
    }
  }

  function renderPosterCanvas(ctx) {
    var meta = ctx.meta || {};
    var summary = ctx.summary || {};
    var balances = ctx.balances || {};
    var helpers = ctx.helpers || {};
    var lang = getLang(ctx);
    var dict = COPY[lang];

    var width = 1080;
    var height = 1920;
    var canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    var canvasCtx = canvas.getContext("2d");
    if (!canvasCtx) {
      return null;
    }

    var copy = getParticipantCopy(meta, lang);
    var displayFont = '"Arial Black", "Helvetica Neue", "Liberation Sans", Arial, sans-serif';
    var serifFont = 'italic 400 28px Georgia, "Liberation Serif", serif';
    var monoFont = '"Courier 10 Pitch", "Liberation Mono", "Courier New", monospace';

    /* Matte offset charcoal backdrop */
    canvasCtx.fillStyle = "#141413";
    canvasCtx.fillRect(0, 0, width, height);

    /* Thin concentric vinyl/radar rings radiating behind the receipt */
    canvasCtx.save();
    canvasCtx.strokeStyle = "rgba(242, 237, 226, 0.11)";
    canvasCtx.lineWidth = 2;
    [390, 470, 550, 630, 710].forEach(function (radius) {
      canvasCtx.beginPath();
      canvasCtx.arc(width / 2, 920, radius, 0, Math.PI * 2);
      canvasCtx.stroke();
    });
    canvasCtx.restore();

    /* Editorial top stamp line */
    canvasCtx.textAlign = "center";
    canvasCtx.textBaseline = "middle";
    canvasCtx.font = "700 24px " + monoFont;
    canvasCtx.fillStyle = "#F2EDE2";
    canvasCtx.fillText(
      "TRICOUNT WRAPPED · " + String(meta.period_label || "").toUpperCase(),
      width / 2,
      138
    );

    /* Thermal receipt paper */
    var cardX = 116;
    var cardY = 212;
    var cardW = 848;
    var cardH = 1500;

    canvasCtx.save();
    canvasCtx.shadowColor = "rgba(0, 0, 0, 0.56)";
    canvasCtx.shadowBlur = 48;
    canvasCtx.shadowOffsetY = 24;
    drawSerratedReceiptPath(canvasCtx, cardX, cardY, cardW, cardH, 24, 18);
    canvasCtx.fillStyle = "#FAF4E4";
    canvasCtx.fill();
    canvasCtx.restore();

    var innerX = cardX + 66;
    var innerW = cardW - 132;
    var cursorY = cardY + 80;

    canvasCtx.textBaseline = "alphabetic";
    canvasCtx.font = "700 22px " + monoFont;
    canvasCtx.fillStyle = "#635D52";
    canvasCtx.textAlign = "left";
    canvasCtx.fillText(copy.ticketHeader, innerX, cursorY);
    canvasCtx.textAlign = "right";
    canvasCtx.fillText(String(meta.period_label || ""), cardX + cardW - 66, cursorY);

    cursorY += 72;

    /* Title */
    canvasCtx.font = "900 50px " + displayFont;
    canvasCtx.fillStyle = "#1B1A17";
    canvasCtx.textAlign = "center";
    var titleLines = wrapCanvasText(canvasCtx, meta.title || "Tricount Wrapped", innerW).slice(0, 2);
    titleLines.forEach(function (line) {
      canvasCtx.fillText(line, width / 2, cursorY);
      cursorY += 56;
    });

    /* Participants */
    canvasCtx.font = "700 24px " + monoFont;
    canvasCtx.fillStyle = "#635D52";
    var participantLines = wrapCanvasText(
      canvasCtx,
      helpers.joinParticipants(meta.participants, lang).toUpperCase(),
      innerW
    ).slice(0, 2);
    participantLines.forEach(function (line) {
      canvasCtx.fillText(line, width / 2, cursorY + 8);
      cursorY += 34;
    });
    cursorY += 18;

    function drawDashedDivider(yPos) {
      canvasCtx.save();
      canvasCtx.beginPath();
      canvasCtx.setLineDash([12, 10]);
      canvasCtx.lineWidth = 3;
      canvasCtx.strokeStyle = "rgba(27, 26, 23, 0.32)";
      canvasCtx.moveTo(innerX, yPos);
      canvasCtx.lineTo(cardX + cardW - 66, yPos);
      canvasCtx.stroke();
      canvasCtx.restore();
    }

    drawDashedDivider(cursorY);
    cursorY += 54;

    /* Retro circular rubber stamp on left + Archetype copy on right */
    var sealCx = innerX + 94;
    var sealCy = cursorY + 88;
    canvasCtx.save();
    canvasCtx.translate(sealCx, sealCy);
    canvasCtx.rotate(-0.1);
    canvasCtx.strokeStyle = "#C83517";
    canvasCtx.lineWidth = 3.5;
    canvasCtx.beginPath();
    canvasCtx.arc(0, 0, 82, 0, Math.PI * 2);
    canvasCtx.stroke();

    canvasCtx.setLineDash([6, 5]);
    canvasCtx.lineWidth = 2;
    canvasCtx.beginPath();
    canvasCtx.arc(0, 0, 68, 0, Math.PI * 2);
    canvasCtx.stroke();
    canvasCtx.setLineDash([]);

    canvasCtx.lineWidth = 2;
    canvasCtx.beginPath();
    canvasCtx.arc(0, 0, 46, 0, Math.PI * 2);
    canvasCtx.stroke();

    canvasCtx.fillStyle = "#C83517";
    canvasCtx.font = "700 12px " + monoFont;
    canvasCtx.textAlign = "center";
    canvasCtx.textBaseline = "middle";
    canvasCtx.fillText(copy.sealCanvasTop, 0, -57);
    canvasCtx.fillText(copy.sealCanvasOfficial, 0, 57);
    canvasCtx.font = "700 34px " + displayFont;
    canvasCtx.textBaseline = "alphabetic";
    canvasCtx.fillText("♥", 0, 12);
    canvasCtx.restore();

    var copyX = innerX + 210;
    var copyW = innerW - 210;
    var personaCodeCanvas =
      ctx.personality && typeof ctx.personality.code === "string" && ctx.personality.code
        ? ctx.personality.code
        : "";
    var archKickerCanvas = personaCodeCanvas
      ? copy.archetypeKicker + " · " + personaCodeCanvas
      : copy.archetypeKicker;
    canvasCtx.textAlign = "left";
    canvasCtx.font = "700 20px " + monoFont;
    canvasCtx.fillStyle = "#C83517";
    canvasCtx.fillText(archKickerCanvas, copyX, cursorY + 30);

    canvasCtx.font = "900 38px " + displayFont;
    canvasCtx.fillStyle = "#1B1A17";
    var archTitleLines = wrapCanvasText(
      canvasCtx,
      summary.archetype_title || dict.summaryTitleFallback,
      copyW
    ).slice(0, 2);
    var archY = cursorY + 80;
    archTitleLines.forEach(function (line) {
      canvasCtx.fillText(line, copyX, archY);
      archY += 44;
    });

    canvasCtx.font = serifFont;
    canvasCtx.fillStyle = "#635D52";
    var allSubLines = wrapCanvasText(canvasCtx, summary.archetype_subtitle || "", copyW);
    var archSubLines;
    if (allSubLines.length > 3) {
      archSubLines = [
        truncateCanvasText(canvasCtx, allSubLines[0], copyW),
        truncateCanvasText(canvasCtx, allSubLines[1], copyW),
        truncateCanvasText(canvasCtx, allSubLines.slice(2).join(" "), copyW)
      ];
    } else {
      archSubLines = allSubLines.map(function (line) {
        return truncateCanvasText(canvasCtx, line, copyW);
      });
    }
    var subY = archY + 6;
    var subStep = archSubLines.length >= 3 ? 32 : 34;
    archSubLines.forEach(function (line) {
      canvasCtx.fillText(line, copyX, subY);
      subY += subStep;
    });

    cursorY = Math.max(sealCy + 114, subY + 34);
    drawDashedDivider(cursorY);
    cursorY += 74;

    /* 4 Highlights with authentic receipt dotted leaders */
    var highlights = Array.isArray(summary.highlights) ? summary.highlights.slice(0, 4) : [];
    highlights.forEach(function (item) {
      var lbl = String(item.label || "").toUpperCase();
      var val = String(item.value || "");

      canvasCtx.textAlign = "left";
      canvasCtx.font = "700 23px " + monoFont;
      canvasCtx.fillStyle = "#635D52";
      var labelW = canvasCtx.measureText(lbl).width;
      canvasCtx.fillText(lbl, innerX, cursorY);

      var maxValW = Math.max(80, innerW - labelW - 28);
      canvasCtx.textAlign = "right";
      canvasCtx.fillStyle = "#1B1A17";
      var valSizes = [28, 23, 20];
      var chosenSize = valSizes[valSizes.length - 1];
      for (var sIdx = 0; sIdx < valSizes.length; sIdx++) {
        canvasCtx.font = "700 " + valSizes[sIdx] + "px " + monoFont;
        if (canvasCtx.measureText(val).width <= maxValW) {
          chosenSize = valSizes[sIdx];
          break;
        }
      }
      canvasCtx.font = "700 " + chosenSize + "px " + monoFont;
      var displayVal =
        canvasCtx.measureText(val).width > maxValW
          ? truncateCanvasText(canvasCtx, val, maxValW)
          : val;
      canvasCtx.fillText(displayVal, cardX + cardW - 66, cursorY);

      cursorY += 94;
    });

    var pngTransfers =
      balances && balances.has_allocations && Array.isArray(balances.settlements)
        ? balances.settlements
        : [];
    if (pngTransfers.length > 0) {
      var topTr = pngTransfers[0];
      var extraTxt = formatMoreSuffix(pngTransfers.length - 1, dict, true);
      var balanceText =
        dict.canvasBalancePrefix +
        String(topTr.from_name || "").toUpperCase() +
        " → " +
        String(topTr.to_name || "").toUpperCase() +
        " " +
        String(topTr.amount_formatted || "") +
        extraTxt;
      canvasCtx.textAlign = "center";
      canvasCtx.font = "700 20px " + monoFont;
      canvasCtx.fillStyle = "#C83517";
      var balanceLines = wrapCanvasText(canvasCtx, balanceText, innerW);
      if (balanceLines.length > 2) {
        balanceLines = [
          truncateCanvasText(canvasCtx, balanceLines[0], innerW),
          truncateCanvasText(canvasCtx, balanceLines.slice(1).join(" "), innerW)
        ];
      } else {
        balanceLines = balanceLines.map(function (line) {
          return truncateCanvasText(canvasCtx, line, innerW);
        });
      }
      var balY = cursorY - 22;
      balanceLines.forEach(function (line) {
        canvasCtx.fillText(line, width / 2, balY);
        balY += 26;
      });
      cursorY = balY + 12;
    }

    drawDashedDivider(cursorY - 12);

    /* Barcode */
    var barcodeY = cardY + cardH - 188;
    var barcodeX = innerX + 54;
    var barcodeW = innerW - 108;
    var barCursor = barcodeX;
    var barWidths = [6, 3, 9, 4, 2, 7, 3, 5, 8, 3, 4, 6, 2, 9, 4, 5];
    var idx = 0;
    canvasCtx.fillStyle = "#1B1A17";
    while (barCursor < barcodeX + barcodeW) {
      var bw = barWidths[idx % barWidths.length];
      var gap = barWidths[(idx + 3) % barWidths.length];
      if (barCursor + bw <= barcodeX + barcodeW) {
        canvasCtx.fillRect(barCursor, barcodeY, bw, 68);
      }
      barCursor += bw + gap;
      idx++;
    }

    var footY = barcodeY + 106;
    var versionLabel = "";
    if (meta.app_version) {
      var rawVer = String(meta.app_version).trim();
      versionLabel = rawVer.charAt(0) === "v" ? rawVer : "v" + rawVer;
    } else {
      var versionEl = document.getElementById("s8-version");
      versionLabel = versionEl && versionEl.textContent ? versionEl.textContent.trim() : "";
    }
    var generatedLabel = meta.generated_at ? "GEN " + meta.generated_at : "TRICOUNT WRAPPED";
    var leftFooterLabel = versionLabel ? generatedLabel + " · " + versionLabel : generatedLabel;
    canvasCtx.font = "700 20px " + monoFont;
    canvasCtx.fillStyle = "#635D52";
    canvasCtx.textAlign = "left";
    canvasCtx.fillText(leftFooterLabel, innerX, footY);
    canvasCtx.textAlign = "right";
    canvasCtx.fillText(copy.footerTag, cardX + cardW - 66, footY);

    canvasCtx.textAlign = "center";
    canvasCtx.font = "700 22px " + monoFont;
    canvasCtx.fillStyle = "rgba(242, 237, 226, 0.45)";
    canvasCtx.fillText(copy.canvasWatermark, width / 2, 1814);

    var periodSlug = meta.year ? String(meta.year) : helpers.slugifyPeriod(meta.period_label || "all");
    var fileName = "tricount_wrapped_" + periodSlug + ".png";
    var shareTitle =
      (meta.title || "Tricount Wrapped") + (meta.period_label ? " · " + meta.period_label : "");
    var shareText =
      copy.shareTextBase + (meta.period_label ? " (" + meta.period_label + ")" : "") + ".";

    return {
      canvas: canvas,
      fileName: fileName,
      title: shareTitle,
      text: shareText
    };
  }

  function fallbackDownloadPoster(poster, onDone) {
    function triggerLink(url, revokeAfter) {
      var link = document.createElement("a");
      link.download = poster.fileName;
      link.href = url;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      if (revokeAfter) {
        setTimeout(function () {
          URL.revokeObjectURL(url);
        }, 1500);
      }
      if (typeof onDone === "function") {
        onDone();
      }
    }

    if (poster.canvas.toBlob) {
      poster.canvas.toBlob(function (blob) {
        if (!blob) {
          triggerLink(poster.canvas.toDataURL("image/png"), false);
          return;
        }
        var url = URL.createObjectURL(blob);
        triggerLink(url, true);
      }, "image/png");
    } else {
      triggerLink(poster.canvas.toDataURL("image/png"), false);
    }
  }

  function exportPosterPng(ctx) {
    var poster = renderPosterCanvas(ctx);
    if (!poster) {
      return;
    }

    var helpers = ctx.helpers || {};
    var dict = getCopy(ctx);
    var btnDownloadLabel =
      (ctx.elements && ctx.elements.btnDownloadLabel) ||
      document.getElementById("btn-download-label");
    if (downloadLabelTimer === null && cachedDownloadDefaultLabel === null && btnDownloadLabel) {
      cachedDownloadDefaultLabel = btnDownloadLabel.textContent || null;
    }
    var defaultDownloadLabel = cachedDownloadDefaultLabel || dict.downloadDefaultFallback;

    function handleDownloaded() {
      playSparkleCue(ctx);
      if (btnDownloadLabel) {
        if (downloadLabelTimer !== null) {
          clearTimeout(downloadLabelTimer);
        }
        btnDownloadLabel.textContent = dict.downloadSavedFlash;
        downloadLabelTimer = setTimeout(function () {
          btnDownloadLabel.textContent = defaultDownloadLabel;
          downloadLabelTimer = null;
        }, 2200);
      }
    }

    if (typeof helpers.shareOrDownloadPng === "function") {
      helpers.shareOrDownloadPng({
        canvas: poster.canvas,
        fileName: poster.fileName,
        title: poster.title,
        text: poster.text,
        mode: "download",
        onDownloaded: handleDownloaded
      });
      return;
    }

    fallbackDownloadPoster(poster, handleDownloaded);
  }

  function sharePosterPng(ctx) {
    var poster = renderPosterCanvas(ctx);
    if (!poster) {
      return;
    }

    var helpers = ctx.helpers || {};
    var dict = getCopy(ctx);
    var btnShareLabel =
      (ctx.elements && ctx.elements.btnShareLabel) || document.getElementById("btn-share-label");

    if (shareLabelTimer === null) {
      shareDefaultLabel =
        btnShareLabel && btnShareLabel.textContent
          ? btnShareLabel.textContent
          : dict.shareDefaultFallback;
    }
    var defaultLabel = shareDefaultLabel || dict.shareDefaultFallback;

    function restoreShareLabel() {
      if (shareLabelTimer !== null) {
        clearTimeout(shareLabelTimer);
        shareLabelTimer = null;
      }
      if (btnShareLabel) {
        btnShareLabel.textContent = defaultLabel;
      }
      shareDefaultLabel = null;
    }

    function flashShareLabel(message) {
      if (!btnShareLabel) {
        return;
      }
      if (shareLabelTimer !== null) {
        clearTimeout(shareLabelTimer);
      }
      btnShareLabel.textContent = message;
      shareLabelTimer = setTimeout(function () {
        btnShareLabel.textContent = defaultLabel;
        shareLabelTimer = null;
        shareDefaultLabel = null;
      }, 2200);
    }

    if (typeof helpers.shareOrDownloadPng === "function") {
      helpers.shareOrDownloadPng({
        canvas: poster.canvas,
        fileName: poster.fileName,
        title: poster.title,
        text: poster.text,
        mode: "share",
        onShared: function () {
          playSparkleCue(ctx);
          flashShareLabel(dict.shareSharedFlash);
        },
        onCopied: function () {
          playSparkleCue(ctx);
          flashShareLabel(dict.shareCopiedFlash);
        },
        onDownloaded: function () {
          playSparkleCue(ctx);
          flashShareLabel(dict.shareSavedFlash);
        },
        onCanceled: function () {
          restoreShareLabel();
        }
      });
      return;
    }

    fallbackDownloadPoster(poster, function () {
      playSparkleCue(ctx);
      flashShareLabel(dict.shareSavedFlash);
    });
  }

  /* ------------------------------------------------------------------------
     Theme Registration
     ------------------------------------------------------------------------ */

  window.TricountPlayer.registerTheme({
    id: "2026-op-art",
    defaultDurationMs: SLIDE_DURATION_MS,
    slides: [
      {
        id: "cover",
        num: "01",
        name: "Portada",
        light: true,
        durationMs: SLIDE_DURATION_MS,
        audioEnergy: 1,
        backdrop: ["#df3b19", "#d8cbb0"],
        onEnter: animateSlide1CoverGsap
      },
      {
        id: "first-expense",
        num: "02",
        name: "El primer ticket",
        light: false,
        durationMs: FIRST_SLIDE_DURATION_MS,
        audioEnergy: 1,
        backdrop: ["#df3b19", "#2a2723"],
        onEnter: animateSlideFirstExpense
      },
      {
        id: "totals",
        num: "03",
        name: "El gran total",
        light: false,
        durationMs: SLIDE_DURATION_MS,
        audioEnergy: 2,
        backdrop: ["#8585e8", "#2d2a4a"],
        onEnter: animateSlide2Totals
      },
      {
        id: "rivalry",
        num: "04",
        name: "El gran duelo",
        light: true,
        durationMs: SUSPENSE_SLIDE_DURATION_MS,
        audioEnergy: 2,
        backdrop: ["#6e8f1a", "#6b6bd6"],
        onEnter: startSlide3Suspense
      },
      {
        id: "epic",
        num: "05",
        name: "El capricho del año",
        light: false,
        durationMs: SUSPENSE_SLIDE_DURATION_MS,
        audioEnergy: 2,
        backdrop: ["#df3b19", "#3d201a"],
        onEnter: startSlide4Suspense
      },
      {
        id: "micro",
        num: "06",
        name: "El micro-gasto",
        light: true,
        durationMs: SLIDE_DURATION_MS,
        audioEnergy: 2,
        backdrop: ["#df3b19", "#dfd7c5"],
        onEnter: animateSlide5MicroGsap
      },
      {
        id: "classics",
        num: "07",
        name: "Vuestro ADN de gastos",
        light: false,
        durationMs: SLIDE_DURATION_MS,
        audioEnergy: 3,
        backdrop: ["#a6c93b", "#2a3319"],
        onEnter: function (ctx) {
          renderSlide6Categories(ctx, 200);
          animateSlide6ClassicsGsap(ctx);
        }
      },
      {
        id: "rhythm",
        num: "08",
        name: "Ritmo del año",
        light: true,
        durationMs: SLIDE_DURATION_MS,
        audioEnergy: 3,
        backdrop: ["#df3b19", "#c9bea7"],
        onEnter: function (ctx) {
          ctx.player.trackRaf(requestAnimationFrame(centerSlide7PeakBar));
          animateSlide7RhythmGsap(ctx);
        }
      },
      {
        id: "calendar",
        num: "09",
        name: "Constancia diaria",
        light: false,
        durationMs: CALENDAR_SLIDE_DURATION_MS,
        audioEnergy: 2,
        backdrop: ["#8585e8", "#2d2a3d"],
        onEnter: animateSlideCalendar
      },
      {
        id: "personality",
        num: "10",
        name: "Personalidad financiera",
        light: true,
        durationMs: PERSONALITY_SLIDE_DURATION_MS,
        audioEnergy: 3,
        audioCue: "sparkle",
        backdrop: ["#df3b19", "#d8cbb0"],
        onEnter: animateSlidePersonality
      },
      {
        id: "summary",
        num: "11",
        name: "El ticket final",
        light: false,
        durationMs: SLIDE_DURATION_MS,
        audioEnergy: 1,
        backdrop: ["#c83517", "#3a3126"],
        onEnter: animateSlide8SummaryGsap
      }
    ],
    getChapterName: function (index, defaultName, ctx) {
      var dict = getCopy(ctx);
      var meta = (ctx && ctx.meta) || {};
      var isSolo = Array.isArray(meta.participants) && meta.participants.length <= 1;
      if (meta.is_all_time && dict.allTimeChapters && dict.allTimeChapters[index]) {
        return dict.allTimeChapters[index];
      }
      if (index === 6 && isSolo) {
        return dict.classicsHeadingSolo;
      }
      if (dict.chapters && dict.chapters[index]) {
        return dict.chapters[index];
      }
      return defaultName;
    },
    mount: function (ctx) {
      var btnDownloadLabel =
        (ctx.elements && ctx.elements.btnDownloadLabel) ||
        document.getElementById("btn-download-label");
      if (btnDownloadLabel && btnDownloadLabel.textContent) {
        cachedDownloadDefaultLabel = btnDownloadLabel.textContent;
      }
      renderSlide1Cover(ctx);
      renderSlideFirstExpense(ctx);
      renderSlide2Totals(ctx);
      renderSlide3Rivalry(ctx);
      renderSlide4Epic(ctx);
      renderSlide5Micro(ctx);
      renderSlide6Categories(ctx, 200);
      renderSlide7Rhythm(ctx);
      renderSlideCalendar(ctx);
      renderSlidePersonality(ctx);
      renderSlide8Summary(ctx);
    },
    onExportPng: exportPosterPng,
    onSharePng: sharePosterPng
  });
})();
