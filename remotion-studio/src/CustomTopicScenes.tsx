import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_CODE, FONT_MONO, pickDisplayFont } from "./fonts";
import {
  CursorPointer,
  EASE_OUT_CUBIC,
  EASE_OUT_EXPO,
  type SceneItem,
  type ThemePreset,
} from "./motionPresets";

export const SpotlightLauncherScene: React.FC<{
  scene: SceneItem;
  theme: ThemePreset;
  shadow: string;
  border: string;
}> = ({ scene, theme, shadow, border }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const displayFont = pickDisplayFont(theme.fontStyle);

  const keys = (scene.hotkeyLabel || "Control + Space").split("+").map((k) => k.trim());
  const keyPress = frame >= 10 && frame <= 24 ? interpolate(frame, [10, 16, 24], [0, 8, 0], { extrapolateRight: "clamp" }) : 0;
  const pillSpring = spring({
    frame: Math.max(0, frame - 20),
    fps,
    config: { damping: 16, stiffness: 170 },
  });
  const cmdText = scene.interactionPrompt || scene.diagramNodes[0] || "Words into actions";
  const typedLen = Math.floor(
    interpolate(frame, [26, 62], [0, cmdText.length], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
  );
  const isActivated = frame >= 66;

  return (
    <div style={{ width: 880, display: "flex", flexDirection: "column", alignItems: "center", gap: 34 }}>
      {/* Tactile shortcut keycaps */}
      <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
        {keys.map((keyName, idx) => (
          <React.Fragment key={keyName}>
            <div
              style={{
                padding: "16px 32px",
                borderRadius: 18,
                backgroundColor: frame >= 10 && frame <= 26 ? theme.accent : theme.cardBg,
                color: frame >= 10 && frame <= 26 ? "#FFFFFF" : theme.textPrimary,
                border,
                boxShadow: frame >= 10 && frame <= 26 ? "none" : "0 8px 0 rgba(17,21,28,0.08)",
                fontFamily: FONT_MONO,
                fontSize: 28,
                fontWeight: 700,
                transform: `translateY(${keyPress}px)`,
              }}
            >
              {keyName}
            </div>
            {idx < keys.length - 1 && (
              <span style={{ fontFamily: FONT_MONO, fontSize: 28, color: theme.textSecondary }}>+</span>
            )}
          </React.Fragment>
        ))}
      </div>

      {/* Floating Desktop Command Pill */}
      <div
        style={{
          width: "100%",
          borderRadius: 999,
          backgroundColor: theme.cardBg,
          border: `2px solid ${isActivated ? theme.accent : "rgba(17,21,28,0.10)"}`,
          boxShadow: shadow,
          padding: "24px 36px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          scale: `${interpolate(pillSpring, [0, 1], [0.88, 1])}`,
          opacity: interpolate(pillSpring, [0, 0.4], [0, 1], { extrapolateRight: "clamp" }),
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <div
            style={{
              width: 18,
              height: 18,
              borderRadius: "50%",
              backgroundColor: theme.accent,
              boxShadow: `0 0 0 ${6 + Math.sin(frame * 0.25) * 3}px rgba(79, 70, 229, 0.16)`,
            }}
          />
          <span
            style={{
              fontFamily: FONT_CODE,
              fontSize: 28,
              fontWeight: 600,
              color: theme.textPrimary,
            }}
          >
            {cmdText.slice(0, typedLen)}
          </span>
        </div>
        <div
          style={{
            padding: "10px 22px",
            borderRadius: 999,
            backgroundColor: isActivated ? theme.accent : theme.bg,
            color: isActivated ? "#FFFFFF" : theme.textSecondary,
            fontFamily: FONT_MONO,
            fontSize: 20,
            fontWeight: 700,
          }}
        >
          {isActivated ? "RUNNING" : "READY"}
        </div>
      </div>

      {/* Minimal workspace preview row responding beneath pill */}
      <div style={{ width: "100%", display: "flex", gap: 22 }}>
        {(scene.diagramNodes.slice(0, 2).length === 2 ? scene.diagramNodes.slice(0, 2) : ["macOS Apps", "Instant Action"]).map(
          (winTitle, idx) => {
            const cardLit = isActivated && idx === 1;
            return (
              <div
                key={winTitle}
                style={{
                  flex: 1,
                  height: 180,
                  borderRadius: 24,
                  backgroundColor: cardLit ? theme.accent : theme.cardBg,
                  border,
                  boxShadow: shadow,
                  padding: 28,
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                  opacity: interpolate(pillSpring, [0.2, 0.9], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
                }}
              >
                <div style={{ display: "flex", gap: 8 }}>
                  <span style={{ width: 10, height: 10, borderRadius: "50%", backgroundColor: cardLit ? "rgba(255,255,255,0.45)" : theme.dotColor }} />
                  <span style={{ width: 10, height: 10, borderRadius: "50%", backgroundColor: cardLit ? "rgba(255,255,255,0.45)" : theme.dotColor }} />
                </div>
                <div
                  style={{
                    fontFamily: displayFont,
                    fontSize: 32,
                    fontWeight: 700,
                    color: cardLit ? "#FFFFFF" : theme.textPrimary,
                  }}
                >
                  {winTitle}
                </div>
              </div>
            );
          },
        )}
      </div>
    </div>
  );
};

export const ScreenOverlayDemoScene: React.FC<{
  scene: SceneItem;
  theme: ThemePreset;
  shadow: string;
  border: string;
}> = ({ scene, theme, shadow, border }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const displayFont = pickDisplayFont(theme.fontStyle);

  const scanProgress = interpolate(frame, [8, 36], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });
  const clickFrame = 46;
  const completed = frame >= clickFrame + 6;
  const popSpring = spring({
    frame: Math.max(0, frame - 6),
    fps,
    config: { damping: 18, stiffness: 150 },
  });

  return (
    <div
      style={{
        position: "relative",
        width: 880,
        height: 560,
        borderRadius: 30,
        backgroundColor: theme.cardBg,
        border,
        boxShadow: shadow,
        padding: 36,
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        scale: `${interpolate(popSpring, [0, 1], [0.94, 1])}`,
      }}
    >
      {/* Clean macOS-style minimal top dots + title (zero HUD badges) */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ display: "flex", gap: 10 }}>
          <span style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: theme.dotColor }} />
          <span style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: theme.dotColor }} />
          <span style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: theme.dotColor }} />
        </div>
        <span style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 600, color: theme.textSecondary }}>
          {scene.diagramNodes[0] || "DESKTOP WORKSPACE"}
        </span>
      </div>

      {/* Interactive App UI Canvas with Screen-Vision Highlight Box */}
      <div style={{ display: "flex", gap: 24, height: 290 }}>
        <div
          style={{
            flex: 1,
            borderRadius: 22,
            backgroundColor: theme.bg,
            border: "1px solid rgba(17,21,28,0.06)",
            padding: 26,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div style={{ fontFamily: FONT_MONO, fontSize: 20, color: theme.textSecondary }}>WINDOW A</div>
          <div style={{ fontFamily: displayFont, fontSize: 32, fontWeight: 700, color: theme.textPrimary }}>
            {scene.diagramNodes[1] || "See Screen"}
          </div>
          <div style={{ height: 10, width: `${Math.round(scanProgress * 100)}%`, borderRadius: 5, backgroundColor: theme.accent }} />
        </div>

        <div
          style={{
            flex: 1,
            borderRadius: 22,
            backgroundColor: theme.bg,
            border: `2.5px solid ${frame >= 26 ? theme.accent : "rgba(17,21,28,0.06)"}`,
            padding: 26,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            position: "relative",
          }}
        >
          <div style={{ fontFamily: FONT_MONO, fontSize: 20, color: theme.accent }}>
            {completed ? "CLICKED ✓" : "TARGET ELEMENT"}
          </div>
          <div style={{ fontFamily: displayFont, fontSize: 32, fontWeight: 700, color: theme.textPrimary }}>
            {scene.diagramNodes[2] || "Instant Action"}
          </div>
          <div
            style={{
              alignSelf: "flex-start",
              padding: "12px 26px",
              borderRadius: 14,
              backgroundColor: completed ? "#059669" : theme.accent,
              color: "#FFFFFF",
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 700,
            }}
          >
            {completed ? "Applied ✓" : "Run Task"}
          </div>
        </div>
      </div>

      {/* Bottom contextual status strip */}
      <div
        style={{
          fontFamily: FONT_MONO,
          fontSize: 22,
          fontWeight: 600,
          color: completed ? "#059669" : theme.textSecondary,
        }}
      >
        {completed ? `Completed: ${scene.cardDetails?.[0] || scene.headline}` : "Scanning active desktop controls..."}
      </div>

      <CursorPointer
        waypoints={[
          { frame: 10, x: 210, y: 270 },
          { frame: clickFrame - 4, x: 560, y: 375, click: true },
          { frame: clickFrame + 24, x: 640, y: 420 },
        ]}
        exitFrame={clickFrame + 32}
        accent={theme.accent}
      />
    </div>
  );
};

