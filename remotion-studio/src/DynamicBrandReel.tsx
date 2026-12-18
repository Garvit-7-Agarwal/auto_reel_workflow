import React, { useMemo } from "react";
import { createTikTokStyleCaptions, type Caption } from "@remotion/captions";
import { Audio } from "@remotion/media";
import { TransitionSeries, springTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { AbsoluteFill, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_DISPLAY } from "./fonts";
import { SceneRenderer } from "./InteractiveScenes";
import type { DynamicReelProps, ThemePreset } from "./motionPresets";

export type { DynamicReelProps, SceneItem, ThemePreset } from "./motionPresets";

const DynamicCaptions: React.FC<{
  captions: Caption[];
  theme: ThemePreset;
  cutoffMs: number;
}> = ({ captions, theme, cutoffMs }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentTimeMs = (frame / fps) * 1000;

  const { pages } = useMemo(
    () =>
      createTikTokStyleCaptions({
        captions,
        combineTokensWithinMilliseconds: 950,
      }),
    [captions],
  );

  const activePage = pages.find((page, index) => {
    const next = pages[index + 1];
    const pageEndMs = next
      ? Math.min(page.startMs + 2100, next.startMs)
      : page.startMs + 1500;
    return currentTimeMs >= page.startMs && currentTimeMs < pageEndMs;
  });

  if (!activePage || currentTimeMs > cutoffMs) {
    return null;
  }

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
          backgroundColor: theme.captionBg,
          border:
            theme.mode === "dark"
              ? "1px solid rgba(255,255,255,0.12)"
              : "1px solid rgba(17,21,28,0.08)",
          boxShadow: "0 16px 40px rgba(17, 21, 28, 0.12)",
          borderRadius: 22,
          paddingLeft: 32,
          paddingRight: 32,
          paddingTop: 18,
          paddingBottom: 18,
          maxWidth: 880,
          textAlign: "center",
        }}
      >
        <span
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 42,
            fontWeight: 800,
            letterSpacing: "-0.03em",
            lineHeight: 1.25,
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
                    ? theme.accent
                    : isSpoken
                      ? theme.captionText
                      : theme.textSecondary,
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

export const DynamicBrandReel: React.FC<DynamicReelProps> = (props) => {
  const springTimingConfig = springTiming({
    config: { damping: 200 },
    durationInFrames: props.transitionFrames,
  });

  const bgmVolume = (f: number) => {
    const fadeIn = interpolate(f, [0, 24], [0.06, 1.0], { extrapolateRight: "clamp" });
    const fadeOutStart = Math.max(0, props.durationInFrames - 72);
    const fadeOut = interpolate(f, [fadeOutStart, props.durationInFrames], [1, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    // Duck BGM smoothly while narration is active; lift slightly during lead-in & outro
    const tMs = (f / Math.max(props.fps, 1)) * 1000;
    const leadInMs = (props.leadInFrames / Math.max(props.fps, 1)) * 1000;
    const voiceActive = tMs >= leadInMs && tMs <= props.voiceoverCutoffMs;
    const duckedLevel = voiceActive ? 0.17 : 0.25;
    return fadeIn * fadeOut * duckedLevel;
  };

  return (
    <AbsoluteFill style={{ backgroundColor: props.theme.bg }}>
      <TransitionSeries>
        {props.scenes.map((scene, idx) => (
          <React.Fragment key={scene.sceneNumber}>
            <TransitionSeries.Sequence durationInFrames={scene.durationFrames}>
              <SceneRenderer
                scene={scene}
                theme={props.theme}
                sourceDomain={props.sourceDomain}
                title={props.title}
              />
            </TransitionSeries.Sequence>
            {idx < props.scenes.length - 1 &&
              (scene.transitionPreset === "wipe" ? (
                <TransitionSeries.Transition
                  presentation={wipe({ direction: "from-left" })}
                  timing={springTimingConfig}
                />
              ) : scene.transitionPreset === "fade" ? (
                <TransitionSeries.Transition
                  presentation={fade()}
                  timing={springTimingConfig}
                />
              ) : (
                <TransitionSeries.Transition
                  presentation={slide({ direction: "from-right" })}
                  timing={springTimingConfig}
                />
              ))}
          </React.Fragment>
        ))}
      </TransitionSeries>

      <DynamicCaptions
        captions={props.captions}
        theme={props.theme}
        cutoffMs={props.voiceoverCutoffMs}
      />

      {props.bgmSrc && (
        <Audio src={staticFile(props.bgmSrc)} volume={bgmVolume} />
      )}

      {props.voiceoverSrc && (
        <Sequence from={props.leadInFrames}>
          <Audio src={staticFile(props.voiceoverSrc)} volume={1.0} />
        </Sequence>
      )}

      {props.sfxEvents.map((sfx, i) => (
        <Sequence key={`${sfx.src}-${i}`} from={sfx.frame} durationInFrames={50}>
          <Audio src={staticFile(sfx.src)} volume={sfx.volume} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
