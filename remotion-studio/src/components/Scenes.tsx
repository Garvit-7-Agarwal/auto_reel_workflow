import React from "react";
import { Video } from "@remotion/media";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { FONT_CODE, FONT_DISPLAY, FONT_MONO } from "../fonts";
import {
  BraunOrangeGrid,
  FloatingCard,
  IndigoDotMatrixGrid,
  SwissLimestoneGrid,
  VercelBlueprintGrid,
} from "./LightGrids";

const EASE_OUT_EXPO = Easing.bezier(0.16, 1, 0.3, 1);

const MaskedLine: React.FC<{
  delayFrames: number;
  children: React.ReactNode;
}> = ({ delayFrames, children }) => {
  const frame = useCurrentFrame();
  const local = Math.max(0, frame - delayFrames);
  const y = interpolate(local, [0, 26], [110, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });
  const opacity = interpolate(local, [0, 14], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  return (
    <div style={{ overflow: "hidden", paddingBottom: 6 }}>
      <div style={{ translate: `0px ${y}%`, opacity }}>{children}</div>
    </div>
  );
};

/* ============================================================================
 * SCENE 1 — HOOK (0.00s -> 5.55s, 333 frames)
 * ========================================================================== */
export const SceneHook: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const switchFrame = 156; // ~2.60s
  const showPartB = frame >= switchFrame;

  // Part B entrance
  const partBLocal = Math.max(0, frame - switchFrame);
  const partBSlide = interpolate(partBLocal, [0, 24], [60, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });
  const partBOpacity = interpolate(partBLocal, [0, 16], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const cardSpring = spring({
    frame: Math.max(0, partBLocal - 8),
    fps,
    config: { damping: 18, stiffness: 150 },
  });

  if (!showPartB) {
    return (
      <SwissLimestoneGrid>
        <AbsoluteFill
          style={{
            justifyContent: "center",
            alignItems: "flex-start",
            paddingLeft: 108,
            paddingRight: 108,
            paddingBottom: 140,
          }}
        >
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 96,
              fontWeight: 900,
              letterSpacing: "-0.055em",
              lineHeight: 1.02,
            }}
          >
            <MaskedLine delayFrames={4}>
              <span style={{ color: "#A3A39E" }}>Build a</span>
            </MaskedLine>
            <MaskedLine delayFrames={14}>
              <span style={{ color: "#111111" }}>full website</span>
            </MaskedLine>
            <MaskedLine delayFrames={24}>
              <span style={{ color: "#111111" }}>
                with zero code<span style={{ color: "#E62E2D" }}>.</span>
              </span>
            </MaskedLine>
          </div>
        </AbsoluteFill>
      </SwissLimestoneGrid>
    );
  }

  return (
    <BraunOrangeGrid>
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          paddingBottom: 160,
          opacity: partBOpacity,
          translate: `0px ${partBSlide}px`,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 210,
            fontWeight: 800,
            letterSpacing: "-0.06em",
            lineHeight: 0.9,
            color: "#11151C",
          }}
        >
          0
        </div>
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 26,
            fontWeight: 600,
            letterSpacing: "0.18em",
            color: "#646B78",
            marginTop: 18,
            marginBottom: 56,
          }}
        >
          LINES OF CODE
        </div>

        <FloatingCard
          width={860}
          borderRadius={26}
          shadow="0 24px 60px rgba(17, 21, 28, 0.06)"
          scale={interpolate(cardSpring, [0, 1], [0.94, 1])}
          translateY={interpolate(cardSpring, [0, 1], [24, 0])}
          padding={36}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}
          >
            <div
              style={{
                fontFamily: FONT_CODE,
                fontSize: 32,
                fontWeight: 600,
                color: "#11151C",
              }}
            >
              <span style={{ color: "#FF5500", marginRight: 18 }}>$</span>
              describe your idea
            </div>
            <div
              style={{
                backgroundColor: "#FF5500",
                color: "#FFFFFF",
                fontFamily: FONT_MONO,
                fontSize: 22,
                fontWeight: 600,
                letterSpacing: "0.08em",
                paddingLeft: 24,
                paddingRight: 24,
                paddingTop: 12,
                paddingBottom: 12,
                borderRadius: 999,
              }}
            >
              LIVE
            </div>
          </div>
        </FloatingCard>
      </AbsoluteFill>
    </BraunOrangeGrid>
  );
};

/* ============================================================================
 * SCENE 2 — MEET GOOGLE ANTIGRAVITY (5.30s -> 13.05s, 465 frames)
 * ========================================================================== */