export const VoiceStreamWaveScene: React.FC<{
  scene: SceneItem;
  theme: ThemePreset;
  shadow: string;
  border: string;
}> = ({ scene, theme, shadow, border }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const displayFont = pickDisplayFont(theme.fontStyle);
  const enterSpring = spring({
    frame: Math.max(0, frame - 4),
    fps,
    config: { damping: 18, stiffness: 150 },
  });

  return (
    <div style={{ width: 880, display: "flex", flexDirection: "column", gap: 28 }}>
      {/* Live Audio Stream Equalizer Card */}
      <div
        style={{
          borderRadius: 28,
          backgroundColor: theme.cardBg,
          border,
          boxShadow: shadow,
          padding: "34px 40px",
          display: "flex",
          flexDirection: "column",
          gap: 24,
          scale: `${interpolate(enterSpring, [0, 1], [0.94, 1])}`,
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontFamily: FONT_MONO, fontSize: 22, fontWeight: 700, color: theme.accent }}>
            AUDIO + VIDEO STREAM
          </span>
          <span style={{ fontFamily: FONT_MONO, fontSize: 20, color: theme.textSecondary }}>
            REAL-TIME
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", height: 110, gap: 10 }}>
          {Array.from({ length: 16 }).map((_, i) => {
            const wave = Math.abs(Math.sin(frame * 0.22 + i * 0.55));
            const h = 24 + wave * 78;
            return (
              <div
                key={i}
                style={{
                  flex: 1,
                  height: h,
                  borderRadius: 8,
                  backgroundColor: i % 3 === 0 ? theme.accent : theme.textPrimary,
                  opacity: i % 3 === 0 ? 1 : 0.78,
                }}
              />
            );
          })}
        </div>
      </div>

      {/* Streaming Output Pills */}
      <div style={{ display: "flex", gap: 20 }}>
        {scene.diagramNodes.slice(0, 3).map((label, idx) => {
          const cardPop = spring({
            frame: Math.max(0, frame - (16 + idx * 14)),
            fps,
            config: { damping: 17, stiffness: 155 },
          });
          const lit = frame >= 24 + idx * 20;
          return (
            <div
              key={`${label}-${idx}`}
              style={{
                flex: 1,
                height: 156,
                borderRadius: 24,
                backgroundColor: lit ? theme.accent : theme.cardBg,
                border,
                boxShadow: shadow,
                padding: 24,
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
                opacity: interpolate(cardPop, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }),
                translate: `0px ${interpolate(cardPop, [0, 1], [18, 0])}px`,
              }}
            >
              <span
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 20,
                  color: lit ? "rgba(255,255,255,0.82)" : theme.textSecondary,
                }}
              >
                0{idx + 1}
              </span>
              <span
                style={{
                  fontFamily: displayFont,
                  fontSize: 28,
                  fontWeight: 700,
                  lineHeight: 1.15,
                  color: lit ? "#FFFFFF" : theme.textPrimary,
                }}
              >
                {label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const OverrideSafetyScene: React.FC<{
  scene: SceneItem;
  theme: ThemePreset;
  shadow: string;
  border: string;
}> = ({ scene, theme, shadow, border }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const displayFont = pickDisplayFont(theme.fontStyle);

  // Double-tap Esc animation at frames 22 & 34
  const press1 = frame >= 20 && frame <= 30 ? interpolate(frame, [20, 24, 30], [0, 8, 0]) : 0;
  const press2 = frame >= 34 && frame <= 44 ? interpolate(frame, [34, 38, 44], [0, 8, 0]) : 0;
  const keyDrop = Math.max(press1, press2);
  const paused = frame >= 40;
  const cardSpring = spring({
    frame: Math.max(0, frame - 4),
    fps,
    config: { damping: 18, stiffness: 150 },
  });

  return (
    <div style={{ width: 860, display: "flex", flexDirection: "column", alignItems: "center", gap: 34 }}>
      <div
        style={{
          padding: "22px 44px",
          borderRadius: 22,
          backgroundColor: paused ? "#059669" : theme.cardBg,
          color: paused ? "#FFFFFF" : theme.textPrimary,
          border,
          boxShadow: shadow,
          fontFamily: FONT_MONO,
          fontSize: 34,
          fontWeight: 700,
          transform: `translateY(${keyDrop}px)`,
        }}
      >
        Esc ×2
      </div>

      <div
        style={{
          width: "100%",
          borderRadius: 28,
          backgroundColor: theme.cardBg,
          border: `2px solid ${paused ? "#059669" : theme.accent}`,
          boxShadow: shadow,
          padding: "40px 42px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          scale: `${interpolate(cardSpring, [0, 1], [0.94, 1])}`,
        }}
      >
        <div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 700,
              color: paused ? "#059669" : theme.accent,
              marginBottom: 12,
            }}
          >
            {paused ? "USER CONTROL ACTIVE" : "AGENT RUNNING"}
          </div>
          <div
            style={{
              fontFamily: displayFont,
              fontSize: 40,
              fontWeight: 800,
              color: theme.textPrimary,
            }}
          >
            {paused ? "You Can Take Over Anytime" : scene.cardDetails?.[0] || "Steer or Pause Instantly"}
          </div>
        </div>
        <div
          style={{
            width: 24,
            height: 24,
            borderRadius: "50%",
            backgroundColor: paused ? "#059669" : theme.accent,
          }}
        />
      </div>

      <div
        style={{
          fontFamily: FONT_MONO,
          fontSize: 22,
          color: theme.textSecondary,
          opacity: interpolate(frame, [30, 48], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE_OUT_CUBIC }),
        }}
      >
        GUIDE • CHANGE DIRECTION • STOP INSTANTLY
      </div>
    </div>
  );
};
