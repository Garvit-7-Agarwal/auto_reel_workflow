import React from "react";
import type { Caption } from "@remotion/captions";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface ThemePreset {
  id: string;
  mode: "light" | "dark";
  bg: string;
  gridStyle: "blueprint" | "engineering" | "dots";
  gridColor: string;
  dotColor: string;
  textPrimary: string;
  textSecondary: string;
  accent: string;
  cardBg: string;
  captionBg: string;
  captionText: string;
  fontStyle?: string;
}

export interface SceneItem {
  sceneNumber: number;
  durationFrames: number;
  layout:
    | "kinetic_hook"
    | "product_frame"
    | "interactive_prompt"
    | "split_comparison"
    | "metric_odometer"
    | "packet_flow"
    | "tactile_3d_card"
    | "diagram_flow"
    | "code_card"
    | "broll_card"
    | "spotlight_launcher"
    | "screen_overlay_demo"
    | "voice_stream_wave"
    | "override_safety_card"
    | "cta_lockup";
  motionPreset?: string;
  transitionPreset?: "slide" | "wipe" | "fade";
  headline: string;
  sublabel: string;
  narrationSegment: string;
  visualNote: string;
  mediaSrc: string;
  supportingMediaSrc?: string;
  interactionPrompt?: string;
  heroMetric?: string;
  hotkeyLabel?: string;
  comparisonPair?: string[];
  diagramNodes: string[];
  cardDetails?: string[];
  codeLines: string[];
}

export interface DynamicReelProps {
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  transitionFrames: number;
  leadInFrames: number;
  voiceoverCutoffMs: number;
  topicKey: string;
  title: string;
  hook: string;
  narrativeStructure?: string;
  sourceDomain: string;
  theme: ThemePreset;
  voiceoverSrc: string;
  bgmSrc: string;
  sfxEvents: { frame: number; src: string; volume: number }[];
  captions: Caption[];
  scenes: SceneItem[];
}

export const EASE_OUT_EXPO = Easing.bezier(0.16, 1, 0.3, 1);
export const EASE_OUT_CUBIC = Easing.out(Easing.cubic);

export const useCameraMotion = (
  durationFrames: number,
  mode: "push" | "pull" = "push",
): { scale: number; panX: number; panY: number } => {
  const frame = useCurrentFrame();
  const safeDur = Math.max(durationFrames, 30);
  const progress = interpolate(frame, [0, safeDur], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.ease),
  });
  const scale =
    mode === "push"
      ? interpolate(progress, [0, 1], [1.0, 1.075])
      : interpolate(progress, [0, 1], [1.075, 1.0]);
  const panX = interpolate(progress, [0, 1], [0, mode === "push" ? -10 : 8]);
  const panY = interpolate(progress, [0, 1], [0, -6]);
  return { scale, panX, panY };
};

export const ThemeCanvas: React.FC<{
  theme: ThemePreset;
  children: React.ReactNode;
}> = ({ theme, children }) => {
  const bgStyle: React.CSSProperties =
    theme.gridStyle === "blueprint"
      ? {
          backgroundColor: theme.bg,
          backgroundImage: `
            radial-gradient(circle at 0 0, ${theme.dotColor} 1.6px, transparent 1.6px),
            linear-gradient(to right, ${theme.gridColor} 1px, transparent 1px),
            linear-gradient(to bottom, ${theme.gridColor} 1px, transparent 1px)
          `,
          backgroundSize: "72px 72px",
        }
      : theme.gridStyle === "dots"
        ? {
            backgroundColor: theme.bg,
            backgroundImage: `radial-gradient(${theme.dotColor} 1.6px, transparent 1.6px)`,
            backgroundSize: "32px 32px",
          }
        : {
            backgroundColor: theme.bg,
            backgroundImage: `
              linear-gradient(to right, ${theme.gridColor} 1px, transparent 1px),
              linear-gradient(to bottom, ${theme.gridColor} 1px, transparent 1px)
            `,
            backgroundSize: "96px 96px",
          };

  return <AbsoluteFill style={bgStyle}>{children}</AbsoluteFill>;
};

