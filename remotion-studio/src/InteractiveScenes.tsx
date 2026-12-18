import React from "react";
import { Video } from "@remotion/media";
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { FONT_CODE, FONT_MONO, pickDisplayFont } from "./fonts";
import {
  OverrideSafetyScene,
  ScreenOverlayDemoScene,
  SpotlightLauncherScene,
  VoiceStreamWaveScene,
} from "./CustomTopicScenes";
import {
  CursorPointer,
  EASE_OUT_CUBIC,
  EASE_OUT_EXPO,
  MaskedText,
  ThemeCanvas,
  useCameraMotion,
  type SceneItem,
  type ThemePreset,
} from "./motionPresets";

const clipWords = (text: string, maxLen: number) => {
  const clean = text.trim();
  if (clean.length <= maxLen) return clean;
  const sliced = clean.slice(0, maxLen);
  const lastSpace = sliced.lastIndexOf(" ");
  return lastSpace > 8 ? sliced.slice(0, lastSpace) : sliced;
};

const cardShadow = (theme: ThemePreset) =>
  theme.mode === "dark"
    ? "0 28px 64px rgba(0, 0, 0, 0.45)"
    : theme.id === "neo_brutalist_zine"
      ? "10px 10px 0px #111111"
      : "0 26px 60px rgba(9, 9, 11, 0.08)";

const cardBorder = (theme: ThemePreset) =>
  theme.mode === "dark"
    ? "1px solid rgba(255, 255, 255, 0.12)"
    : theme.id === "neo_brutalist_zine"
      ? "3.5px solid #111111"
      : "1px solid rgba(17, 21, 28, 0.07)";

const SceneHeader: React.FC<{
  headline: string;
  sublabel: string;
  theme: ThemePreset;
}> = ({ headline, sublabel, theme }) => {
  const frame = useCurrentFrame();
  const displayFont = pickDisplayFont(theme.fontStyle);
  const opacity = interpolate(frame, [0, 12], [0.25, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_CUBIC,
  });

  return (
    <div style={{ textAlign: "center", marginBottom: 46, opacity }}>
      <div
        style={{
          fontFamily: displayFont,
          fontSize: 74,
          fontWeight: theme.fontStyle === "serif" ? 400 : 800,
          letterSpacing: theme.fontStyle === "serif" ? "-0.03em" : "-0.05em",
          lineHeight: 1.04,
          color: theme.textPrimary,
        }}
      >
        {headline}
      </div>
      <div
        style={{
          fontFamily: FONT_MONO,
          fontSize: 22,
          fontWeight: 600,
          letterSpacing: "0.16em",
          color: theme.accent,
          marginTop: 14,
        }}
      >
        {sublabel}
      </div>
    </div>
  );
};

