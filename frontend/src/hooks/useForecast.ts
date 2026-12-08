import { useCallback, useEffect, useState } from "react";
import { fetchForecast, type Forecast } from "../api/forecast";

export type ForecastState =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "success"; forecast: Forecast };

type Settled = { key: string } & ({ forecast: Forecast } | { error: unknown });

/**
 * Loads the daily forecast for a city. Stale responses are ignored and in-flight requests are aborted
 * when the city changes or the component unmounts.
 */
export function useForecast(city: string): ForecastState & { retry: () => void } {
  const [attempt, setAttempt] = useState(0);
  const [settled, setSettled] = useState<Settled | null>(null);
  const requestKey = `${city}#${attempt}`;

  useEffect(() => {
    const controller = new AbortController();
    fetchForecast(city, { signal: controller.signal })
      .then((forecast) => setSettled({ key: requestKey, forecast }))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setSettled({ key: requestKey, error });
      });
    return () => controller.abort();
  }, [city, requestKey]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  // Anything settled for a previous city/attempt counts as still loading the current one.
  if (settled?.key !== requestKey) return { status: "loading", retry };
  if ("error" in settled) return { status: "error", error: settled.error, retry };
  return { status: "success", forecast: settled.forecast, retry };
}
