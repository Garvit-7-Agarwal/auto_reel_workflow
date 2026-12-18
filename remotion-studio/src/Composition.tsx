import React from "react";
import { Audio } from "@remotion/media";
import { TransitionSeries, springTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { AbsoluteFill, Sequence, staticFile } from "remotion";
import { LightCaptions } from "./components/LightCaptions";
import {
  SceneAgentLoop,
  SceneBigQuestion,
  SceneCTA,
  SceneCreativeLeverage,
  SceneHook,
  SceneMeetAntigravity,
} from "./components/Scenes";

const TRANSITION_FRAMES = 15;
const SPRING_TIMING = springTiming({
  config: { damping: 200 },
  durationInFrames: TRANSITION_FRAMES,
});

export const AntigravityReel: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#F2F2EE" }}>
      <TransitionSeries>
        {/* Scene 1: 0.00s -> 5.55s (starts 0, next starts 318 = 5.30s) */}
        <TransitionSeries.Sequence durationInFrames={333}>
          <SceneHook />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={slide({ direction: "from-bottom" })}
          timing={SPRING_TIMING}
        />

        {/* Scene 2: 5.30s -> 13.05s (starts 318, next starts 768 = 12.80s) */}
        <TransitionSeries.Sequence durationInFrames={465}>
          <SceneMeetAntigravity />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={slide({ direction: "from-right" })}
          timing={SPRING_TIMING}
        />

        {/* Scene 3: 12.80s -> 21.45s (starts 768, next starts 1272 = 21.20s) */}
        <TransitionSeries.Sequence durationInFrames={519}>
          <SceneAgentLoop />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={fade()}
          timing={SPRING_TIMING}
        />

        {/* Scene 4: 21.20s -> 27.05s (starts 1272, next starts 1608 = 26.80s) */}
        <TransitionSeries.Sequence durationInFrames={351}>
          <SceneCreativeLeverage />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={slide({ direction: "from-right" })}
          timing={SPRING_TIMING}
        />

        {/* Scene 5: 26.80s -> 31.55s (starts 1608, next starts 1878 = 31.30s) */}
        <TransitionSeries.Sequence durationInFrames={285}>
          <SceneBigQuestion />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={fade()}
          timing={SPRING_TIMING}
        />

        {/* Scene 6: 31.30s -> 37.00s (starts 1878, ends 2220) */}
        <TransitionSeries.Sequence durationInFrames={342}>
          <SceneCTA />
        </TransitionSeries.Sequence>
      </TransitionSeries>

      {/* Light-theme high-contrast word-by-word captions */}
      <LightCaptions />

      {/* Subtle ambient background music bed */}
      <Audio src={staticFile("audio/bgm.wav")} volume={0.34} />

      {/* Primary narration voiceover */}
      <Sequence from={24}>
        <Audio src={staticFile("audio/voiceover.mp3")} volume={1.0} />
      </Sequence>

      {/* Curated sound effects synced to visual cuts & micro-interactions */}
      <Sequence from={156} durationInFrames={30}>
        <Audio
          src={staticFile(
            "audio/sfx/c02_tactile_clicks__01_ceramic_keycap_thock.wav",
          )}
          volume={0.4}
        />
      </Sequence>
      <Sequence from={318} durationInFrames={40}>
        <Audio
          src={staticFile(
            "audio/sfx/c01_transitions__01_silk_air_whoosh_fast.wav",
          )}
          volume={0.32}
        />
      </Sequence>
      <Sequence from={330} durationInFrames={30}>
        <Audio
          src={staticFile("audio/sfx/c03_ui_pops__01_soft_wooden_pop.wav")}
          volume={0.35}
        />
      </Sequence>
      <Sequence from={543} durationInFrames={30}>
        <Audio
          src={staticFile("audio/sfx/c01_transitions__04_clean_whip_cut.wav")}
          volume={0.28}
        />
      </Sequence>
      <Sequence from={768} durationInFrames={45}>
        <Audio
          src={staticFile(
            "audio/sfx/c01_transitions__03_frosted_glass_shimmer_swipe.wav",
          )}
          volume={0.32}
        />
      </Sequence>
      <Sequence from={966} durationInFrames={25}>
        <Audio
          src={staticFile(
            "audio/sfx/c02_tactile_clicks__02_braun_rotary_detent.wav",
          )}
          volume={0.35}
        />
      </Sequence>
      <Sequence from={1122} durationInFrames={40}>
        <Audio
          src={staticFile(
            "audio/sfx/c04_data_ticks__03_code_spotlight_glide.wav",
          )}
          volume={0.34}
        />
      </Sequence>
      <Sequence from={1206} durationInFrames={30}>
        <Audio
          src={staticFile(
            "audio/sfx/c02_tactile_clicks__03_split_flap_double_clack.wav",
          )}
          volume={0.38}
        />
      </Sequence>
      <Sequence from={1212} durationInFrames={60}>
        <Audio
          src={staticFile(
            "audio/sfx/c05_payoff_chimes__03_emerald_success_spark.wav",
          )}
          volume={0.32}
        />
      </Sequence>
      <Sequence from={1272} durationInFrames={40}>
        <Audio
          src={staticFile("audio/sfx/c01_transitions__02_warm_paper_glide.wav")}
          volume={0.32}
        />
      </Sequence>
      <Sequence from={1608} durationInFrames={60}>
        <Audio
          src={staticFile(
            "audio/sfx/c06_subtle_impacts__01_clean_keynote_sub_hit.wav",
          )}
          volume={0.36}
        />
      </Sequence>
      <Sequence from={1878} durationInFrames={70}>
        <Audio
          src={staticFile("audio/sfx/c05_payoff_chimes__04_minimal_bell_ping.wav")}
          volume={0.32}
        />
      </Sequence>
    </AbsoluteFill>
  );
};
