/* ==========================================================================
   Tricount Wrapped — 2027 Chromatic Studio Theme (Vanilla ES5)
   Combines hero GSAP 3 timelines with declarative [data-count]/[data-w]
   helpers and shared ctx.patterns visualizations (mini-calendars,
   typewriter, 4-letter financial personality + aura).
   ========================================================================== */

(function () {
  "use strict";

  function byId(id) {
    return document.getElementById(id);
  }

  function clearNode(node) {
    while (node && node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function getAuraPair(ctx) {
    var persona = ctx && ctx.personality;
    if (persona && Array.isArray(persona.aura_colors) && persona.aura_colors.length >= 2) {
      return [String(persona.aura_colors[0]), String(persona.aura_colors[1])];
    }
    return ["#7b61ff", "#ff5e3a"];
  }

  function buildBalanceSummaryLine(ctx) {
    var balances = ctx.balances || {};
    if (!balances.has_allocations) {
      return "";
    }
    var settlements = Array.isArray(balances.settlements) ? balances.settlements : [];
    if (settlements.length === 0) {
      return "Cuentas en paz: 0,00 € pendientes de liquidar.";
    }
    var first = settlements[0];
    var extra = settlements.length > 1 ? " (+ " + (settlements.length - 1) + " más)" : "";
    return (
      "Para quedar en paz: " +
      first.from_name +
      " → " +
      first.to_name +
      " (" +
      first.amount_formatted +
      ")" +
      extra
    );
  }

  function mountCover(ctx) {
    var meta = ctx.meta || {};
    var badgeEl = byId("chr-cover-badge");
    var periodEl = byId("chr-cover-period");
    var subEl = byId("chr-cover-subtitle");
    var partsEl = byId("chr-cover-participants");
    var participants = Array.isArray(meta.participants) ? meta.participants : [];
    var isSolo = participants.length <= 1;

    if (badgeEl) {
      badgeEl.textContent = (meta.emoji ? meta.emoji + " " : "") + (meta.title || "Tricount");
    }
    if (periodEl) {
      var periodLabel = meta.period_label || "2026";
      periodEl.textContent = periodLabel;
      periodEl.classList.toggle("is-long", String(periodLabel).length > 6);
    }
    if (subEl) {
      subEl.textContent = isSolo
        ? "Tu año financiero en colores, rachas y tickets inolvidables."
        : "Vuestro año compartido en colores, rachas y tickets inolvidables.";
    }
    if (partsEl) {
      clearNode(partsEl);
      participants.forEach(function (name) {
        var chip = document.createElement("span");
        chip.className = "chr-chip";
        chip.textContent = String(name);
        partsEl.appendChild(chip);
      });
    }
  }

  function mountFirstExpense(ctx) {
    var first = ctx.firstExpense || null;
    var dateEl = byId("chr-first-date");
    var dayTagEl = byId("chr-first-day-tag");
    var amountEl = byId("chr-first-amount");
    var payerEl = byId("chr-first-payer");
    var catEl = byId("chr-first-category");
    var splitEl = byId("chr-first-split-note");

    if (!first) {
      if (dateEl) {
        dateEl.textContent = "El primer registro que abrió este periodo.";
      }
      return;
    }

    if (dateEl) {
      dateEl.textContent = "El " + first.date_long_formatted + " se estrenó el marcador.";
    }
    if (dayTagEl) {
      dayTagEl.textContent = "DÍA #" + String(first.days_into_year || 1) + " DEL AÑO";
    }
    if (amountEl) {
      amountEl.textContent = first.amount_formatted || "";
    }
    if (payerEl) {
      payerEl.textContent = "Pagó " + (first.payer_name || "Participante");
    }
    if (catEl) {
      catEl.textContent = first.category || "Otro";
    }
    if (splitEl) {
      if (Array.isArray(first.participants) && first.participants.length >= 2) {
        splitEl.textContent = "Compartido entre " + ctx.helpers.joinParticipants(first.participants) + ".";
      } else {
        splitEl.textContent = "Un ticket inaugural que dio el pistoletazo de salida.";
      }
    }
  }

  function mountTotals(ctx) {
    var totals = ctx.totals || {};
    var meta = ctx.meta || {};
    var isSolo = Array.isArray(meta.participants) && meta.participants.length <= 1;
    var headingEl = byId("chr-totals-heading");
    var totalEl = byId("chr-total-spent");
    var countEl = byId("chr-total-count");
    var avgEl = byId("chr-avg-ticket");
    var funEl = byId("chr-fun-note");

    if (headingEl) {
      headingEl.textContent = isSolo ? "Todo lo que moviste" : "Todo lo que movisteis";
    }
    if (totalEl) {
      totalEl.setAttribute("data-count", String(totals.total_spent || 0));
      totalEl.setAttribute("data-count-format", "currency");
      totalEl.setAttribute("data-count-currency", meta.currency_symbol || "€");
      totalEl.setAttribute("data-count-final", totals.total_spent_formatted || "0,00 €");
      totalEl.setAttribute("data-count-duration", "1150");
      totalEl.setAttribute("data-count-delay", "140");
      totalEl.setAttribute("data-count-bump", "true");
    }
    if (countEl) {
      countEl.setAttribute("data-count", String(totals.expense_count || 0));
      countEl.setAttribute("data-count-format", "number");
      countEl.setAttribute("data-count-duration", "900");
      countEl.setAttribute("data-count-delay", "280");
    }
    if (avgEl) {
      avgEl.setAttribute("data-count", String(totals.average_ticket || 0));
      avgEl.setAttribute("data-count-format", "currency");
      avgEl.setAttribute("data-count-currency", meta.currency_symbol || "€");
      avgEl.setAttribute("data-count-final", totals.average_ticket_formatted || "0,00 €");
      avgEl.setAttribute("data-count-duration", "960");
      avgEl.setAttribute("data-count-delay", "340");
    }
    if (funEl && totals.fun_comparison) {
      var fc = totals.fun_comparison;
      funEl.textContent =
        "Equivale a " +
        ctx.helpers.formatSpanishNumber(fc.count || 0, 0) +
        " " +
        (fc.label || "cafés") +
        ".";
    }
  }

  function mountCalendar(ctx) {
    var cal = ctx.calendar || null;
    var mountEl = byId("chr-calendar-mount");
    var activeDaysEl = byId("chr-cal-active-days");
    var streakDaysEl = byId("chr-cal-streak-days");
    var readoutEl = byId("chr-cal-readout");
    var headingEl = byId("chr-cal-heading");
    var isSolo = Array.isArray(ctx.meta && ctx.meta.participants) && ctx.meta.participants.length <= 1;

    if (headingEl) {
      headingEl.textContent = isSolo ? "Tu mapa de actividad" : "Vuestro mapa de actividad";
    }
    if (!cal) {
      return;
    }

    if (activeDaysEl) {
      activeDaysEl.setAttribute("data-count", String(cal.display_year_active_days || cal.active_days || 0));
      activeDaysEl.setAttribute("data-count-format", "number");
      activeDaysEl.setAttribute("data-count-duration", "850");
      activeDaysEl.setAttribute("data-count-delay", "180");
    }
    if (streakDaysEl && cal.longest_streak) {
      streakDaysEl.setAttribute("data-count", String(cal.longest_streak.days || 0));
      streakDaysEl.setAttribute("data-count-format", "number");
      streakDaysEl.setAttribute("data-count-duration", "850");
      streakDaysEl.setAttribute("data-count-delay", "280");
    }
    if (readoutEl) {
      if (cal.busiest_day) {
        readoutEl.textContent =
          "Toca cualquier día con color · Día pico: " +
          cal.busiest_day.date_formatted +
          " (" +
          cal.busiest_day.total_formatted +
          ")";
      } else {
        readoutEl.textContent = "Toca cualquier día con color para ver el detalle.";
      }
    }

    ctx.patterns.renderMiniCalendars(mountEl, cal, {
      interactive: true,
      readoutEl: readoutEl,
      showCaption: true
    });
  }

  function mountRivalry(ctx) {
    var rivalry = ctx.rivalry || {};
    var balances = ctx.balances || {};
    var payers = Array.isArray(rivalry.payers) ? rivalry.payers : [];
    var isSolo = payers.length <= 1;
    var headingEl = byId("chr-rivalry-heading");
    var taglineEl = byId("chr-rivalry-tagline");
    var listEl = byId("chr-rivalry-list");

    if (headingEl) {
      headingEl.textContent = isSolo ? "Protagonista absoluto" : "El gran duelo";
    }
    if (taglineEl) {
      taglineEl.textContent = rivalry.tagline || "";
    }
    if (!listEl) {
      return;
    }
    clearNode(listEl);

    var balanceById = {};
    if (balances.has_allocations && Array.isArray(balances.participants)) {
      balances.participants.forEach(function (b) {
        balanceById[b.id] = b;
      });
    }

    var topCountId = rivalry.top_by_count_id || null;
    var topAmountId = rivalry.top_by_amount_id || null;

    payers.forEach(function (payer, idx) {
      var card = document.createElement("div");
      card.className = "chr-payer-card";

      var top = document.createElement("div");
      top.className = "chr-payer-top";

      var nameEl = document.createElement("span");
      nameEl.className = "chr-payer-name";
      nameEl.textContent = payer.name || "Participante";
      top.appendChild(nameEl);

      var badges = document.createElement("div");
      badges.className = "chr-payer-badges";

      if (!isSolo && topAmountId && payer.id === topAmountId) {
        var bAmt = document.createElement("span");
        bAmt.className = "chr-badge-mini";
        bAmt.textContent = "MÁS IMPORTE";
        badges.appendChild(bAmt);
      }
      if (!isSolo && topCountId && payer.id === topCountId && topCountId !== topAmountId) {
        var bCnt = document.createElement("span");
        bCnt.className = "chr-badge-mini";
        bCnt.textContent = "MÁS TICKETS";
        badges.appendChild(bCnt);
      }
      var bal = balanceById[payer.id];
      if (bal && !isSolo) {
        var bNet = document.createElement("span");
        bNet.className =
          "chr-badge-mini " + (bal.net_balance >= 0 ? "is-balance-pos" : "is-balance-neg");
        bNet.textContent = "BALANCE " + bal.net_balance_formatted;
        badges.appendChild(bNet);
      }
      top.appendChild(badges);
      card.appendChild(top);

      var track = document.createElement("div");
      track.className = "chr-bar-track";
      var fill = document.createElement("span");
      fill.className = "chr-bar-fill";
      fill.setAttribute("data-w", String(Math.max(4, Math.min(100, Number(payer.total_pct || 0)))));
      fill.setAttribute("data-w-delay", String(180 + idx * 110));
      track.appendChild(fill);
      card.appendChild(track);

      var stats = document.createElement("div");
      stats.className = "chr-payer-stats";

      var leftStat = document.createElement("span");
      leftStat.textContent =
        (payer.total_formatted || "") + " · " + String(payer.count || 0) + " tickets";

      var rightStat = document.createElement("span");
      rightStat.className = "tabular-nums";
      rightStat.setAttribute("data-count", String(payer.total_pct || 0));
      rightStat.setAttribute("data-count-format", "pct");
      rightStat.setAttribute("data-count-final", ctx.helpers.formatPct(payer.total_pct || 0));
      rightStat.setAttribute("data-count-delay", String(160 + idx * 100));
      rightStat.textContent = "0%";

      stats.appendChild(leftStat);
      stats.appendChild(rightStat);
      card.appendChild(stats);

      listEl.appendChild(card);
    });
  }

  function mountExtremes(ctx) {
    var epics = Array.isArray(ctx.epicExpenses) ? ctx.epicExpenses : [];
    var smallest = ctx.smallestExpense || null;

    if (epics.length > 0) {
      var top = epics[0];
      var epicDate = byId("chr-epic-date");
      var epicAmount = byId("chr-epic-amount");
      var epicDesc = byId("chr-epic-desc");
      var epicMeta = byId("chr-epic-meta");
      var runnersEl = byId("chr-epic-runners");

      if (epicDate) {
        epicDate.textContent = top.date_formatted || "";
      }
      if (epicAmount) {
        epicAmount.textContent = top.amount_formatted || "";
      }
      if (epicDesc) {
        epicDesc.textContent = top.description || "";
      }
      if (epicMeta) {
        epicMeta.textContent = "Pagó " + (top.payer_name || "") + " · " + (top.category || "");
      }
      if (runnersEl) {
        clearNode(runnersEl);
        epics.slice(1, 3).forEach(function (item) {
          var row = document.createElement("div");
          row.className = "chr-runner-row";

          var desc = document.createElement("span");
          desc.className = "chr-runner-desc";
          desc.textContent = "#" + item.rank + " · " + item.description;

          var val = document.createElement("span");
          val.className = "tabular-nums";
          val.textContent = item.amount_formatted;

          row.appendChild(desc);
          row.appendChild(val);
          runnersEl.appendChild(row);
        });
      }
    }

    if (smallest) {
      var microDate = byId("chr-micro-date");
      var microAmount = byId("chr-micro-amount");
      var microDesc = byId("chr-micro-desc");
      var microPayer = byId("chr-micro-payer");
      if (microDate) {
        microDate.textContent = smallest.date_formatted || "";
      }
      if (microAmount) {
        microAmount.textContent = smallest.amount_formatted || "";
      }
      if (microDesc) {
        microDesc.textContent = smallest.description || "";
      }
      if (microPayer) {
        microPayer.textContent = "Pagó " + (smallest.payer_name || "");
      }
    }
  }

  function mountCategories(ctx) {
    var categories = ctx.categories || {};
    var items = Array.isArray(categories.by_frequency) ? categories.by_frequency : [];
    var isSolo = Array.isArray(ctx.meta && ctx.meta.participants) && ctx.meta.participants.length <= 1;
    var headingEl = byId("chr-cats-heading");
    var subEl = byId("chr-cats-sub");
    var listEl = byId("chr-cats-list");

    if (headingEl) {
      headingEl.textContent = isSolo ? "En qué se te va" : "En qué se nos va";
    }
    if (subEl) {
      subEl.textContent = "Top categorías ordenadas por frecuencia de tickets.";
    }
    if (!listEl) {
      return;
    }
    clearNode(listEl);

    var maxCount = 1;
    items.forEach(function (cat) {
      if (cat.count > maxCount) {
        maxCount = cat.count;
      }
    });

    items.forEach(function (cat, idx) {
      var row = document.createElement("div");
      row.className = "chr-cat-row";

      var head = document.createElement("div");
      head.className = "chr-cat-head";

      var nameEl = document.createElement("span");
      nameEl.className = "chr-cat-name";
      nameEl.textContent = "#" + (idx + 1) + " · " + cat.display_label;

      var numsEl = document.createElement("span");
      numsEl.className = "chr-cat-nums tabular-nums";
      numsEl.textContent = String(cat.count) + "x · " + cat.total_formatted;

      head.appendChild(nameEl);
      head.appendChild(numsEl);
      row.appendChild(head);

      var track = document.createElement("div");
      track.className = "chr-bar-track";
      var fill = document.createElement("span");
      fill.className = "chr-bar-fill";
      var relWidth = Math.max(8, Math.round((cat.count / maxCount) * 100));
      fill.setAttribute("data-w", String(relWidth));
      fill.setAttribute("data-w-delay", String(160 + idx * 90));
      track.appendChild(fill);
      row.appendChild(track);

      listEl.appendChild(row);
    });
  }

  function mountPersonality(ctx) {
    var mountEl = byId("chr-personality-mount");
    ctx.patterns.renderPersonality(mountEl, ctx.personality, {
      kicker: "08 · PERSONALIDAD FINANCIERA"
    });
  }

  function mountSummary(ctx) {
    var meta = ctx.meta || {};
    var totals = ctx.totals || {};
    var cal = ctx.calendar || null;
    var persona = ctx.personality || null;
    var summary = ctx.summary || {};
    var cats = ctx.categories || {};
    var topCat = Array.isArray(cats.by_frequency) && cats.by_frequency[0] ? cats.by_frequency[0] : null;
    var streak = (ctx.habits && ctx.habits.longest_streak) || null;
    var pair = getAuraPair(ctx);

    var posterCard = byId("chr-poster-card");
    if (posterCard) {
      posterCard.style.setProperty("--chr-poster-a", pair[0]);
      posterCard.style.setProperty("--chr-poster-b", pair[1]);
    }

    var titleEl = byId("chr-poster-title");
    var periodEl = byId("chr-poster-period");
    var codeEl = byId("chr-poster-code");
    var archTitleEl = byId("chr-poster-arch-title");
    var archTagEl = byId("chr-poster-arch-tag");
    var gridEl = byId("chr-poster-grid");
    var balNoteEl = byId("chr-poster-balance-note");

    if (titleEl) {
      titleEl.textContent = (meta.emoji ? meta.emoji + " " : "") + (meta.title || "Tricount");
    }
    if (periodEl) {
      periodEl.textContent = meta.period_label || "";
    }
    if (codeEl) {
      codeEl.textContent = (persona && persona.code) || "2027";
    }
    if (archTitleEl) {
      archTitleEl.textContent = (persona && persona.title) || summary.archetype_title || "";
    }
    if (archTagEl) {
      archTagEl.textContent = (persona && persona.tagline) || summary.archetype_subtitle || "";
    }

    if (gridEl) {
      clearNode(gridEl);
      var stats = [
        { label: "Total gastado", value: totals.total_spent_formatted || "0,00 €" },
        {
          label: "Días activos",
          value: cal
            ? String(cal.display_year_active_days) + " / " + String(cal.days_in_display_year)
            : String(totals.expense_count || 0) + " tickets"
        },
        {
          label: "Categoría top",
          value: topCat ? topCat.display_label + " (" + topCat.count + "x)" : "—"
        },
        {
          label: "Racha máxima",
          value: streak ? String(streak.days) + (streak.days === 1 ? " día" : " días") : "—"
        }
      ];
      stats.forEach(function (item) {
        var box = document.createElement("div");
        box.className = "chr-poster-stat";
        var lbl = document.createElement("span");
        lbl.textContent = item.label;
        var val = document.createElement("strong");
        val.textContent = item.value;
        box.appendChild(lbl);
        box.appendChild(val);
        gridEl.appendChild(box);
      });
    }

    if (balNoteEl) {
      balNoteEl.textContent = buildBalanceSummaryLine(ctx);
    }
  }

  /* ------------------------------------------------------------------------
     Native 1080x1920 Canvas 2D PNG Poster Renderer (100% Offline)
     ------------------------------------------------------------------------ */

  function drawRoundedRect(c, x, y, w, h, r) {
    var radius = Math.min(r, w / 2, h / 2);
    c.beginPath();
    c.moveTo(x + radius, y);
    c.arcTo(x + w, y, x + w, y + h, radius);
    c.arcTo(x + w, y + h, x, y + h, radius);
    c.arcTo(x, y + h, x, y, radius);
    c.arcTo(x, y, x + w, y, radius);
    c.closePath();
  }

  function wrapCanvasText(c, text, x, y, maxWidth, lineHeight, maxLines) {
    var words = String(text || "").split(/\s+/);
    var line = "";
    var lines = [];
    for (var i = 0; i < words.length; i += 1) {
      var candidate = line ? line + " " + words[i] : words[i];
      if (c.measureText(candidate).width > maxWidth && line) {
        lines.push(line);
        line = words[i];
        if (lines.length >= maxLines) {
          break;
        }
      } else {
        line = candidate;
      }
    }
    if (line && lines.length < maxLines) {
      lines.push(line);
    }
    for (var j = 0; j < lines.length; j += 1) {
      c.fillText(lines[j], x, y + j * lineHeight);
    }
    return y + lines.length * lineHeight;
  }

  function renderPosterCanvas(ctx) {
    var W = 1080;
    var H = 1920;
    var canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    var c = canvas.getContext("2d");
    var pair = getAuraPair(ctx);
    var meta = ctx.meta || {};
    var totals = ctx.totals || {};
    var cal = ctx.calendar || null;
    var persona = ctx.personality || null;
    var summary = ctx.summary || {};
    var cats = ctx.categories || {};
    var topCat = Array.isArray(cats.by_frequency) && cats.by_frequency[0] ? cats.by_frequency[0] : null;
    var streak = (ctx.habits && ctx.habits.longest_streak) || null;

    // Base dark canvas
    c.fillStyle = "#0d0e14";
    c.fillRect(0, 0, W, H);

    // Layered radial-gradient aura glows (fast & reliable without ctx.filter)
    var g1 = c.createRadialGradient(220, 320, 20, 220, 320, 680);
    g1.addColorStop(0, pair[0]);
    g1.addColorStop(1, "rgba(13, 14, 20, 0)");
    c.globalAlpha = 0.56;
    c.fillStyle = g1;
    c.fillRect(0, 0, W, H);

    var g2 = c.createRadialGradient(880, 1500, 20, 880, 1500, 720);
    g2.addColorStop(0, pair[1]);
    g2.addColorStop(1, "rgba(13, 14, 20, 0)");
    c.fillStyle = g2;
    c.fillRect(0, 0, W, H);
    c.globalAlpha = 1;

    // Subtle dark scrim for crisp contrast
    c.fillStyle = "rgba(13, 14, 20, 0.42)";
    c.fillRect(0, 0, W, H);

    // Outer editorial card
    drawRoundedRect(c, 74, 112, W - 148, H - 224, 46);
    c.fillStyle = "rgba(19, 21, 32, 0.82)";
    c.fill();
    c.lineWidth = 2;
    c.strokeStyle = "rgba(246, 241, 231, 0.22)";
    c.stroke();

    // Header
    c.fillStyle = "rgba(246, 241, 231, 0.72)";
    c.font = "700 28px ui-monospace, SFMono-Regular, Menlo, monospace";
    c.fillText("TRICOUNT WRAPPED · " + String(meta.period_label || "2026").toUpperCase(), 132, 208);

    c.fillStyle = "#f6f1e7";
    c.font = "900 58px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
    wrapCanvasText(
      c,
      (meta.emoji ? meta.emoji + " " : "") + (meta.title || "Tricount"),
      132,
      292,
      W - 264,
      68,
      2
    );

    // 4-letter financial code + archetype panel
    drawRoundedRect(c, 132, 420, W - 264, 340, 32);
    c.fillStyle = "rgba(13, 14, 20, 0.68)";
    c.fill();
    c.strokeStyle = "rgba(246, 241, 231, 0.18)";
    c.stroke();

    drawRoundedRect(c, 174, 468, 250, 108, 22);
    c.fillStyle = "#f6f1e7";
    c.fill();
    c.fillStyle = "#0d0e14";
    c.font = "900 62px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
    c.textAlign = "center";
    c.fillText((persona && persona.code) || "2027", 299, 544);
    c.textAlign = "left";

    c.fillStyle = "#ffb703";
    c.font = "700 24px ui-monospace, SFMono-Regular, Menlo, monospace";
    c.fillText("ARQUETIPO FINANCIERO", 460, 504);

    c.fillStyle = "#f6f1e7";
    c.font = "900 46px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
    wrapCanvasText(
      c,
      (persona && persona.title) || summary.archetype_title || "Tricount Wrapped",
      460,
      564,
      W - 630,
      54,
      2
    );

    c.fillStyle = "rgba(246, 241, 231, 0.82)";
    c.font = "600 30px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
    wrapCanvasText(
      c,
      (persona && persona.tagline) || summary.archetype_subtitle || "",
      174,
      656,
      W - 348,
      40,
      2
    );

    // 2x2 Key Metrics Grid
    var gridItems = [
      { label: "TOTAL GASTADO", value: totals.total_spent_formatted || "0,00 €" },
      {
        label: "DÍAS ACTIVOS",
        value: cal
          ? String(cal.display_year_active_days) + " / " + String(cal.days_in_display_year)
          : String(totals.expense_count || 0) + " tickets"
      },
      {
        label: "CATEGORÍA TOP",
        value: topCat ? topCat.display_label + " (" + topCat.count + "x)" : "—"
      },
      {
        label: "RACHA MÁXIMA",
        value: streak ? String(streak.days) + (streak.days === 1 ? " día" : " días") : "—"
      }
    ];

    for (var gi = 0; gi < gridItems.length; gi += 1) {
      var col = gi % 2;
      var row = Math.floor(gi / 2);
      var bx = 132 + col * 422;
      var by = 812 + row * 214;
      drawRoundedRect(c, bx, by, 394, 186, 26);
      c.fillStyle = "rgba(255, 255, 255, 0.06)";
      c.fill();
      c.strokeStyle = "rgba(246, 241, 231, 0.14)";
      c.stroke();

      c.fillStyle = "rgba(246, 241, 231, 0.64)";
      c.font = "700 22px ui-monospace, SFMono-Regular, Menlo, monospace";
      c.fillText(gridItems[gi].label, bx + 28, by + 56);

      c.fillStyle = "#f6f1e7";
      c.font = "800 36px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
      wrapCanvasText(c, gridItems[gi].value, bx + 28, by + 112, 338, 42, 2);
    }

    // 4 Trait Bars on poster if available
    if (persona && Array.isArray(persona.traits) && persona.traits.length > 0) {
      var ty = 1296;
      for (var ti = 0; ti < persona.traits.length; ti += 1) {
        var tr = persona.traits[ti];
        var domPct = Number(tr.dominant_pct != null ? tr.dominant_pct : tr.score || 0);
        c.fillStyle = "rgba(246, 241, 231, 0.85)";
        c.font = "700 24px ui-monospace, SFMono-Regular, Menlo, monospace";
        c.fillText(
          String(tr.left_label) + " / " + String(tr.right_label) + " · " + String(domPct) + "%",
          132,
          ty
        );
        drawRoundedRect(c, 132, ty + 16, W - 264, 18, 9);
        c.fillStyle = "rgba(246, 241, 231, 0.16)";
        c.fill();

        var fillW = Math.max(24, Math.round(((W - 264) * Math.max(0, Math.min(100, domPct))) / 100));
        var fillX = tr.dominant_side === "left" ? 132 : 132 + (W - 264) - fillW;
        drawRoundedRect(c, fillX, ty + 16, fillW, 18, 9);
        var grad = c.createLinearGradient(132, 0, W - 132, 0);
        grad.addColorStop(0, pair[0]);
        grad.addColorStop(1, pair[1]);
        c.fillStyle = grad;
        c.fill();
        ty += 82;
      }
    }

    // Balance line + Footer
    var balanceLine = buildBalanceSummaryLine(ctx);
    if (balanceLine) {
      c.fillStyle = "#38bdf8";
      c.font = "700 24px ui-monospace, SFMono-Regular, Menlo, monospace";
      wrapCanvasText(c, balanceLine, 132, 1660, W - 264, 34, 2);
    }

    var verEl = byId("chr-poster-version");
    var verText = verEl ? verEl.textContent : "";
    c.fillStyle = "rgba(246, 241, 231, 0.56)";
    c.font = "700 24px ui-monospace, SFMono-Regular, Menlo, monospace";
    c.fillText("TRICOUNT WRAPPED · 2027-CHROMATIC " + verText, 132, 1756);

    return canvas;
  }

  function exportPosterPng(ctx, mode) {
    var canvas = renderPosterCanvas(ctx);
    var slug = ctx.helpers.slugifyPeriod((ctx.meta && ctx.meta.period_label) || "2027");
    var filename = "tricount-wrapped-chromatic-" + slug + ".png";
    if (mode === "share") {
      return ctx.helpers.shareOrDownloadPng(canvas, {
        filename: filename,
        title: (ctx.meta && ctx.meta.title) || "Tricount Wrapped",
        text: "Nuestro Tricount Wrapped " + ((ctx.meta && ctx.meta.period_label) || "")
      });
    }
    var dataUrl = canvas.toDataURL("image/png");
    ctx.helpers.triggerPngDownload(dataUrl, filename);
    return true;
  }

  /* ------------------------------------------------------------------------
     Theme Registration (Hero GSAP Timelines + Declarative + ctx.patterns)
     ------------------------------------------------------------------------ */

  window.TricountPlayer.registerTheme({
    id: "2027-chromatic",
    defaultDurationMs: 6500,
    slides: [
      {
        id: "cover",
        num: "01",
        name: "Portada",
        light: false,
        audioEnergy: 1,
        audioCue: "sparkle",
        backdrop: ["#7b61ff", "#ff5e3a"],
        onEnter: function (ctx) {
          if (!ctx.gsap || ctx.helpers.isReducedMotion()) {
            return;
          }
          var tl = ctx.gsap.timeline();
          var periodEl = byId("chr-cover-period");
          var orbitOuter = byId("chr-orbit-outer");
          var orbitInner = byId("chr-orbit-inner");

          if (ctx.plugins && ctx.plugins.DrawSVGPlugin && orbitOuter && orbitInner) {
            tl.fromTo(
              [orbitOuter, orbitInner],
              { drawSVG: "0%" },
              { drawSVG: "100%", duration: 1.1, stagger: 0.14, ease: ctx.eases.editorial },
              0
            );
          }

          if (ctx.plugins && ctx.plugins.SplitText && periodEl) {
            var split = ctx.player.registerSplit(periodEl, { type: "chars" });
            if (split && split.chars && split.chars.length > 0) {
              tl.fromTo(
                split.chars,
                { y: 24, opacity: 0 },
                {
                  y: 0,
                  opacity: 1,
                  duration: 0.56,
                  stagger: 0.045,
                  ease: ctx.eases.stamp,
                  clearProps: "transform"
                },
                0.08
              );
            }
          }

          var chips = ctx.slides[0] ? ctx.slides[0].querySelectorAll(".chr-chip") : [];
          if (chips.length > 0) {
            tl.fromTo(
              chips,
              { y: 12, opacity: 0 },
              { y: 0, opacity: 1, duration: 0.4, stagger: 0.06, ease: ctx.eases.editorial },
              0.38
            );
          }

          ctx.player.setActiveTimeline(tl);
        }
      },
      {
        id: "first-expense",
        num: "02",
        name: "El primer ticket",
        light: false,
        durationMs: 7000,
        audioEnergy: 1,
        backdrop: ["#ff5e3a", "#1c1f2e"],
        onEnter: function (ctx) {
          var typedEl = byId("chr-first-typed");
          var cursorEl = byId("chr-first-cursor");
          var text = (ctx.firstExpense && ctx.firstExpense.description) || "Primer gasto del periodo";
          ctx.patterns.typewrite(typedEl, {
            text: text,
            cursorEl: cursorEl,
            delayMs: 360,
            targetDurationMs: 1500,
            sound: true,
            soundEvery: 2
          });
        }
      },
      {
        id: "totals",
        num: "03",
        name: "El gran total",
        light: false,
        audioEnergy: 2,
        audioCue: "impact",
        backdrop: ["#10b981", "#7b61ff"],
        onEnter: function () {
          // Animated automatically by player.js declarative [data-count] engine!
        }
      },
      {
        id: "calendar",
        num: "04",
        name: "Constancia diaria",
        light: false,
        durationMs: 7800,
        audioEnergy: 2,
        backdrop: ["#38bdf8", "#7b61ff"],
        onEnter: function (ctx) {
          var mountEl = byId("chr-calendar-mount");
          ctx.patterns.animateMiniCalendars(mountEl, {
            delay: 0.12,
            monthStagger: 0.07,
            dayStagger: 0.004,
            pulseStreak: true
          });
        }
      },
      {
        id: "rivalry",
        num: "05",
        name: "El gran duelo",
        light: false,
        audioEnergy: 3,
        audioCue: "riser",
        audioCueDuration: 0.85,
        backdrop: ["#ffb703", "#ff5e3a"],
        onEnter: function () {
          // Bars & percentages animated automatically by declarative [data-w] & [data-count]!
        }
      },
      {
        id: "extremes",
        num: "06",
        name: "Extremos del año",
        light: false,
        audioEnergy: 3,
        audioCue: "stamp",
        backdrop: ["#ff5e3a", "#10b981"],
        onEnter: function (ctx) {
          if (!ctx.gsap || ctx.helpers.isReducedMotion()) {
            return;
          }
          var tl = ctx.gsap.timeline();
          var epicCard = byId("chr-epic-card");
          var microCard = byId("chr-micro-card");
          var wavePath = byId("chr-wave-path");

          if (epicCard) {
            tl.fromTo(
              epicCard,
              { y: 22, scale: 0.94, opacity: 0 },
              { y: 0, scale: 1, opacity: 1, duration: 0.56, ease: ctx.eases.cardPop, clearProps: "transform" },
              0.08
            );
          }
          if (ctx.plugins && ctx.plugins.DrawSVGPlugin && wavePath) {
            tl.fromTo(
              wavePath,
              { drawSVG: "0%" },
              { drawSVG: "100%", duration: 0.55, ease: ctx.eases.editorial },
              0.32
            );
          }
          if (microCard) {
            tl.fromTo(
              microCard,
              { y: 20, opacity: 0 },
              { y: 0, opacity: 1, duration: 0.5, ease: ctx.eases.editorial, clearProps: "transform" },
              0.44
            );
          }
          ctx.player.setActiveTimeline(tl);
        }
      },
      {
        id: "categories",
        num: "07",
        name: "Top categorías",
        light: false,
        audioEnergy: 2,
        backdrop: ["#7b61ff", "#38bdf8"],
        onEnter: function () {
          // Category bars animated automatically by declarative [data-w]!
        }
      },
      {
        id: "personality",
        num: "08",
        name: "Personalidad",
        light: false,
        durationMs: 7800,
        audioEnergy: 4,
        audioCue: "sparkle",
        backdrop: ["#7b61ff", "#ff5e3a"],
        onEnter: function (ctx) {
          var mountEl = byId("chr-personality-mount");
          var pair = getAuraPair(ctx);
          if (ctx.elements && ctx.elements.stageBackdrop) {
            ctx.elements.stageBackdrop.style.setProperty("--backdrop-a", pair[0]);
            ctx.elements.stageBackdrop.style.setProperty("--backdrop-b", pair[1]);
          }
          if (ctx.gsap && !ctx.helpers.isReducedMotion()) {
            var tl = ctx.gsap.timeline();
            ctx.patterns.animatePersonality(mountEl, { timeline: tl });
            ctx.player.setActiveTimeline(tl);
          } else {
            ctx.patterns.animatePersonality(mountEl);
          }
        }
      },
      {
        id: "summary",
        num: "09",
        name: "Resumen final",
        light: false,
        audioEnergy: 1,
        audioCue: "sparkle",
        backdrop: ["#7b61ff", "#ff5e3a"],
        onEnter: function (ctx) {
          if (!ctx.gsap || ctx.helpers.isReducedMotion()) {
            return;
          }
          var card = byId("chr-poster-card");
          if (card) {
            var tl = ctx.gsap.timeline();
            tl.fromTo(
              card,
              { y: 20, scale: 0.96, opacity: 0 },
              { y: 0, scale: 1, opacity: 1, duration: 0.62, ease: ctx.eases.cardPop, clearProps: "transform" }
            );
            ctx.player.setActiveTimeline(tl);
          }
        }
      }
    ],
    mount: function (ctx) {
      mountCover(ctx);
      mountFirstExpense(ctx);
      mountTotals(ctx);
      mountCalendar(ctx);
      mountRivalry(ctx);
      mountExtremes(ctx);
      mountCategories(ctx);
      mountPersonality(ctx);
      mountSummary(ctx);
    },
    onExportPng: function (ctx) {
      return exportPosterPng(ctx, "download");
    },
    onSharePng: function (ctx) {
      return exportPosterPng(ctx, "share");
    }
  });
})();
