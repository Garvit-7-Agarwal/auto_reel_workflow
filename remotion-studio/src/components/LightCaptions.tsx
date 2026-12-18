import React, { useMemo } from "react";
import { createTikTokStyleCaptions, type Caption } from "@remotion/captions";
import {
  AbsoluteFill,
  Easing,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import rawCaptions from "../captions.json";
import { FONT_DISPLAY } from "../fonts";

const TYPED_CAPTIONS: Caption[] = rawCaptions as Caption[];

export const LightCaptions: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentTimeMs = (frame / fps) * 1000;

  const { pages } = useMemo(
    () =>
      createTikTokStyleCaptions({
        captions: TYPED_CAPTIONS,
        combineTokensWithinMilliseconds: 1050,
      }),
    [],
  );

  // Find active page
  const activePage = pages.find((page, index) => {
    const next = pages[index + 1];
    const pageEndMs = next
      ? Math.min(page.startMs + 2200, next.startMs)
      : page.startMs + 1600;
    return currentTimeMs >= page.startMs && currentTimeMs < pageEndMs;
  });

  if (!activePage || currentTimeMs > 34950) {
    return null;
  }

  const pageAgeMs = currentTimeMs - activePage.startMs;
  const enterOpacity = interpolate(pageAgeMs, [0, 120], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const enterY = interpolate(pageAgeMs, [0, 150], [10, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  // Choose subtle accent matching current scene
  const accentColor =
    currentTimeMs < 5300
      ? "#E62E2D"
      : currentTimeMs < 12800
        ? "#0055FF"
        : currentTimeMs < 18700
          ? "#4F46E5"
          : currentTimeMs < 21200
            ? "#059669"
            : currentTimeMs < 26800
              ? "#FF5500"
              : currentTimeMs < 31300
                ? "#E62E2D"
                : "#0055FF";

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: "flex-end",
        alignItems: "center",
        paddingBottom: 225,
        paddingLeft: 88,
        paddingRight: 88,
      }}
    >
      <div
        style={{
          opacity: enterOpacity,
          translate: `0px ${enterY}px`,
          backgroundColor: "rgba(255, 255, 255, 0.92)",
          border: "1px solid rgba(17, 21, 28, 0.08)",
          boxShadow: "0 16px 40px rgba(17, 21, 28, 0.09)",
          borderRadius: 22,
          paddingLeft: 34,
          paddingRight: 34,
          paddingTop: 18,
          paddingBottom: 18,
          maxWidth: 880,
          textAlign: "center",
          backdropFilter: "blur(16px)",
        }}
      >
        <span
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 44,
            fontWeight: 800,
            letterSpacing: "-0.03em",
            lineHeight: 1.25,
            color: "#11151C",
            whiteSpace: "pre-wrap",
          }}
        >
          {activePage.tokens.map((token) => {
            const isActive =
              currentTimeMs >= token.fromMs && currentTimeMs <= token.toMs;
            const isSpoken = currentTimeMs > token.toMs;
            return (
              <span
                key={`${token.fromMs}-${token.text}`}
                style={{
                  color: isActive
                    ? accentColor
                    : isSpoken
                      ? "#11151C"
                      : "#646B78",
                }}
              >
                {token.text}
              </span>
            );
          })}
        </span>
      </div>
    </AbsoluteFill>
  );
};
