import React from "react";
import { Easing, interpolate } from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { C } from "./tokens";

const { fontFamily: INTER } = loadInter("normal", {
  weights: ["600", "700", "800"],
  subsets: ["latin"],
});
const { fontFamily: MONO } = loadJetBrainsMono("normal", {
  weights: ["400", "500", "700"],
  subsets: ["latin"],
});

const ease = (t: number, a = 0, b = 0.38) =>
  interpolate(t, [a, b], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });

const center: React.CSSProperties = {
  position: "absolute",
  left: 0,
  right: 0,
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
};

// HERO WORD: giant glowing word, blur-in + slow dolly 1.0->1.12
export const HeroWord: React.FC<any> = ({ t, dur, props, accent }) => {
  const e = ease(t, 0, 0.32);
  const s = 1 + 0.12 * Math.min(1, t / Math.max(dur, 0.5));
  return (
    <div style={{ ...center, top: 670 }}>
      <div
        style={{
          fontFamily: INTER,
          fontSize: props.size ?? 190,
          fontWeight: 800,
          color: accent,
          opacity: e,
          filter: `blur(${(1 - e) * 6}px)`,
          transform: `scale(${s})`,
          letterSpacing: props.spaced ? "0.14em" : "-0.03em",
          textShadow: `0 0 28px ${accent}99, 0 0 72px ${accent}59`,
          textAlign: "center",
        }}
      >
        {props.word}
      </div>
      {props.sub && (
        <div
          style={{
            marginTop: 28,
            fontFamily: MONO,
            fontSize: 24,
            letterSpacing: "0.22em",
            color: C.text_mid,
            textTransform: "uppercase",
            opacity: ease(t, 0.16, 0.5),
          }}
        >
          {props.sub}
        </div>
      )}
    </div>
  );
};

