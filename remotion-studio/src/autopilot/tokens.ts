// Design tokens sourced from reels-autopilot/references/design_tokens.json
export const T = {
  canvas: { w: 1080, h: 1920, fps: 60 },
  color: {
    bg_base: "#030505",
    bg_panel: "#0A100D",
    bg_panel_alt: "#0B1611",
    stroke_idle: "#1E2A25",
    stroke_dim: "#2A3530",
    mint: "#30C090",
    mint_bright: "#48E0B0",
    emerald: "#309078",
    cyan: "#48C0D8",
    amber: "#F0A830",
    amber_warm_scene: "#D8A860",
    orange: "#F07830",
    red: "#F06048",
    green_ok: "#3DDC84",
    indigo_store: "#5B7CFA",
    violet_turn: "#9B7BFF",
    text_hi: "#F2F2F2",
    text_mid: "#B8C2BD",
    text_dim: "#5E6662",
    caption_upcoming: "#666B68",
  },
  hud: {
    margin_x: 110,
    series_baseline_y: 267,
    progress_bar: { y: 300, h: 5, gap: 6 },
    stage_pill: { y: 326, h: 48, radius: 24 },
    mnemonic_chips: { y: 400, h: 50 },
  },
  caption: {
    size_px: 52,
    line_height: 1.18,
    y_center_px: 1270,
    stroke: "0 3px 16px rgba(0,0,0,0.88)",
  },
} as const;

export const C = T.color;

export const accentOf = (p?: string): string =>
  (
    {
      mint: C.mint,
      red: C.red,
      amber: C.amber,
      indigo: C.violet_turn,
    } as Record<string, string>
  )[p ?? "mint"] ?? C.mint;
