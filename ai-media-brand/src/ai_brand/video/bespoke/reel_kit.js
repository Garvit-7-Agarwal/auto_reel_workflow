/**
 * reel_kit.js — Shared Brand Chrome, Safe-Zone Captions & Animation SDK
 * Canvas: 1080x1920 (9:16 vertical Instagram Reels / Shorts)
 * Palette: Deep technical obsidian (#0A0F14 -> #141F38) with neon mint, cyan, amber, red, indigo, violet.
 */

(function (global) {
  "use strict";

  const PALETTE = {
    bgTop: "#0A0F14",
    bgMid: "#0E1626",
    bgBottom: "#141F38",
    panel: "rgba(11, 18, 28, 0.90)",
    panelSolid: "#0B121C",
    strokeIdle: "#1F2E3D",
    strokeBright: "#334B63",
    mint: "#30C090",
    mintBright: "#48E0B0",
    cyan: "#48C0D8",
    amber: "#F0A830",
    orange: "#F07830",
    red: "#F06048",
    green: "#3DDC84",
    indigo: "#5B7CFA",
    violet: "#9B7BFF",
    textHi: "#F4F7FA",
    textMid: "#B6C2CF",
    textDim: "#64748B",
    captionUpcoming: "#6B7785",
  };

  // ---- Pure Deterministic Math & Easing ----
  function clamp(v, min = 0, max = 1) {
    return Math.max(min, Math.min(max, v));
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function invLerp(a, b, v) {
    if (Math.abs(b - a) < 1e-6) return 0;
    return clamp((v - a) / (b - a));
  }

  function easeOutCubic(t) {
    const x = clamp(t);
    return 1 - Math.pow(1 - x, 3);
  }

  function easeInOutCubic(t) {
    const x = clamp(t);
    return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  }

  function easeOutBack(t, s = 1.45) {
    const x = clamp(t) - 1;
    return 1 + (s + 1) * x * x * x + s * x * x;
  }

  function spring(t, stiffness = 12, damping = 0.65) {
    const x = Math.max(0, t);
    const omega = stiffness;
    return clamp(1 - Math.exp(-damping * omega * x) * Math.cos(omega * x), 0, 1.18);
  }

  function beatProgress(t, beat, fadeIn = 0.0, fadeOut = 0.0) {
    if (!beat) return 0;
    const dur = Math.max(0.05, beat.end_s - beat.start_s);
    const p = clamp((t - beat.start_s) / dur);
    if (fadeIn > 0 && t < beat.start_s + fadeIn) return clamp((t - beat.start_s) / fadeIn);
    if (fadeOut > 0 && t > beat.end_s - fadeOut) return clamp((beat.end_s - t) / fadeOut);
    return p;
  }

  function seededRandom(seed) {
    let s = (Math.floor(seed) || 1) % 2147483647;
    if (s <= 0) s += 2147483646;
    return function () {
      s = (s * 16807) % 2147483647;
      return (s - 1) / 2147483646;
    };
  }

  function hexToRgba(hex, alpha = 1) {
    if (!hex || typeof hex !== "string") return `rgba(72,224,176,${alpha})`;
    if (hex.startsWith("rgb")) return hex;
    let h = hex.replace("#", "");
    if (h.length === 3) h = h.split("").map((c) => c + c).join("");
    const num = parseInt(h, 16);
    if (Number.isNaN(num)) return `rgba(72,224,176,${alpha})`;
    const r = (num >> 16) & 255;
    const g = (num >> 8) & 255;
    const b = num & 255;
    return `rgba(${r},${g},${b},${clamp(alpha)})`;
  }

  function lerpColor(hexA, hexB, t) {
    const k = clamp(t);
    const parse = (h) => {
      let c = String(h || "#000000").replace("#", "");
      if (c.length === 3) c = c.split("").map((ch) => ch + ch).join("");
      const n = parseInt(c, 16) || 0;
      return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
    };
    const [r1, g1, b1] = parse(hexA);
    const [r2, g2, b2] = parse(hexB);
    return `rgb(${Math.round(lerp(r1, r2, k))},${Math.round(lerp(g1, g2, k))},${Math.round(lerp(b1, b2, k))})`;
  }

  // ---- Background & Brand Chrome ----
  function drawBackground(ctx, opts = {}) {
    const w = opts.width || 1080;
    const h = opts.height || 1920;
    const accent = opts.accentColor || PALETTE.mint;
    const glowX = opts.glowX != null ? opts.glowX : w * 0.5;
    const glowY = opts.glowY != null ? opts.glowY : h * 0.44;
    const glowR = opts.glowR != null ? opts.glowR : 580;
    const glowAlpha = opts.glowAlpha != null ? opts.glowAlpha : 0.14;
    const nightMix = clamp(opts.nightMix || 0);

    // Base dark obsidian -> deep slate-navy vertical gradient
    const bgGrad = ctx.createLinearGradient(0, 0, 0, h);
    bgGrad.addColorStop(0, lerpColor(PALETTE.bgTop, "#04060D", nightMix));
    bgGrad.addColorStop(0.55, lerpColor(PALETTE.bgMid, "#090E1E", nightMix));
    bgGrad.addColorStop(1, lerpColor(PALETTE.bgBottom, "#0C1226", nightMix));
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, w, h);

    // Subtle technical grid
    ctx.save();
    ctx.strokeStyle = hexToRgba("#8BA6C6", lerp(0.055, 0.03, nightMix));
    ctx.lineWidth = 1;
    const step = 60;
    ctx.beginPath();
    for (let x = 0; x <= w; x += step) {
      ctx.moveTo(x + 0.5, 0);
      ctx.lineTo(x + 0.5, h);
    }
    for (let y = 0; y <= h; y += step) {
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(w, y + 0.5);
    }
    ctx.stroke();
    ctx.restore();

    // Soft radial hero glow behind stage focal point
    const rg = ctx.createRadialGradient(glowX, glowY, 12, glowX, glowY, glowR);
    rg.addColorStop(0, hexToRgba(accent, glowAlpha));
    rg.addColorStop(0.5, hexToRgba(accent, glowAlpha * 0.35));
    rg.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = rg;
    ctx.fillRect(0, 0, w, h);

    // Edge vignette for depth & crisp contrast
    const vg = ctx.createRadialGradient(w * 0.5, h * 0.48, w * 0.28, w * 0.5, h * 0.5, h * 0.65);
    vg.addColorStop(0, "rgba(0,0,0,0)");
    vg.addColorStop(1, "rgba(2,4,8,0.62)");
    ctx.fillStyle = vg;
    ctx.fillRect(0, 0, w, h);
  }

  function roundedRectPath(ctx, x, y, w, h, r) {
    const rad = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rad, y);
    ctx.arcTo(x + w, y, x + w, y + h, rad);
    ctx.arcTo(x + w, y + h, x, y + h, rad);
    ctx.arcTo(x, y + h, x, y, rad);
    ctx.arcTo(x, y, x + w, y, rad);
    ctx.closePath();
  }

  function drawRoundedCard(ctx, x, y, w, h, r = 18, fill = PALETTE.panel, stroke = PALETTE.strokeIdle, lineWidth = 2) {
    ctx.save();
    roundedRectPath(ctx, x, y, w, h, r);
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    if (stroke && lineWidth > 0) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = lineWidth;
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawGlow(ctx, x, y, radius, color = PALETTE.mintBright, alpha = 0.45) {
    ctx.save();
    const g = ctx.createRadialGradient(x, y, 2, x, y, Math.max(8, radius));
    g.addColorStop(0, hexToRgba(color, alpha));
    g.addColorStop(0.5, hexToRgba(color, alpha * 0.28));
    g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, Math.max(8, radius), 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function drawHeaderHUD(ctx, opts = {}) {
    const seriesLabel = String(opts.seriesLabel || "SYSTEM LAB").toUpperCase();
    const badgeText = String(opts.badgeText || "INTERVIEW PREP").toUpperCase();
    const phaseLabel = String(opts.phaseLabel || "EXPLAINER").toUpperCase();
    const phaseColor = opts.phaseColor || PALETTE.mintBright;
    const totalSegments = Math.max(1, opts.totalSegments || 1);
    const activeSegment = clamp(opts.activeSegment || 0, 0, totalSegments - 1);
    const segmentProgress = clamp(opts.segmentProgress != null ? opts.segmentProgress : 1);

    const mx = 90;
    const rightX = 1080 - 90;

    ctx.save();
    // Top row: Series label (left) + topic badge (right)
    ctx.font = '700 24px "JetBrains Mono", "SF Mono", Menlo, monospace';
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    ctx.fillStyle = PALETTE.textHi;
    ctx.fillText(seriesLabel, mx, 118);

    ctx.font = '600 22px "JetBrains Mono", "SF Mono", Menlo, monospace';
    ctx.textAlign = "right";
    ctx.fillStyle = PALETTE.textMid;
    ctx.fillText(badgeText, rightX, 118);

    // Segmented progress bar directly underneath
    const barY = 148;
    const barH = 6;
    const gap = 6;
    const totalW = rightX - mx;
    const segW = (totalW - gap * (totalSegments - 1)) / totalSegments;
    for (let i = 0; i < totalSegments; i++) {
      const sx = mx + i * (segW + gap);
      roundedRectPath(ctx, sx, barY, segW, barH, 3);
      ctx.fillStyle = "rgba(255,255,255,0.12)";
      ctx.fill();
      let fillFrac = 0;
      if (i < activeSegment) fillFrac = 1;
      else if (i === activeSegment) fillFrac = segmentProgress;
      if (fillFrac > 0.01) {
        roundedRectPath(ctx, sx, barY, Math.max(4, segW * fillFrac), barH, 3);
        ctx.fillStyle = i === activeSegment ? phaseColor : "#F1F5F9";
        ctx.fill();
      }
    }

    // Active stage pill
    ctx.font = '700 21px "JetBrains Mono", "SF Mono", Menlo, monospace';
    const textW = ctx.measureText(phaseLabel).width;
    const pillW = Math.min(totalW, textW + 58);
    const pillH = 44;
    const pillX = mx;
    const pillY = 172;
    drawRoundedCard(ctx, pillX, pillY, pillW, pillH, 22, "rgba(10, 16, 26, 0.88)", hexToRgba(phaseColor, 0.65), 2);
    // Glowing status dot
    drawGlow(ctx, pillX + 24, pillY + pillH / 2, 16, phaseColor, 0.55);
    ctx.fillStyle = phaseColor;
    ctx.beginPath();
    ctx.arc(pillX + 24, pillY + pillH / 2, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.textAlign = "left";
    ctx.fillStyle = PALETTE.textHi;
    ctx.fillText(phaseLabel, pillX + 42, pillY + pillH / 2 + 1);
    ctx.restore();
  }

  function drawCounterCard(ctx, x, y, w, h, label, value, accentColor = PALETTE.cyan) {
    drawRoundedCard(ctx, x, y, w, h, 16, "rgba(10, 17, 28, 0.88)", hexToRgba(accentColor, 0.48), 2);
    ctx.save();
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = '700 17px "JetBrains Mono", "SF Mono", Menlo, monospace';
    ctx.fillStyle = PALETTE.textMid;
    ctx.fillText(String(label).toUpperCase(), x + w / 2, y + h * 0.30);

    ctx.font = '800 34px "JetBrains Mono", "SF Mono", Menlo, monospace';
    ctx.fillStyle = accentColor;
    ctx.fillText(String(value), x + w / 2, y + h * 0.68);
    ctx.restore();
  }

  function drawCounter(ctx, x, y, label, currentVal, targetVal, progress, accent = PALETTE.mintBright) {
    const val = Math.round(lerp(currentVal, targetVal, easeOutCubic(progress)));
    drawCounterCard(ctx, x, y, 210, 84, label, val.toLocaleString("en-US"), accent);
  }

  function drawArrow(ctx, x1, y1, x2, y2, color = PALETTE.mintBright, lineWidth = 4, headLen = 16, dashed = false) {
    const angle = Math.atan2(y2 - y1, x2 - x1);
    ctx.save();
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = lineWidth;
    ctx.lineCap = "round";
    if (dashed) ctx.setLineDash([12, 10]);
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.moveTo(x2, y2);
    ctx.lineTo(x2 - headLen * Math.cos(angle - Math.PI / 6), y2 - headLen * Math.sin(angle - Math.PI / 6));
    ctx.lineTo(x2 - headLen * Math.cos(angle + Math.PI / 6), y2 - headLen * Math.sin(angle + Math.PI / 6));
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  function drawDashedWire(ctx, points, t, color = PALETTE.cyan, lineWidth = 3.5, speed = 70) {
    if (!points || points.length < 2) return;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = lineWidth;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.setLineDash([14, 12]);
    ctx.lineDashOffset = -t * speed;
    ctx.beginPath();
    ctx.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i < points.length; i++) {
      ctx.lineTo(points[i][0], points[i][1]);
    }
    ctx.stroke();
    ctx.restore();
  }

  function drawParticleStream(ctx, x1, y1, x2, y2, t, count = 6, color = PALETTE.mintBright, radius = 6, speed = 0.8) {
    ctx.save();
    for (let i = 0; i < count; i++) {
      const p = ((t * speed) + i / count) % 1;
      const px = lerp(x1, x2, p);
      const py = lerp(y1, y2, p);
      const fade = Math.sin(p * Math.PI);
      drawGlow(ctx, px, py, radius * 3.0, color, fade * 0.45);
      ctx.fillStyle = hexToRgba(color, 0.35 + fade * 0.65);
      ctx.beginPath();
      ctx.arc(px, py, radius * (0.65 + 0.35 * fade), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function cameraTransform(ctx, cx, cy, zoom = 1, panX = 0, panY = 0, rotRad = 0) {
    ctx.translate(cx + panX, cy + panY);
    if (rotRad) ctx.rotate(rotRad);
    ctx.scale(zoom, zoom);
    ctx.translate(-cx, -cy);
  }

  // ---- SVG Sprite Preloader & Crisp Drawer ----
  const _spriteCache = new Map();

  function preloadSvgSprites(spriteList) {
    if (!Array.isArray(spriteList) || spriteList.length === 0) return Promise.resolve(_spriteCache);
    const promises = spriteList.map((sp) => {
      return new Promise((resolve) => {
        if (!sp || !sp.id || !sp.svg_markup) return resolve();
        let raw = sp.svg_markup.trim();
        if (!raw.startsWith("<svg")) {
          const vb = sp.viewBox || "0 0 128 128";
          raw = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}">${raw}</svg>`;
        } else if (!raw.includes("xmlns=")) {
          raw = raw.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"');
        }
        const blob = new Blob([raw], { type: "image/svg+xml;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {
          _spriteCache.set(sp.id, img);
          URL.revokeObjectURL(url);
          resolve();
        };
        img.onerror = () => {
          URL.revokeObjectURL(url);
          resolve();
        };
        img.src = url;
      });
    });
    return Promise.all(promises).then(() => _spriteCache);
  }

  function drawSvgSprite(ctx, id, x, y, w, h, opts = {}) {
    const img = _spriteCache.get(id);
    if (!img) return false;
    ctx.save();
    if (opts.alpha != null) ctx.globalAlpha = clamp(opts.alpha);
    ctx.translate(x, y);
    if (opts.rot) ctx.rotate(opts.rot);
    if (opts.flipX) ctx.scale(-1, 1);
    if (opts.tintGlow) {
      ctx.shadowColor = opts.tintGlow;
      ctx.shadowBlur = opts.glowBlur || 24;
    }
    ctx.drawImage(img, -w / 2, -h / 2, w, h);
    ctx.restore();
    return true;
  }

  // ---- Instagram Safe-Zone Word-Synced Dual Captions (y = 1460..1660) ----
  function _wrapWords(ctx, wordObjects, maxWidth) {
    const lines = [];
    let current = [];
    let curW = 0;
    const spaceW = ctx.measureText(" ").width;
    for (const wo of wordObjects) {
      const ww = ctx.measureText(wo.word).width;
      if (current.length > 0 && curW + spaceW + ww > maxWidth) {
        lines.push(current);
        current = [wo];
        curW = ww;
      } else {
        curW = current.length > 0 ? curW + spaceW + ww : ww;
        current.push(wo);
      }
    }
    if (current.length > 0) lines.push(current);
    return lines;
  }

  function findActiveBeat(t, beats) {
    if (!Array.isArray(beats) || beats.length === 0) return { beat: null, index: -1 };
    for (let i = 0; i < beats.length; i++) {
      const b = beats[i];
      if (t >= b.start_s - 0.04 && (i === beats.length - 1 || t < beats[i + 1].start_s - 0.04)) {
        return { beat: b, index: i };
      }
    }
    if (t < beats[0].start_s) return { beat: beats[0], index: 0 };
    return { beat: beats[beats.length - 1], index: beats.length - 1 };
  }

  function drawCaptions(ctx, t, beats, _words, accentColor = PALETTE.mintBright) {
    const { beat } = findActiveBeat(t, beats);
    if (!beat) return;

    // Safe zone: left margin 90px, extra right safety 130px for IG like/comment/share rail
    const leftPad = 90;
    const rightPad = 130;
    const boxW = 1080 - leftPad - rightPad; // 860px wide
    const boxX = leftPad;
    const centerX = boxX + boxW / 2;
    const boxY = 1456;
    const boxH = 204;

    drawRoundedCard(ctx, boxX, boxY, boxW, boxH, 24, "rgba(6, 11, 18, 0.86)", "rgba(255,255,255,0.12)", 1.5);

    const kws = new Set((beat.keywords || []).map((k) => String(k).toLowerCase().replace(/[^a-z0-9]/g, "")));
    // Default hierarchy: UPPER primary caption = Indian English (spoken 1:1), LOWER secondary = Hinglish
    const upperText = String(beat.caption_english || beat.caption_hinglish || "").trim();
    const lowerText = String(beat.caption_hinglish || "").trim();
    const wordObjs = Array.isArray(beat.en_words) && beat.en_words.length
      ? beat.en_words
      : (Array.isArray(beat.words) && beat.words.length
          ? beat.words
          : upperText.split(/\s+/).filter(Boolean).map((w) => ({ word: w, start_s: beat.start_s, end_s: beat.end_s })));

    // Primary upper ENGLISH caption (bold word-highlighted, max 2 wrapped lines)
    ctx.save();
    let fontSize = 40;
    ctx.font = `800 ${fontSize}px "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
    let lines = _wrapWords(ctx, wordObjs, boxW - 56);
    if (lines.length > 2) {
      fontSize = 33;
      ctx.font = `800 ${fontSize}px "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
      lines = _wrapWords(ctx, wordObjs, boxW - 52);
    }
    const visibleLines = lines.slice(0, 2);
    const lineH = fontSize * 1.24;
    const topTextY = visibleLines.length === 1 ? boxY + 66 : boxY + 46;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";

    for (let li = 0; li < visibleLines.length; li++) {
      const ln = visibleLines[li];
      const spW = ctx.measureText(" ").width;
      const totalLineW = ln.reduce((acc, w) => acc + ctx.measureText(w.word).width, 0) + spW * Math.max(0, ln.length - 1);
      let x = centerX - totalLineW / 2;
      const y = topTextY + li * lineH;

      for (const wo of ln) {
        const clean = wo.word.toLowerCase().replace(/[^a-z0-9]/g, "");
        const isKw = kws.has(clean) && clean.length > 0;
        const isActive = t >= wo.start_s - 0.03 && t <= wo.end_s + 0.05;
        const isSpoken = t >= wo.start_s - 0.03;

        if (isActive) {
          const ww = ctx.measureText(wo.word).width;
          roundedRectPath(ctx, x - 6, y - fontSize * 0.56, ww + 12, fontSize * 1.12, 8);
          ctx.fillStyle = hexToRgba(accentColor, 0.22);
          ctx.fill();
        }
        ctx.fillStyle = isActive
          ? accentColor
          : isSpoken
            ? (isKw ? PALETTE.mintBright : PALETTE.textHi)
            : (isKw ? hexToRgba(PALETTE.mint, 0.72) : PALETTE.captionUpcoming);
        ctx.fillText(wo.word, x, y);
        x += ctx.measureText(wo.word).width + spW;
      }
    }

    // Secondary lower HINGLISH subtitle directly underneath (smaller, crisp, max 2 short lines)
    if (lowerText && lowerText.toLowerCase() !== upperText.toLowerCase()) {
      ctx.font = '500 24px "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
      ctx.fillStyle = PALETTE.textMid;
      ctx.textAlign = "center";
      const hiWords = lowerText.split(/\s+/).map((w) => ({ word: w }));
      const hiLines = _wrapWords(ctx, hiWords, boxW - 56).slice(0, 2);
      const hiStartY = hiLines.length === 1 ? boxY + 154 : boxY + 140;
      for (let hi = 0; hi < hiLines.length; hi++) {
        ctx.fillText(hiLines[hi].map((w) => w.word).join(" "), centerX, hiStartY + hi * 28);
      }
    }
    ctx.restore();
  }

  global.ReelKit = {
    PALETTE,
    clamp,
    lerp,
    invLerp,
    easeOutCubic,
    easeInOutCubic,
    easeOutBack,
    spring,
    beatProgress,
    seededRandom,
    hexToRgba,
    lerpColor,
    drawBackground,
    roundedRectPath,
    drawRoundedCard,
    drawGlow,
    drawHeaderHUD,
    drawCounterCard,
    drawCounter,
    drawArrow,
    drawDashedWire,
    drawParticleStream,
    cameraTransform,
    preloadSvgSprites,
    drawSvgSprite,
    findActiveBeat,
    drawCaptions,
  };
})(typeof window !== "undefined" ? window : globalThis);