export const SceneMeetAntigravity: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const headerOpacity = interpolate(frame, [0, 20], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const headerY = interpolate(frame, [0, 26], [30, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });

  const swapFrame = 225; // ~3.75s into scene (~9.05s total)
  const swapProgress = interpolate(
    frame,
    [swapFrame, swapFrame + 22],
    [0, 1],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: EASE_OUT_EXPO,
    },
  );

  const uiEnter = spring({
    frame: Math.max(0, frame - 10),
    fps,
    config: { damping: 20, stiffness: 130 },
  });

  return (
    <VercelBlueprintGrid>
      <AbsoluteFill
        style={{
          alignItems: "center",
          paddingTop: 250,
          paddingLeft: 88,
          paddingRight: 88,
        }}
      >
        <div
          style={{
            textAlign: "center",
            opacity: headerOpacity,
            translate: `0px ${headerY}px`,
            marginBottom: 56,
          }}
        >
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 88,
              fontWeight: 800,
              letterSpacing: "-0.055em",
              lineHeight: 1.0,
              color: "#09090B",
            }}
          >
            Antigravity
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 24,
              fontWeight: 600,
              letterSpacing: "0.16em",
              color: "#0055FF",
              marginTop: 18,
            }}
          >
            GOOGLE AI PLATFORM
          </div>
        </div>

        <div
          style={{
            position: "relative",
            width: 904,
            height: 760,
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
          }}
        >
          {/* Card A: Official Google Antigravity Composer UI */}
          <div
            style={{
              position: "absolute",
              opacity: 1 - swapProgress,
              translate: `0px ${interpolate(swapProgress, [0, 1], [0, -36])}px`,
              scale: `${interpolate(swapProgress, [0, 1], [1, 0.96])}`,
            }}
          >
            <FloatingCard
              width={740}
              height={740}
              borderRadius={34}
              shadow="0 28px 64px rgba(9, 9, 11, 0.08)"
              backgroundColor="transparent"
              showBorder={false}
              scale={interpolate(uiEnter, [0, 1], [0.92, 1])}
              translateY={interpolate(uiEnter, [0, 1], [32, 0])}
            >
              <Img
                src={staticFile("assets/antigravity/new-chat.png")}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "contain",
                }}
              />
            </FloatingCard>
          </div>

          {/* Card B: Framed 16:9 developer B-roll (zero cropping/distortion) */}
          {frame >= swapFrame - 6 && (
            <div
              style={{
                position: "absolute",
                opacity: swapProgress,
                translate: `0px ${interpolate(swapProgress, [0, 1], [44, 0])}px`,
                scale: `${interpolate(swapProgress, [0, 1], [0.95, 1])}`,
              }}
            >
              <FloatingCard
                width={904}
                height={508}
                borderRadius={28}
                shadow="0 28px 64px rgba(9, 9, 11, 0.09)"
              >
                <Video
                  src={staticFile(
                    "assets/brolls/software_developer_coding_multi_monitor_desk_horizontal_16x9.mp4",
                  )}
                  trimBefore={2 * fps}
                  muted
                  objectFit="cover"
                  style={{
                    width: "100%",
                    height: "100%",
                  }}
                />
              </FloatingCard>
            </div>
          )}
        </div>
      </AbsoluteFill>
    </VercelBlueprintGrid>
  );
};

/* ============================================================================
 * SCENE 3 — AUTONOMOUS AGENT LOOP (12.80s -> 21.45s, 519 frames)
 * ========================================================================== */
