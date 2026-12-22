import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { C, accentOf } from "./tokens";
import { Hud } from "./Hud";
import { Caption, type CaptionPhrase } from "./Caption";
import { SCENES } from "./scenes";

const { fontFamily: INTER } = loadInter("normal", {
  weights: ["600", "700", "800"],
  subsets: ["latin"],
});

export const AutopilotReel: React.FC<{ manifest: any }> = ({ manifest }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;

  if (!manifest || !manifest.beats?.length) {
    return (
      <AbsoluteFill
        style={{
          background: C.bg_base,
          color: C.text_hi,
          alignItems: "center",
          justifyContent: "center",
          fontFamily: INTER,
          fontSize: 40,
        }}
      >
        AutopilotReel — awaiting manifest
      </AbsoluteFill>
    );
  }

  const beats: any[] = manifest.beats;
  const chunks: any[] = beats.flatMap((b) =>
    b.chunks.map((c: any) => ({ ...c, beat: b })),
  );

  let cur = chunks[0];
  for (const c of chunks) {
    if (c.start_s <= t) cur = c;
  }

  // Bilingual phrase lookup (exact word-level timestamps from Whisper + audio alignment)
  const phrases: CaptionPhrase[] = manifest.captions_bilingual ?? [];
  let activePhrase: CaptionPhrase | null = null;
  for (const p of phrases) {
    if (t >= p.start_s - 0.02 && t <= p.end_s + 0.14) {
      activePhrase = p;
    }
  }
  // Fallback to chunk only if captions_bilingual is absent
  if (!activePhrase && phrases.length === 0 && cur && t <= cur.end_s + 0.14) {
    activePhrase = {
      id: cur.id,
      hinglish: cur.caption,
      english: cur.english ?? "",
      keywords: cur.keywords ?? [],
      start_s: cur.start_s,
      end_s: cur.end_s,
    };
  }

  const beat = cur.beat;
  const accent = accentOf(beat.palette ?? "mint");
  const chunkStart: Record<string, number> = Object.fromEntries(
    chunks.map((c) => [c.id, c.start_s]),
  );
  const total = manifest.meta.target_duration_s ?? 77;
  const phases = [
    "hook",
    "naive",
    "analogy",
    "mechanism",
    "formula",
    "keywords",
    "cta",
  ];
  const phaseIdx = Math.max(0, phases.indexOf(beat.phase));

  const phaseSpan = (p: string): [number, number] => {
    const bs = beats.filter((b) => b.phase === p).flatMap((b) => b.chunks);
    return [bs[0]?.start_s ?? 0, bs[bs.length - 1]?.end_s ?? total];
  };

  const prog = phases.map((p, i) => {
    const [a, b] = phaseSpan(p);
    if (i < phaseIdx) return 1;
    if (i > phaseIdx) return 0;
    return Math.min(1, Math.max(0, (t - a) / Math.max(0.01, b - a)));
  });

  // Light up mnemonic chips cleanly as each concept is introduced
  const activeChipsCount =
    phaseIdx > 3
      ? 3
      : phaseIdx === 3
        ? cur.id === "c17"
          ? 3
          : cur.id === "c15" || cur.id === "c16"
            ? 2
            : 1
        : 0;

  // Context-aware smooth transition timings (snappier on hook/hero hits, smoother on analogies/diagrams)
  const transitionFor = (sceneType: string): { enterS: number; exitS: number } => {
    if (sceneType === "hero_word" || sceneType === "hook_number") {
      return { enterS: 0.2, exitS: 0.18 };
    }
    if (sceneType === "term_tag") {
      return { enterS: 0.22, exitS: 0.22 };
    }
    if (sceneType === "analogy_illustration" || sceneType === "hash_ring") {
      return { enterS: 0.36, exitS: 0.3 };
    }
    return { enterS: 0.28, exitS: 0.24 };
  };

  return (
    <AbsoluteFill
      style={{
        background: C.bg_base,
        fontFamily: INTER,
        overflow: "hidden",
      }}
    >
      {/* Subtle radial glow behind hero zone */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(640px at 50% 42%, ${accent}20, transparent 70%)`,
        }}
      />

      {/* Red problem tint */}
      {beat.palette === "red" && (
        <AbsoluteFill style={{ background: `${C.red}12` }} />
      )}

      {/* Subtle architectural dot grid for depth */}
      <AbsoluteFill
        style={{
          backgroundImage: `radial-gradient(rgba(255,255,255,0.035) 1px, transparent 1px)`,
          backgroundSize: "36px 36px",
          pointerEvents: "none",
        }}
      />

      {/* Active scenes with smooth context-aware enter/exit fades */}
      {beats.flatMap((b) =>
        b.scenes.map((s: any, i: number) => {
          const a = chunkStart[s.at_chunk] ?? 0;
          const endChunk = s.until_chunk
            ? chunks.find((c) => c.id === s.until_chunk)
            : b.chunks[b.chunks.length - 1];
          const e = endChunk?.end_s ?? total;
          const { enterS, exitS } = transitionFor(s.type);
          const lastChunkId = chunks[chunks.length - 1]?.id;
          const isFinalScene = Boolean(lastChunkId && s.until_chunk === lastChunkId);

          if (t < a - 0.02 || (!isFinalScene && t > e + exitS)) return null;
          const Comp = SCENES[s.type];
          if (!Comp) return null;

          // Keep frame 0 instantly visible for strong hook
          const sceneEnter =
            s.at_chunk === "c1"
              ? 1
              : interpolate(t, [a, a + enterS], [0, 1], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                  easing: Easing.bezier(0.22, 1, 0.36, 1),
                });
          const sceneExit = isFinalScene
            ? 1
            : interpolate(t, [e - 0.04, e + exitS], [1, 0], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
                easing: Easing.bezier(0.4, 0, 1, 1),
              });
          const sceneOpacity = Math.min(sceneEnter, sceneExit);
          const sceneScale =
            s.type === "hero_word" || s.type === "hook_number"
              ? 1
              : 0.985 + 0.015 * sceneEnter;

          return (
            <div
              key={`${b.id}-${i}`}
              style={{
                position: "absolute",
                inset: 0,
                opacity: sceneOpacity,
                transform: `scale(${sceneScale})`,
                transformOrigin: "540px 800px",
              }}
            >
              <Comp
                t={Math.max(0, t - a)}
                dur={Math.max(0.2, e - a)}
                props={s.props ?? {}}
                cues={s.cues ?? []}
                chunkStart={chunkStart}
                now={t}
                accent={accent}
              />
            </div>
          );
        }),
      )}

      <Hud
        series={manifest.meta.series_label}
        category={manifest.meta.category_label ?? "SYSTEM DESIGN"}
        ep={manifest.meta.episode}
        progress={prog}
        pill={beat.stage_pill}
        chips={manifest.topic.mnemonic_chips ?? []}
        activeChipsCount={activeChipsCount}
      />

      <Caption phrase={activePhrase} t={t} />
    </AbsoluteFill>
  );
};
