"use client";
import { useTheme } from "@/lib/theme";
import Icon from "./Icons";

/** One click flips light/dark. System / text size live in Settings > Appearance. */
export default function ThemeToggle() {
  const { resolved, toggle } = useTheme();
  const dark = resolved === "dark";
  return (
    <button className="iconbtn" onClick={toggle} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} title={dark ? "Light theme" : "Dark theme"}>
      <Icon name={dark ? "sun" : "moon"} />
    </button>
  );
}