export const SceneAgentLoop: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Sub-beats aligned to voiceover:
  // 0..198: "Just describe your idea, and its AI agents can plan tasks,"
  // 198..354: "write code," (official an-ai-ide-core.mp4)
  // 354..438: "run tests," (d10_tactile_3d__05_emerald_vernier_caliper_9x16.jpg -> 99.9% TEST COVERAGE)
  // 438..519: "and even fix errors." (d10_tactile_3d__08_mechanical_split_flap_200ok_9x16.jpg -> 200 OK)

  const ideStart = 198;
  const testStart = 354;
  const fixStart = 438;

  if (frame >= fixStart) {
    const local = frame - fixStart;
    const pop = spring({
      frame: local,
      fps,
      config: { damping: 16, stiffness: 180 },
    });
    return (
      <AbsoluteFill style={{ backgroundColor: "#F5F5F0" }}>
        <Img
          src={staticFile(
            "assets/styles/d10_tactile_3d__08_mechanical_split_flap_200ok_9x16.jpg",
          )}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            scale: `${interpolate(pop, [0, 1], [1.05, 1])}`,
          }}
        />
        <AbsoluteFill
          style={{
            alignItems: "center",
            paddingTop: 360,
          }}
        >
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 28,
              fontWeight: 600,
              letterSpacing: "0.18em",
              color: "#059669",
              opacity: interpolate(local, [4, 18], [0, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
                easing: Easing.out(Easing.cubic),
              }),
            }}
          >
            ERRORS FIXED
          </div>
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  if (frame >= testStart) {
    const local = frame - testStart;
    const zoom = interpolate(local, [0, 84], [1.04, 1.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: EASE_OUT_EXPO,
    });
    return (
      <AbsoluteFill style={{ backgroundColor: "#F8FAFC" }}>
        <Img
          src={staticFile(
            "assets/styles/d10_tactile_3d__05_emerald_vernier_caliper_9x16.jpg",
          )}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            scale: `${zoom}`,
          }}
        />
      </AbsoluteFill>
    );
  }

  const showIDE = frame >= ideStart;
  const ideBlend = interpolate(frame, [ideStart, ideStart + 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });

  // Active orbital node index in 3A (0: Plan, 1: Code, 2: Test, 3: Fix)
  const activeStep = frame < 95 ? 0 : frame < 145 ? 1 : frame < 175 ? 2 : 3;

  return (
    <IndigoDotMatrixGrid>
      <AbsoluteFill
        style={{
          alignItems: "center",
          paddingTop: 250,
          paddingLeft: 88,
          paddingRight: 88,
        }}
      >
        <div style={{ textAlign: "center", marginBottom: 54 }}>
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 92,
              fontWeight: 800,
              letterSpacing: "-0.055em",
              lineHeight: 1.0,
              color: "#1E1B4B",
            }}
          >
            {showIDE ? "Code" : "Loop"}
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 24,
              fontWeight: 600,
              letterSpacing: "0.18em",
              color: "#4F46E5",
              marginTop: 18,
            }}
          >
            {showIDE ? "AI AGENT IDE" : "AGENT RUNTIME"}
          </div>
        </div>

        {/* 3A: Orbital Plan -> Code -> Test -> Fix */}
        {!showIDE && (
          <div
            style={{
              position: "relative",
              width: 680,
              height: 540,
              display: "flex",
              justifyContent: "center",
              alignItems: "center",
              marginTop: 24,
            }}
          >
            {/* Dashed orbital ring */}
            <svg
              width={440}
              height={440}
              viewBox="0 0 440 440"
              style={{ position: "absolute" }}
            >
              <circle
                cx={220}
                cy={220}
                r={172}
                fill="none"
                stroke="#C7CEEA"
                strokeWidth={5}
                strokeDasharray="12 14"
              />
            </svg>

            {[
              { label: "Plan", x: 0, y: -172 },
              { label: "Code", x: 172, y: 0 },
              { label: "Test", x: 0, y: 172 },
              { label: "Fix", x: -172, y: 0 },
            ].map((node, i) => {
              const isActive = i === activeStep;
              return (
                <div
                  key={node.label}
                  style={{
                    position: "absolute",
                    translate: `${node.x}px ${node.y}px`,
                    width: 196,
                    height: 84,
                    borderRadius: 999,
                    backgroundColor: isActive ? "#4F46E5" : "#FFFFFF",
                    color: isActive ? "#FFFFFF" : "#1E1B4B",
                    border: isActive
                      ? "2px solid #4F46E5"
                      : "2px solid #D7DDF5",
                    boxShadow: isActive
                      ? "0 18px 40px rgba(79, 70, 229, 0.25)"
                      : "0 12px 32px rgba(30, 27, 75, 0.05)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontFamily: FONT_DISPLAY,
                    fontSize: 34,
                    fontWeight: 700,
                    scale: isActive ? "1.06" : "1",
                  }}
                >
                  {node.label}
                </div>
              );
            })}
          </div>
        )}

        {/* 3B: Official Google Antigravity IDE square showcase */}
        {showIDE && (
          <FloatingCard
            width={780}
            height={780}
            borderRadius={32}
            shadow="0 28px 64px rgba(30, 27, 75, 0.09)"
            backgroundColor="transparent"
            showBorder={false}
            opacity={ideBlend}
            scale={interpolate(ideBlend, [0, 1], [0.95, 1])}
            translateY={interpolate(ideBlend, [0, 1], [28, 0])}
          >
            <Video
              src={staticFile("assets/antigravity/an-ai-ide-core.mp4")}
              trimBefore={4 * fps}
              muted
              objectFit="cover"
              style={{
                width: "100%",
                height: "100%",
              }}
            />
          </FloatingCard>
        )}
      </AbsoluteFill>
    </IndigoDotMatrixGrid>
  );
};

