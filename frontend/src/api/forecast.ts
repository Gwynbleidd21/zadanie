import { getJson } from "./client";

export type Units = "metric" | "imperial";

/** Mirrors the backend `ForecastDay` model (GET /forecast). */
export type ForecastDay = {
  /** Calendar date in the city's own timezone, `YYYY-MM-DD`. */
  date: string;
  weather_code: number | null;
  description: string;
  temp_max: number | null;
  temp_min: number | null;
  precipitation_probability: number | null;
};

/** Mirrors the backend `Forecast` model (GET /forecast). */
export type Forecast = {
  city: string;
  country: string;
  latitude: number;
  longitude: number;
  timezone: string;
  units: Units;
  days: ForecastDay[];
};

export const FORECAST_DAYS = 10;

export function fetchForecast(
  city: string,
  { days = FORECAST_DAYS, units = "metric", signal }: { days?: number; units?: Units; signal?: AbortSignal } = {},
): Promise<Forecast> {
  return getJson<Forecast>("/forecast", { city, days, units }, signal);
}