// HOOK NUMBER: big number counting up + animated server strip reacting on crash
export const HookNumber: React.FC<any> = ({ t, props, accent, chunkStart, now }) => {
  const v = Math.round(
    interpolate(t, [0, props.count_s ?? 1.2], [props.from ?? 0, props.to], {
      extrapolateRight: "clamp",
      easing: Easing.bezier(0.22, 1, 0.36, 1),
    }),
  );
  const crashAt = chunkStart?.c2 ?? now - t + 1.9;
  const crashed = now >= crashAt;
  const crashAge = Math.max(0, now - crashAt);
  const shakeX = crashed && crashAge < 0.45 ? Math.sin(crashAge * 48) * 10 * (1 - crashAge / 0.45) : 0;
  const pulse = 1 + 0.03 * Math.sin(t * 5.5);

  return (
    <div style={{ ...center, top: 530, transform: `translateX(${shakeX}px)` }}>
      <div
        style={{
          fontFamily: MONO,
          fontSize: 205,
          fontWeight: 700,
          color: accent,
          transform: `scale(${pulse})`,
          textShadow: `0 0 42px ${accent}99, 0 0 96px ${accent}44`,
          letterSpacing: "-0.04em",
        }}
      >
        {props.prefix ?? ""}
        {v.toLocaleString("en-IN")}
        {props.suffix ?? ""}
      </div>
      <div
        style={{
          marginTop: 14,
          fontFamily: MONO,
          fontSize: 23,
          letterSpacing: "0.18em",
          color: C.text_hi,
          textAlign: "center",
          maxWidth: 820,
          opacity: ease(t, 0.12, 0.45),
        }}
      >
        {props.label}
      </div>

      {/* Animated server strip: S1–S4 online, S5+ drops in -> cache crash flash */}
      <div
        style={{
          marginTop: 44,
          display: "flex",
          gap: 18,
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {["S1", "S2", "S3", "S4", "S5+"].map((srv, i) => {
          const isNew = i === 4;
          const enter = isNew ? ease(now - (chunkStart?.c1 ?? 0) - 0.85, 0, 0.3) : ease(t, 0.08 * i, 0.08 * i + 0.25);
          const col = isNew ? C.amber : crashed && i !== 0 ? C.red : C.mint;
          return (
            <div
              key={srv}
              style={{
                width: 96,
                height: 76,
                borderRadius: 16,
                border: `2.5px solid ${col}`,
                background: `${col}18`,
                boxShadow: crashed && i !== 0 ? `0 0 22px ${col}55` : `0 0 14px ${col}26`,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                fontFamily: MONO,
                fontSize: 22,
                fontWeight: 700,
                color: C.text_hi,
                opacity: enter,
                transform: `scale(${0.86 + 0.14 * enter}) translateY(${(1 - enter) * 14}px)`,
              }}
            >
              <span>{srv}</span>
              <span style={{ fontSize: 13, color: col, marginTop: 2 }}>
                {isNew ? "NEW" : crashed && i !== 0 ? "MISS" : "HIT"}
              </span>
            </div>
          );
        })}
      </div>

      {/* Animated progress bar showing 80% cache collapse */}
      <div
        style={{
          marginTop: 38,
          width: 740,
          height: 16,
          borderRadius: 8,
          background: C.stroke_idle,
          overflow: "hidden",
          border: `1px solid ${accent}44`,
        }}
      >
        <div
          style={{
            width: `${Math.min(100, (v / Math.max(props.to, 1)) * (props.to ?? 80))}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${accent}AA, ${accent})`,
            boxShadow: `0 0 24px ${accent}`,
          }}
        />
      </div>
    </div>
  );
};

// COMPARISON CARDS: side-by-side cards synced to actual narration chunks
export const ComparisonCards: React.FC<any> = ({ t, dur, props, chunkStart, now }) => {
  const secondColor = props.secondIsBad ? C.red : C.green_ok;
  const secondMark = props.secondIsBad ? "🚨" : "✅";
  const cards = [
    { k: "bad", c: C.mint, m: "1️⃣" },
    { k: "good", c: secondColor, m: secondMark },
  ];
  if (!props.secondIsBad) {
    cards[0].c = C.red;
    cards[0].m = "❌";
  }

  const secondAt =
    (props.secondChunk && chunkStart?.[props.secondChunk]) ??
    now - t + Math.min(2.2, Math.max(0.8, (dur || 4) * 0.42));

  return (
    <div
      style={{
        position: "absolute",
        top: 565,
        left: 88,
        right: 88,
        display: "flex",
        gap: 28,
      }}
    >
      {cards.map((s, i) => {
        const localT = i === 0 ? t : now - secondAt;
        const e = ease(localT, 0, 0.36);
        const badgeE = ease(localT, 0.35, 0.7);
        const shake = i === 1 && localT > 0 && localT < 0.42 ? Math.sin(localT * 52) * 8 * (1 - localT / 0.42) : 0;
        return (
          <div
            key={s.k}
            style={{
              flex: 1,
              minHeight: 465,
              padding: 34,
              borderRadius: 24,
              border: `3px solid ${s.c}`,
              background: `${s.c}12`,
              boxShadow: `0 0 40px ${s.c}30`,
              opacity: e,
              transform: `translateX(${shake}px) translateY(${(1 - e) * 28}px)`,
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
            }}
          >
            <div>
              <div style={{ fontSize: 56 }}>{s.m}</div>
              <div
                style={{
                  fontFamily: INTER,
                  fontSize: 38,
                  fontWeight: 800,
                  color: C.text_hi,
                  marginTop: 16,
                }}
              >
                {props[s.k]?.title}
              </div>
              <div
                style={{
                  fontFamily: MONO,
                  fontSize: 25,
                  color: C.text_mid,
                  marginTop: 20,
                  lineHeight: 1.5,
                  whiteSpace: "pre-wrap",
                }}
              >
                {props[s.k]?.body}
              </div>
            </div>
            <div
              style={{
                marginTop: 22,
                padding: "12px 16px",
                borderRadius: 12,
                border: `1.5px solid ${s.c}88`,
                background: `${s.c}1A`,
                fontFamily: MONO,
                fontSize: 21,
                fontWeight: 700,
                color: s.c,
                textAlign: "center",
                opacity: badgeE,
                transform: `scale(${0.92 + 0.08 * badgeE})`,
              }}
            >
              {i === 0 ? "user_7 → S3 ✓ HIT" : "user_7 → S2 ✗ MISS"}
            </div>
          </div>
        );
      })}
    </div>
  );
};

// ANALOGY ILLUSTRATION: warm amber Indian "Gol Table" analogy with clean breathing room
export const AnalogyIllustration: React.FC<any> = ({ t, props, chunkStart, now }) => {
  const cx = 540;
  const cy = 815;
  const tableR = 116;
  const seatR = 204;
  const angles4 = [-90, 0, 90, 180];
  const fifthAt = chunkStart?.c10 ?? now - t + 4.0;
  const shiftAt = chunkStart?.c11 ?? now - t + 8.0;
  const fifthIn = ease(now - fifthAt, 0, 0.5);
  const shiftGlow = ease(now - shiftAt, 0, 0.5);

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <div
        style={{
          position: "absolute",
          top: 482,
          left: 0,
          right: 0,
          textAlign: "center",
          fontFamily: MONO,
          fontSize: 22,
          letterSpacing: "0.22em",
          color: C.amber,
          opacity: ease(t, 0, 0.4),
        }}
      >
        {props.title ?? "GOL TABLE ANALOGY"}
      </div>

      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <radialGradient id="amberGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={C.amber} stopOpacity="0.24" />
            <stop offset="100%" stopColor={C.amber} stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Warm ambient circle */}
        <circle cx={cx} cy={cy} r={330} fill="url(#amberGlow)" />

        {/* Dashed ring guide */}
        <circle
          cx={cx}
          cy={cy}
          r={seatR}
          fill="none"
          stroke={`${C.amber}44`}
          strokeWidth={2}
          strokeDasharray="10 10"
        />

        {/* Round wooden table */}
        <circle
          cx={cx}
          cy={cy}
          r={tableR}
          fill="#22180C"
          stroke={C.amber}
          strokeWidth={4}
        />
        <text
          x={cx}
          y={cy + 8}
          textAnchor="middle"
          fill={C.amber}
          fontFamily={MONO}
          fontSize={26}
          fontWeight={700}
          letterSpacing="0.16em"
        >
          GOL TABLE
        </text>

        {/* 4 original seats */}
        {angles4.map((deg, idx) => {
          const rad = (deg * Math.PI) / 180;
          const x = cx + Math.cos(rad) * seatR;
          const y = cy + Math.sin(rad) * seatR;
          const e = ease(t, 0.35 + idx * 0.16, 0.75 + idx * 0.16);
          const isNeighbor = idx === 1;
          return (
            <g key={deg} opacity={e}>
              <circle
                cx={x}
                cy={y}
                r={44}
                fill={isNeighbor && shiftGlow > 0.2 ? "#2E2109" : "#121720"}
                stroke={isNeighbor && shiftGlow > 0.2 ? C.mint_bright : C.amber}
                strokeWidth={3}
              />
              <text
                x={x}
                y={y + 10}
                textAnchor="middle"
                fill={C.text_hi}
                fontFamily={MONO}
                fontSize={24}
                fontWeight={700}
              >
                D{idx + 1}
              </text>
            </g>
          );
        })}

        {/* 5th new friend enters between D1 and D2 */}
        <g opacity={fifthIn} transform={`translate(0, ${(1 - fifthIn) * -35})`}>
          {(() => {
            const rad = (-45 * Math.PI) / 180;
            const x = cx + Math.cos(rad) * seatR;
            const y = cy + Math.sin(rad) * seatR;
            return (
              <>
                <circle
                  cx={x}
                  cy={y}
                  r={48}
                  fill="#0B2219"
                  stroke={C.mint_bright}
                  strokeWidth={4}
                />
                <text
                  x={x}
                  y={y + 10}
                  textAnchor="middle"
                  fill={C.mint_bright}
                  fontFamily={MONO}
                  fontSize={24}
                  fontWeight={700}
                >
                  D5+
                </text>
              </>
            );
          })()}
        </g>

        {/* Small shift arc + travelling dot indicator between D5 and D2 */}
        {shiftGlow > 0.05 && (() => {
          const arcDeg = -34 + ((Math.max(0, now - shiftAt) * 38) % 30);
          const aRad = (arcDeg * Math.PI) / 180;
          const dotX = cx + Math.cos(aRad) * (seatR + 62);
          const dotY = cy + Math.sin(aRad) * (seatR + 62);
          return (
            <g opacity={shiftGlow}>
              <path
                d={`M ${cx + Math.cos((-34 * Math.PI) / 180) * (seatR + 62)} ${cy + Math.sin((-34 * Math.PI) / 180) * (seatR + 62)} A ${seatR + 62} ${seatR + 62} 0 0 1 ${cx + Math.cos((-4 * Math.PI) / 180) * (seatR + 62)} ${cy + Math.sin((-4 * Math.PI) / 180) * (seatR + 62)}`}
                fill="none"
                stroke={C.mint_bright}
                strokeWidth={5}
                strokeDasharray="10 8"
              />
              <circle cx={dotX} cy={dotY} r={9} fill={C.mint_bright} />
              {/* SAFE badges on D1, D3, D4 */}
              {[-90, 90, 180].map((deg) => {
                const rad = (deg * Math.PI) / 180;
                const bx = cx + Math.cos(rad) * (seatR + 68);
                const by = cy + Math.sin(rad) * (seatR + 68);
                return (
                  <text
                    key={`safe-${deg}`}
                    x={bx}
                    y={by + 6}
                    textAnchor="middle"
                    fill={C.mint_bright}
                    fontFamily={MONO}
                    fontSize={16}
                    fontWeight={700}
                  >
                    SAFE ✓
                  </text>
                );
              })}
            </g>
          );
        })()}
      </svg>

      <div
        style={{
          position: "absolute",
          top: 1090,
          left: 100,
          right: 100,
          textAlign: "center",
          fontFamily: INTER,
          fontSize: 30,
          fontWeight: 600,
          color: C.text_mid,
          opacity: ease(t, 0.5, 0.9),
        }}
      >
        {props.subtitle}
      </div>
    </div>
  );
};