/* ============================================================================
 * SCENE 4 — CREATIVE LEVERAGE (21.20s -> 27.05s, 351 frames)
 * ========================================================================== */
export const SceneCreativeLeverage: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const splitFrame = 162; // 2.70s into scene (~23.90s total)
  if (frame < splitFrame) {
    const zoom = interpolate(frame, [0, splitFrame], [1.04, 1.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: EASE_OUT_EXPO,
    });
    const textOpacity = interpolate(frame, [10, 28], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.cubic),
    });
    return (
      <AbsoluteFill style={{ backgroundColor: "#F3F4F7" }}>
        <Img
          src={staticFile(
            "assets/styles/d10_tactile_3d__03_braun_bento_materials_9x16.jpg",
          )}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            scale: `${zoom}`,
          }}
        />
        <AbsoluteFill
          style={{
            justifyContent: "center",
            alignItems: "center",
            paddingBottom: 200,
            opacity: textOpacity,
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(255, 255, 255, 0.94)",
              paddingLeft: 44,
              paddingRight: 44,
              paddingTop: 22,
              paddingBottom: 22,
              borderRadius: 24,
              boxShadow: "0 24px 60px rgba(17, 21, 28, 0.12)",
              fontFamily: FONT_DISPLAY,
              fontSize: 64,
              fontWeight: 800,
              letterSpacing: "-0.045em",
              color: "#11151C",
            }}
          >
            Less boilerplate<span style={{ color: "#FF5500" }}>.</span>
          </div>
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  const local = frame - splitFrame;
  const enter = interpolate(local, [0, 22], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });

  return (
    <BraunOrangeGrid>
      <AbsoluteFill
        style={{
          alignItems: "center",
          paddingTop: 270,
          paddingLeft: 88,
          paddingRight: 88,
        }}
      >
        <div
          style={{
            textAlign: "center",
            marginBottom: 64,
            opacity: enter,
            translate: `0px ${interpolate(enter, [0, 1], [28, 0])}px`,
          }}
        >
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 88,
              fontWeight: 800,
              letterSpacing: "-0.055em",
              lineHeight: 1.0,
              color: "#11151C",
            }}
          >
            Create more<span style={{ color: "#FF5500" }}>.</span>
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 24,
              fontWeight: 600,
              letterSpacing: "0.18em",
              color: "#646B78",
              marginTop: 18,
            }}
          >
            IDEAS TO LIFE
          </div>
        </div>

        <FloatingCard
          width={904}
          height={508}
          borderRadius={28}
          shadow="0 24px 60px rgba(17, 21, 28, 0.08)"
          opacity={enter}
          scale={interpolate(enter, [0, 1], [0.95, 1])}
          translateY={interpolate(enter, [0, 1], [32, 0])}
        >
          <Video
            src={staticFile(
              "assets/brolls/tech_team_collaborating_in_modern_startup_office_horizontal_16x9.mp4",
            )}
            trimBefore={2.5 * fps}
            muted
            objectFit="cover"
            style={{
              width: "100%",
              height: "100%",
            }}
          />
        </FloatingCard>
      </AbsoluteFill>
    </BraunOrangeGrid>
  );
};

/* ============================================================================
 * SCENE 5 — THE BIG QUESTION (26.80s -> 31.55s, 285 frames)
 * ========================================================================== */
export const SceneBigQuestion: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cardReveal = spring({
    frame: Math.max(0, frame - 18),
    fps,
    config: { damping: 20, stiffness: 135 },
  });

  return (
    <SwissLimestoneGrid>
      <AbsoluteFill
        style={{
          alignItems: "center",
          paddingTop: 260,
          paddingLeft: 88,
          paddingRight: 88,
        }}
      >
        <div
          style={{
            width: 904,
            fontFamily: FONT_DISPLAY,
            fontSize: 88,
            fontWeight: 900,
            letterSpacing: "-0.055em",
            lineHeight: 1.02,
            marginBottom: 64,
          }}
        >
          <MaskedLine delayFrames={2}>
            <span style={{ color: "#A3A39E" }}>Is AI the</span>
          </MaskedLine>
          <MaskedLine delayFrames={12}>
            <span style={{ color: "#111111" }}>
              future of code<span style={{ color: "#E62E2D" }}>?</span>
            </span>
          </MaskedLine>
        </div>

        <FloatingCard
          width={904}
          height={508}
          borderRadius={28}
          shadow="0 28px 64px rgba(17, 17, 17, 0.08)"
          scale={interpolate(cardReveal, [0, 1], [0.94, 1])}
          translateY={interpolate(cardReveal, [0, 1], [36, 0])}
          opacity={interpolate(cardReveal, [0, 0.6], [0, 1], {
            extrapolateRight: "clamp",
          })}
        >
          <Video
            src={staticFile(
              "assets/brolls/humanoid_ai_robot_typing_at_computer_lab_horizontal_16x9.mp4",
            )}
            trimBefore={2 * fps}
            muted
            objectFit="cover"
            style={{
              width: "100%",
              height: "100%",
            }}
          />
        </FloatingCard>
      </AbsoluteFill>
    </SwissLimestoneGrid>
  );
};

