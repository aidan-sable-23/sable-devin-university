import { useEffect, useState } from "react";

export type Theme = "system" | "light" | "dark";

const KEY = "taskboard-theme";

function stored(): Theme {
  const value = window.localStorage.getItem(KEY);
  return value === "light" || value === "dark" ? value : "system";
}

/** Put the saved choice on <html>; "system" removes it so the CSS follows prefers-color-scheme. */
export function applyTheme(theme: Theme = stored()): void {
  if (theme === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
}

/** Chooses between the system setting, light and dark; the choice is remembered in this browser. */
export function ThemeToggle({ className = "" }: { className?: string }) {
  const [theme, setTheme] = useState<Theme>(stored);

  useEffect(() => {
    if (theme === "system") window.localStorage.removeItem(KEY);
    else window.localStorage.setItem(KEY, theme);
    applyTheme(theme);
  }, [theme]);

  return (
    <select
      id="theme"
      className={`theme ${className}`.trim()}
      aria-label="Theme"
      value={theme}
      onChange={(e) => setTheme(e.target.value as Theme)}
    >
      <option value="system">System theme</option>
      <option value="light">Light</option>
      <option value="dark">Dark</option>
    </select>
  );
}