// HASH RING: animated Consistent Hashing ring with clean label spacing & clockwise lookup
export const HashRingScene: React.FC<any> = ({ t, props, chunkStart, now }) => {
  const cx = 540;
  const cy = 815;
  const r = 222;

  const addStart = chunkStart?.[props.stepAddChunk] ?? now - t + 6;
  const vnodeStart = chunkStart?.[props.stepVnodeChunk] ?? now - t + 10;

  const showNewServer = ease(now - addStart, 0, 0.45);
  const showVnodes = ease(now - vnodeStart, 0, 0.45);

  const ringDraw = ease(t, 0, 0.8);
  const servers = [
    { label: "S1", deg: -90, color: C.mint },
    { label: "S2", deg: 0, color: C.mint },
    { label: "S3", deg: 90, color: C.mint },
    { label: "S4", deg: 180, color: C.mint },
  ];
  const keys = [
    { label: "K1", deg: -135, targetDeg: -90 },
    { label: "K2", deg: -62, targetDeg: -45 },
    { label: "K3", deg: 40, targetDeg: 90 },
  ];
  const vnodes = [-20, 48, 138, 228];

  const pt = (deg: number, rad = r) => {
    const a = (deg * Math.PI) / 180;
    return [cx + Math.cos(a) * rad, cy + Math.sin(a) * rad];
  };

  // Animated clockwise pulse angle
  const sweepDeg = ((t * 52) % 360) - 90;
  const [px, py] = pt(sweepDeg, r);

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <div
        style={{
          position: "absolute",
          top: 474,
          left: 0,
          right: 0,
          textAlign: "center",
          fontFamily: MONO,
          fontSize: 22,
          letterSpacing: "0.22em",
          color: C.mint_bright,
        }}
      >
        {props.label ?? "CONSISTENT HASH RING"}
      </div>

      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <filter id="ringGlow">
            <feGaussianBlur stdDeviation="8" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Main Hash Ring */}
        <circle
          cx={cx}
          cy={cy}
          r={r}
          fill="none"
          stroke={C.stroke_dim}
          strokeWidth={6}
        />
        <circle
          cx={cx}
          cy={cy}
          r={r}
          fill="none"
          stroke={C.mint}
          strokeWidth={4}
          strokeDasharray={2 * Math.PI * r}
          strokeDashoffset={(1 - ringDraw) * 2 * Math.PI * r}
          opacity={0.75}
          transform={`rotate(-90 ${cx} ${cy})`}
        />

        {/* Travelling clockwise packet */}
        <circle cx={px} cy={py} r={10} fill={C.cyan} filter="url(#ringGlow)" />

        {/* Center label */}
        <text
          x={cx}
          y={cy - 10}
          textAnchor="middle"
          fill={showNewServer > 0.3 ? C.mint_bright : C.text_hi}
          fontFamily={MONO}
          fontSize={showNewServer > 0.3 ? 44 : 28}
          fontWeight={700}
        >
          {showNewServer > 0.3 ? "~20%" : "0 → 2³²−1"}
        </text>
        <text
          x={cx}
          y={cy + 34}
          textAnchor="middle"
          fill={C.text_mid}
          fontFamily={MONO}
          fontSize={20}
          letterSpacing="0.14em"
        >
          {showVnodes > 0.3
            ? "VNODES = EVEN LOAD"
            : showNewServer > 0.3
              ? "KEYS MOVED (VS 80%)"
              : "CLOCKWISE LOOKUP →"}
        </text>

        {/* Keys placed on ring with animated clockwise arc trails */}
        {keys.map((k, idx) => {
          const [x, y] = pt(k.deg, r);
          const e = ease(t, 0.7 + idx * 0.22, 1.1 + idx * 0.22);
          const isK2 = k.label === "K2";
          const k2Moved = isK2 && showNewServer > 0.35;
          const arcEndDeg = isK2 ? (k2Moved ? -45 : 0) : k.targetDeg;
          const [tx, ty] = pt(arcEndDeg, r);
          const arcHighlight = isK2 && showNewServer > 0.2 ? C.green_ok : C.amber;
          return (
            <g key={k.label} opacity={e}>
              <path
                d={`M ${x} ${y} A ${r} ${r} 0 0 1 ${tx} ${ty}`}
                fill="none"
                stroke={arcHighlight}
                strokeWidth={k2Moved ? 7 : 4}
                opacity={k2Moved ? 0.95 : 0.45}
                strokeDasharray="10 6"
              />
              <circle cx={x} cy={y} r={k2Moved ? 19 : 16} fill={arcHighlight} />
              <text
                x={x}
                y={y + 6}
                textAnchor="middle"
                fill="#030505"
                fontFamily={MONO}
                fontSize={14}
                fontWeight={700}
              >
                {k.label}
              </text>
            </g>
          );
        })}

        {/* Virtual Nodes with sequential glow pulse */}
        {showVnodes > 0.05 &&
          vnodes.map((deg, idx) => {
            const [x, y] = pt(deg, r);
            const pulse = 1 + 0.14 * Math.max(0, Math.sin(t * 4.5 - idx * 0.9));
            return (
              <g
                key={deg}
                opacity={showVnodes}
                transform={`translate(${x}, ${y}) scale(${pulse}) translate(${-x}, ${-y})`}
              >
                <circle
                  cx={x}
                  cy={y}
                  r={18}
                  fill={C.bg_panel}
                  stroke={C.cyan}
                  strokeWidth={3}
                  strokeDasharray="4 3"
                />
                <text
                  x={x}
                  y={y + 5}
                  textAnchor="middle"
                  fill={C.cyan}
                  fontFamily={MONO}
                  fontSize={12}
                  fontWeight={700}
                >
                  V{idx + 1}
                </text>
              </g>
            );
          })}

        {/* 4 original servers */}
        {servers.map((s, idx) => {
          const [x, y] = pt(s.deg, r);
          const e = ease(t, 0.3 + idx * 0.14, 0.65 + idx * 0.14);
          return (
            <g key={s.label} opacity={e} filter="url(#ringGlow)">
              <rect
                x={x - 36}
                y={y - 36}
                width={72}
                height={72}
                rx={18}
                fill={C.bg_panel}
                stroke={s.color}
                strokeWidth={3}
              />
              <text
                x={x}
                y={y + 9}
                textAnchor="middle"
                fill={C.text_hi}
                fontFamily={MONO}
                fontSize={26}
                fontWeight={700}
              >
                {s.label}
              </text>
            </g>
          );
        })}

        {/* New server S5 added smoothly */}
        {showNewServer > 0.05 &&
          (() => {
            const [x, y] = pt(-45, r);
            return (
              <g
                opacity={showNewServer}
                filter="url(#ringGlow)"
                transform={`translate(${x}, ${y}) scale(${0.7 + 0.3 * showNewServer}) translate(${-x}, ${-y})`}
              >
                <rect
                  x={x - 42}
                  y={y - 42}
                  width={84}
                  height={84}
                  rx={20}
                  fill="#0B261C"
                  stroke={C.green_ok}
                  strokeWidth={4}
                />
                <text
                  x={x}
                  y={y + 9}
                  textAnchor="middle"
                  fill={C.green_ok}
                  fontFamily={MONO}
                  fontSize={26}
                  fontWeight={700}
                >
                  S5+
                </text>
              </g>
            );
          })()}
      </svg>
    </div>
  );
};

