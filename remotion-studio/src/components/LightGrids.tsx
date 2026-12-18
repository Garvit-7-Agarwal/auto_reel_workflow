import React from "react";
import { AbsoluteFill } from "remotion";

export const SwissLimestoneGrid: React.FC<{ children?: React.ReactNode }> = ({
  children,
}) => (
  <AbsoluteFill
    style={{
      backgroundColor: "#F2F2EE",
      backgroundImage: `
        linear-gradient(to right, rgba(17, 17, 17, 0.075) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(17, 17, 17, 0.075) 1px, transparent 1px)
      `,
      backgroundSize: "120px 120px",
    }}
  >
    {children}
  </AbsoluteFill>
);

export const VercelBlueprintGrid: React.FC<{ children?: React.ReactNode }> = ({
  children,
}) => (
  <AbsoluteFill
    style={{
      backgroundColor: "#FAFAFA",
      backgroundImage: `
        radial-gradient(circle at 0 0, #C8C8D0 1.6px, transparent 1.6px),
        linear-gradient(to right, rgba(9, 9, 11, 0.04) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(9, 9, 11, 0.04) 1px, transparent 1px)
      `,
      backgroundSize: "72px 72px",
    }}
  >
    {children}
  </AbsoluteFill>
);

export const IndigoDotMatrixGrid: React.FC<{ children?: React.ReactNode }> = ({
  children,
}) => (
  <AbsoluteFill
    style={{
      backgroundColor: "#F4F5FB",
      backgroundImage: `radial-gradient(#C7CEEA 1.6px, transparent 1.6px)`,
      backgroundSize: "32px 32px",
    }}
  >
    {children}
  </AbsoluteFill>
);

export const BraunOrangeGrid: React.FC<{ children?: React.ReactNode }> = ({
  children,
}) => (
  <AbsoluteFill
    style={{
      backgroundColor: "#F3F4F7",
      backgroundImage: `
        linear-gradient(to right, rgba(17, 21, 28, 0.065) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(17, 21, 28, 0.065) 1px, transparent 1px),
        linear-gradient(to right, rgba(17, 21, 28, 0.025) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(17, 21, 28, 0.025) 1px, transparent 1px)
      `,
      backgroundSize: "96px 96px, 96px 96px, 24px 24px, 24px 24px",
    }}
  >
    {children}
  </AbsoluteFill>
);

export const FloatingCard: React.FC<{
  width: number;
  height?: number;
  borderRadius?: number;
  shadow?: string;
  scale?: number;
  translateY?: number;
  opacity?: number;
  padding?: number;
  backgroundColor?: string;
  showBorder?: boolean;
  children: React.ReactNode;
}> = ({
  width,
  height,
  borderRadius = 28,
  shadow = "0 28px 64px rgba(9, 9, 11, 0.08)",
  scale = 1,
  translateY = 0,
  opacity = 1,
  padding = 0,
  backgroundColor = "#FFFFFF",
  showBorder = true,
  children,
}) => (
  <div
    style={{
      width,
      height,
      borderRadius,
      backgroundColor,
      boxShadow: shadow,
      overflow: "hidden",
      padding,
      opacity,
      scale: `${scale}`,
      translate: `0px ${translateY}px`,
      border: showBorder ? "1px solid rgba(17, 21, 28, 0.06)" : "none",
    }}
  >
    {children}
  </div>
);
