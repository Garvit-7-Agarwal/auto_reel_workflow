import React from "react";
import { Easing, interpolate } from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { C } from "./tokens";

const { fontFamily: INTER } = loadInter("normal", {
  weights: ["500", "600", "700", "800"],
  subsets: ["latin"],
});

export interface WordTiming {
  word: string;
  start_s: number;
  end_s: number;
}

export interface CaptionPhrase {
  id: string;
  hinglish: string;
  english: string;
  keywords?: string[];
  start_s: number;
  end_s: number;
  words?: WordTiming[];
  en_words?: WordTiming[];
}

export const Caption: React.FC<{
  phrase: CaptionPhrase | null;
  t: number;
}> = ({ phrase, t }) => {
  if (!phrase) return null;
  if (t < phrase.start_s - 0.02 || t > phrase.end_s + 0.14) return null;

  const enter = interpolate(t, [phrase.start_s - 0.02, phrase.start_s + 0.10], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });
  const exit = interpolate(t, [phrase.end_s + 0.02, phrase.end_s + 0.14], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacity = Math.min(enter, exit);

  const kw = (phrase.keywords ?? []).map((k) => k.toLowerCase());
  const hiWords: WordTiming[] =
    phrase.words && phrase.words.length > 0
      ? phrase.words
      : (() => {
          const list = phrase.hinglish.split(/\s+/).filter(Boolean);
          const span = Math.max(phrase.end_s - phrase.start_s, 0.25);
          return list.map((w, i) => ({
            word: w,
            start_s: phrase.start_s + (span * i) / list.length,
            end_s: phrase.start_s + (span * (i + 1)) / list.length,
          }));
        })();

  const enWords: WordTiming[] =
    phrase.en_words && phrase.en_words.length > 0
      ? phrase.en_words
      : (() => {
          const list = phrase.english.split(/\s+/).filter(Boolean);
          const span = Math.max(phrase.end_s - phrase.start_s, 0.25);
          return list.map((w, i) => ({
            word: w,
            start_s: phrase.start_s + (span * i) / list.length,
            end_s: phrase.start_s + (span * (i + 1)) / list.length,
          }));
        })();

  return (
    <div
      style={{
        position: "absolute",
        left: 72,
        right: 72,
        top: 1170,
        height: 215,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        textAlign: "center",
        gap: 14,
        opacity,
        transform: `translateY(${(1 - enter) * 6}px)`,
        pointerEvents: "none",
      }}
    >
      {/* Primary Caption: Hinglish (larger, bolder, prominent) */}
      <div
        style={{
          fontFamily: INTER,
          fontSize: 46,
          fontWeight: 700,
          lineHeight: 1.18,
          letterSpacing: "-0.02em",
          maxWidth: 920,
          textShadow: "0 3px 16px rgba(0,0,0,0.92)",
        }}
      >
        {hiWords.map((w, i) => {
          const clean = w.word.toLowerCase().replace(/[.,?!—–"'():]/g, "");
          const isKw = kw.some(
            (x) =>
              clean.length > 0 &&
              (clean === x ||
                (clean.length >= 2 && x.replace(/[.,?!—–"'():]/g, "") === clean)),
          );
          const isActive = t >= w.start_s && t < w.end_s;
          const isSpoken = t >= w.start_s;
          return (
            <span
              key={`hi-${i}-${w.word}`}
              style={{
                color: isSpoken
                  ? isKw
                    ? C.mint_bright
                    : C.text_hi
                  : C.caption_upcoming,
                fontWeight: isKw ? 800 : 700,
                textShadow:
                  isActive && isKw
                    ? `0 0 26px ${C.mint}88, 0 3px 16px rgba(0,0,0,0.92)`
                    : isSpoken && isKw
                      ? `0 0 18px ${C.mint}55, 0 3px 16px rgba(0,0,0,0.92)`
                      : "0 3px 16px rgba(0,0,0,0.92)",
              }}
            >
              {w.word}{" "}
            </span>
          );
        })}
      </div>

      {/* Secondary Caption: Complete English Translation (slightly smaller, clean, balanced) */}
      <div
        style={{
          fontFamily: INTER,
          fontSize: 28,
          fontWeight: 500,
          lineHeight: 1.25,
          letterSpacing: "-0.01em",
          maxWidth: 860,
          padding: "6px 20px",
          borderRadius: 12,
          background: "rgba(3, 5, 5, 0.62)",
          border: "1px solid rgba(255, 255, 255, 0.08)",
          textShadow: "0 2px 10px rgba(0,0,0,0.9)",
        }}
      >
        {enWords.map((w, i) => {
          const isSpoken = t >= w.start_s;
          return (
            <span
              key={`en-${i}-${w.word}`}
              style={{
                color: isSpoken ? "#C8D2CE" : "#5F6A66",
              }}
            >
              {w.word}{" "}
            </span>
          );
        })}
      </div>
    </div>
  );
};
