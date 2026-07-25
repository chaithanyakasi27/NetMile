"use client";
import { useTheme } from "./ThemeProvider";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  const isLight = theme === "light";

  return (
    <button
      onClick={toggle}
      aria-label="Toggle light / dark theme"
      className="flex items-center gap-2 text-xs font-medium text-white/50 hover:text-white"
    >
      <span className="hidden sm:inline">{isLight ? "Light" : "Dark"}</span>
      <span
        className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
          isLight ? "bg-ink-700" : "bg-amber/80"
        }`}
      >
        <span
          className={`inline-block h-4.5 w-4.5 h-[18px] w-[18px] transform rounded-full bg-white shadow transition-transform ${
            isLight ? "translate-x-1" : "translate-x-6"
          }`}
        />
      </span>
    </button>
  );
}