// FORMULA BAR with animated Modulo vs Hash Ring comparison bars
export const FormulaBar: React.FC<any> = ({ t, props, accent }) => {
  const e = ease(t, 0, 0.35);
  const barModulo = ease(t, 0.45, 1.15);
  const barRing = ease(t, 0.85, 1.55);
  return (
    <div style={{ ...center, top: 610 }}>
      <div
        style={{
          padding: "36px 56px",
          borderRadius: 26,
          border: `3px solid ${accent}`,
          boxShadow: `0 0 48px ${accent}55`,
          background: C.bg_panel,
          fontFamily: MONO,
          fontSize: 54,
          fontWeight: 700,
          color: C.text_hi,
          opacity: e,
          transform: `scale(${0.94 + 0.06 * e})`,
        }}
      >
        {props.formula}
      </div>

      {/* Live visual comparison bars */}
      <div style={{ marginTop: 48, width: 780, display: "flex", flexDirection: "column", gap: 24 }}>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", fontFamily: MONO, fontSize: 22, color: C.red, marginBottom: 8 }}>
            <span>MODULO (% N)</span>
            <span>~80% MOVED ❌</span>
          </div>
          <div style={{ height: 22, borderRadius: 11, background: C.stroke_idle, overflow: "hidden" }}>
            <div style={{ width: `${barModulo * 80}%`, height: "100%", background: C.red, boxShadow: `0 0 18px ${C.red}88`, borderRadius: 11 }} />
          </div>
        </div>

        <div>
          <div style={{ display: "flex", justifyContent: "space-between", fontFamily: MONO, fontSize: 22, color: C.mint_bright, marginBottom: 8 }}>
            <span>HASH RING</span>
            <span>~20% MOVED ✅</span>
          </div>
          <div style={{ height: 22, borderRadius: 11, background: C.stroke_idle, overflow: "hidden" }}>
            <div style={{ width: `${barRing * 20}%`, height: "100%", background: C.mint_bright, boxShadow: `0 0 18px ${C.mint}88`, borderRadius: 11 }} />
          </div>
        </div>
      </div>

      {props.sub && (
        <div
          style={{
            marginTop: 28,
            fontFamily: INTER,
            fontSize: 26,
            color: C.text_mid,
            opacity: ease(t, 0.9, 1.3),
          }}
        >
          {props.sub}
        </div>
      )}
    </div>
  );
};

