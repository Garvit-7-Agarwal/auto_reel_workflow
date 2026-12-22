import type { CalculateMetadataFunction } from "remotion";
import { Composition } from "remotion";
import { AntigravityReel } from "./Composition";
import {
  DynamicBrandReel,
  type DynamicReelProps,
} from "./DynamicBrandReel";
import { AutopilotReel } from "./autopilot/AutopilotReel";

const DEFAULT_DYNAMIC_PROPS: DynamicReelProps = {
  fps: 60,
  width: 1080,
  height: 1920,
  durationInFrames: 300,
  transitionFrames: 14,
  leadInFrames: 21,
  voiceoverCutoffMs: 4500,
  topicKey: "sample",
  title: "Sample AI Topic",
  hook: "Discover what is new in AI.",
  sourceDomain: "huggingface.co",
  theme: {
    id: "clean_light_architectural_grid",
    mode: "light",
    bg: "#FAFAFA",
    gridStyle: "blueprint",
    gridColor: "rgba(9, 9, 11, 0.045)",
    dotColor: "#C8C8D0",
    textPrimary: "#09090B",
    textSecondary: "#71717A",
    accent: "#0055FF",
    cardBg: "#FFFFFF",
    captionBg: "rgba(255, 255, 255, 0.92)",
    captionText: "#11151C",
  },
  voiceoverSrc: "",
  bgmSrc: "",
  sfxEvents: [],
  captions: [],
  scenes: [
    {
      sceneNumber: 1,
      durationFrames: 300,
      layout: "kinetic_hook",
      headline: "Sample AI Hook",
      sublabel: "AI UPDATES",
      narrationSegment: "",
      visualNote: "",
      mediaSrc: "",
      diagramNodes: ["Input", "Process", "Output"],
      codeLines: ["const ai = true;"],
    },
  ],
};

const calculateDynamicMetadata: CalculateMetadataFunction<
  Record<string, unknown>
> = ({ props }) => {
  const typed = props as unknown as DynamicReelProps;
  return {
    durationInFrames: Math.max(60, typed.durationInFrames || 300),
    fps: typed.fps || 60,
    width: typed.width || 1080,
    height: typed.height || 1920,
  };
};

const calculateAutopilotMetadata: CalculateMetadataFunction<
  Record<string, unknown>
> = ({ props }) => {
  const m = (props as { manifest?: { meta?: { target_duration_s?: number } } })
    .manifest;
  return {
    durationInFrames: Math.ceil((m?.meta?.target_duration_s ?? 70) * 60),
    fps: 60,
    width: 1080,
    height: 1920,
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="AntigravityReel"
        component={AntigravityReel}
        durationInFrames={2220}
        fps={60}
        width={1080}
        height={1920}
      />
      <Composition
        id="DynamicBrandReel"
        component={DynamicBrandReel as unknown as React.ComponentType<Record<string, unknown>>}
        durationInFrames={300}
        fps={60}
        width={1080}
        height={1920}
        defaultProps={DEFAULT_DYNAMIC_PROPS as unknown as Record<string, unknown>}
        calculateMetadata={calculateDynamicMetadata}
      />
      <Composition
        id="AutopilotReel"
        component={AutopilotReel as unknown as React.ComponentType<Record<string, unknown>>}
        durationInFrames={4200}
        fps={60}
        width={1080}
        height={1920}
        defaultProps={{ manifest: null }}
        calculateMetadata={calculateAutopilotMetadata}
      />
    </>
  );
};