export const MaskedText: React.FC<{
  delay?: number;
  children: React.ReactNode;
}> = ({ delay = 0, children }) => {
  const frame = useCurrentFrame();
  const local = Math.max(0, frame - delay);
  const y = interpolate(local, [0, 22], [108, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });
  const opacity = interpolate(local, [0, 12], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_CUBIC,
  });
  return (
    <div style={{ overflow: "hidden", paddingBottom: 6 }}>
      <div style={{ translate: `0px ${y}%`, opacity }}>{children}</div>
    </div>
  );
};

export interface CursorWaypoint {
  frame: number;
  x: number;
  y: number;
  click?: boolean;
}

export const CursorPointer: React.FC<{
  startX?: number;
  startY?: number;
  endX?: number;
  endY?: number;
  moveStartFrame?: number;
  clickFrame?: number;
  waypoints?: CursorWaypoint[];
  exitFrame?: number;
  accent: string;
}> = ({
  startX = 0,
  startY = 0,
  endX = 0,
  endY = 0,
  moveStartFrame = 12,
  clickFrame = 36,
  waypoints,
  exitFrame,
  accent,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pts: CursorWaypoint[] =
    waypoints && waypoints.length >= 2
      ? waypoints
      : [
          { frame: moveStartFrame, x: startX, y: startY },
          { frame: moveStartFrame + 22, x: endX, y: endY, click: true },
        ];

  let x = pts[0].x;
  let y = pts[0].y;
  if (frame <= pts[0].frame) {
    x = pts[0].x;
    y = pts[0].y;
  } else if (frame >= pts[pts.length - 1].frame) {
    x = pts[pts.length - 1].x;
    y = pts[pts.length - 1].y;
  } else {
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i];
      const b = pts[i + 1];
      if (frame >= a.frame && frame <= b.frame) {
        const seg = Math.max(1, b.frame - a.frame);
        const moveWindow = Math.min(seg, 24);
        const t = interpolate(frame, [a.frame, a.frame + moveWindow], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: EASE_OUT_EXPO,
        });
        x = interpolate(t, [0, 1], [a.x, b.x]);
        y = interpolate(t, [0, 1], [a.y, b.y]);
        break;
      }
    }
  }

  const fadeIn = interpolate(frame, [pts[0].frame - 4, pts[0].frame + 6], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const fadeOut = exitFrame
    ? interpolate(frame, [exitFrame - 10, exitFrame], [1, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 1;
  const opacity = fadeIn * fadeOut;
  if (opacity <= 0.01) {
    return null;
  }

  // Find most recent click event at or before current frame
  const clickFrames =
    waypoints && waypoints.length >= 2
      ? pts.filter((w) => w.click).map((w) => w.frame + 4)
      : [clickFrame];
  const latestClick = [...clickFrames].reverse().find((cf) => frame >= cf);

  let cursorScale = 1;
  let rippleRadius = 0;
  let rippleOpacity = 0;
  if (latestClick !== undefined) {
    const pressSpring = spring({
      frame: Math.max(0, frame - latestClick),
      fps,
      config: { damping: 14, stiffness: 260 },
    });
    if (frame < latestClick + 16) {
      cursorScale = interpolate(pressSpring, [0, 0.4, 1], [1, 0.82, 1]);
    }
    rippleRadius = interpolate(frame, [latestClick, latestClick + 22], [8, 46], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: EASE_OUT_CUBIC,
    });
    rippleOpacity = interpolate(frame, [latestClick, latestClick + 22], [0.58, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  }

  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        opacity,
        pointerEvents: "none",
        transform: `scale(${cursorScale})`,
        transformOrigin: "top left",
        zIndex: 20,
      }}
    >
      {latestClick !== undefined && rippleOpacity > 0.02 && (
        <div
          style={{
            position: "absolute",
            left: -rippleRadius / 2,
            top: -rippleRadius / 2,
            width: rippleRadius,
            height: rippleRadius,
            borderRadius: "50%",
            border: `2.5px solid ${accent}`,
            opacity: rippleOpacity,
          }}
        />
      )}
      <svg width="34" height="38" viewBox="0 0 28 32" fill="none">
        <path
          d="M4 2L24 16.5L14.5 18.8L19 28.5L15.2 30.2L10.8 20.5L4 25.5V2Z"
          fill="#11151C"
          stroke="#FFFFFF"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
};
