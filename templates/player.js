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
  var firstExpense = report.first_expense || null;
  var calendar = report.calendar || null;
  var personality = report.personality || null;

  /* ------------------------------------------------------------------------
     Localization Payload Parsing (#wrapped-i18n)
     ------------------------------------------------------------------------ */

  var ES_MONTH_SHORT = [
    "Ene",
    "Feb",
    "Mar",
    "Abr",
    "May",
    "Jun",
    "Jul",
    "Ago",
    "Sep",
    "Oct",
    "Nov",
    "Dic"
  ];
  var EN_MONTH_SHORT = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec"
  ];

  var DEFAULT_I18N = {
    es: {
      enable_sound: "Activar sonido",
      mute_sound: "Silenciar sonido",
      pause_playback: "Pausar reproducción",
      resume_playback: "Reanudar reproducción",
      index_kicker: "ÍNDICE",
      chapter_story_singular: "Historia",
      chapter_story_plural: "Historias",
      chapter_story_prefix: "Historia",
      chapter_current: "Actual",
      chapter_go: "Ir",
      share_btn: "Compartir",
      share_png_aria: "Compartir imagen PNG",
      share_img_aria: "Compartir imagen",
      copy_btn: "Copiar",
      copy_png_aria: "Copiar imagen PNG al portapapeles",
      copy_img_aria: "Copiar imagen al portapapeles",
      group_fallback: "El grupo",
      join_and: " y ",
      month_short: ES_MONTH_SHORT,
      cal_title_prefix: "Mapa diario de",
      cal_active_day_singular: "día activo",
      cal_active_day_plural: "días activos",
      cal_active_total_suffix: "en total",
      cal_aria_prefix: "Calendario anual de gastos",
      cal_expense_singular: "gasto",
      cal_expense_plural: "gastos",
      cal_in_streak_suffix: "· en tu racha récord",
      persona_kicker: "PERSONALIDAD FINANCIERA",
      persona_fallback_title: "Vuestro Estilo Tricount",
      persona_code_aria: "Código financiero"
    },
    en: {
      enable_sound: "Enable sound",
      mute_sound: "Mute sound",
      pause_playback: "Pause playback",
      resume_playback: "Resume playback",
      index_kicker: "INDEX",
      chapter_story_singular: "Story",
      chapter_story_plural: "Stories",
      chapter_story_prefix: "Story",
      chapter_current: "Current",
      chapter_go: "Go",
      share_btn: "Share",
      share_png_aria: "Share PNG image",
      share_img_aria: "Share image",
      copy_btn: "Copy",
      copy_png_aria: "Copy PNG image to clipboard",
      copy_img_aria: "Copy image to clipboard",
      group_fallback: "The group",
      join_and: " and ",
      month_short: EN_MONTH_SHORT,
      cal_title_prefix: "Daily map for",
      cal_active_day_singular: "active day",
      cal_active_day_plural: "active days",
      cal_active_total_suffix: "total",
      cal_aria_prefix: "Annual expense calendar",
      cal_expense_singular: "expense",
      cal_expense_plural: "expenses",
      cal_in_streak_suffix: "· in your record streak",
      persona_kicker: "FINANCIAL PERSONALITY",
      persona_fallback_title: "Your Tricount Style",
      persona_code_aria: "Financial code"
    }
  };

  function normalizeLang(value) {
    var cleaned = String(value || "").trim().toLowerCase();
    return cleaned === "en" ? "en" : "es";
  }

  var docLang =
    document.documentElement && document.documentElement.getAttribute
      ? document.documentElement.getAttribute("lang")
      : "";
  var lang = normalizeLang(meta.lang || docLang || "es");
  var i18n = {};
  var baseI18n = DEFAULT_I18N[lang];
  Object.keys(baseI18n).forEach(function (k) {
    i18n[k] = baseI18n[k];
  });

  var i18nEl = document.getElementById("wrapped-i18n");
  if (i18nEl) {
    try {
      var parsedI18n = JSON.parse(i18nEl.textContent || "{}");
      if (parsedI18n && typeof parsedI18n === "object" && !Array.isArray(parsedI18n)) {
        Object.keys(parsedI18n).forEach(function (key) {
          i18n[key] = parsedI18n[key];
        });
      }
    } catch (i18nErr) {
      console.error("Failed to parse #wrapped-i18n JSON:", i18nErr);
    }
  }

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
  var btnSound = document.getElementById("btn-sound");
  var iconSoundOn = document.getElementById("icon-sound-on");
  var iconSoundOff = document.getElementById("icon-sound-off");
  var btnChapters = document.getElementById("btn-chapters");
  var btnCloseChapters = document.getElementById("btn-close-chapters");
  var chapterDrawerEl = document.getElementById("chapter-drawer");
  var chapterDrawerKickerEl = document.getElementById("chapter-drawer-kicker");
  var chapterListEl = document.getElementById("chapter-list");
  var iconPause = document.getElementById("icon-pause");
  var iconPlay = document.getElementById("icon-play");
  var pauseBadge = document.getElementById("pause-badge");
  var stageBackdropEl = document.getElementById("stage-backdrop");
  var desktopHintEl = document.getElementById("desktop-shortcuts-hint");
  var btnStagePrev = document.getElementById("btn-stage-prev");
  var btnStageNext = document.getElementById("btn-stage-next");
  var storyFooterEl = document.getElementById("story-footer");
  var footerDownloadWrap = document.getElementById("footer-download-wrap");
  var btnDownload = document.getElementById("btn-download-png");
  var btnDownloadLabel = document.getElementById("btn-download-label");
  var btnShare = document.getElementById("btn-share-png");
  var btnShareLabel = document.getElementById("btn-share-label");
  var btnReplay = document.getElementById("btn-replay");

  var elements = {
    player: playerEl,
    stageBackdrop: stageBackdropEl,
    desktopHint: desktopHintEl,
    progressBars: progressBarsEl,
    slidesStage: slidesStageEl,
    btnPrev: btnPrev,
    btnNext: btnNext,
    btnPause: btnPause,
    btnSound: btnSound,
    iconSoundOn: iconSoundOn,
    iconSoundOff: iconSoundOff,
    btnChapters: btnChapters,
    btnCloseChapters: btnCloseChapters,
    chapterDrawer: chapterDrawerEl,
    chapterDrawerKicker: chapterDrawerKickerEl,
    chapterList: chapterListEl,
    iconPause: iconPause,
    iconPlay: iconPlay,
    pauseBadge: pauseBadge,
    btnStagePrev: btnStagePrev,
    btnStageNext: btnStageNext,
    storyFooter: storyFooterEl,
    footerDownloadWrap: footerDownloadWrap,
    btnDownload: btnDownload,
    btnDownloadLabel: btnDownloadLabel,
    btnShare: btnShare,
    btnShareLabel: btnShareLabel,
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
     Shared Formatting & DOM Helpers
     ------------------------------------------------------------------------ */

  var EN_TIGHT_PREFIX_SYMBOLS = { "€": true, "$": true, "£": true, "¥": true };

  function isReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function formatNumber(value, decimals, targetLang) {
    var num = Number(value);
    if (!isFinite(num)) {
      num = 0;
    }
    var resolvedLang = targetLang ? normalizeLang(targetLang) : lang;
    var dec = typeof decimals === "number" ? decimals : 0;
    var fixed = num.toFixed(dec);
    if (Number(fixed) === 0) {
      fixed = (0).toFixed(dec);
    }
    var parts = fixed.split(".");
    var thousandsSep = resolvedLang === "en" ? "," : ".";
    var decimalSep = resolvedLang === "en" ? "." : ",";
    var intPart = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, thousandsSep);
    return dec > 0 ? intPart + decimalSep + parts[1] : intPart;
  }

  function formatSpanishNumber(value, decimals) {
    return formatNumber(value, decimals, "es");
  }

  function formatCurrency(value, symbol, targetLang) {
    var num = Number(value);
    if (!isFinite(num)) {
      num = 0;
    }
    var resolvedLang = targetLang ? normalizeLang(targetLang) : lang;
    var sym = symbol || meta.currency_symbol || "€";
    var rounded = Number(num.toFixed(2));
    var sign = rounded < 0 ? "-" : "";
    var absFormatted = formatNumber(Math.abs(rounded), 2, resolvedLang);
    if (resolvedLang === "en") {
      if (EN_TIGHT_PREFIX_SYMBOLS[sym]) {
        return sign + sym + absFormatted;
      }
      return sign + sym + " " + absFormatted;
    }
    return sign + absFormatted + " " + sym;
  }

  function formatPct(value, targetLang) {
    var num = Number(value);
    if (!isFinite(num)) {
      return "0%";
    }
    var resolvedLang = targetLang ? normalizeLang(targetLang) : lang;
    if (Number(num.toFixed(1)) === 0) {
      return "0%";
    }
    return formatNumber(num, num % 1 === 0 ? 0 : 1, resolvedLang) + "%";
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

  function joinParticipants(list, targetLang) {
    var resolvedLang = targetLang ? normalizeLang(targetLang) : lang;
    if (!Array.isArray(list) || list.length === 0) {
      var fallback =
        resolvedLang === lang && i18n.group_fallback
          ? String(i18n.group_fallback)
          : resolvedLang === "en"
          ? "The group"
          : "El grupo";
      return fallback.charAt(0).toUpperCase() + fallback.slice(1);
    }
    if (list.length === 1) {
      return String(list[0]);
    }
    if (list.length === 2) {
      return String(list[0]) + " & " + String(list[1]);
    }
    var joinAnd =
      resolvedLang === lang && i18n.join_and
        ? String(i18n.join_and)
        : resolvedLang === "en"
        ? " and "
        : " y ";
    return list.slice(0, -1).join(", ") + joinAnd + list[list.length - 1];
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

  function canShareFiles() {
    try {
      if (
        typeof navigator === "undefined" ||
        !navigator ||
        typeof navigator.share !== "function" ||
        typeof navigator.canShare !== "function" ||
        typeof File !== "function"
      ) {
        return false;
      }
      var probe = new File([""], "wrapped.png", { type: "image/png" });
      return navigator.canShare({ files: [probe] }) === true;
    } catch (err) {
      return false;
    }
  }

  function canCopyPngToClipboard() {
    try {
      return Boolean(
        typeof window !== "undefined" &&
          typeof window.ClipboardItem === "function" &&
          typeof navigator !== "undefined" &&
          navigator.clipboard &&
          typeof navigator.clipboard.write === "function" &&
          (typeof window.isSecureContext === "undefined" || window.isSecureContext)
      );
    } catch (err) {
      return false;
    }
  }

  function dataUrlToBlob(dataUrl) {
    if (!dataUrl || typeof Blob !== "function") {
      return null;
    }
    try {
      var parts = String(dataUrl).split(",");
      if (parts.length < 2) {
        return null;
      }
      var mimeMatch = parts[0].match(/:([^;]+);/);
      var mime = mimeMatch ? mimeMatch[1] : "image/png";
      var binary = window.atob(parts[1]);
      var len = binary.length;
      var bytes = new Uint8Array(len);
      for (var i = 0; i < len; i++) {
        bytes[i] = binary.charCodeAt(i);
      }
      return new Blob([bytes], { type: mime });
    } catch (err) {
      return null;
    }
  }

  function resolveCanvasDataUrl(canvas) {
    if (!canvas || typeof canvas.toDataURL !== "function") {
      return null;
    }
    try {
      return canvas.toDataURL("image/png");
    } catch (err) {
      return null;
    }
  }

  function triggerPngDownload(blob, dataUrl, fileName) {
    var safeName = fileName || "tricount_wrapped.png";
    var objectUrl = null;
    var href = null;

    if (blob && typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
      try {
        objectUrl = URL.createObjectURL(blob);
        href = objectUrl;
      } catch (err) {
        objectUrl = null;
      }
    }

    if (!href && dataUrl) {
      href = dataUrl;
    }

    if (!href) {
      return false;
    }

    var link = document.createElement("a");
    link.download = safeName;
    link.href = href;
    if (document.body) {
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } else {
      link.click();
    }

    if (objectUrl && typeof URL !== "undefined" && typeof URL.revokeObjectURL === "function") {
      setTimeout(function () {
        try {
          URL.revokeObjectURL(objectUrl);
        } catch (err2) {
          // Ignore object URL revocation errors.
        }
      }, 1500);
    }

    return true;
  }

  function shareOrDownloadPng(opts) {
    var cfg = opts || {};
    var fileName = cfg.fileName || "tricount_wrapped.png";
    var title = typeof cfg.title === "string" ? cfg.title : "";
    var text = typeof cfg.text === "string" ? cfg.text : "";
    var mode = cfg.mode || "download";

    function notifyError(err) {
      if (typeof cfg.onError === "function") {
        cfg.onError(err);
      }
    }

    function doDownload(blob, dataUrl) {
      try {
        var ok = triggerPngDownload(blob, dataUrl, fileName);
        if (!ok && !dataUrl && cfg.canvas) {
          ok = triggerPngDownload(null, resolveCanvasDataUrl(cfg.canvas), fileName);
        }
        if (ok) {
          if (typeof cfg.onDownloaded === "function") {
            cfg.onDownloaded();
          }
        } else {
          notifyError(new Error("PNG download failed"));
        }
      } catch (err) {
        notifyError(err);
      }
    }

    function tryClipboardCopy(blob, dataUrl) {
      if (!blob || !canCopyPngToClipboard()) {
        doDownload(blob, dataUrl);
        return;
      }
      try {
        var itemData = {};
        itemData["image/png"] = blob;
        var clipItem = new window.ClipboardItem(itemData);
        var writePromise = navigator.clipboard.write([clipItem]);
        if (writePromise && typeof writePromise.then === "function") {
          writePromise.then(
            function () {
              if (typeof cfg.onCopied === "function") {
                cfg.onCopied();
              }
            },
            function () {
              doDownload(blob, dataUrl);
            }
          );
        } else if (typeof cfg.onCopied === "function") {
          cfg.onCopied();
        }
      } catch (err) {
        doDownload(blob, dataUrl);
      }
    }

    function handleResolved(blob, dataUrl) {
      if (!blob && !dataUrl) {
        notifyError(new Error("PNG export unavailable"));
        return;
      }

      if (mode !== "share") {
        doDownload(blob, dataUrl);
        return;
      }

      if (blob && canShareFiles()) {
        try {
          var file = new File([blob], fileName, { type: "image/png" });
          var sharePromise = navigator.share({
            files: [file],
            title: title,
            text: text
          });
          if (sharePromise && typeof sharePromise.then === "function") {
            sharePromise.then(
              function () {
                if (typeof cfg.onShared === "function") {
                  cfg.onShared();
                }
              },
              function (err) {
                if (err && err.name === "AbortError") {
                  if (typeof cfg.onCanceled === "function") {
                    cfg.onCanceled();
                  }
                  return;
                }
                tryClipboardCopy(blob, dataUrl);
              }
            );
          } else if (typeof cfg.onShared === "function") {
            cfg.onShared();
          }
          return;
        } catch (shareErr) {
          if (shareErr && shareErr.name === "AbortError") {
            if (typeof cfg.onCanceled === "function") {
              cfg.onCanceled();
            }
            return;
          }
          tryClipboardCopy(blob, dataUrl);
          return;
        }
      }

      if (blob && canCopyPngToClipboard()) {
        tryClipboardCopy(blob, dataUrl);
        return;
      }

      doDownload(blob, dataUrl);
    }

    if (cfg.blob) {
      handleResolved(cfg.blob, null);
      return;
    }

    if (cfg.canvas && typeof cfg.canvas.toBlob === "function") {
      try {
        cfg.canvas.toBlob(function (blob) {
          if (blob) {
            handleResolved(blob, null);
            return;
          }
          var fallbackUrl = resolveCanvasDataUrl(cfg.canvas);
          handleResolved(dataUrlToBlob(fallbackUrl), fallbackUrl);
        }, "image/png");
        return;
      } catch (toBlobErr) {
        var catchUrl = resolveCanvasDataUrl(cfg.canvas);
        handleResolved(dataUrlToBlob(catchUrl), catchUrl);
        return;
      }
    }

    if (cfg.canvas) {
      var dataUrl = resolveCanvasDataUrl(cfg.canvas);
      handleResolved(dataUrlToBlob(dataUrl), dataUrl);
      return;
    }

    handleResolved(null, null);
  }

  var helpers = {
    formatNumber: formatNumber,
    formatSpanishNumber: formatSpanishNumber,
    formatCurrency: formatCurrency,
    formatPct: formatPct,
    getMonthKey: getMonthKey,
    isReducedMotion: isReducedMotion,
    joinParticipants: joinParticipants,
    slugifyPeriod: slugifyPeriod,
    createSvgElement: createSvgElement,
    canShareFiles: canShareFiles,
    canCopyPngToClipboard: canCopyPngToClipboard,
    triggerPngDownload: triggerPngDownload,
    shareOrDownloadPng: shareOrDownloadPng
  };

  /* ------------------------------------------------------------------------
     Procedural Offline Web Audio Soundtrack Engine (100% Web Audio API)
     ------------------------------------------------------------------------ */

  var AudioCtxCtor = window.AudioContext || window.webkitAudioContext || null;
  var MASTER_VOLUME = 0.78;
  var GAIN_EPSILON = 0.0001;
  var SCHEDULER_INTERVAL_MS = 25;
  var SCHEDULE_AHEAD_SEC = 0.14;
  var DEFAULT_AUDIO_BPM = 112;
  var DEFAULT_AUDIO_CHORDS = [
    [53, 57, 60, 64],
    [52, 55, 60, 62],
    [50, 53, 57, 60],
    [50, 53, 58, 62]
  ];
  var DEFAULT_AUDIO_BASS = [41, 36, 38, 34];

  function safeDecodeQueryToken(token) {
    try {
      return decodeURIComponent(String(token || "").replace(/\+/g, " "));
    } catch (err) {
      return String(token || "");
    }
  }

  function parseMuteQueryParam() {
    try {
      var search = window.location && window.location.search ? String(window.location.search) : "";
      if (!search || search.charAt(0) !== "?") {
        return false;
      }
      var query = search.slice(1);
      if (!query) {
        return false;
      }
      var pairs = query.split("&");
      for (var i = 0; i < pairs.length; i++) {
        var part = pairs[i];
        if (!part) {
          continue;
        }
        var eqIdx = part.indexOf("=");
        var rawKey = eqIdx === -1 ? part : part.slice(0, eqIdx);
        var rawVal = eqIdx === -1 ? "" : part.slice(eqIdx + 1);
        var key = safeDecodeQueryToken(rawKey).toLowerCase();
        var val = safeDecodeQueryToken(rawVal).toLowerCase();
        if (key === "mute" && (eqIdx === -1 || val === "" || val === "1" || val === "true")) {
          return true;
        }
        if ((key === "sound" || key === "audio") && (val === "0" || val === "false" || val === "off")) {
          return true;
        }
      }
    } catch (err) {
      // Ignore malformed location search values safely.
    }
    return false;
  }

  var initialMuteFromQuery = parseMuteQueryParam();

  var audioState = {
    started: false,
    muted: initialMuteFromQuery,
    userExplicitMute: initialMuteFromQuery,
    constructionFailed: false,
    energy: null,
    currentStep: 0,
    nextStepTime: 0,
    schedulerTimerId: null,
    activeCueHandles: []
  };

  var audioConfig = {
    bpm: DEFAULT_AUDIO_BPM,
    chords: DEFAULT_AUDIO_CHORDS.slice(),
    bass: DEFAULT_AUDIO_BASS.slice(),
    totalSteps: DEFAULT_AUDIO_CHORDS.length * 16
  };

  var audioCtx = null;
  var masterGain = null;
  var compressorNode = null;
  var dryBus = null;
  var reverbSend = null;
  var convolverNode = null;
  var reverbReturn = null;
  var delaySend = null;
  var delayNode = null;
  var delayFilter = null;
  var delayFeedback = null;
  var delayReturn = null;
  var noiseBuffer = null;

  function cloneChords(chords) {
    var out = [];
    for (var i = 0; i < chords.length; i++) {
      out.push(chords[i].slice());
    }
    return out;
  }

  function isValidMidiList(arr) {
    if (!Array.isArray(arr) || arr.length === 0) {
      return false;
    }
    for (var i = 0; i < arr.length; i++) {
      if (typeof arr[i] !== "number" || !isFinite(arr[i])) {
        return false;
      }
    }
    return true;
  }

  function configureAudio(cfg) {
    var bpm = DEFAULT_AUDIO_BPM;
    var chords = cloneChords(DEFAULT_AUDIO_CHORDS);
    var bass = DEFAULT_AUDIO_BASS.slice();

    if (cfg && typeof cfg === "object") {
      if (typeof cfg.bpm === "number" && isFinite(cfg.bpm) && cfg.bpm > 0) {
        bpm = Math.max(40, Math.min(220, cfg.bpm));
      }
      if (Array.isArray(cfg.chords) && cfg.chords.length > 0) {
        var validChords = [];
        for (var i = 0; i < cfg.chords.length; i++) {
          if (isValidMidiList(cfg.chords[i])) {
            validChords.push(cfg.chords[i].slice());
          }
        }
        if (validChords.length > 0) {
          chords = validChords;
        }
      }
      if (isValidMidiList(cfg.bass)) {
        bass = cfg.bass.slice();
      }
    }

    audioConfig.bpm = bpm;
    audioConfig.chords = chords;
    audioConfig.bass = bass;
    audioConfig.totalSteps = Math.max(16, chords.length * 16);
    audioState.currentStep = audioState.currentStep % audioConfig.totalSteps;

    if (audioCtx && delayNode && delayNode.delayTime) {
      var dottedEighth = Math.min(0.9, getStepDurationSec() * 3);
      try {
        delayNode.delayTime.setValueAtTime(dottedEighth, audioCtx.currentTime);
      } catch (err) {
        delayNode.delayTime.value = dottedEighth;
      }
    }
  }

  function getStepDurationSec() {
    return 60 / audioConfig.bpm / 4;
  }

  function midiToFreq(midi) {
    return 440 * Math.pow(2, (midi - 69) / 12);
  }

  function isAudioSupported() {
    return Boolean(AudioCtxCtor && !audioState.constructionFailed);
  }

  function isAudioSuspended() {
    return Boolean(state.manualPaused || state.holdPaused || state.drawerOpen || document.hidden);
  }

  function isAudioPlaying() {
    return Boolean(audioState.started && !audioState.muted && !isAudioSuspended());
  }

  function createNoiseBuffer(ctx) {
    var rate = ctx.sampleRate || 44100;
    var length = Math.max(1, Math.floor(rate * 2.0));
    var buffer = ctx.createBuffer(1, length, rate);
    var data = buffer.getChannelData(0);
    for (var i = 0; i < length; i++) {
      data[i] = Math.random() * 2 - 1;
    }
    return buffer;
  }

  function createReverbImpulse(ctx) {
    var rate = ctx.sampleRate || 44100;
    var length = Math.max(1, Math.floor(rate * 1.4));
    var channels = 2;
    var impulse = ctx.createBuffer(channels, length, rate);
    var fadeInSamples = Math.max(1, Math.floor(rate * 0.005));
    for (var ch = 0; ch < channels; ch++) {
      var data = impulse.getChannelData(ch);
      var lp = 0;
      for (var i = 0; i < length; i++) {
        var white = Math.random() * 2 - 1;
        lp = lp * 0.48 + white * 0.52;
        var fadeIn = i < fadeInSamples ? i / fadeInSamples : 1;
        var decay = Math.pow(1 - i / length, 2.8);
        data[i] = lp * fadeIn * decay * 0.42;
      }
    }
    return impulse;
  }

  function ensureAudioContext() {
    if (audioCtx) {
      return true;
    }
    if (!isAudioSupported()) {
      return false;
    }
    try {
      audioCtx = new AudioCtxCtor();
      masterGain = audioCtx.createGain();
      masterGain.gain.value = !audioState.muted && !isAudioSuspended() ? MASTER_VOLUME : 0;
      masterGain.connect(audioCtx.destination);

      if (typeof audioCtx.createDynamicsCompressor === "function") {
        compressorNode = audioCtx.createDynamicsCompressor();
        compressorNode.threshold.value = -16;
        compressorNode.knee.value = 18;
        compressorNode.ratio.value = 4;
        compressorNode.attack.value = 0.004;
        compressorNode.release.value = 0.18;
        compressorNode.connect(masterGain);
      } else {
        compressorNode = masterGain;
      }

      dryBus = audioCtx.createGain();
      dryBus.gain.value = 0.85;
      dryBus.connect(compressorNode);

      noiseBuffer = createNoiseBuffer(audioCtx);

      reverbSend = audioCtx.createGain();
      reverbSend.gain.value = 1.0;
      if (typeof audioCtx.createConvolver === "function") {
        convolverNode = audioCtx.createConvolver();
        convolverNode.buffer = createReverbImpulse(audioCtx);
        reverbReturn = audioCtx.createGain();
        reverbReturn.gain.value = 0.28;
        reverbSend.connect(convolverNode);
        convolverNode.connect(reverbReturn);
        reverbReturn.connect(compressorNode);
      } else {
        reverbSend.connect(compressorNode);
      }

      delaySend = audioCtx.createGain();
      delaySend.gain.value = 1.0;
      if (typeof audioCtx.createDelay === "function") {
        delayNode = audioCtx.createDelay(1.0);
        delayNode.delayTime.value = Math.min(0.9, getStepDurationSec() * 3);
        delayFeedback = audioCtx.createGain();
        delayFeedback.gain.value = 0.3;
        delayReturn = audioCtx.createGain();
        delayReturn.gain.value = 0.22;
        if (typeof audioCtx.createBiquadFilter === "function") {
          delayFilter = audioCtx.createBiquadFilter();
          delayFilter.type = "lowpass";
          delayFilter.frequency.value = 2300;
          delaySend.connect(delayNode);
          delayNode.connect(delayFilter);
          delayFilter.connect(delayFeedback);
          delayFeedback.connect(delayNode);
          delayFilter.connect(delayReturn);
          delayReturn.connect(compressorNode);
        } else {
          delaySend.connect(delayNode);
          delayNode.connect(delayFeedback);
          delayFeedback.connect(delayNode);
          delayNode.connect(delayReturn);
          delayReturn.connect(compressorNode);
        }
      } else {
        delaySend.connect(compressorNode);
      }

      return true;
    } catch (err) {
      audioState.constructionFailed = true;
      audioCtx = null;
      masterGain = null;
      return false;
    }
  }

  function resumeAudioContext() {
    if (!audioCtx || audioCtx.state !== "suspended" || typeof audioCtx.resume !== "function") {
      return;
    }
    try {
      var res = audioCtx.resume();
      if (res && typeof res.catch === "function") {
        res.catch(function () {});
      }
    } catch (err) {
      // Ignore resume restrictions outside active user gestures.
    }
  }

  function rampMasterGain(targetVal, durationSec) {
    if (!audioCtx || !masterGain || !masterGain.gain) {
      return;
    }
    var now = audioCtx.currentTime;
    var param = masterGain.gain;
    var dur = typeof durationSec === "number" && durationSec > 0 ? durationSec : 0.05;
    try {
      if (typeof param.cancelScheduledValues === "function") {
        param.cancelScheduledValues(now);
      }
      if (typeof param.setValueAtTime === "function") {
        param.setValueAtTime(param.value, now);
      }
      if (typeof param.linearRampToValueAtTime === "function") {
        param.linearRampToValueAtTime(targetVal, now + dur);
      } else {
        param.value = targetVal;
      }
    } catch (err) {
      param.value = targetVal;
    }
  }

  function routeOutput(node, dryLevel, reverbLevel, delayLevel) {
    if (dryBus && dryLevel > 0) {
      var drySend = audioCtx.createGain();
      drySend.gain.value = dryLevel;
      node.connect(drySend);
      drySend.connect(dryBus);
    }
    if (reverbSend && reverbLevel > 0) {
      var rev = audioCtx.createGain();
      rev.gain.value = reverbLevel;
      node.connect(rev);
      rev.connect(reverbSend);
    }
    if (delaySend && delayLevel > 0) {
      var del = audioCtx.createGain();
      del.gain.value = delayLevel;
      node.connect(del);
      del.connect(delaySend);
    }
  }

  function schedulePad(time, chord, barDurationSec, energy) {
    if (!audioCtx || !Array.isArray(chord) || chord.length === 0) {
      return;
    }
    var padFilter = audioCtx.createBiquadFilter();
    padFilter.type = "lowpass";
    padFilter.frequency.setValueAtTime(920 + energy * 180, time);
    padFilter.Q.value = 0.7;

    var padGain = audioCtx.createGain();
    var totalEnd = time + barDurationSec + 0.35;
    var peak = energy >= 2 ? 0.025 : 0.022;
    padGain.gain.setValueAtTime(GAIN_EPSILON, time);
    padGain.gain.linearRampToValueAtTime(peak, time + 0.26);
    padGain.gain.setValueAtTime(peak, time + Math.max(0.3, barDurationSec - 0.1));
    padGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, totalEnd);

    padFilter.connect(padGain);
    routeOutput(padGain, 0.72, 0.45, 0);

    for (var i = 0; i < chord.length; i++) {
      var osc = audioCtx.createOscillator();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(midiToFreq(chord[i]), time);
      osc.detune.setValueAtTime(i % 2 === 0 ? -4 : 4, time);
      osc.connect(padFilter);
      osc.start(time);
      osc.stop(totalEnd + 0.03);
    }
  }

  function schedulePluck(time, midiNote, energy) {
    if (!audioCtx) {
      return;
    }
    var osc = audioCtx.createOscillator();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(midiToFreq(midiNote), time);

    var filter = audioCtx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(2200 + energy * 320, time);
    filter.Q.value = 1.0;

    var gain = audioCtx.createGain();
    var decay = energy >= 3 ? 0.17 : 0.22;
    var peak = energy >= 2 ? 0.08 : 0.068;
    gain.gain.setValueAtTime(GAIN_EPSILON, time);
    gain.gain.linearRampToValueAtTime(peak, time + 0.006);
    gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, time + decay);

    osc.connect(filter);
    filter.connect(gain);
    routeOutput(gain, 0.85, 0.28, 0.34);

    osc.start(time);
    osc.stop(time + decay + 0.03);
  }

  function scheduleKick(time, energy) {
    if (!audioCtx) {
      return;
    }
    var osc = audioCtx.createOscillator();
    osc.type = "sine";
    osc.frequency.setValueAtTime(132, time);
    osc.frequency.exponentialRampToValueAtTime(46, time + 0.085);

    var gain = audioCtx.createGain();
    var peak = energy >= 3 ? 0.44 : 0.36;
    gain.gain.setValueAtTime(GAIN_EPSILON, time);
    gain.gain.linearRampToValueAtTime(peak, time + 0.004);
    gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, time + 0.24);

    osc.connect(gain);
    if (dryBus) {
      gain.connect(dryBus);
    }
    osc.start(time);
    osc.stop(time + 0.26);
  }

  function scheduleBass(time, midiNote, energy) {
    if (!audioCtx) {
      return;
    }
    var freq = midiToFreq(midiNote);
    var tri = audioCtx.createOscillator();
    tri.type = "triangle";
    tri.frequency.setValueAtTime(freq, time);

    var saw = audioCtx.createOscillator();
    saw.type = "sawtooth";
    saw.frequency.setValueAtTime(freq, time);

    var triMix = audioCtx.createGain();
    triMix.gain.value = 0.72;
    var sawMix = audioCtx.createGain();
    sawMix.gain.value = 0.28;

    var filter = audioCtx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(energy >= 3 ? 620 : 500, time);
    filter.frequency.exponentialRampToValueAtTime(175, time + 0.16);
    filter.Q.value = 1.9;

    var gain = audioCtx.createGain();
    var peak = energy >= 3 ? 0.24 : 0.2;
    gain.gain.setValueAtTime(GAIN_EPSILON, time);
    gain.gain.linearRampToValueAtTime(peak, time + 0.008);
    gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, time + 0.22);

    tri.connect(triMix);
    saw.connect(sawMix);
    triMix.connect(filter);
    sawMix.connect(filter);
    filter.connect(gain);
    if (dryBus) {
      gain.connect(dryBus);
    }

    tri.start(time);
    saw.start(time);
    tri.stop(time + 0.24);
    saw.stop(time + 0.24);
  }

  function scheduleHat(time, level, decaySec) {
    if (!audioCtx || !noiseBuffer) {
      return;
    }
    var src = audioCtx.createBufferSource();
    src.buffer = noiseBuffer;

    var filter = audioCtx.createBiquadFilter();
    filter.type = "highpass";
    filter.frequency.setValueAtTime(7200, time);

    var gain = audioCtx.createGain();
    var decay = decaySec || 0.045;
    gain.gain.setValueAtTime(GAIN_EPSILON, time);
    gain.gain.linearRampToValueAtTime(level, time + 0.002);
    gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, time + decay);

    src.connect(filter);
    filter.connect(gain);
    routeOutput(gain, 0.85, 0.12, 0);

    src.start(time);
    src.stop(time + decay + 0.02);
  }

  function scheduleClap(time) {
    if (!audioCtx || !noiseBuffer) {
      return;
    }
    var src = audioCtx.createBufferSource();
    src.buffer = noiseBuffer;

    var filter = audioCtx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.setValueAtTime(1450, time);
    filter.Q.value = 1.4;

    var gain = audioCtx.createGain();
    gain.gain.setValueAtTime(GAIN_EPSILON, time);
    gain.gain.linearRampToValueAtTime(0.14, time + 0.003);
    gain.gain.exponentialRampToValueAtTime(0.015, time + 0.01);
    gain.gain.setValueAtTime(0.15, time + 0.011);
    gain.gain.exponentialRampToValueAtTime(0.018, time + 0.021);
    gain.gain.setValueAtTime(0.16, time + 0.022);
    gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, time + 0.16);

    src.connect(filter);
    filter.connect(gain);
    routeOutput(gain, 0.82, 0.36, 0.12);

    src.start(time);
    src.stop(time + 0.18);
  }

  function scheduleStep(stepIndex, time) {
    var energy = audioState.energy != null ? audioState.energy : 1;
    if (energy <= 0 || !audioCtx) {
      return;
    }

    var barIdx = Math.floor(stepIndex / 16) % audioConfig.chords.length;
    var stepInBar = stepIndex % 16;
    var chord = audioConfig.chords[barIdx];
    var bassMidi = audioConfig.bass[barIdx % audioConfig.bass.length];
    var stepDur = getStepDurationSec();

    if (energy >= 1 && stepInBar === 0) {
      schedulePad(time, chord, stepDur * 16, energy);
    }

    if (energy >= 1) {
      var pluckSteps =
        energy === 1
          ? [0, 3, 6, 10, 12]
          : energy === 2
            ? [0, 2, 3, 6, 8, 10, 12, 14]
            : [0, 2, 3, 6, 8, 10, 12, 14, 15];
      var pluckIdx = pluckSteps.indexOf(stepInBar);
      if (pluckIdx !== -1 && chord && chord.length > 0) {
        var note = chord[pluckIdx % chord.length];
        if (stepInBar === 6 || stepInBar === 14) {
          note += 12;
        }
        schedulePluck(time, note, energy);
      }
    }

    if (energy >= 2 && stepInBar % 4 === 0) {
      scheduleKick(time, energy);
    }

    if (energy >= 2) {
      var bassSteps = energy >= 3 ? [0, 3, 6, 8, 10, 14] : [0, 3, 8, 11];
      if (bassSteps.indexOf(stepInBar) !== -1) {
        var bNote = bassMidi;
        if (energy >= 3 && (stepInBar === 10 || stepInBar === 14)) {
          bNote += 12;
        }
        scheduleBass(time, bNote, energy);
      }
    }

    if (energy >= 4) {
      if (stepInBar % 4 === 2) {
        var openHat = stepInBar === 14 && barIdx % 2 === 1;
        scheduleHat(time, openHat ? 0.08 : 0.068, openHat ? 0.13 : 0.05);
      } else if (stepInBar % 4 === 0) {
        scheduleHat(time, 0.042, 0.04);
      } else {
        scheduleHat(time, 0.026, 0.032);
      }
    } else if (energy >= 2) {
      if (stepInBar % 4 === 2) {
        scheduleHat(time, energy >= 3 ? 0.064 : 0.052, 0.046);
      } else if (energy >= 3 && stepInBar === 15) {
        scheduleHat(time, 0.032, 0.035);
      }
    }

    if (energy >= 3 && (stepInBar === 4 || stepInBar === 12)) {
      scheduleClap(time);
    }
  }

  function schedulerTick() {
    if (!isAudioPlaying() || !audioCtx) {
      stopScheduler();
      return;
    }
    var now = audioCtx.currentTime;
    var horizon = now + SCHEDULE_AHEAD_SEC;
    if (audioState.nextStepTime < now - 0.25) {
      audioState.nextStepTime = now + 0.05;
    }
    var stepDur = getStepDurationSec();
    while (audioState.nextStepTime < horizon) {
      scheduleStep(audioState.currentStep, audioState.nextStepTime);
      audioState.nextStepTime += stepDur;
      audioState.currentStep = (audioState.currentStep + 1) % audioConfig.totalSteps;
    }
  }

  function startScheduler() {
    if (!audioCtx || audioState.schedulerTimerId !== null || !isAudioPlaying()) {
      return;
    }
    audioState.nextStepTime = Math.max(audioState.nextStepTime || 0, audioCtx.currentTime + 0.05);
    audioState.schedulerTimerId = setInterval(schedulerTick, SCHEDULER_INTERVAL_MS);
  }

  function stopScheduler() {
    if (audioState.schedulerTimerId !== null) {
      clearInterval(audioState.schedulerTimerId);
      audioState.schedulerTimerId = null;
    }
  }

  function registerCueHandle(nodes, gains, endTime) {
    var handle = {
      active: true,
      timerId: null,
      stop: function (immediateTime) {
        if (!handle.active) {
          return;
        }
        handle.active = false;
        if (handle.timerId !== null) {
          clearTimeout(handle.timerId);
          handle.timerId = null;
        }
        var t =
          typeof immediateTime === "number"
            ? immediateTime
            : audioCtx
              ? audioCtx.currentTime
              : 0;
        for (var gIdx = 0; gIdx < gains.length; gIdx++) {
          var g = gains[gIdx];
          try {
            if (g && g.gain) {
              g.gain.cancelScheduledValues(t);
              g.gain.setValueAtTime(g.gain.value, t);
              g.gain.linearRampToValueAtTime(0, t + 0.02);
            }
          } catch (err) {
            // Ignore envelope cleanup errors on completed nodes.
          }
        }
        for (var nIdx = 0; nIdx < nodes.length; nIdx++) {
          var node = nodes[nIdx];
          try {
            if (node && typeof node.stop === "function") {
              node.stop(t + 0.025);
            }
          } catch (err2) {
            // Ignore already-stopped scheduled audio sources.
          }
        }
      }
    };
    audioState.activeCueHandles.push(handle);
    var now = audioCtx ? audioCtx.currentTime : 0;
    var delayMs = Math.max(50, Math.ceil((endTime - now) * 1000) + 120);
    handle.timerId = setTimeout(function () {
      handle.active = false;
      handle.timerId = null;
      audioState.activeCueHandles = audioState.activeCueHandles.filter(function (item) {
        return item !== handle;
      });
    }, delayMs);
    return handle;
  }

  function stopCues() {
    var handles = audioState.activeCueHandles.slice();
    audioState.activeCueHandles = [];
    var now = audioCtx ? audioCtx.currentTime : 0;
    for (var i = 0; i < handles.length; i++) {
      handles[i].stop(now);
    }
  }

  function playCueRiser(opts) {
    if (!audioCtx || !noiseBuffer) {
      return;
    }
    var dur =
      opts && typeof opts.duration === "number" && isFinite(opts.duration) && opts.duration > 0
        ? Math.max(0.2, Math.min(6.0, opts.duration))
        : 1.4;
    var now = audioCtx.currentTime;
    var end = now + dur;
    var nodes = [];
    var gains = [];

    var noiseSrc = audioCtx.createBufferSource();
    noiseSrc.buffer = noiseBuffer;
    noiseSrc.loop = true;

    var bpFilter = audioCtx.createBiquadFilter();
    bpFilter.type = "bandpass";
    bpFilter.Q.value = 2.8;
    bpFilter.frequency.setValueAtTime(280, now);
    bpFilter.frequency.exponentialRampToValueAtTime(4200, end);

    var sweepGain = audioCtx.createGain();
    sweepGain.gain.setValueAtTime(GAIN_EPSILON, now);
    sweepGain.gain.exponentialRampToValueAtTime(0.16, Math.max(now + 0.05, end - 0.04));
    sweepGain.gain.linearRampToValueAtTime(GAIN_EPSILON, end + 0.03);

    noiseSrc.connect(bpFilter);
    bpFilter.connect(sweepGain);
    routeOutput(sweepGain, 0.78, 0.35, 0);
    noiseSrc.start(now);
    noiseSrc.stop(end + 0.04);
    nodes.push(noiseSrc);
    gains.push(sweepGain);

    var tickCount = 10;
    for (var k = 0; k < tickCount; k++) {
      var u = k / tickCount;
      var tickOffset = dur * (1 - Math.pow(1 - u, 1.65));
      var tickTime = now + tickOffset;
      var tickOsc = audioCtx.createOscillator();
      tickOsc.type = "triangle";
      tickOsc.frequency.setValueAtTime(660 + u * 660, tickTime);

      var tickGain = audioCtx.createGain();
      tickGain.gain.setValueAtTime(GAIN_EPSILON, tickTime);
      tickGain.gain.linearRampToValueAtTime(0.04 + u * 0.03, tickTime + 0.004);
      tickGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, tickTime + 0.036);

      tickOsc.connect(tickGain);
      routeOutput(tickGain, 0.75, 0.25, 0.15);
      tickOsc.start(tickTime);
      tickOsc.stop(tickTime + 0.05);
      nodes.push(tickOsc);
      gains.push(tickGain);
    }

    registerCueHandle(nodes, gains, end + 0.06);
  }

  function playCueImpact() {
    if (!audioCtx) {
      return;
    }
    var now = audioCtx.currentTime;
    var nodes = [];
    var gains = [];

    // Deep sub kick drop
    var kickOsc = audioCtx.createOscillator();
    kickOsc.type = "sine";
    kickOsc.frequency.setValueAtTime(112, now);
    kickOsc.frequency.exponentialRampToValueAtTime(38, now + 0.14);

    var kickGain = audioCtx.createGain();
    kickGain.gain.setValueAtTime(GAIN_EPSILON, now);
    kickGain.gain.linearRampToValueAtTime(0.48, now + 0.005);
    kickGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.45);

    kickOsc.connect(kickGain);
    if (dryBus) {
      kickGain.connect(dryBus);
    }
    kickOsc.start(now);
    kickOsc.stop(now + 0.48);
    nodes.push(kickOsc);
    gains.push(kickGain);

    // Airy shimmer burst
    if (noiseBuffer) {
      var shimSrc = audioCtx.createBufferSource();
      shimSrc.buffer = noiseBuffer;

      var shimFilter = audioCtx.createBiquadFilter();
      shimFilter.type = "highpass";
      shimFilter.frequency.setValueAtTime(2400, now);
      shimFilter.frequency.exponentialRampToValueAtTime(6000, now + 0.55);

      var shimGain = audioCtx.createGain();
      shimGain.gain.setValueAtTime(GAIN_EPSILON, now);
      shimGain.gain.linearRampToValueAtTime(0.14, now + 0.015);
      shimGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.65);

      shimSrc.connect(shimFilter);
      shimFilter.connect(shimGain);
      routeOutput(shimGain, 0.55, 0.65, 0.2);
      shimSrc.start(now);
      shimSrc.stop(now + 0.68);
      nodes.push(shimSrc);
      gains.push(shimGain);
    }

    // Harmonic bell chord derived from current bar chord
    var barIdx = Math.floor(audioState.currentStep / 16) % audioConfig.chords.length;
    var chord = audioConfig.chords[barIdx] || DEFAULT_AUDIO_CHORDS[0];
    var bellNotes = [chord[0] + 12, chord[Math.min(2, chord.length - 1)] + 12, chord[chord.length - 1] + 12];
    for (var i = 0; i < bellNotes.length; i++) {
      var bellOsc = audioCtx.createOscillator();
      bellOsc.type = i === 0 ? "triangle" : "sine";
      bellOsc.frequency.setValueAtTime(midiToFreq(bellNotes[i]), now);

      var bellGain = audioCtx.createGain();
      bellGain.gain.setValueAtTime(GAIN_EPSILON, now);
      bellGain.gain.linearRampToValueAtTime(0.075, now + 0.008);
      bellGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.85);

      bellOsc.connect(bellGain);
      routeOutput(bellGain, 0.72, 0.52, 0.3);
      bellOsc.start(now);
      bellOsc.stop(now + 0.88);
      nodes.push(bellOsc);
      gains.push(bellGain);
    }

    // Re-align the 16th-note step grid to the impact transient
    var barBase = Math.floor(audioState.currentStep / 16) * 16;
    audioState.currentStep = (barBase + 1) % audioConfig.totalSteps;
    audioState.nextStepTime = now + getStepDurationSec();

    registerCueHandle(nodes, gains, now + 0.9);
  }

  function playCueSparkle() {
    if (!audioCtx) {
      return;
    }
    var now = audioCtx.currentTime;
    var barIdx = Math.floor(audioState.currentStep / 16) % audioConfig.chords.length;
    var chord = audioConfig.chords[barIdx] || DEFAULT_AUDIO_CHORDS[0];
    var notes = [];
    for (var i = 0; i < 4; i++) {
      notes.push(chord[i % chord.length] + 24);
    }
    var nodes = [];
    var gains = [];
    for (var k = 0; k < notes.length; k++) {
      var t = now + k * 0.048;
      var osc = audioCtx.createOscillator();
      osc.type = "sine";
      osc.frequency.setValueAtTime(midiToFreq(notes[k]), t);

      var gain = audioCtx.createGain();
      gain.gain.setValueAtTime(GAIN_EPSILON, t);
      gain.gain.linearRampToValueAtTime(0.075, t + 0.004);
      gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, t + 0.36);

      osc.connect(gain);
      routeOutput(gain, 0.72, 0.48, 0.32);
      osc.start(t);
      osc.stop(t + 0.39);
      nodes.push(osc);
      gains.push(gain);
    }
    registerCueHandle(nodes, gains, now + 0.58);
  }

  function playCueTap() {
    if (!audioCtx) {
      return;
    }
    var now = audioCtx.currentTime;
    var nodes = [];
    var gains = [];

    var osc = audioCtx.createOscillator();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(920, now);
    osc.frequency.exponentialRampToValueAtTime(420, now + 0.018);

    var gain = audioCtx.createGain();
    gain.gain.setValueAtTime(GAIN_EPSILON, now);
    gain.gain.linearRampToValueAtTime(0.075, now + 0.002);
    gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.024);

    osc.connect(gain);
    if (dryBus) {
      gain.connect(dryBus);
    }
    osc.start(now);
    osc.stop(now + 0.03);
    nodes.push(osc);
    gains.push(gain);

    if (noiseBuffer) {
      var nSrc = audioCtx.createBufferSource();
      nSrc.buffer = noiseBuffer;
      var bp = audioCtx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.setValueAtTime(3200, now);
      bp.Q.value = 1.6;
      var nGain = audioCtx.createGain();
      nGain.gain.setValueAtTime(GAIN_EPSILON, now);
      nGain.gain.linearRampToValueAtTime(0.04, now + 0.001);
      nGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.012);
      nSrc.connect(bp);
      bp.connect(nGain);
      if (dryBus) {
        nGain.connect(dryBus);
      }
      nSrc.start(now);
      nSrc.stop(now + 0.02);
      nodes.push(nSrc);
      gains.push(nGain);
    }

    registerCueHandle(nodes, gains, now + 0.04);
  }

  function playCueStamp() {
    if (!audioCtx) {
      return;
    }
    var now = audioCtx.currentTime;
    var nodes = [];
    var gains = [];

    // Tactile ink-stamp thud
    var thudOsc = audioCtx.createOscillator();
    thudOsc.type = "sine";
    thudOsc.frequency.setValueAtTime(160, now);
    thudOsc.frequency.exponentialRampToValueAtTime(52, now + 0.07);

    var thudGain = audioCtx.createGain();
    thudGain.gain.setValueAtTime(GAIN_EPSILON, now);
    thudGain.gain.linearRampToValueAtTime(0.32, now + 0.004);
    thudGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.14);

    thudOsc.connect(thudGain);
    routeOutput(thudGain, 0.9, 0.14, 0);
    thudOsc.start(now);
    thudOsc.stop(now + 0.16);
    nodes.push(thudOsc);
    gains.push(thudGain);

    // Crisp paper/rubber transient
    if (noiseBuffer) {
      var snapSrc = audioCtx.createBufferSource();
      snapSrc.buffer = noiseBuffer;
      var snapFilter = audioCtx.createBiquadFilter();
      snapFilter.type = "bandpass";
      snapFilter.frequency.setValueAtTime(1800, now);
      snapFilter.Q.value = 1.8;

      var snapGain = audioCtx.createGain();
      snapGain.gain.setValueAtTime(GAIN_EPSILON, now);
      snapGain.gain.linearRampToValueAtTime(0.14, now + 0.002);
      snapGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.038);

      snapSrc.connect(snapFilter);
      snapFilter.connect(snapGain);
      routeOutput(snapGain, 0.85, 0.22, 0);
      snapSrc.start(now);
      snapSrc.stop(now + 0.05);
      nodes.push(snapSrc);
      gains.push(snapGain);
    }

    registerCueHandle(nodes, gains, now + 0.18);
  }

  function playCueType() {
    if (!audioCtx || isReducedMotion()) {
      return;
    }
    var now = audioCtx.currentTime;
    var nodes = [];
    var gains = [];

    var osc = audioCtx.createOscillator();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(1180, now);
    osc.frequency.exponentialRampToValueAtTime(640, now + 0.01);

    var gain = audioCtx.createGain();
    gain.gain.setValueAtTime(GAIN_EPSILON, now);
    gain.gain.linearRampToValueAtTime(0.026, now + 0.0015);
    gain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.011);

    osc.connect(gain);
    if (dryBus) {
      gain.connect(dryBus);
    }
    osc.start(now);
    osc.stop(now + 0.015);
    nodes.push(osc);
    gains.push(gain);

    if (noiseBuffer) {
      var nSrc = audioCtx.createBufferSource();
      nSrc.buffer = noiseBuffer;
      var bp = audioCtx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.setValueAtTime(3800, now);
      bp.Q.value = 2.1;

      var nGain = audioCtx.createGain();
      nGain.gain.setValueAtTime(GAIN_EPSILON, now);
      nGain.gain.linearRampToValueAtTime(0.024, now + 0.001);
      nGain.gain.exponentialRampToValueAtTime(GAIN_EPSILON, now + 0.009);

      nSrc.connect(bp);
      bp.connect(nGain);
      if (dryBus) {
        nGain.connect(dryBus);
      }
      nSrc.start(now);
      nSrc.stop(now + 0.014);
      nodes.push(nSrc);
      gains.push(nGain);
    }

    registerCueHandle(nodes, gains, now + 0.02);
  }

  function updateSoundUi() {
    var supported = isAudioSupported();
    var playing = isAudioPlaying();
    var armed = Boolean(
      supported &&
        state.currentIndex === 0 &&
        !audioState.started &&
        !audioState.userExplicitMute
    );
    if (btnSound) {
      btnSound.classList.toggle("is-hidden", !supported);
      btnSound.setAttribute("aria-pressed", playing ? "true" : "false");
      btnSound.setAttribute("aria-label", playing ? i18n.mute_sound : i18n.enable_sound);
      btnSound.classList.toggle("is-sound-active", playing);
      btnSound.classList.toggle("is-sound-armed", armed);
    }
    if (iconSoundOn && iconSoundOff) {
      iconSoundOn.classList.toggle("is-hidden", !playing);
      iconSoundOff.classList.toggle("is-hidden", playing);
    }
  }

  function syncAudioPlaybackState() {
    if (!audioState.started || !audioCtx) {
      updateSoundUi();
      return;
    }
    if (audioState.muted || isAudioSuspended()) {
      if (isAudioSuspended()) {
        stopCues();
      }
      rampMasterGain(0, 0.05);
      stopScheduler();
    } else {
      resumeAudioContext();
      rampMasterGain(MASTER_VOLUME, 0.05);
      startScheduler();
    }
    updateSoundUi();
  }

  function setAudioEnergy(level) {
    var num = Number(level);
    if (!isFinite(num)) {
      return audioState.energy != null ? audioState.energy : 1;
    }
    var clamped = Math.max(0, Math.min(4, Math.round(num)));
    audioState.energy = clamped;
    return clamped;
  }

  function unlockAudio() {
    if (!isAudioSupported() || audioState.userExplicitMute) {
      return false;
    }
    var wasStarted = audioState.started;
    if (!wasStarted) {
      if (!ensureAudioContext()) {
        updateSoundUi();
        return false;
      }
      audioState.started = true;
    }
    resumeAudioContext();
    if (audioState.energy === null) {
      setAudioEnergy(resolveSlideAudioEnergy(state.currentIndex));
    }
    if (isAudioPlaying()) {
      if (wasStarted) {
        rampMasterGain(MASTER_VOLUME, 0.05);
      }
      startScheduler();
    }
    updateSoundUi();
    return true;
  }

  function setAudioMuted(nextMuted) {
    var shouldMute = Boolean(nextMuted);
    audioState.muted = shouldMute;
    audioState.userExplicitMute = shouldMute;

    if (!isAudioSupported()) {
      updateSoundUi();
      return audioState.muted;
    }

    if (shouldMute) {
      stopCues();
      rampMasterGain(0, 0.05);
      stopScheduler();
      updateSoundUi();
    } else if (!audioState.started) {
      unlockAudio();
    } else {
      syncAudioPlaybackState();
    }
    return audioState.muted;
  }

  function toggleAudio() {
    if (!isAudioSupported()) {
      return false;
    }
    if (!audioState.started && !audioState.userExplicitMute) {
      audioState.muted = false;
      return unlockAudio();
    }
    if (audioState.userExplicitMute) {
      audioState.userExplicitMute = false;
      audioState.muted = false;
      if (!audioState.started) {
        return unlockAudio();
      }
      syncAudioPlaybackState();
      return true;
    }
    return !setAudioMuted(!audioState.muted);
  }

  function playAudioCue(name, opts) {
    if (!isAudioPlaying() || !audioCtx || !name) {
      return false;
    }
    if (name === "riser") {
      playCueRiser(opts);
      return true;
    }
    if (name === "impact") {
      playCueImpact();
      return true;
    }
    if (name === "sparkle") {
      playCueSparkle();
      return true;
    }
    if (name === "tap") {
      playCueTap();
      return true;
    }
    if (name === "stamp") {
      playCueStamp();
      return true;
    }
    if (name === "type") {
      if (isReducedMotion()) {
        return false;
      }
      playCueType();
      return true;
    }
    return false;
  }

  var audioController = {
    isSupported: isAudioSupported,
    isMuted: function () {
      return Boolean(audioState.muted);
    },
    isPlaying: isAudioPlaying,
    unlock: unlockAudio,
    toggle: toggleAudio,
    setMuted: setAudioMuted,
    setEnergy: setAudioEnergy,
    playCue: playAudioCue,
    stopCues: stopCues
  };

  /* ------------------------------------------------------------------------
     Player State & Animation Lifecycle
     ------------------------------------------------------------------------ */

  var state = {
    currentIndex: 0,
    slideVisitId: 0,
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

  function resolveSlideAudioEnergy(index) {
    var def = slideDefs[index];
    if (def && typeof def.audioEnergy === "number" && isFinite(def.audioEnergy)) {
      return Math.max(0, Math.min(4, Math.round(def.audioEnergy)));
    }
    if (totalSlides <= 1 || index === 0 || index === totalSlides - 1) {
      return 1;
    }
    return 2;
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
    stopCues();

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
     Pause-Aware RAF Loop & Declarative Animation Helpers ([data-count], [data-w])
     ------------------------------------------------------------------------ */

  function createPauseableRafLoop(durationMs, delayMs, onProgress, onDone) {
    var dur = Math.max(0, Number(durationMs) || 0);
    var delay = Math.max(0, Number(delayMs) || 0);
    var elapsed = 0;
    var lastTs = 0;
    var paused = isPlaybackPaused();
    var killed = false;
    var done = false;
    var rafId = null;

    function step(now) {
      rafId = null;
      if (killed || done) {
        return;
      }
      if (!paused) {
        if (lastTs > 0) {
          var delta = now - lastTs;
          if (delta > 0) {
            elapsed += Math.min(100, delta);
          }
        }
        lastTs = now;

        if (elapsed >= delay) {
          var activeElapsed = elapsed - delay;
          var progress = dur > 0 ? Math.min(1, activeElapsed / dur) : 1;
          if (onProgress) {
            onProgress(progress);
          }
          if (progress >= 1) {
            done = true;
            if (onDone) {
              onDone();
            }
            return;
          }
        }
      } else {
        lastTs = 0;
      }
      rafId = requestAnimationFrame(step);
    }

    var controller = {
      paused: function (nextPaused) {
        if (arguments.length === 0) {
          return paused;
        }
        var shouldPause = Boolean(nextPaused);
        if (shouldPause === paused) {
          return controller;
        }
        paused = shouldPause;
        lastTs = 0;
        if (!paused && !killed && !done && rafId === null) {
          rafId = requestAnimationFrame(step);
        }
        return controller;
      },
      kill: function () {
        killed = true;
        if (rafId !== null) {
          cancelAnimationFrame(rafId);
          rafId = null;
        }
        return controller;
      }
    };

    trackSubAnimation(controller);
    rafId = requestAnimationFrame(step);
    return controller;
  }

  function easeOutExpo(progress) {
    return progress >= 1 ? 1 : 1 - Math.pow(2, -10 * progress);
  }

  function parseDelayAttrMs(el, attrName, fallbackMs) {
    if (!el) {
      return fallbackMs;
    }
    var raw = el.getAttribute(attrName);
    if (raw !== null && raw !== "") {
      var parsed = Number(raw);
      if (isFinite(parsed) && parsed >= 0) {
        return parsed;
      }
    }
    if (el.style && typeof el.style.getPropertyValue === "function") {
      var cssDelay = (el.style.getPropertyValue("--delay") || "").trim();
      if (cssDelay) {
        if (cssDelay.slice(-2) === "ms") {
          var msVal = parseFloat(cssDelay);
          if (isFinite(msVal) && msVal >= 0) {
            return msVal;
          }
        } else if (cssDelay.slice(-1) === "s") {
          var secVal = parseFloat(cssDelay);
          if (isFinite(secVal) && secVal >= 0) {
            return secVal * 1000;
          }
        }
      }
    }
    return fallbackMs;
  }

  function collectMatchingElements(rootEl, selector) {
    if (!rootEl) {
      return [];
    }
    var list = [];
    if (typeof rootEl.matches === "function" && rootEl.matches(selector)) {
      list.push(rootEl);
    }
    if (typeof rootEl.querySelectorAll === "function") {
      var found = Array.prototype.slice.call(rootEl.querySelectorAll(selector));
      for (var i = 0; i < found.length; i += 1) {
        list.push(found[i]);
      }
    }
    return list;
  }

  function formatDeclarativeCount(el, value, isFinal) {
    if (isFinal) {
      var finalOverride = el.getAttribute("data-count-final");
      if (finalOverride !== null && finalOverride !== "") {
        return finalOverride;
      }
    }
    var fmt = (el.getAttribute("data-count-format") || "number").toLowerCase();
    var decAttr = el.getAttribute("data-count-decimals");
    var hasCustomDecimals = decAttr !== null && decAttr !== "" && isFinite(Number(decAttr));
    var decimals = hasCustomDecimals ? Math.max(0, Math.min(4, Math.round(Number(decAttr)))) : null;
    var prefix = el.getAttribute("data-count-prefix") || "";
    var suffix = el.getAttribute("data-count-suffix") || "";
    var body = "";

    if (fmt === "currency") {
      var currencySym = el.getAttribute("data-count-currency") || meta.currency_symbol || "€";
      if (hasCustomDecimals) {
        var numVal = Number(value);
        if (!isFinite(numVal)) {
          numVal = 0;
        }
        var roundedVal = Number(numVal.toFixed(decimals));
        var curSign = roundedVal < 0 ? "-" : "";
        var absText = formatNumber(Math.abs(roundedVal), decimals, lang);
        if (lang === "en") {
          body = EN_TIGHT_PREFIX_SYMBOLS[currencySym]
            ? curSign + currencySym + absText
            : curSign + currencySym + " " + absText;
        } else {
          body = curSign + absText + " " + currencySym;
        }
      } else {
        body = formatCurrency(value, currencySym, lang);
      }
    } else if (fmt === "pct") {
      if (hasCustomDecimals) {
        body = formatNumber(value, decimals, lang) + "%";
      } else {
        body = formatPct(value, lang);
      }
    } else {
      body = formatNumber(value, hasCustomDecimals ? decimals : 0, lang);
    }

    return prefix + body + suffix;
  }

  function animateCounts(rootEl, opts) {
    var options = opts || {};
    var includeManual = Boolean(options.includeManual);
    var force = Boolean(options.force);
    var timeline = options.timeline || null;
    var position = typeof options.position !== "undefined" ? options.position : undefined;
    var nodes = collectMatchingElements(rootEl, "[data-count]");
    var reduced = isReducedMotion();
    var animatedCount = 0;

    nodes.forEach(function (el) {
      if (!includeManual && el.getAttribute("data-declarative") === "manual") {
        return;
      }
      if (!force && el._twCountVisitId === state.slideVisitId) {
        return;
      }
      var targetVal = Number(el.getAttribute("data-count"));
      if (!isFinite(targetVal)) {
        return;
      }
      el._twCountVisitId = state.slideVisitId;
      animatedCount += 1;

      var fromRaw = el.getAttribute("data-count-from");
      var fromVal = fromRaw !== null && fromRaw !== "" && isFinite(Number(fromRaw)) ? Number(fromRaw) : 0;
      var durationRaw = el.getAttribute("data-count-duration");
      var durationMs =
        durationRaw !== null && durationRaw !== "" && isFinite(Number(durationRaw))
          ? Math.max(100, Number(durationRaw))
          : 920;
      var delayMs = parseDelayAttrMs(el, "data-count-delay", 120);
      var shouldBump = el.getAttribute("data-count-bump") === "true";

      if (reduced) {
        el.textContent = formatDeclarativeCount(el, targetVal, true);
        return;
      }

      el.textContent = formatDeclarativeCount(el, fromVal, false);

      if (gsapLib) {
        var proxy = { val: fromVal };
        var tweenVars = {
          val: targetVal,
          duration: durationMs / 1000,
          ease: EASE_EDITORIAL,
          onUpdate: function () {
            el.textContent = formatDeclarativeCount(el, proxy.val, false);
          },
          onComplete: function () {
            el.textContent = formatDeclarativeCount(el, targetVal, true);
            if (shouldBump) {
              triggerBump(el);
            }
          }
        };
        if (timeline && typeof timeline.to === "function") {
          var countPos =
            typeof position === "number" && delayMs > 0
              ? position + delayMs / 1000
              : position;
          if (delayMs > 0 && typeof position === "undefined") {
            tweenVars.delay = delayMs / 1000;
          }
          timeline.to(proxy, tweenVars, countPos);
        } else {
          tweenVars.delay = delayMs / 1000;
          trackSubAnimation(gsapLib.to(proxy, tweenVars));
        }
      } else {
        createPauseableRafLoop(
          durationMs,
          delayMs,
          function (progress) {
            var eased = easeOutExpo(progress);
            var currentVal = fromVal + (targetVal - fromVal) * eased;
            el.textContent = formatDeclarativeCount(el, currentVal, false);
          },
          function () {
            el.textContent = formatDeclarativeCount(el, targetVal, true);
            if (shouldBump) {
              triggerBump(el);
            }
          }
        );
      }
    });

    return animatedCount;
  }

  function animateWidths(rootEl, opts) {
    var options = opts || {};
    var includeManual = Boolean(options.includeManual);
    var force = Boolean(options.force);
    var timeline = options.timeline || null;
    var position = typeof options.position !== "undefined" ? options.position : undefined;
    var nodes = collectMatchingElements(rootEl, "[data-w]");
    var reduced = isReducedMotion();
    var animatedCount = 0;

    nodes.forEach(function (el) {
      if (!includeManual && el.getAttribute("data-declarative") === "manual") {
        return;
      }
      if (!force && el._twWidthVisitId === state.slideVisitId) {
        return;
      }
      var rawW = String(el.getAttribute("data-w") || "").trim();
      if (rawW.slice(-1) === "%") {
        rawW = rawW.slice(0, -1).trim();
      }
      var parsedW = Number(rawW);
      if (!isFinite(parsedW)) {
        return;
      }
      var targetPct = Math.max(0, Math.min(100, parsedW));
      el._twWidthVisitId = state.slideVisitId;
      animatedCount += 1;

      var durationRaw = el.getAttribute("data-w-duration");
      var durationMs =
        durationRaw !== null && durationRaw !== "" && isFinite(Number(durationRaw))
          ? Math.max(100, Number(durationRaw))
          : 740;
      var delayMs = parseDelayAttrMs(el, "data-w-delay", 220);

      if (reduced) {
        el.style.transition = "none";
        el.style.width = targetPct + "%";
        return;
      }

      el.style.transition = "none";
      el.style.width = "0%";

      if (gsapLib) {
        var toVars = {
          width: targetPct + "%",
          duration: durationMs / 1000,
          ease: EASE_EDITORIAL
        };
        if (timeline && typeof timeline.fromTo === "function") {
          var widthPos =
            typeof position === "number" && delayMs > 0
              ? position + delayMs / 1000
              : position;
          if (delayMs > 0 && typeof position === "undefined") {
            toVars.delay = delayMs / 1000;
          }
          timeline.fromTo(el, { width: "0%" }, toVars, widthPos);
        } else {
          toVars.delay = delayMs / 1000;
          trackSubAnimation(gsapLib.fromTo(el, { width: "0%" }, toVars));
        }
      } else {
        createPauseableRafLoop(
          durationMs,
          delayMs,
          function (progress) {
            var currentPct = targetPct * easeOutExpo(progress);
            el.style.width = currentPct.toFixed(2) + "%";
          },
          function () {
            el.style.width = targetPct + "%";
          }
        );
      }
    });

    return animatedCount;
  }

  function runDeclarativeAnimations(rootEl, opts) {
    var countAnimated = animateCounts(rootEl, opts);
    var widthAnimated = animateWidths(rootEl, opts);
    return {
      counts: countAnimated,
      widths: widthAnimated
    };
  }

  /* ------------------------------------------------------------------------
     Reusable Visual & Animation Patterns (ctx.patterns)
     ------------------------------------------------------------------------ */

  function splitCodePointsEs5(text) {
    var str = String(text == null ? "" : text);
    var tokens = [];
    var idx = 0;
    var len = str.length;
    while (idx < len) {
      var code = str.charCodeAt(idx);
      if (code >= 0xd800 && code <= 0xdbff && idx + 1 < len) {
        var next = str.charCodeAt(idx + 1);
        if (next >= 0xdc00 && next <= 0xdfff) {
          tokens.push(str.slice(idx, idx + 2));
          idx += 2;
          continue;
        }
      }
      tokens.push(str.charAt(idx));
      idx += 1;
    }
    return tokens;
  }

  function clearChildren(el) {
    while (el && el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function renderMiniCalendars(container, calendarData, opts) {
    if (!container) {
      return null;
    }
    var data = calendarData || calendar;
    var options = opts || {};
    clearChildren(container);

    if (!data || typeof data !== "object") {
      return null;
    }

    var monthShortList =
      Array.isArray(i18n.month_short) && i18n.month_short.length === 12
        ? i18n.month_short
        : lang === "en"
        ? EN_MONTH_SHORT
        : ES_MONTH_SHORT;
    var expenseSingular = i18n.cal_expense_singular || (lang === "en" ? "expense" : "gasto");
    var expensePlural = i18n.cal_expense_plural || (lang === "en" ? "expenses" : "gastos");

    var displayYear = Number(data.display_year || meta.year || new Date().getFullYear());
    if (!isFinite(displayYear)) {
      displayYear = new Date().getFullYear();
    }
    var isMultiYear = Boolean(data.is_multi_year);
    var daysMap = data.days && typeof data.days === "object" ? data.days : {};
    var interactive = options.interactive !== false;
    var readoutEl = options.readoutEl || null;
    var onDaySelect = typeof options.onDaySelect === "function" ? options.onDaySelect : null;

    var monthsData =
      Array.isArray(data.months) && data.months.length === 12
        ? data.months
        : (function () {
            var fallback = [];
            for (var m = 0; m < 12; m += 1) {
              var firstWeekday = (new Date(displayYear, m, 1).getDay() + 6) % 7;
              var daysInMonth = new Date(displayYear, m + 1, 0).getDate();
              fallback.push({
                year: displayYear,
                month: m + 1,
                short_label: monthShortList[m],
                days_in_month: daysInMonth,
                first_weekday: firstWeekday
              });
            }
            return fallback;
          })();

    if (options.showCaption !== false && isMultiYear) {
      var caption = document.createElement("p");
      caption.className = "tw-cal-caption";
      var totalActiveAll = Number(data.active_days || 0);
      var activeDayWord =
        totalActiveAll === 1
          ? i18n.cal_active_day_singular || (lang === "en" ? "active day" : "día activo")
          : i18n.cal_active_day_plural || (lang === "en" ? "active days" : "días activos");
      var totalSuffix = i18n.cal_active_total_suffix || (lang === "en" ? "total" : "en total");
      var titlePrefix =
        i18n.cal_title_prefix || (lang === "en" ? "Daily map for" : "Mapa diario de");
      caption.textContent =
        titlePrefix +
        " " +
        displayYear +
        " · " +
        formatNumber(totalActiveAll, 0, lang) +
        " " +
        activeDayWord +
        " " +
        totalSuffix;
      container.appendChild(caption);
    }

    var grid = document.createElement("div");
    grid.className = "tw-cal-grid";
    grid.setAttribute("role", "group");
    var calAriaPrefix =
      i18n.cal_aria_prefix || (lang === "en" ? "Annual expense calendar" : "Calendario anual de gastos");
    grid.setAttribute("aria-label", calAriaPrefix + " " + displayYear);

    var selectedBtn = null;
    var cellsCount = 0;

    function handleCellSelect(btn, dayInfo, isoDate) {
      if (selectedBtn && selectedBtn !== btn) {
        selectedBtn.classList.remove("is-selected");
        selectedBtn.setAttribute("aria-pressed", "false");
      }
      selectedBtn = btn;
      btn.classList.add("is-selected");
      btn.setAttribute("aria-pressed", "true");
      if (audioController.isPlaying()) {
        audioController.playCue("tap");
      }
      if (readoutEl) {
        var ticketWord = dayInfo.count === 1 ? expenseSingular : expensePlural;
        var streakSuffix =
          i18n.cal_in_streak_suffix ||
          (lang === "en" ? "· in your record streak" : "· en tu racha récord");
        var streakTag = dayInfo.in_longest_streak ? " " + streakSuffix : "";
        readoutEl.textContent =
          dayInfo.date_formatted +
          " · " +
          dayInfo.count +
          " " +
          ticketWord +
          " · " +
          dayInfo.total_formatted +
          streakTag;
      }
      if (onDaySelect) {
        onDaySelect({
          date: isoDate,
          day: dayInfo
        });
      }
    }

    for (var mIdx = 0; mIdx < monthsData.length; mIdx += 1) {
      var mInfo = monthsData[mIdx];
      var mNum = Number(mInfo.month || mIdx + 1);
      var mDays = Number(mInfo.days_in_month || new Date(displayYear, mNum, 0).getDate());
      var mOffset =
        typeof mInfo.first_weekday === "number" && isFinite(mInfo.first_weekday)
          ? Math.max(0, Math.min(6, Math.round(mInfo.first_weekday)))
          : (new Date(displayYear, mNum - 1, 1).getDay() + 6) % 7;

      var monthEl = document.createElement("div");
      monthEl.className = "tw-cal-month";

      var nameEl = document.createElement("div");
      nameEl.className = "tw-cal-month-name";
      nameEl.textContent = String(mInfo.short_label || monthShortList[mNum - 1] || "").toUpperCase();
      monthEl.appendChild(nameEl);

      var daysEl = document.createElement("div");
      daysEl.className = "tw-cal-days";

      for (var p = 0; p < mOffset; p += 1) {
        var padEl = document.createElement("span");
        padEl.className = "tw-cal-day is-pad";
        padEl.setAttribute("aria-hidden", "true");
        daysEl.appendChild(padEl);
      }

      for (var d = 1; d <= mDays; d += 1) {
        var isoKey = displayYear + "-" + padTwo(mNum) + "-" + padTwo(d);
        var dayInfo = daysMap[isoKey] || null;
        var level = dayInfo ? Math.max(1, Math.min(4, Number(dayInfo.intensity || 1))) : 0;
        var isActiveDay = Boolean(dayInfo);
        var cellEl = document.createElement(interactive && isActiveDay ? "button" : "span");
        cellEl.className = "tw-cal-day";
        cellEl.setAttribute("data-level", String(level));
        cellEl.setAttribute("data-month", String(mIdx));
        cellEl.setAttribute("data-day", String(d));
        cellEl.setAttribute("data-date", isoKey);
        var delaySec = (0.28 + mIdx * 0.08 + (d - 1) * 0.0045).toFixed(3);
        cellEl.style.setProperty("--tw-cal-delay", delaySec + "s");

        if (isActiveDay) {
          cellEl.classList.add("is-active");
          if (dayInfo.in_longest_streak) {
            cellEl.classList.add("is-streak");
          }
          var gWord = dayInfo.count === 1 ? expenseSingular : expensePlural;
          cellEl.setAttribute(
            "aria-label",
            dayInfo.date_formatted + ": " + dayInfo.count + " " + gWord + ", " + dayInfo.total_formatted
          );
          if (interactive) {
            cellEl.type = "button";
            cellEl.setAttribute("data-interactive", "true");
            cellEl.setAttribute("aria-pressed", "false");
            (function (btnRef, infoRef, isoRef) {
              btnRef.addEventListener("click", function (ev) {
                ev.stopPropagation();
                handleCellSelect(btnRef, infoRef, isoRef);
              });
            })(cellEl, dayInfo, isoKey);
          }
        } else {
          cellEl.setAttribute("aria-hidden", "true");
        }

        daysEl.appendChild(cellEl);
        cellsCount += 1;
      }

      monthEl.appendChild(daysEl);
      grid.appendChild(monthEl);
    }

    container.appendChild(grid);

    return {
      displayYear: displayYear,
      isMultiYear: isMultiYear,
      activeDays: Number(data.active_days || 0),
      displayYearActiveDays: Number(data.display_year_active_days || 0),
      cellsCount: cellsCount
    };
  }

  function animateMiniCalendars(container, opts) {
    if (!container) {
      return null;
    }
    var options = opts || {};
    var cells = Array.prototype.slice.call(container.querySelectorAll(".tw-cal-day:not(.is-pad)"));
    if (cells.length === 0) {
      return null;
    }

    if (isReducedMotion()) {
      cells.forEach(function (cell) {
        cell.style.opacity = "1";
        cell.style.transform = "none";
      });
      return null;
    }

    if (gsapLib) {
      var monthStep = typeof options.monthStagger === "number" ? options.monthStagger : 0.075;
      var dayStep = typeof options.dayStagger === "number" ? options.dayStagger : 0.004;
      var baseDelay = typeof options.delay === "number" ? options.delay : 0.14;
      var fromVars = { scale: 0.25, opacity: 0 };
      var toVars = {
        scale: 1,
        opacity: 1,
        duration: 0.34,
        ease: EASE_CARD_POP,
        stagger: function (_idx, target) {
          var m = Number(target.getAttribute("data-month") || 0);
          var d = Number(target.getAttribute("data-day") || 1);
          return m * monthStep + (d - 1) * dayStep;
        },
        clearProps: "transform"
      };

      var anim = null;
      if (options.timeline && typeof options.timeline.fromTo === "function") {
        options.timeline.fromTo(cells, fromVars, toVars, options.position);
        anim = options.timeline;
      } else {
        toVars.delay = baseDelay;
        anim = trackSubAnimation(gsapLib.fromTo(cells, fromVars, toVars));
      }

      var streakCells = Array.prototype.slice.call(container.querySelectorAll(".tw-cal-day.is-streak"));
      if (streakCells.length > 0 && options.pulseStreak !== false) {
        trackSubAnimation(
          gsapLib.to(streakCells, {
            scale: 1.16,
            duration: 0.42,
            delay: baseDelay + 1.45,
            repeat: 1,
            yoyo: true,
            stagger: 0.04,
            ease: "sine.inOut",
            clearProps: "transform"
          })
        );
      }
      return anim;
    }

    return null;
  }

  function typewrite(targetEl, opts) {
    if (!targetEl) {
      return null;
    }
    var options = typeof opts === "string" ? { text: opts } : opts || {};
    var rawText = String(options.text == null ? "" : options.text);
    var maxLength =
      typeof options.maxLength === "number" && options.maxLength > 4
        ? Math.round(options.maxLength)
        : 140;
    var tokens = splitCodePointsEs5(rawText);
    if (tokens.length > maxLength) {
      tokens = tokens.slice(0, maxLength - 1);
      tokens.push("…");
    }
    var fullText = tokens.join("");
    var cursorEl = options.cursorEl || null;
    var onDone = typeof options.onDone === "function" ? options.onDone : null;
    var soundEnabled = options.sound !== false;
    var soundEvery =
      typeof options.soundEvery === "number" && options.soundEvery >= 1
        ? Math.round(options.soundEvery)
        : 2;

    if (cursorEl) {
      cursorEl.classList.add("tw-type-cursor");
      cursorEl.classList.remove("is-done");
    }

    if (isReducedMotion() || tokens.length === 0) {
      targetEl.textContent = fullText;
      if (cursorEl) {
        cursorEl.classList.add("is-done");
      }
      if (onDone) {
        onDone();
      }
      return null;
    }

    var delayMs = typeof options.delayMs === "number" ? Math.max(0, options.delayMs) : 450;
    var targetDurationMs =
      typeof options.targetDurationMs === "number" ? Math.max(200, options.targetDurationMs) : 1550;
    var minCharMs = typeof options.minCharMs === "number" ? Math.max(10, options.minCharMs) : 24;
    var maxCharMs = typeof options.maxCharMs === "number" ? Math.max(minCharMs, options.maxCharMs) : 76;
    var charMs = Math.max(minCharMs, Math.min(maxCharMs, targetDurationMs / Math.max(1, tokens.length)));
    var totalTypingMs = Math.max(180, Math.round(charMs * tokens.length));

    targetEl.textContent = "";
    var lastIdx = 0;
    var soundStep = 0;

    function applyIndex(nextIdx) {
      var clamped = Math.max(0, Math.min(tokens.length, nextIdx));
      if (clamped === lastIdx) {
        return;
      }
      if (clamped > lastIdx && soundEnabled && audioController.isPlaying()) {
        var addedChar = tokens[clamped - 1];
        if (addedChar && addedChar.trim() !== "") {
          soundStep += 1;
          if (soundStep % soundEvery === 1 || soundEvery === 1) {
            audioController.playCue("type");
          }
        }
      }
      lastIdx = clamped;
      targetEl.textContent = tokens.slice(0, clamped).join("");
    }

    function finishTyping() {
      targetEl.textContent = fullText;
      if (cursorEl) {
        cursorEl.classList.add("is-done");
      }
      if (onDone) {
        onDone();
      }
    }

    if (gsapLib) {
      var proxy = { idx: 0 };
      var tweenVars = {
        idx: tokens.length,
        duration: totalTypingMs / 1000,
        ease: "none",
        onUpdate: function () {
          applyIndex(Math.floor(proxy.idx));
        },
        onComplete: finishTyping
      };
      if (options.timeline && typeof options.timeline.to === "function") {
        if (delayMs > 0 && typeof options.position === "undefined") {
          tweenVars.delay = delayMs / 1000;
        }
        options.timeline.to(proxy, tweenVars, options.position);
        return options.timeline;
      }
      tweenVars.delay = delayMs / 1000;
      return trackSubAnimation(gsapLib.to(proxy, tweenVars));
    }

    return createPauseableRafLoop(
      totalTypingMs,
      delayMs,
      function (progress) {
        applyIndex(Math.floor(progress * tokens.length));
      },
      finishTyping
    );
  }

  function renderPersonality(container, personalityData, opts) {
    if (!container) {
      return null;
    }
    var data = personalityData || personality;
    var options = opts || {};
    clearChildren(container);

    var shell = document.createElement("div");
    shell.className = "tw-persona-shell";

    var auraColors =
      data && Array.isArray(data.aura_colors) && data.aura_colors.length >= 2
        ? data.aura_colors
        : ["#6C4BFF", "#FF5E3A"];

    shell.style.setProperty("--tw-aura-1", String(auraColors[0]));
    shell.style.setProperty("--tw-aura-2", String(auraColors[1]));

    var auraLayer = document.createElement("div");
    auraLayer.className = "tw-aura";
    auraLayer.setAttribute("aria-hidden", "true");
    for (var orbIdx = 1; orbIdx <= 3; orbIdx += 1) {
      var orb = document.createElement("span");
      orb.className = "tw-aura-orb tw-aura-orb-" + orbIdx;
      auraLayer.appendChild(orb);
    }
    var scrim = document.createElement("span");
    scrim.className = "tw-aura-scrim";
    auraLayer.appendChild(scrim);
    shell.appendChild(auraLayer);

    var content = document.createElement("div");
    content.className = "tw-persona-content";

    var kicker = document.createElement("p");
    kicker.className = "tw-persona-kicker";
    kicker.textContent =
      options.kicker ||
      i18n.persona_kicker ||
      (lang === "en" ? "FINANCIAL PERSONALITY" : "PERSONALIDAD FINANCIERA");
    content.appendChild(kicker);

    var hasFullProfile = Boolean(
      data &&
        typeof data.code === "string" &&
        data.code.length === 4 &&
        Array.isArray(data.traits) &&
        data.traits.length > 0
    );

    if (!hasFullProfile) {
      var fallbackTitle = document.createElement("h2");
      fallbackTitle.className = "tw-persona-title";
      fallbackTitle.textContent =
        (data && data.title) ||
        summary.archetype_title ||
        i18n.persona_fallback_title ||
        (lang === "en" ? "Your Tricount Style" : "Vuestro Estilo Tricount");
      content.appendChild(fallbackTitle);

      var fallbackSub = document.createElement("p");
      fallbackSub.className = "tw-persona-desc";
      fallbackSub.textContent =
        (data && data.description) || summary.archetype_subtitle || "";
      content.appendChild(fallbackSub);

      shell.appendChild(content);
      container.appendChild(shell);
      return { isLegacyFallback: true };
    }

    var codeRow = document.createElement("div");
    codeRow.className = "tw-persona-code";
    codeRow.setAttribute(
      "aria-label",
      (i18n.persona_code_aria || (lang === "en" ? "Financial code" : "Código financiero")) +
        " " +
        data.code
    );

    var legendList = Array.isArray(data.legend) ? data.legend : [];
    for (var i = 0; i < 4; i += 1) {
      var leg = legendList[i] || { letter: data.code.charAt(i), label: "", detail: "" };
      var tile = document.createElement("div");
      tile.className = "tw-persona-letter-card";
      if (leg.detail) {
        tile.title = leg.detail;
      }

      var b = document.createElement("b");
      b.textContent = String(leg.letter || data.code.charAt(i));
      tile.appendChild(b);

      var small = document.createElement("small");
      small.textContent = String(leg.label || "");
      tile.appendChild(small);

      codeRow.appendChild(tile);
    }
    content.appendChild(codeRow);

    var titleEl = document.createElement("h2");
    titleEl.className = "tw-persona-title";
    titleEl.textContent = String(data.title || "");
    content.appendChild(titleEl);

    if (data.tagline) {
      var taglineEl = document.createElement("p");
      taglineEl.className = "tw-persona-tagline";
      taglineEl.textContent = String(data.tagline);
      content.appendChild(taglineEl);
    }

    if (data.description) {
      var descEl = document.createElement("p");
      descEl.className = "tw-persona-desc";
      descEl.textContent = String(data.description);
      content.appendChild(descEl);
    }

    var traitsWrap = document.createElement("div");
    traitsWrap.className = "tw-traits";

    for (var tIdx = 0; tIdx < data.traits.length; tIdx += 1) {
      var trait = data.traits[tIdx];
      var domSide = trait.dominant_side === "left" ? "left" : "right";
      var domPct = Math.max(
        0,
        Math.min(100, Math.round(Number(trait.dominant_pct != null ? trait.dominant_pct : trait.score || 0)))
      );

      var row = document.createElement("div");
      row.className = "tw-trait-row";

      var poles = document.createElement("div");
      poles.className = "tw-trait-poles";

      var leftPole = document.createElement("span");
      leftPole.className = "tw-trait-pole is-left" + (domSide === "left" ? " is-dominant" : "");
      leftPole.textContent = String(trait.left_letter || "") + " · " + String(trait.left_label || "");

      var pctEl = document.createElement("span");
      pctEl.className = "tw-trait-pct";
      pctEl.setAttribute("data-count", String(domPct));
      pctEl.setAttribute("data-count-format", "pct");
      pctEl.setAttribute("data-count-decimals", "0");
      pctEl.setAttribute("data-count-final", domPct + "%");
      pctEl.setAttribute("data-count-duration", "820");
      pctEl.setAttribute("data-count-delay", String(120 + tIdx * 90));
      pctEl.setAttribute("data-declarative", "manual");
      pctEl.textContent = "0%";

      var rightPole = document.createElement("span");
      rightPole.className = "tw-trait-pole is-right" + (domSide === "right" ? " is-dominant" : "");
      rightPole.textContent = String(trait.right_label || "") + " · " + String(trait.right_letter || "");

      poles.appendChild(leftPole);
      poles.appendChild(pctEl);
      poles.appendChild(rightPole);

      var track = document.createElement("div");
      track.className = "tw-trait-track";
      track.setAttribute("role", "progressbar");
      track.setAttribute(
        "aria-label",
        String(trait.label || "") +
          ": " +
          (domSide === "left" ? String(trait.left_label || "") : String(trait.right_label || "")) +
          " " +
          domPct +
          "%"
      );
      track.setAttribute("aria-valuemin", "0");
      track.setAttribute("aria-valuemax", "100");
      track.setAttribute("aria-valuenow", String(domPct));

      var fill = document.createElement("span");
      fill.className = "tw-trait-fill " + (domSide === "left" ? "is-from-left" : "is-from-right");
      fill.setAttribute("data-w", String(domPct));
      fill.setAttribute("data-w-duration", "780");
      fill.setAttribute("data-w-delay", String(160 + tIdx * 90));
      fill.setAttribute("data-declarative", "manual");

      track.appendChild(fill);
      row.appendChild(poles);
      row.appendChild(track);
      traitsWrap.appendChild(row);
    }

    content.appendChild(traitsWrap);
    shell.appendChild(content);
    container.appendChild(shell);

    return {
      isLegacyFallback: false,
      code: data.code
    };
  }

  function animatePersonality(container, opts) {
    if (!container) {
      return null;
    }
    var options = opts || {};

    if (isReducedMotion()) {
      runDeclarativeAnimations(container, { includeManual: true, force: true });
      return null;
    }

    if (gsapLib) {
      var tl = options.timeline || gsapLib.timeline();
      var ownsTimeline = !options.timeline;
      var pos = typeof options.position !== "undefined" ? options.position : undefined;

      var letterCards = Array.prototype.slice.call(container.querySelectorAll(".tw-persona-letter-card"));
      var titleEl = container.querySelector(".tw-persona-title");
      var taglineEl = container.querySelector(".tw-persona-tagline");
      var descEl = container.querySelector(".tw-persona-desc");
      var traitRows = Array.prototype.slice.call(container.querySelectorAll(".tw-trait-row"));

      if (letterCards.length > 0) {
        tl.fromTo(
          letterCards,
          { y: 18, scale: 0.84, opacity: 0 },
          {
            y: 0,
            scale: 1,
            opacity: 1,
            duration: 0.48,
            stagger: 0.08,
            ease: EASE_STAMP,
            clearProps: "transform"
          },
          pos
        );
      }

      var textTargets = [titleEl, taglineEl, descEl].filter(Boolean);
      if (textTargets.length > 0) {
        tl.fromTo(
          textTargets,
          { y: 14, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.45,
            stagger: 0.07,
            ease: EASE_EDITORIAL,
            clearProps: "transform"
          },
          letterCards.length > 0 ? "-=0.22" : pos
        );
      }

      if (traitRows.length > 0) {
        tl.fromTo(
          traitRows,
          { y: 10, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.36,
            stagger: 0.06,
            ease: EASE_EDITORIAL,
            clearProps: "transform"
          },
          "-=0.18"
        );
      }

      var traitsStart =
        typeof pos === "number" && tl.duration() === 0
          ? pos
          : Math.max(0, tl.duration() - 0.12);
      runDeclarativeAnimations(container, {
        timeline: tl,
        position: traitsStart,
        includeManual: true,
        force: true
      });

      if (ownsTimeline) {
        trackSubAnimation(tl);
      }
      return tl;
    }

    runDeclarativeAnimations(container, { includeManual: true, force: true });
    return null;
  }

  var patternsApi = {
    renderMiniCalendars: renderMiniCalendars,
    animateMiniCalendars: animateMiniCalendars,
    typewrite: typewrite,
    renderPersonality: renderPersonality,
    animatePersonality: animatePersonality
  };

  /* ------------------------------------------------------------------------
     Header, Progress Bars & Chapter Drawer
     ------------------------------------------------------------------------ */

  function getResolvedChapterName(item, idx) {
    var storyPrefix = i18n.chapter_story_prefix || (lang === "en" ? "Story" : "Historia");
    var defaultName = (item && item.name) || storyPrefix + " " + (idx + 1);
    if (activeTheme && typeof activeTheme.getChapterName === "function") {
      return activeTheme.getChapterName(idx, defaultName, sharedContext);
    }
    return defaultName;
  }

  function syncStageNavButtons() {
    var atStart = totalSlides <= 0 || state.currentIndex <= 0;
    var atEnd = totalSlides <= 0 || state.currentIndex >= totalSlides - 1;
    if (btnStagePrev) {
      btnStagePrev.disabled = atStart;
      btnStagePrev.setAttribute("aria-disabled", atStart ? "true" : "false");
    }
    if (btnStageNext) {
      btnStageNext.disabled = atEnd;
      btnStageNext.setAttribute("aria-disabled", atEnd ? "true" : "false");
    }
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
      var indexKicker = i18n.index_kicker || (lang === "en" ? "INDEX" : "ÍNDICE");
      var storyWord =
        totalSlides === 1
          ? i18n.chapter_story_singular || (lang === "en" ? "Story" : "Historia")
          : i18n.chapter_story_plural || (lang === "en" ? "Stories" : "Historias");
      chapterDrawerKickerEl.textContent =
        indexKicker + " · " + countLabel + " " + String(storyWord).toUpperCase();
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

    syncStageNavButtons();
    updateSoundUi();
    renderChapterList();
  }

  function renderChapterList() {
    if (!chapterListEl) {
      return;
    }
    chapterListEl.innerHTML = "";
    var currentText = String(i18n.chapter_current || (lang === "en" ? "Current" : "Actual")).toUpperCase();
    var goText = String(i18n.chapter_go || (lang === "en" ? "Go" : "Ir")).toUpperCase() + " →";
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
      tone.textContent = idx === state.currentIndex ? currentText : goText;

      btn.appendChild(num);
      btn.appendChild(name);
      btn.appendChild(tone);

      btn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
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
    var showPausedBadge = Boolean(state.manualPaused || state.holdPaused);
    var playbackPaused = isPlaybackPaused();
    var effectivelyPaused =
      state.manualPaused || state.holdPaused || state.drawerOpen || document.hidden || isLast;
    if (playerEl) {
      playerEl.classList.toggle("is-paused", showPausedBadge);
      playerEl.classList.toggle("is-playback-paused", playbackPaused);
    }
    if (pauseBadge) {
      pauseBadge.classList.toggle("is-hidden", !showPausedBadge);
      pauseBadge.setAttribute("aria-hidden", showPausedBadge ? "false" : "true");
    }
    if (btnPause) {
      btnPause.setAttribute("aria-pressed", state.manualPaused ? "true" : "false");
      btnPause.setAttribute(
        "aria-label",
        state.manualPaused ? i18n.resume_playback : i18n.pause_playback
      );
    }
    if (iconPause && iconPlay) {
      iconPause.classList.toggle("is-hidden", effectivelyPaused);
      iconPlay.classList.toggle("is-hidden", !effectivelyPaused);
    }
    syncSlideTimelinePause();
    syncAudioPlaybackState();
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

  var DEFAULT_LIGHT_BACKDROP = ["#df3b19", "#c8bea8"];
  var DEFAULT_DARK_BACKDROP = ["#8585e8", "#2a2833"];

  function syncBackdrop(slideDef) {
    if (!stageBackdropEl) {
      return;
    }
    var isLight = Boolean(slideDef && slideDef.light);
    var defaults = isLight ? DEFAULT_LIGHT_BACKDROP : DEFAULT_DARK_BACKDROP;
    var pair =
      slideDef &&
      Array.isArray(slideDef.backdrop) &&
      slideDef.backdrop.length >= 2 &&
      slideDef.backdrop[0] &&
      slideDef.backdrop[1]
        ? slideDef.backdrop
        : defaults;
    var colorA = String(pair[0]);
    var colorB = String(pair[1]);

    stageBackdropEl.style.setProperty("--backdrop-a", colorA);
    stageBackdropEl.style.setProperty("--backdrop-b", colorB);
    stageBackdropEl.style.background =
      "radial-gradient(circle at 26% 24%, " +
      colorA +
      ", transparent 58%), radial-gradient(circle at 74% 76%, " +
      colorB +
      ", transparent 56%)";
  }

  function updateShareButtonUi() {
    if (!btnShare) {
      return;
    }
    var hasShareHandler = Boolean(activeTheme && typeof activeTheme.onSharePng === "function");
    if (!hasShareHandler) {
      btnShare.classList.add("is-hidden");
      return;
    }
    if (canShareFiles()) {
      btnShare.classList.remove("is-hidden");
      if (btnShareLabel) {
        btnShareLabel.textContent = i18n.share_btn;
      }
      btnShare.setAttribute("aria-label", i18n.share_png_aria);
      btnShare.setAttribute("title", i18n.share_img_aria);
    } else if (canCopyPngToClipboard()) {
      btnShare.classList.remove("is-hidden");
      if (btnShareLabel) {
        btnShareLabel.textContent = i18n.copy_btn;
      }
      btnShare.setAttribute("aria-label", i18n.copy_png_aria);
      btnShare.setAttribute("title", i18n.copy_img_aria);
    } else {
      btnShare.classList.add("is-hidden");
    }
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
    state.slideVisitId += 1;
    state.elapsedMs = 0;
    hasEnteredSlide = true;

    var currentDef = slideDefs[clamped];
    if (playerEl) {
      var isLight = Boolean(currentDef && currentDef.light);
      playerEl.setAttribute("data-active-slide", String(clamped));
      playerEl.classList.toggle("is-light-slide", isLight);
      playerEl.classList.toggle("is-dark-slide", !isLight);
    }
    syncBackdrop(currentDef);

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

    syncStageNavButtons();

    audioController.setEnergy(resolveSlideAudioEnergy(clamped));
    if (currentDef && currentDef.audioCue) {
      if (!(currentDef.audioCue === "riser" && isReducedMotion())) {
        audioController.playCue(currentDef.audioCue, {
          duration: currentDef.audioCueDuration
        });
      }
    }

    if (currentDef && typeof currentDef.onEnter === "function") {
      currentDef.onEnter(sharedContext);
    }

    if (slides[clamped] && (!currentDef || currentDef.declarative !== false)) {
      runDeclarativeAnimations(slides[clamped]);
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
        var isExcludedBtn = Boolean(
          ev.target && ev.target.closest && ev.target.closest("#btn-sound, #btn-pause")
        );
        if (!isExcludedBtn && !audioState.userExplicitMute) {
          audioController.unlock();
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

      playerEl.addEventListener("click", function (ev) {
        var isExcludedBtn = Boolean(
          ev.target && ev.target.closest && ev.target.closest("#btn-sound, #btn-pause")
        );
        if (!isExcludedBtn && !audioState.userExplicitMute) {
          audioController.unlock();
        }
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
            if (audioController.isPlaying() && state.currentIndex < totalSlides - 1) {
              audioController.playCue("tap");
            }
            nextSlide();
          } else {
            if (audioController.isPlaying() && state.currentIndex > 0) {
              audioController.playCue("tap");
            }
            prevSlide();
          }
          return;
        }

        if (!wasHold && Math.abs(dx) < 16 && Math.abs(dy) < 16) {
          var rect = playerEl.getBoundingClientRect();
          var relX = ev.clientX - rect.left;
          if (relX < rect.width * 0.3) {
            if (audioController.isPlaying() && state.currentIndex > 0) {
              audioController.playCue("tap");
            }
            prevSlide();
          } else {
            if (audioController.isPlaying() && state.currentIndex < totalSlides - 1) {
              audioController.playCue("tap");
            }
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
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying() && state.currentIndex > 0) {
          audioController.playCue("tap");
        }
        prevSlide();
      });
    }

    if (btnNext) {
      btnNext.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying() && state.currentIndex < totalSlides - 1) {
          audioController.playCue("tap");
        }
        nextSlide();
      });
    }

    if (btnStagePrev) {
      btnStagePrev.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying()) {
          audioController.playCue("tap");
        }
        prevSlide();
      });
    }

    if (btnStageNext) {
      btnStageNext.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying()) {
          audioController.playCue("tap");
        }
        nextSlide();
      });
    }

    if (btnSound) {
      btnSound.addEventListener("click", function (ev) {
        ev.stopPropagation();
        audioController.toggle();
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
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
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

    if (btnShare) {
      btnShare.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (activeTheme && typeof activeTheme.onSharePng === "function") {
          activeTheme.onSharePng(sharedContext);
        }
      });
    }

    document.addEventListener("visibilitychange", function () {
      state.lastFrameTs = 0;
      updatePauseUi();
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.ctrlKey || ev.metaKey || ev.altKey) {
        return;
      }
      var activeEl = document.activeElement;
      var activeTag = activeEl && activeEl.tagName ? activeEl.tagName.toUpperCase() : "";
      if (activeTag === "INPUT" || activeTag === "TEXTAREA" || activeTag === "SELECT") {
        return;
      }
      if (activeEl && activeEl.isContentEditable) {
        return;
      }

      if (ev.key === "Escape" && state.drawerOpen) {
        ev.preventDefault();
        toggleChapterDrawer(false);
        return;
      }
      if (ev.key === "c" || ev.key === "C") {
        ev.preventDefault();
        toggleChapterDrawer();
        return;
      }
      if (ev.key === "m" || ev.key === "M") {
        ev.preventDefault();
        audioController.toggle();
        return;
      }
      if (state.drawerOpen) {
        return;
      }
      if (ev.key === "p" || ev.key === "P") {
        ev.preventDefault();
        state.manualPaused = !state.manualPaused;
        updatePauseUi();
        return;
      }
      if (ev.key === "Home") {
        ev.preventDefault();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying() && state.currentIndex > 0) {
          audioController.playCue("tap");
        }
        goToSlide(0, "prev");
      } else if (ev.key === "End") {
        ev.preventDefault();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying() && state.currentIndex < totalSlides - 1) {
          audioController.playCue("tap");
        }
        goToSlide(totalSlides - 1, "next");
      } else if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying() && state.currentIndex > 0) {
          audioController.playCue("tap");
        }
        prevSlide();
      } else if (ev.key === "ArrowRight") {
        ev.preventDefault();
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
        if (audioController.isPlaying() && state.currentIndex < totalSlides - 1) {
          audioController.playCue("tap");
        }
        nextSlide();
      } else if (ev.key === "Enter") {
        if (activeEl && activeEl.id === "btn-sound") {
          return;
        }
        if (!audioState.userExplicitMute) {
          audioController.unlock();
        }
      } else if (ev.key === " " || ev.code === "Space") {
        if (activeTag === "BUTTON" || activeTag === "A") {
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
    animateCounts: animateCounts,
    animateWidths: animateWidths,
    runDeclarativeAnimations: runDeclarativeAnimations,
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
      lang: lang,
      i18n: i18n,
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
      firstExpense: firstExpense,
      calendar: calendar,
      personality: personality,
      player: playerController,
      patterns: patternsApi,
      audio: audioController,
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
    var storyPrefix = i18n.chapter_story_prefix || (lang === "en" ? "Story" : "Historia");
    return slides.map(function (el, idx) {
      return {
        id: el.getAttribute("data-slide-id") || "slide-" + idx,
        num: padTwo(idx + 1),
        name: el.getAttribute("data-chapter-name") || storyPrefix + " " + (idx + 1),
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
    configureAudio(activeTheme.audio);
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
    updateShareButtonUi();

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
    audio: audioController,
    patterns: patternsApi,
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