/* ============================================================================
 * SCENE 6 — CTA & CLEAN HOLD (31.30s -> 37.00s, 342 frames)
 * ========================================================================== */
export const SceneCTA: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const titleOpacity = interpolate(frame, [0, 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const titleY = interpolate(frame, [0, 26], [32, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });

  const nodeLeft = spring({
    frame: Math.max(0, frame - 14),
    fps,
    config: { damping: 18, stiffness: 140 },
  });
  const nodeRight = spring({
    frame: Math.max(0, frame - 26),
    fps,
    config: { damping: 18, stiffness: 140 },
  });
  const connectorProgress = interpolate(frame, [20, 48], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_OUT_EXPO,
  });

  return (
    <VercelBlueprintGrid>
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          paddingBottom: 140,
          paddingLeft: 88,
          paddingRight: 88,
        }}
      >
        <div
          style={{
            textAlign: "center",
            opacity: titleOpacity,
            translate: `0px ${titleY}px`,
            marginBottom: 72,
          }}
        >
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 92,
              fontWeight: 800,
              letterSpacing: "-0.055em",
              lineHeight: 1.0,
              color: "#09090B",
            }}
          >
            Your turn<span style={{ color: "#0055FF" }}>.</span>
          </div>
          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 24,
              fontWeight: 600,
              letterSpacing: "0.18em",
              color: "#71717A",
              marginTop: 22,
            }}
          >
            FOLLOW FOR MORE AI UPDATES
          </div>
        </div>

        {/* Clean architectural 2-node action lockup mirroring d02_vercel_blueprint_cobalt */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 28,
          }}
        >
          <FloatingCard
            width={340}
            height={148}
            borderRadius={26}
            shadow="0 28px 64px rgba(9, 9, 11, 0.07)"
            scale={interpolate(nodeLeft, [0, 1], [0.9, 1])}
            translateY={interpolate(nodeLeft, [0, 1], [24, 0])}
            opacity={interpolate(nodeLeft, [0, 0.6], [0, 1], {
              extrapolateRight: "clamp",
            })}
          >
            <div
              style={{
                width: "100%",
                height: "100%",
                display: "flex",
                justifyContent: "center",
                alignItems: "center",
                fontFamily: FONT_DISPLAY,
                fontSize: 36,
                fontWeight: 700,
                color: "#09090B",
              }}
            >
              Comment
            </div>
          </FloatingCard>

          <svg width={88} height={24} viewBox="0 0 88 24">
            <line
              x1={4}
              y1={12}
              x2={4 + 80 * connectorProgress}
              y2={12}
              stroke="#0055FF"
              strokeWidth={4}
              strokeDasharray="8 8"
              strokeLinecap="round"
            />
          </svg>

          <FloatingCard
            width={340}
            height={148}
            borderRadius={26}
            backgroundColor="#0055FF"
            shadow="0 28px 64px rgba(0, 85, 255, 0.25)"
            scale={interpolate(nodeRight, [0, 1], [0.9, 1])}
            translateY={interpolate(nodeRight, [0, 1], [24, 0])}
            opacity={interpolate(nodeRight, [0, 0.6], [0, 1], {
              extrapolateRight: "clamp",
            })}
          >
            <div
              style={{
                width: "100%",
                height: "100%",
                display: "flex",
                justifyContent: "center",
                alignItems: "center",
                fontFamily: FONT_DISPLAY,
                fontSize: 36,
                fontWeight: 700,
                color: "#FFFFFF",
              }}
            >
              Follow
            </div>
          </FloatingCard>
        </div>
      </AbsoluteFill>
    </VercelBlueprintGrid>
  );
};
