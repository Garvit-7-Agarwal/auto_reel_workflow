import { loadFont as loadIBMPlexMono } from "@remotion/google-fonts/IBMPlexMono";
import { loadFont as loadInstrumentSerif } from "@remotion/google-fonts/InstrumentSerif";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { loadFont as loadSpaceGrotesk } from "@remotion/google-fonts/SpaceGrotesk";

const inter = loadInter("normal", {
  weights: ["400", "500", "600", "700", "800", "900"],
  subsets: ["latin"],
});

const jetbrainsMono = loadJetBrainsMono("normal", {
  weights: ["500", "600", "700"],
  subsets: ["latin"],
});

const ibmPlexMono = loadIBMPlexMono("normal", {
  weights: ["500", "600"],
  subsets: ["latin"],
});

const spaceGrotesk = loadSpaceGrotesk("normal", {
  weights: ["600", "700"],
  subsets: ["latin"],
});

const instrumentSerif = loadInstrumentSerif("normal", {
  weights: ["400"],
  subsets: ["latin"],
});

export const FONT_DISPLAY = inter.fontFamily;
export const FONT_CODE = jetbrainsMono.fontFamily;
export const FONT_MONO = ibmPlexMono.fontFamily;
export const FONT_ZINE = spaceGrotesk.fontFamily;
export const FONT_EDITORIAL = instrumentSerif.fontFamily;

export const pickDisplayFont = (fontStyle?: string): string => {
  if (fontStyle === "serif") return FONT_EDITORIAL;
  if (fontStyle === "display") return FONT_ZINE;
  return FONT_DISPLAY;
};