// KEYWORD CHIPS: exact interview phrases popping sequentially synced to beat duration
export const KeywordChips: React.FC<any> = ({ t, dur, props }) => {
  const list: string[] = props.keywords ?? [];
  const step = Math.min(0.75, Math.max(0.35, (dur * 0.72) / Math.max(list.length, 1)));
  return (
    <div style={{ ...center, top: 530 }}>
      <div
        style={{
          fontFamily: MONO,
          fontSize: 22,
          letterSpacing: "0.22em",
          color: C.mint,
          marginBottom: 30,
        }}
      >
        {props.title ?? "INTERVIEW KEYWORDS"}
      </div>
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 18,
          width: 780,
          alignItems: "center",
        }}
      >
        {list.map((kw, i) => {
          const e = ease(t, 0.1 + i * step, 0.42 + i * step);
          return (
            <div
              key={kw}
              style={{
                width: "100%",
                padding: "20px 30px",
                borderRadius: 18,
                border: `2px solid ${C.mint}88`,
                background: `${C.mint}12`,
                boxShadow: `0 0 24px ${C.mint}22`,
                fontFamily: INTER,
                fontSize: 34,
                fontWeight: 700,
                color: C.text_hi,
                textAlign: "center",
                opacity: e,
                transform: `translateY(${(1 - e) * 18}px)`,
              }}
            >
              ✓ {kw}
            </div>
          );
        })}
      </div>
    </div>
  );
};

// COMMENT CTA with gentle breathing border glow
export const CommentCta: React.FC<any> = ({ t, props }) => {
  const glow = 0.22 + 0.16 * Math.sin(t * 3.8);
  return (
    <div style={{ ...center, top: 535 }}>
      <div
        style={{
          fontFamily: INTER,
          fontSize: 108,
          fontWeight: 800,
          color: C.violet_turn,
          textShadow: `0 0 38px ${C.violet_turn}88`,
          opacity: ease(t, 0, 0.35),
        }}
      >
        TUM BATAO 🤔
      </div>
      <div
        style={{
          marginTop: 48,
          padding: "28px 38px",
          width: 860,
          borderRadius: 28,
          border: `2.5px solid ${C.mint}`,
          background: `${C.mint}0F`,
          boxShadow: `0 0 ${Math.round(28 + glow * 45)}px ${C.mint}${Math.round(glow * 255).toString(16).padStart(2, "0")}`,
          fontFamily: INTER,
          fontSize: 34,
          fontWeight: 600,
          lineHeight: 1.32,
          color: C.text_hi,
          textAlign: "center",
          opacity: ease(t, 0.35, 0.8),
        }}
      >
        💬 {props.question}
      </div>
      {props.next_ep && (
        <div
          style={{
            marginTop: 44,
            padding: "14px 28px",
            borderRadius: 16,
            border: `1.5px solid ${C.amber}88`,
            background: "#2A1F08",
            color: C.amber,
            fontFamily: MONO,
            fontSize: 22,
            letterSpacing: "0.14em",
            opacity: ease(t, 0.9, 1.4),
            transform: `translateY(${(1 - ease(t, 0.9, 1.4)) * 12}px)`,
          }}
        >
          {props.next_ep}
        </div>
      )}
    </div>
  );
};

// TERM TAG: amber micro-tag positioned safely BELOW bilingual captions & ABOVE IG bottom bar
export const TermTag: React.FC<any> = ({ t, dur, props }) => (
  <div
    style={{
      ...center,
      top: 1418,
      opacity: ease(t, 0, 0.25) * (1 - ease(t, Math.max(0.3, dur - 0.25), dur)),
    }}
  >
    <div
      style={{
        padding: "14px 28px",
        borderRadius: 14,
        border: `2px solid ${C.amber}`,
        background: "#2A1F08",
        color: C.amber,
        fontFamily: MONO,
        fontSize: 25,
      }}
    >
      <span style={{ opacity: 0.65, letterSpacing: "0.12em" }}>
        TERM IN ENGLISH{" "}
      </span>
      <b>{props.term}</b>
    </div>
  </div>
);

