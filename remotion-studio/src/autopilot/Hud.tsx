import React from "react";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { C, T } from "./tokens";

const { fontFamily: MONO } = loadJetBrainsMono("normal", {
  weights: ["400", "500", "700"],
  subsets: ["latin"],
});

const toneMap: Record<string, string> = {
  problem: C.red,
  solution: C.mint,
  analogy: C.amber,
  turn: C.violet_turn,
  neutral: C.text_mid,
};

interface Chip {
  letter: string;
  label: string;
}

export const Hud: React.FC<{
  series: string;
  category: string;
  ep: number;
  progress: number[];
  pill: { text: string; tone: string };
  chips: Chip[];
  activeChipsCount: number;
}> = ({ series, category, ep, progress, pill, chips, activeChipsCount }) => {
  const H = T.hud;
  const pillColor = toneMap[pill.tone] ?? C.mint;
  const epStr = String(ep).padStart(2, "0");

  return (
    <>
      {/* Top Series + Episode Row */}
      <div
        style={{
          position: "absolute",
          left: H.margin_x,
          right: H.margin_x,
          top: H.series_baseline_y - 28,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          fontFamily: MONO,
          textTransform: "uppercase",
          fontSize: 26,
          letterSpacing: "0.22em",
        }}
      >
        <b style={{ color: C.text_hi, fontWeight: 700 }}>{series}</b>
        <span style={{ color: C.text_dim, fontWeight: 400 }}>
          {category} · EP {epStr}
        </span>
      </div>

      {/* 7-Segment Progress Bar */}
      <div
        style={{
          position: "absolute",
          left: H.margin_x,
          right: H.margin_x,
          top: H.progress_bar.y,
          display: "flex",
          gap: H.progress_bar.gap,
        }}
      >
        {progress.map((p, i) => (
          <div
            key={i}
            style={{
              flex: 1,
              height: H.progress_bar.h,
              background: C.stroke_idle,
              borderRadius: 3,
              overflow: "hidden",
            }}
          >
            <div
              style={{
                width: `${Math.min(1, Math.max(0, p)) * 100}%`,
                height: "100%",
                background: "#FFFFFF",
                borderRadius: 3,
              }}
            />
          </div>
        ))}
      </div>

      {/* Stage Pill */}
      <div
        style={{
          position: "absolute",
          left: H.margin_x,
          top: H.stage_pill.y,
          height: H.stage_pill.h,
          padding: "0 22px",
          display: "flex",
          alignItems: "center",
          gap: 12,
          borderRadius: H.stage_pill.radius,
          border: `2px solid ${pillColor}77`,
          color: pillColor,
          background: `${pillColor}14`,
          boxShadow: `0 0 22px ${pillColor}26`,
          fontFamily: MONO,
          textTransform: "uppercase",
          fontSize: 21,
          fontWeight: 500,
          letterSpacing: "0.16em",
        }}
      >
        <i
          style={{
            width: 10,
            height: 10,
            borderRadius: 5,
            background: pillColor,
            boxShadow: `0 0 10px ${pillColor}`,
            display: "inline-block",
          }}
        />
        {pill.text}
      </div>

      {/* Mnemonic Chips (light up mint as concepts arrive) */}
      {chips.length > 0 && (
        <div
          style={{
            position: "absolute",
            left: H.margin_x,
            top: H.mnemonic_chips.y,
            display: "flex",
            gap: 16,
          }}
        >
          {chips.map((c, idx) => {
            const active = idx < activeChipsCount;
            return (
              <div
                key={c.letter}
                style={{
                  height: H.mnemonic_chips.h,
                  padding: "0 18px",
                  display: "flex",
                  alignItems: "center",
                  gap: 10,
                  border: `2px solid ${active ? `${C.mint}AA` : C.stroke_idle}`,
                  background: active ? `${C.mint}18` : "rgba(10,16,13,0.65)",
                  boxShadow: active ? `0 0 18px ${C.mint}38` : "none",
                  borderRadius: 16,
                  fontFamily: MONO,
                  textTransform: "uppercase",
                  fontSize: 18,
                  letterSpacing: "0.10em",
                  color: active ? C.mint_bright : C.text_dim,
                }}
              >
                <b style={{ fontWeight: 700, color: active ? C.text_hi : C.text_dim }}>
                  {c.letter}
                </b>
                <span>{c.label}</span>
              </div>
            );
          })}
        </div>
      )}
    </>
  );
};
