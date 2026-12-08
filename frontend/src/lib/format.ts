import type { Units } from "../api/forecast";

/**
 * Formats a `YYYY-MM-DD` calendar date. It is parsed and printed in UTC so the browser's own timezone
 * cannot shift it to the previous or next day.
 */
export function formatForecastDate(isoDate: string): { weekday: string; date: string } {
  const date = new Date(`${isoDate}T00:00:00Z`);
  return {
    weekday: date.toLocaleDateString(undefined, { weekday: "short", timeZone: "UTC" }),
    date: date.toLocaleDateString(undefined, { day: "numeric", month: "short", timeZone: "UTC" }),
  };
}

export function formatTemperature(value: number | null, units: Units): string {
  if (value === null) return "–";
  return `${Math.round(value)}°${units === "imperial" ? "F" : "C"}`;
}