// 1. FLOW DIAGRAM: animated architecture nodes with glowing travelling packets
export const FlowDiagramScene: React.FC<any> = ({ t, dur, props, accent, words }) => {
  const nodes: string[] = (props.nodes && props.nodes.length >= 2) ? props.nodes.slice(0, 4) : ["Client", "Load Balancer", "Cache", "Database"];
  const n = nodes.length;
  const startY = 540;
  const gapY = Math.min(165, 480 / Math.max(n - 1, 1));
  const wordProg = words && words.length > 0
    ? Math.min(1, words.filter((w: any) => (t + (words[0]?.start_s ?? 0)) >= w.start_s).length / Math.max(words.length, 1))
    : Math.min(1, t / Math.max(dur, 1));
  const activeIdx = Math.min(n - 1, Math.floor(wordProg * n));
  const pktProg = (t * 0.95) % 1;
  const pktY = startY + pktProg * gapY * (n - 1);

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <div style={{ position: "absolute", top: 472, left: 0, right: 0, textAlign: "center", fontFamily: MONO, fontSize: 22, letterSpacing: "0.2em", color: accent }}>
        {props.label ?? "SYSTEM ARCHITECTURE FLOW"}
      </div>
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
        <line x1={540} y1={startY} x2={540} y2={startY + gapY * (n - 1)} stroke={C.stroke_dim} strokeWidth={5} strokeDasharray="10 8" />
        <circle cx={540} cy={pktY} r={11} fill={accent} />
      </svg>
      {nodes.map((label, i) => {
        const e = ease(t, i * 0.14, i * 0.14 + 0.28);
        const lit = i <= activeIdx;
        return (
          <div
            key={`${label}-${i}`}
            style={{
              position: "absolute",
              left: 240,
              width: 600,
              top: startY + i * gapY - 40,
              height: 82,
              borderRadius: 18,
              border: `2.5px solid ${lit ? accent : C.stroke_idle}`,
              background: lit ? `${accent}1A` : C.bg_panel,
              boxShadow: lit ? `0 0 28px ${accent}38` : "none",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontFamily: MONO,
              fontSize: 26,
              fontWeight: 700,
              color: lit ? C.text_hi : C.text_mid,
              opacity: e,
              transform: `scale(${0.92 + 0.08 * e})`,
            }}
          >
            {label}
          </div>
        );
      })}
    </div>
  );
};

// 2. SPLIT TRADEOFF: dynamic VS balance / bars (e.g., Latency vs Throughput)
export const SplitTradeoffScene: React.FC<any> = ({ t, props, accent }) => {
  const left = props.left ?? "LATENCY";
  const right = props.right ?? "THROUGHPUT";
  const eL = ease(t, 0.05, 0.38);
  const eR = ease(t, 0.28, 0.62);
  const sway = Math.sin(t * 2.4) * 6;
  return (
    <div style={{ ...center, top: 530 }}>
      <div style={{ fontFamily: MONO, fontSize: 22, letterSpacing: "0.2em", color: C.amber, marginBottom: 34 }}>
        {props.label ?? "KEY INTERVIEW TRADE-OFF"}
      </div>
      <div style={{ display: "flex", gap: 34, alignItems: "center", width: 900, justifyContent: "center" }}>
        <div style={{ flex: 1, padding: "40px 26px", borderRadius: 24, border: `3px solid ${accent}`, background: `${accent}14`, textAlign: "center", opacity: eL, transform: `translateY(${sway}px)` }}>
          <div style={{ fontFamily: MONO, fontSize: 32, fontWeight: 800, color: accent }}>{left}</div>
          <div style={{ height: 10, borderRadius: 5, background: C.stroke_idle, marginTop: 22, overflow: "hidden" }}>
            <div style={{ width: `${Math.min(100, eL * 82)}%`, height: "100%", background: accent }} />
          </div>
        </div>
        <div style={{ fontFamily: MONO, fontSize: 36, fontWeight: 800, color: C.text_hi, opacity: ease(t, 0.2, 0.5) }}>VS</div>
        <div style={{ flex: 1, padding: "40px 26px", borderRadius: 24, border: `3px solid ${C.cyan}`, background: `${C.cyan}14`, textAlign: "center", opacity: eR, transform: `translateY(${-sway}px)` }}>
          <div style={{ fontFamily: MONO, fontSize: 32, fontWeight: 800, color: C.cyan }}>{right}</div>
          <div style={{ height: 10, borderRadius: 5, background: C.stroke_idle, marginTop: 22, overflow: "hidden" }}>
            <div style={{ width: `${Math.min(100, eR * 68)}%`, height: "100%", background: C.cyan }} />
          </div>
        </div>
      </div>
      {props.caption && (
        <div style={{ marginTop: 40, fontFamily: INTER, fontSize: 28, fontWeight: 600, color: C.text_mid, maxWidth: 820, textAlign: "center", opacity: ease(t, 0.45, 0.85) }}>
          {props.caption}
        </div>
      )}
    </div>
  );
};