export const SceneRenderer: React.FC<{
  scene: SceneItem;
  theme: ThemePreset;
  sourceDomain: string;
  title: string;
}> = ({ scene, theme, sourceDomain, title }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const displayFont = pickDisplayFont(theme.fontStyle);
  const cam = useCameraMotion(
    scene.durationFrames,
    scene.sceneNumber % 2 === 0 ? "pull" : "push",
  );

  const cardSpring = spring({
    frame: Math.max(0, frame - 4),
    fps,
    config: { damping: 19, stiffness: 145 },
  });
  const shadow = cardShadow(theme);
  const border = cardBorder(theme);

  // 1. Kinetic Curiosity Hook (immediate entrance, no duplicated metric line)
  if (scene.layout === "kinetic_hook") {
    const words = scene.headline.split(" ");
    const firstPart = words.slice(0, Math.max(1, Math.ceil(words.length / 2))).join(" ");
    const secondPart = words.slice(Math.max(1, Math.ceil(words.length / 2))).join(" ");
    const hasMetricInline =
      Boolean(scene.heroMetric) &&
      scene.headline.toLowerCase().startsWith((scene.heroMetric || "").toLowerCase());
    const metricPop = spring({
      frame,
      fps,
      config: { damping: 16, stiffness: 170 },
    });

    return (
      <ThemeCanvas theme={theme}>
        <AbsoluteFill
          style={{
            justifyContent: "center",
            alignItems: "flex-start",
            paddingLeft: 100,
            paddingRight: 100,
            paddingBottom: 150,
          }}
        >
          {scene.heroMetric && !hasMetricInline && (
            <div
              style={{
                fontFamily: displayFont,
                fontSize: 112,
                fontWeight: 900,
                letterSpacing: "-0.06em",
                lineHeight: 0.96,
                color: theme.accent,
                marginBottom: 20,
                scale: `${interpolate(metricPop, [0, 1], [0.88, 1])}`,
              }}
            >
              {scene.heroMetric}
            </div>
          )}

          <div
            style={{
              fontFamily: displayFont,
              fontSize: 94,
              fontWeight: theme.fontStyle === "serif" ? 400 : 900,
              letterSpacing: "-0.055em",
              lineHeight: 1.05,
              marginBottom: 34,
            }}
          >
            <MaskedText delay={0}>
              {hasMetricInline && scene.heroMetric ? (
                <span>
                  <span style={{ color: theme.accent }}>{scene.heroMetric}</span>
                  <span style={{ color: theme.textSecondary }}>
                    {firstPart.slice(scene.heroMetric.length)}
                  </span>
                </span>
              ) : (
                <span style={{ color: theme.textSecondary }}>{firstPart}</span>
              )}
            </MaskedText>
            {secondPart && (
              <MaskedText delay={7}>
                <span style={{ color: theme.textPrimary }}>
                  {secondPart}
                  <span style={{ color: theme.accent }}>.</span>
                </span>
              </MaskedText>
            )}
          </div>

          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 24,
              fontWeight: 600,
              letterSpacing: "0.14em",
              color: theme.accent,
              opacity: interpolate(frame, [6, 18], [0.25, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
              }),
            }}
          >
            {clipWords(title, 38).toUpperCase()}
          </div>
        </AbsoluteFill>
      </ThemeCanvas>
    );
  }

  // 2. Interactive CTA Lockup (cursor glides -> taps -> Follow -> Following -> cursor exits)
  if (scene.layout === "cta_lockup") {
    const leftSpring = spring({
      frame: Math.max(0, frame - 6),
      fps,
      config: { damping: 18, stiffness: 150 },
    });
    const rightSpring = spring({
      frame: Math.max(0, frame - 12),
      fps,
      config: { damping: 18, stiffness: 150 },
    });
    const tapFrame = 34;
    const isFollowed = frame >= tapFrame + 6;
    const tapBounce =
      frame >= tapFrame && frame <= tapFrame + 14
        ? interpolate(frame, [tapFrame, tapFrame + 5, tapFrame + 14], [1, 0.91, 1.03], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          })
        : 1;

    return (
      <ThemeCanvas theme={theme}>
        <AbsoluteFill
          style={{
            justifyContent: "center",
            alignItems: "center",
            paddingBottom: 140,
            paddingLeft: 88,
            paddingRight: 88,
          }}
        >
          <div style={{ textAlign: "center", marginBottom: 56, maxWidth: 900 }}>
            <div
              style={{
                fontFamily: displayFont,
                fontSize: scene.headline.length > 26 ? 48 : scene.headline.length > 16 ? 62 : 84,
                fontWeight: 800,
                letterSpacing: "-0.045em",
                lineHeight: 1.08,
                overflowWrap: "anywhere",
                color: theme.textPrimary,
              }}
            >
              {scene.headline}
              <span style={{ color: theme.accent }}>.</span>
            </div>
            <div
              style={{
                fontFamily: FONT_MONO,
                fontSize: 24,
                fontWeight: 600,
                letterSpacing: "0.16em",
                color: theme.textSecondary,
                marginTop: 18,
              }}
            >
              {sourceDomain.toUpperCase()}
            </div>
          </div>

          <div style={{ position: "relative", display: "flex", alignItems: "center", gap: 28 }}>
            <div
              style={{
                width: 310,
                height: 132,
                borderRadius: 24,
                backgroundColor: theme.cardBg,
                border,
                boxShadow: shadow,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontFamily: displayFont,
                fontSize: 34,
                fontWeight: 700,
                color: theme.textPrimary,
                scale: `${interpolate(leftSpring, [0, 1], [0.9, 1])}`,
                opacity: interpolate(leftSpring, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }),
              }}
            >
              Save
            </div>

            <div
              style={{
                width: 340,
                height: 132,
                borderRadius: 24,
                backgroundColor: isFollowed ? "#059669" : theme.accent,
                border: theme.id === "neo_brutalist_zine" ? border : "none",
                boxShadow: shadow,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontFamily: displayFont,
                fontSize: 34,
                fontWeight: 700,
                color: "#FFFFFF",
                scale: `${interpolate(rightSpring, [0, 1], [0.9, 1]) * tapBounce}`,
                opacity: interpolate(rightSpring, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }),
              }}
            >
              {isFollowed ? "Following ✓" : "Follow"}
            </div>

            <CursorPointer
              waypoints={[
                { frame: 10, x: 430, y: 175 },
                { frame: 30, x: 545, y: 82, click: true },
                { frame: 58, x: 640, y: 175 },
              ]}
              exitFrame={66}
              accent={isFollowed ? "#059669" : theme.accent}
            />
          </div>
        </AbsoluteFill>
      </ThemeCanvas>
    );
  }

  return (
    <ThemeCanvas theme={theme}>
      <AbsoluteFill
        style={{
          alignItems: "center",
          paddingTop: 220,
          paddingLeft: 80,
          paddingRight: 80,
        }}
      >
        <SceneHeader headline={scene.headline} sublabel={scene.sublabel} theme={theme} />

        {/* 3. Real Product Screenshot + Camera Motion + Interactive Cursor */}
        {scene.layout === "product_frame" && scene.mediaSrc && (
          <div
            style={{
              position: "relative",
              width: 904,
              height: 565,
              borderRadius: 28,
              backgroundColor: theme.cardBg,
              border,
              boxShadow: shadow,
              overflow: "hidden",
              scale: `${interpolate(cardSpring, [0, 1], [0.94, 1])}`,
              translate: `0px ${interpolate(cardSpring, [0, 1], [28, 0])}px`,
            }}
          >
            <Img
              src={staticFile(scene.mediaSrc)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                transform: `scale(${cam.scale}) translate(${cam.panX}px, ${cam.panY}px)`,
              }}
            />
            <CursorPointer
              waypoints={[
                { frame: 14, x: 220, y: 420 },
                { frame: 36, x: 580, y: 240, click: true },
              ]}
              exitFrame={85}
              accent={theme.accent}
            />
          </div>
        )}

        {/* 4. Interactive Prompt -> Live Output Simulator */}
        {scene.layout === "interactive_prompt" && (
          <div style={{ width: 880, display: "flex", flexDirection: "column", gap: 26 }}>
            <div
              style={{
                position: "relative",
                borderRadius: 24,
                backgroundColor: theme.cardBg,
                border,
                boxShadow: shadow,
                padding: "30px 34px",
                scale: `${interpolate(cardSpring, [0, 1], [0.95, 1])}`,
              }}
            >
              <div
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 20,
                  fontWeight: 600,
                  color: theme.textSecondary,
                  marginBottom: 12,
                }}
              >
                PROMPT INPUT
              </div>
              {(() => {
                const promptText = scene.interactionPrompt || scene.headline;
                const typedChars = Math.floor(
                  interpolate(frame, [6, 36], [0, promptText.length], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  }),
                );
                const cursorVisible = Math.floor(frame / 12) % 2 === 0;
                return (
                  <div
                    style={{
                      fontFamily: FONT_CODE,
                      fontSize: 30,
                      fontWeight: 600,
                      color: theme.textPrimary,
                      minHeight: 44,
                    }}
                  >
                    {promptText.slice(0, typedChars)}
                    <span style={{ color: theme.accent, opacity: cursorVisible ? 1 : 0 }}>|</span>
                  </div>
                );
              })()}
              <CursorPointer
                waypoints={[
                  { frame: 18, x: 620, y: 155 },
                  { frame: 38, x: 790, y: 74, click: true },
                ]}
                exitFrame={74}
                accent={theme.accent}
              />
            </div>

            {(() => {
              const outSpring = spring({
                frame: Math.max(0, frame - 42),
                fps,
                config: { damping: 18, stiffness: 155 },
              });
              return (
                <div
                  style={{
                    borderRadius: 24,
                    backgroundColor: theme.accent,
                    boxShadow: shadow,
                    padding: "32px 36px",
                    opacity: interpolate(outSpring, [0, 0.45], [0, 1], { extrapolateRight: "clamp" }),
                    translate: `0px ${interpolate(outSpring, [0, 1], [24, 0])}px`,
                  }}
                >
                  <div
                    style={{
                      fontFamily: FONT_MONO,
                      fontSize: 20,
                      fontWeight: 600,
                      color: "rgba(255,255,255,0.82)",
                      marginBottom: 10,
                    }}
                  >
                    RESULT
                  </div>
                  <div
                    style={{
                      fontFamily: displayFont,
                      fontSize: 36,
                      fontWeight: 700,
                      color: "#FFFFFF",
                      lineHeight: 1.25,
                    }}
                  >
                    {scene.diagramNodes[scene.diagramNodes.length - 1] || scene.headline}
                  </div>
                </div>
              );
            })()}
          </div>
        )}

        {/* 5. Split Before-vs-After Comparison */}
        {scene.layout === "split_comparison" && (
          <div style={{ width: 904, display: "flex", gap: 28, marginTop: 12 }}>
            {(scene.comparisonPair?.length === 2 ? scene.comparisonPair : ["Before", "After"]).map(
              (label, idx) => {
                const isAfter = idx === 1;
                const sSpring = spring({
                  frame: Math.max(0, frame - (8 + idx * 14)),
                  fps,
                  config: { damping: 17, stiffness: 145 },
                });
                return (
                  <div
                    key={`${label}-${idx}`}
                    style={{
                      flex: 1,
                      height: 360,
                      borderRadius: 26,
                      backgroundColor: isAfter ? theme.accent : theme.cardBg,
                      border,
                      boxShadow: shadow,
                      padding: 36,
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "space-between",
                      scale: `${interpolate(sSpring, [0, 1], [0.92, 1])}`,
                      opacity: interpolate(sSpring, [0, 0.4], [0, 1], { extrapolateRight: "clamp" }),
                    }}
                  >
                    <div
                      style={{
                        fontFamily: FONT_MONO,
                        fontSize: 22,
                        fontWeight: 600,
                        color: isAfter ? "rgba(255,255,255,0.85)" : theme.textSecondary,
                      }}
                    >
                      {isAfter ? "AFTER" : "BEFORE"}
                    </div>
                    <div
                      style={{
                        fontFamily: displayFont,
                        fontSize: 42,
                        fontWeight: 800,
                        letterSpacing: "-0.03em",
                        lineHeight: 1.15,
                        color: isAfter ? "#FFFFFF" : theme.textPrimary,
                      }}
                    >
                      {label}
                    </div>
                  </div>
                );
              },
            )}
          </div>
        )}

        {/* 6. Metric Odometer & Vernier Caliper */}
        {scene.layout === "metric_odometer" && (
          <div style={{ width: 880, display: "flex", flexDirection: "column", alignItems: "center", gap: 36 }}>
            {(() => {
              const rawMetric = scene.heroMetric || "10x";
              const numMatch = rawMetric.match(/(\d+(?:\.\d+)?)/);
              const targetVal = numMatch ? parseFloat(numMatch[1]) : 10;
              const isDecimal = numMatch ? numMatch[1].includes(".") : false;
              const suffix = numMatch ? rawMetric.replace(numMatch[1], "") : "";
              const rollProgress = interpolate(frame, [6, 38], [0, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
                easing: EASE_OUT_EXPO,
              });
              const displayNum = isDecimal
                ? (targetVal * rollProgress).toFixed(1)
                : String(Math.round(targetVal * rollProgress));
              const needlePct = interpolate(rollProgress, [0, 1], [12, 74]);

              return (
                <>
                  <div
                    style={{
                      fontFamily: displayFont,
                      fontSize: 138,
                      fontWeight: 900,
                      letterSpacing: "-0.06em",
                      color: theme.textPrimary,
                    }}
                  >
                    {displayNum}
                    <span style={{ color: theme.accent }}>{suffix}</span>
                  </div>
                  <div
                    style={{
                      width: 820,
                      height: 150,
                      borderRadius: 24,
                      backgroundColor: theme.cardBg,
                      border,
                      boxShadow: shadow,
                      position: "relative",
                      display: "flex",
                      alignItems: "center",
                      paddingLeft: 48,
                      paddingRight: 48,
                    }}
                  >
                    <div
                      style={{
                        width: "100%",
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "flex-end",
                        height: 64,
                      }}
                    >
                      {Array.from({ length: 17 }).map((_, idx) => (
                        <div
                          key={idx}
                          style={{
                            width: idx % 4 === 0 ? 3 : 2,
                            height: idx % 4 === 0 ? 44 : 22,
                            backgroundColor: theme.textSecondary,
                            opacity: idx % 4 === 0 ? 0.55 : 0.25,
                          }}
                        />
                      ))}
                    </div>
                    <div
                      style={{
                        position: "absolute",
                        left: `${needlePct}%`,
                        top: 28,
                        bottom: 28,
                        width: 5,
                        borderRadius: 3,
                        backgroundColor: theme.accent,
                      }}
                    />
                  </div>
                </>
              );
            })()}
          </div>
        )}

        {/* 7. Large Vertical Interactive Workflow (upgraded packet_flow — Scene 4) */}
        {scene.layout === "packet_flow" &&
          (() => {
            const d = scene.durationFrames;
            const clickFrame = 18;
            const streamStart = 26;
            const responseFrame = Math.max(46, Math.floor(d * 0.48));
            const pulseA = ((Math.max(0, frame - streamStart)) % 40) / 40;
            const pulseB = ((Math.max(0, frame - streamStart + 20)) % 40) / 40;
            const isSelected = frame >= clickFrame + 4;
            const outSpring = spring({
              frame: Math.max(0, frame - responseFrame),
              fps,
              config: { damping: 18, stiffness: 145 },
            });

            return (
              <div style={{ position: "relative", width: 860, display: "flex", flexDirection: "column", alignItems: "center" }}>
                {/* Top Interactive Input / Selector Card */}
                <div
                  style={{
                    width: "100%",
                    borderRadius: 26,
                    backgroundColor: theme.cardBg,
                    border: isSelected ? `2px solid ${theme.accent}` : border,
                    boxShadow: shadow,
                    padding: "28px 34px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    scale: `${interpolate(cardSpring, [0, 1], [0.95, 1])}`,
                  }}
                >
                  <div>
                    <div
                      style={{
                        fontFamily: FONT_MONO,
                        fontSize: 20,
                        fontWeight: 600,
                        color: theme.textSecondary,
                        marginBottom: 8,
                      }}
                    >
                      01 {scene.diagramNodes[0]?.toUpperCase() || "INPUT"}
                    </div>
                    <div
                      style={{
                        fontFamily: displayFont,
                        fontSize: 34,
                        fontWeight: 700,
                        color: theme.textPrimary,
                      }}
                    >
                      {scene.cardDetails?.[0] || "Speak or type command"}
                    </div>
                  </div>
                  <div
                    style={{
                      padding: "14px 26px",
                      borderRadius: 18,
                      backgroundColor: isSelected ? theme.accent : theme.bg,
                      color: isSelected ? "#FFFFFF" : theme.textPrimary,
                      fontFamily: FONT_MONO,
                      fontSize: 22,
                      fontWeight: 600,
                    }}
                  >
                    {isSelected ? "VOICE ON" : "SELECT"}
                  </div>
                </div>

                {/* Vertical Signal Connector with Animated Packets */}
                <div style={{ width: 6, height: 64, position: "relative", backgroundColor: theme.dotColor, borderRadius: 3 }}>
                  {frame >= streamStart && (
                    <>
                      <div
                        style={{
                          position: "absolute",
                          top: `${pulseA * 52}px`,
                          left: -6,
                          width: 18,
                          height: 18,
                          borderRadius: "50%",
                          backgroundColor: theme.accent,
                        }}
                      />
                      <div
                        style={{
                          position: "absolute",
                          top: `${pulseB * 52}px`,
                          left: -4,
                          width: 14,
                          height: 14,
                          borderRadius: "50%",
                          backgroundColor: theme.textPrimary,
                          opacity: 0.45,
                        }}
                      />
                    </>
                  )}
                </div>

                {/* Middle Live Processing Card */}
                <div
                  style={{
                    width: "100%",
                    borderRadius: 26,
                    backgroundColor: theme.cardBg,
                    border,
                    boxShadow: shadow,
                    padding: "28px 34px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                  }}
                >
                  <div>
                    <div
                      style={{
                        fontFamily: FONT_MONO,
                        fontSize: 20,
                        fontWeight: 600,
                        color: theme.accent,
                        marginBottom: 8,
                      }}
                    >
                      02 REAL-TIME STREAM
                    </div>
                    <div
                      style={{
                        fontFamily: displayFont,
                        fontSize: 34,
                        fontWeight: 700,
                        color: theme.textPrimary,
                      }}
                    >
                      {scene.diagramNodes[1] || "Live Screen Feed"}
                    </div>
                  </div>
                  <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 46 }}>
                    {[0, 1, 2, 3, 4].map((b) => {
                      const h = frame >= streamStart ? 14 + Math.abs(Math.sin(frame * 0.18 + b * 0.9)) * 30 : 12;
                      return (
                        <div
                          key={b}
                          style={{
                            width: 8,
                            height: h,
                            borderRadius: 4,
                            backgroundColor: theme.accent,
                          }}
                        />
                      );
                    })}
                  </div>
                </div>

                <div style={{ width: 6, height: 56, position: "relative", backgroundColor: theme.dotColor, borderRadius: 3 }}>
                  {frame >= streamStart && (
                    <div
                      style={{
                        position: "absolute",
                        top: `${pulseA * 44}px`,
                        left: -6,
                        width: 18,
                        height: 18,
                        borderRadius: "50%",
                        backgroundColor: theme.accent,
                      }}
                    />
                  )}
                </div>

                {/* Bottom Prominent Output Response */}
                <div
                  style={{
                    width: "100%",
                    borderRadius: 26,
                    backgroundColor: frame >= responseFrame ? theme.accent : theme.cardBg,
                    border: frame >= responseFrame ? `2px solid ${theme.accent}` : border,
                    boxShadow: shadow,
                    padding: "30px 34px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    scale: `${interpolate(outSpring, [0, 1], [0.96, 1])}`,
                  }}
                >
                  <div>
                    <div
                      style={{
                        fontFamily: FONT_MONO,
                        fontSize: 20,
                        fontWeight: 600,
                        color: frame >= responseFrame ? "rgba(255,255,255,0.85)" : theme.textSecondary,
                        marginBottom: 8,
                      }}
                    >
                      03 ACTION OUTPUT
                    </div>
                    <div
                      style={{
                        fontFamily: displayFont,
                        fontSize: 36,
                        fontWeight: 800,
                        color: frame >= responseFrame ? "#FFFFFF" : theme.textPrimary,
                      }}
                    >
                      {scene.diagramNodes[2] || "Desktop Control"}
                    </div>
                  </div>
                </div>

                <CursorPointer
                  waypoints={[
                    { frame: 10, x: 520, y: 170 },
                    { frame: clickFrame - 4, x: 755, y: 66, click: true },
                    { frame: clickFrame + 28, x: 810, y: 205 },
                  ]}
                  exitFrame={clickFrame + 36}
                  accent={theme.accent}
                />
              </div>
            );
          })()}

        {/* 8. Standalone Tactile 3D Showcase (cleanly anchors 3D art to avoid baked-text header crop) */}
        {scene.layout === "tactile_3d_card" && scene.mediaSrc && (
          <div
            style={{
              width: 720,
              height: 620,
              borderRadius: 32,
              backgroundColor: theme.cardBg,
              border,
              boxShadow: shadow,
              overflow: "hidden",
              scale: `${interpolate(cardSpring, [0, 1], [0.93, 1])}`,
              translate: `0px ${interpolate(cardSpring, [0, 1], [26, 0])}px`,
            }}
          >
            <Img
              src={staticFile(scene.mediaSrc)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "center 84%",
                transform: `scale(${cam.scale}) translate(${cam.panX}px, ${cam.panY}px)`,
              }}
            />
          </div>
        )}

        {/* 9. Framed 16:9 B-Roll with Progressive Semantic Callout (Scene 2) */}
        {scene.layout === "broll_card" && scene.mediaSrc && (
          <div style={{ width: 904, display: "flex", flexDirection: "column", alignItems: "center", gap: 30 }}>
            <div
              style={{
                width: 904,
                height: 508,
                borderRadius: 28,
                backgroundColor: theme.cardBg,
                border,
                boxShadow: shadow,
                overflow: "hidden",
                scale: `${interpolate(cardSpring, [0, 1], [0.94, 1])}`,
                translate: `0px ${interpolate(cardSpring, [0, 1], [24, 0])}px`,
              }}
            >
              <Video
                src={staticFile(scene.mediaSrc)}
                muted
                objectFit="cover"
                style={{
                  width: "100%",
                  height: "100%",
                  transform: `scale(${cam.scale})`,
                }}
              />
            </div>

            {(() => {
              const stepTwo = frame >= Math.floor(scene.durationFrames * 0.48);
              const chipSpring = spring({
                frame: Math.max(0, frame - 22),
                fps,
                config: { damping: 18, stiffness: 145 },
              });
              return (
                <div
                  style={{
                    width: 904,
                    borderRadius: 22,
                    backgroundColor: theme.cardBg,
                    border,
                    boxShadow: shadow,
                    padding: "22px 32px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    opacity: interpolate(chipSpring, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }),
                    translate: `0px ${interpolate(chipSpring, [0, 1], [16, 0])}px`,
                  }}
                >
                  <span
                    style={{
                      fontFamily: FONT_MONO,
                      fontSize: 22,
                      fontWeight: 600,
                      color: theme.accent,
                    }}
                  >
                    {stepTwo ? "LIVE ACTION" : "VOICE & TEXT"}
                  </span>
                  <span
                    style={{
                      fontFamily: displayFont,
                      fontSize: 30,
                      fontWeight: 700,
                      color: theme.textPrimary,
                    }}
                  >
                    {stepTwo ? scene.diagramNodes[1] || "Real-Time Execution" : scene.diagramNodes[0]}
                  </span>
                </div>
              );
            })()}
          </div>
        )}

        {/* 10. Restored & Upgraded Sequential Expandable 3-Card Interaction (Scene 3) */}
        {scene.layout === "diagram_flow" &&
          (() => {
            const d = scene.durationFrames;
            const c1Frame = Math.min(18, Math.max(10, Math.floor(d * 0.10)));
            const c2Frame = Math.max(c1Frame + 28, Math.floor(d * 0.38));
            const c3Frame = Math.max(c2Frame + 28, Math.floor(d * 0.68));
            const activeIdx = frame >= c3Frame ? 2 : frame >= c2Frame ? 1 : 0;

            return (
              <div
                style={{
                  position: "relative",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: 24,
                  width: 820,
                  marginTop: 8,
                }}
              >
                {scene.diagramNodes.slice(0, 3).map((label, idx) => {
                  const nodeSpring = spring({
                    frame: Math.max(0, frame - (4 + idx * 9)),
                    fps,
                    config: { damping: 18, stiffness: 155 },
                  });
                  const isExpanded = idx === activeIdx;
                  const clickTime = idx === 0 ? c1Frame : idx === 1 ? c2Frame : c3Frame;
                  const expandSpring = spring({
                    frame: isExpanded ? Math.max(0, frame - clickTime) : 0,
                    fps,
                    config: { damping: 17, stiffness: 165 },
                  });
                  const cardHeight = isExpanded ? interpolate(expandSpring, [0, 1], [126, 236]) : 124;
                  const detailText =
                    scene.cardDetails?.[idx] || `Active focus: ${label}`;

                  return (
                    <React.Fragment key={`${label}-${idx}`}>
                      <div
                        style={{
                          width: 780,
                          height: cardHeight,
                          borderRadius: 26,
                          backgroundColor: isExpanded ? theme.accent : theme.cardBg,
                          border: isExpanded ? `2px solid ${theme.accent}` : border,
                          boxShadow: shadow,
                          display: "flex",
                          flexDirection: "column",
                          justifyContent: "center",
                          paddingLeft: 40,
                          paddingRight: 36,
                          overflow: "hidden",
                          scale: `${interpolate(nodeSpring, [0, 1], [0.93, 1])}`,
                          opacity: interpolate(nodeSpring, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }),
                        }}
                      >
                        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", width: "100%" }}>
                          <span
                            style={{
                              fontFamily: FONT_MONO,
                              fontSize: 25,
                              fontWeight: 600,
                              color: isExpanded ? "rgba(255,255,255,0.85)" : theme.textSecondary,
                            }}
                          >
                            0{idx + 1}
                          </span>
                          <span
                            style={{
                              fontFamily: displayFont,
                              fontSize: 38,
                              fontWeight: 700,
                              letterSpacing: "-0.03em",
                              color: isExpanded ? "#FFFFFF" : theme.textPrimary,
                            }}
                          >
                            {label}
                          </span>
                        </div>

                        {isExpanded && (
                          <div
                            style={{
                              marginTop: 18,
                              paddingTop: 16,
                              borderTop: "1px solid rgba(255,255,255,0.22)",
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "space-between",
                              gap: 20,
                              opacity: interpolate(expandSpring, [0.15, 0.75], [0, 1], {
                                extrapolateLeft: "clamp",
                                extrapolateRight: "clamp",
                              }),
                            }}
                          >
                            <span
                              style={{
                                fontFamily: FONT_MONO,
                                fontSize: 23,
                                fontWeight: 500,
                                color: "rgba(255,255,255,0.94)",
                              }}
                            >
                              {detailText}
                            </span>
                            {idx === 2 && scene.supportingMediaSrc && (
                              <div
                                style={{
                                  width: 112,
                                  height: 68,
                                  borderRadius: 12,
                                  overflow: "hidden",
                                  border: "1px solid rgba(255,255,255,0.35)",
                                  flexShrink: 0,
                                }}
                              >
                                <Img
                                  src={staticFile(scene.supportingMediaSrc)}
                                  style={{
                                    width: "100%",
                                    height: "100%",
                                    objectFit: "cover",
                                    objectPosition: "center 84%",
                                  }}
                                />
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                      {idx < 2 && (
                        <div
                          style={{
                            width: 3,
                            height: 20,
                            backgroundColor: theme.accent,
                            opacity: 0.4,
                          }}
                        />
                      )}
                    </React.Fragment>
                  );
                })}

                <CursorPointer
                  waypoints={[
                    { frame: 8, x: 560, y: 120 },
                    { frame: c1Frame - 4, x: 730, y: 74, click: true },
                    { frame: c2Frame - 4, x: 730, y: 318, click: true },
                    { frame: c3Frame - 4, x: 730, y: 492, click: true },
                    { frame: c3Frame + 28, x: 790, y: 550 },
                  ]}
                  exitFrame={c3Frame + 36}
                  accent={theme.accent}
                />
              </div>
            );
          })()}

        {/* 11. Gliding Code Spotlight Card */}
        {scene.layout === "code_card" && (
          <div
            style={{
              width: 904,
              borderRadius: 28,
              backgroundColor: theme.cardBg,
              border,
              boxShadow: shadow,
              padding: 44,
              scale: `${interpolate(cardSpring, [0, 1], [0.94, 1])}`,
              translate: `0px ${interpolate(cardSpring, [0, 1], [26, 0])}px`,
            }}
          >
            {(() => {
              const focusIdx = frame < 32 ? 1 : 2;
              return scene.codeLines.map((line, i) => {
                const isFocus = i === focusIdx;
                return (
                  <div
                    key={`${line}-${i}`}
                    style={{
                      fontFamily: FONT_CODE,
                      fontSize: 28,
                      fontWeight: 600,
                      lineHeight: 1.65,
                      paddingLeft: 20,
                      paddingRight: 20,
                      paddingTop: 10,
                      paddingBottom: 10,
                      borderRadius: 12,
                      backgroundColor: isFocus
                        ? theme.mode === "dark"
                          ? "rgba(56, 189, 248, 0.14)"
                          : "rgba(0, 85, 255, 0.08)"
                        : "transparent",
                      borderLeft: isFocus ? `4px solid ${theme.accent}` : "4px solid transparent",
                      color: isFocus ? theme.textPrimary : theme.textSecondary,
                      opacity: isFocus ? 1 : 0.45,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {line}
                  </div>
                );
              });
            })()}
          </div>
        )}

        {/* 12-15. Custom Topic-Built Animations */}
        {scene.layout === "spotlight_launcher" && (
          <SpotlightLauncherScene scene={scene} theme={theme} shadow={shadow} border={border} />
        )}
        {scene.layout === "screen_overlay_demo" && (
          <ScreenOverlayDemoScene scene={scene} theme={theme} shadow={shadow} border={border} />
        )}
        {scene.layout === "voice_stream_wave" && (
          <VoiceStreamWaveScene scene={scene} theme={theme} shadow={shadow} border={border} />
        )}
        {scene.layout === "override_safety_card" && (
          <OverrideSafetyScene scene={scene} theme={theme} shadow={shadow} border={border} />
        )}
      </AbsoluteFill>
    </ThemeCanvas>
  );
};