// 3. FLASHCARD DECK: stacked study/Anki cards flipping into view
export const FlashcardDeckScene: React.FC<any> = ({ t, dur, props, accent }) => {
  const cards: string[] = (props.cards && props.cards.length ? props.cards : ["CAP Theorem", "Latency vs Throughput", "Caching Trade-offs"]).slice(0, 3);
  const step = Math.max(0.55, dur / Math.max(cards.length, 1));
  return (
    <div style={{ ...center, top: 530 }}>
      <div style={{ fontFamily: MONO, fontSize: 22, letterSpacing: "0.2em", color: C.amber, marginBottom: 30 }}>
        {props.label ?? "SPACED REPETITION CARDS"}
      </div>
      <div style={{ position: "relative", width: 780, height: 420 }}>
        {cards.map((text, i) => {
          const e = ease(t, i * step * 0.65, i * step * 0.65 + 0.35);
          const rot = (i - 1) * 3.5;
          return (
            <div
              key={`${text}-${i}`}
              style={{
                position: "absolute",
                left: i * 16,
                top: i * 48,
                width: 740,
                padding: "32px 36px",
                borderRadius: 24,
                border: `2.5px solid ${i === cards.length - 1 ? accent : C.amber}`,
                background: "#0F161B",
                boxShadow: `0 18px 40px rgba(0,0,0,0.45)`,
                opacity: e,
                transform: `translateY(${(1 - e) * 44}px) rotate(${rot}deg)`,
              }}
            >
              <div style={{ fontFamily: MONO, fontSize: 16, color: C.text_dim, letterSpacing: "0.18em" }}>
                FLASHCARD 0{i + 1}
              </div>
              <div style={{ fontFamily: INTER, fontSize: 36, fontWeight: 800, color: C.text_hi, marginTop: 10 }}>
                {text}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

// 4. CHECKLIST REVEAL: crisp animated items checking off one by one
export const ChecklistRevealScene: React.FC<any> = ({ t, dur, props, accent, words }) => {
  const items: string[] = (props.items && props.items.length ? props.items : ["Clarify requirements", "Estimate scale", "Design API & DB", "Handle trade-offs"]).slice(0, 4);
  const wordProg = words && words.length > 0
    ? Math.min(1, words.filter((w: any) => (t + (words[0]?.start_s ?? 0)) >= w.start_s).length / Math.max(words.length, 1))
    : Math.min(1, t / Math.max(dur, 1));
  const step = Math.max(0.28, (dur * 0.68) / Math.max(items.length, 1));
  return (
    <div style={{ ...center, top: 530 }}>
      <div style={{ fontFamily: MONO, fontSize: 22, letterSpacing: "0.2em", color: accent, marginBottom: 28 }}>
        {props.label ?? "STRUCTURED CHECKLIST"}
      </div>
      <div style={{ width: 820, display: "flex", flexDirection: "column", gap: 20 }}>
        {items.map((item, i) => {
          const threshold = (i / Math.max(items.length, 1)) * 0.78;
          const e = words && words.length > 0 ? (wordProg >= threshold ? 1 : ease(t, i * step, i * step + 0.24)) : ease(t, i * step, i * step + 0.28);
          return (
            <div key={`${item}-${i}`} style={{ display: "flex", alignItems: "center", gap: 20, padding: "22px 28px", borderRadius: 20, border: `2px solid ${accent}88`, background: `${accent}10`, opacity: e, transform: `translateX(${(1 - e) * -28}px)` }}>
              <div style={{ width: 42, height: 42, borderRadius: 21, background: accent, color: "#030505", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 900, fontSize: 24, flexShrink: 0 }}>
                ✓
              </div>
              <div style={{ fontFamily: INTER, fontSize: 32, fontWeight: 700, color: C.text_hi }}>{item}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

// 5. TERMINAL CODE: dark editor with sequential line reveal & cursor glow
export const TerminalCodeScene: React.FC<any> = ({ t, dur, props, accent }) => {
  const lines: string[] = (props.lines && props.lines.length ? props.lines : ["// Optimal approach", "const map = new Map();", "for (const x of arr) {", "  // O(n) single pass", "}"]).slice(0, 6);
  const step = Math.max(0.25, (dur * 0.72) / Math.max(lines.length, 1));
  return (
    <div style={{ ...center, top: 535 }}>
      <div style={{ width: 860, borderRadius: 24, border: `2px solid ${C.stroke_idle}`, background: "#0A0F14", boxShadow: `0 20px 50px rgba(0,0,0,0.55)`, overflow: "hidden" }}>
        <div style={{ height: 54, padding: "0 22px", borderBottom: `1px solid ${C.stroke_idle}`, display: "flex", alignItems: "center", justifyContent: "space-between", background: "#0E141B" }}>
          <div style={{ display: "flex", gap: 10 }}>
            <span style={{ width: 14, height: 14, borderRadius: 7, background: "#FF5F57" }} />
            <span style={{ width: 14, height: 14, borderRadius: 7, background: "#FEBC2E" }} />
            <span style={{ width: 14, height: 14, borderRadius: 7, background: "#28C840" }} />
          </div>
          <span style={{ fontFamily: MONO, fontSize: 18, color: C.text_dim, letterSpacing: "0.14em" }}>
            {props.title ?? "SOLUTION.TS"}
          </span>
        </div>
        <div style={{ padding: "30px 32px", fontFamily: MONO, fontSize: 28, lineHeight: 1.65 }}>
          {lines.map((ln, i) => {
            const e = ease(t, i * step, i * step + 0.24);
            return (
              <div key={i} style={{ color: ln.trim().startsWith("//") ? C.mint_bright : C.text_hi, opacity: e, transform: `translateX(${(1 - e) * 16}px)` }}>
                {ln}
              </div>
            );
          })}
        </div>
      </div>
      <div style={{ marginTop: 22, fontFamily: MONO, fontSize: 20, color: accent, letterSpacing: "0.16em", opacity: ease(t, 0.2, 0.6) }}>
        {props.badge ?? "CLEAN · OPTIMAL · INTERVIEW READY"}
      </div>
    </div>
  );
};

// 6. ROADMAP STEPS: vertical milestone track with active glowing node
export const RoadmapStepsScene: React.FC<any> = ({ t, dur, props, accent }) => {
  const steps: string[] = (props.steps && props.steps.length ? props.steps : ["Core Concept", "Architecture", "Trade-offs", "Mock Practice"]).slice(0, 4);
  const active = Math.min(steps.length - 1, Math.floor((t / Math.max(dur, 1)) * steps.length));
  return (
    <div style={{ ...center, top: 530 }}>
      <div style={{ fontFamily: MONO, fontSize: 22, letterSpacing: "0.2em", color: accent, marginBottom: 34 }}>
        {props.label ?? "STEP-BY-STEP ROADMAP"}
      </div>
      <div style={{ width: 780, display: "flex", flexDirection: "column", gap: 28 }}>
        {steps.map((s, i) => {
          const lit = i <= active;
          const e = ease(t, i * 0.16, i * 0.16 + 0.3);
          return (
            <div key={`${s}-${i}`} style={{ display: "flex", alignItems: "center", gap: 24, opacity: e }}>
              <div style={{ width: 64, height: 64, borderRadius: 32, border: `3px solid ${lit ? accent : C.stroke_idle}`, background: lit ? `${accent}24` : C.bg_panel, color: lit ? accent : C.text_dim, fontFamily: MONO, fontSize: 26, fontWeight: 800, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: lit ? `0 0 24px ${accent}44` : "none", flexShrink: 0 }}>
                {i + 1}
              </div>
              <div style={{ fontFamily: INTER, fontSize: 36, fontWeight: lit ? 800 : 600, color: lit ? C.text_hi : C.text_mid }}>{s}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

// 7. STAT BARS: animated horizontal visual breakdown bars
export const StatBarsScene: React.FC<any> = ({ t, props, accent }) => {
  const bars: Array<{ label: string; pct: number; color?: string }> =
    props.bars && props.bars.length
      ? props.bars.slice(0, 3)
      : [
          { label: "RANDOM PREP", pct: 32, color: C.red },
          { label: "STRUCTURED PREP", pct: 86, color: accent },
        ];
  return (
    <div style={{ ...center, top: 580 }}>
      <div style={{ fontFamily: MONO, fontSize: 22, letterSpacing: "0.2em", color: C.text_mid, marginBottom: 40 }}>
        {props.label ?? "IMPACT COMPARISON"}
      </div>
      <div style={{ width: 820, display: "flex", flexDirection: "column", gap: 36 }}>
        {bars.map((b, i) => {
          const e = ease(t, i * 0.25, i * 0.25 + 0.65);
          const col = b.color ?? accent;
          return (
            <div key={b.label}>
              <div style={{ display: "flex", justifyContent: "space-between", fontFamily: MONO, fontSize: 24, fontWeight: 700, color: col, marginBottom: 12 }}>
                <span>{b.label}</span>
                <span>{Math.round(b.pct * e)}%</span>
              </div>
              <div style={{ height: 28, borderRadius: 14, background: C.stroke_idle, overflow: "hidden" }}>
                <div style={{ width: `${b.pct * e}%`, height: "100%", background: col, borderRadius: 14, boxShadow: `0 0 22px ${col}66` }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

// 8. QUOTE SPOTLIGHT: dramatic kinetic typographic statement
export const QuoteSpotlightScene: React.FC<any> = ({ t, props, accent }) => {
  const e = ease(t, 0, 0.34);
  const lineW = ease(t, 0.18, 0.58);
  return (
    <div style={{ ...center, top: 610, paddingLeft: 96, paddingRight: 96 }}>
      <div style={{ fontFamily: MONO, fontSize: 22, letterSpacing: "0.22em", color: accent, marginBottom: 24, opacity: e }}>
        {props.kicker ?? "KEY TAKEAWAY"}
      </div>
      <div style={{ fontFamily: INTER, fontSize: 64, fontWeight: 800, color: C.text_hi, textAlign: "center", lineHeight: 1.16, letterSpacing: "-0.03em", opacity: e, transform: `translateY(${(1 - e) * 20}px)` }}>
        {props.text}
      </div>
      <div style={{ width: `${lineW * 420}px`, height: 6, borderRadius: 3, background: accent, marginTop: 34, boxShadow: `0 0 24px ${accent}88` }} />
    </div>
  );
};

export const SCENES: Record<string, React.FC<any>> = {
  hero_word: HeroWord,
  hook_number: HookNumber,
  comparison_cards: ComparisonCards,
  analogy_illustration: AnalogyIllustration,
  hash_ring: HashRingScene,
  formula_bar: FormulaBar,
  keyword_chips: KeywordChips,
  comment_cta: CommentCta,
  term_tag: TermTag,
  flow_diagram: FlowDiagramScene,
  split_tradeoff: SplitTradeoffScene,
  flashcard_deck: FlashcardDeckScene,
  checklist_reveal: ChecklistRevealScene,
  terminal_code: TerminalCodeScene,
  roadmap_steps: RoadmapStepsScene,
  stat_bars: StatBarsScene,
  quote_spotlight: QuoteSpotlightScene,
};
