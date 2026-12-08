import { CalendarDaysIcon, DropletsIcon, RefreshCwIcon } from "lucide-react";
import { useEffect, useRef } from "react";
import { ApiError } from "../api/client";
import { FORECAST_DAYS, type Forecast, type ForecastDay } from "../api/forecast";
import { useForecast } from "../hooks/useForecast";
import { formatForecastDate, formatTemperature } from "../lib/format";
import { iconForWeatherCode } from "../lib/weatherCode";

export const FORECAST_PANEL_ID = "forecast-panel";

type ForecastPanelProps = {
  /** City query, e.g. `Prague,CZ`. */
  city: string;
};

const ForecastPanel = ({ city }: ForecastPanelProps) => {
  const state = useForecast(city);
  const sectionRef = useRef<HTMLElement>(null);

  // Bring the panel into view when a (new) city is selected; the cards above can push it below the fold.
  useEffect(() => {
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    sectionRef.current?.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "nearest" });
  }, [city]);

  const title = state.status === "success" ? `${state.forecast.city}, ${state.forecast.country}` : city;

  return (
    <section
      id={FORECAST_PANEL_ID}
      ref={sectionRef}
      aria-labelledby="forecast-heading"
      className="mx-auto max-w-7xl mt-8 bg-white rounded-xl shadow-lg overflow-hidden"
    >
      <div className="bg-gradient-to-r from-blue-500 to-blue-600 px-6 py-4">
        <h2 id="forecast-heading" className="flex items-center gap-2 text-xl font-bold text-white">
          <CalendarDaysIcon aria-hidden="true" className="w-5 h-5" />
          {FORECAST_DAYS}-day forecast · {title}
        </h2>
      </div>

      <div className="p-4 sm:p-6" aria-live="polite" aria-busy={state.status === "loading"}>
        {state.status === "loading" && <ForecastSkeleton />}
        {state.status === "error" && <ForecastError error={state.error} onRetry={state.retry} />}
        {state.status === "success" && <ForecastList forecast={state.forecast} />}
      </div>
    </section>
  );
};

const ForecastList = ({ forecast }: { forecast: Forecast }) => {
  // Shared scale for the temperature bars, so days can be compared at a glance.
  const temps = forecast.days.flatMap((day) => [day.temp_min, day.temp_max]).filter((t) => t !== null);
  const scale = temps.length > 0 ? { min: Math.min(...temps), max: Math.max(...temps) } : { min: 0, max: 1 };

  return (
    <ol className="divide-y divide-gray-100">
      {forecast.days.map((day, index) => (
        <ForecastRow key={day.date} day={day} isToday={index === 0} units={forecast.units} scale={scale} />
      ))}
    </ol>
  );
};

type ForecastRowProps = {
  day: ForecastDay;
  isToday: boolean;
  units: Forecast["units"];
  scale: { min: number; max: number };
};

const ForecastRow = ({ day, isToday, units, scale }: ForecastRowProps) => {
  const Icon = iconForWeatherCode(day.weather_code);
  const { weekday, date } = formatForecastDate(day.date);

  return (
    <li className="grid grid-cols-[5.5rem_2rem_1fr_auto] sm:grid-cols-[6.5rem_2rem_1fr_4rem_minmax(8rem,14rem)] items-center gap-x-3 py-3">
      <div>
        <div className="font-semibold text-gray-900">{isToday ? "Today" : weekday}</div>
        <time dateTime={day.date} className="text-sm text-gray-600">
          {date}
        </time>
      </div>

      <Icon aria-hidden="true" className="w-7 h-7 text-blue-600" />

      <span className="text-gray-800 capitalize">{day.description}</span>

      <span className="hidden sm:flex items-center gap-1 text-sm text-blue-700 justify-end">
        {day.precipitation_probability !== null && (
          <>
            <DropletsIcon aria-hidden="true" className="w-4 h-4" />
            <span className="sr-only">Chance of precipitation </span>
            {day.precipitation_probability}%
          </>
        )}
      </span>

      <div className="flex items-center justify-end gap-2 text-sm tabular-nums">
        <span className="text-gray-600">
          <span className="sr-only">Low </span>
          {formatTemperature(day.temp_min, units)}
        </span>
        <TemperatureBar min={day.temp_min} max={day.temp_max} scale={scale} />
        <span className="font-semibold text-gray-900">
          <span className="sr-only">High </span>
          {formatTemperature(day.temp_max, units)}
        </span>
      </div>
    </li>
  );
};

type TemperatureBarProps = { min: number | null; max: number | null; scale: { min: number; max: number } };

const TemperatureBar = ({ min, max, scale }: TemperatureBarProps) => {
  const range = scale.max - scale.min || 1;
  const left = min === null ? 0 : ((min - scale.min) / range) * 100;
  const right = max === null ? 100 : ((max - scale.min) / range) * 100;

  return (
    <div aria-hidden="true" className="relative hidden sm:block h-1.5 w-20 rounded-full bg-gray-100">
      <div
        className="absolute h-full rounded-full bg-gradient-to-r from-sky-400 to-orange-400"
        style={{ left: `${left}%`, width: `${Math.max(right - left, 2)}%` }}
      />
    </div>
  );
};

const ForecastSkeleton = () => (
  <div role="status">
    <span className="sr-only">Loading forecast…</span>
    <ul aria-hidden="true" className="divide-y divide-gray-100">
      {Array.from({ length: FORECAST_DAYS }, (_, index) => (
        <li key={index} className="flex items-center gap-3 py-3 animate-pulse">
          <div className="h-9 w-20 rounded bg-gray-100" />
          <div className="h-7 w-7 rounded-full bg-gray-100" />
          <div className="h-4 flex-1 rounded bg-gray-100" />
          <div className="h-4 w-28 rounded bg-gray-100" />
        </li>
      ))}
    </ul>
  </div>
);

const ForecastError = ({ error, onRetry }: { error: unknown; onRetry: () => void }) => {
  const message =
    error instanceof ApiError && error.status === 404
      ? "We couldn't find this city."
      : "The forecast is unavailable right now. Please try again.";

  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-red-800">
      <p>{message}</p>
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-2 rounded-md bg-white px-3 py-1.5 text-sm font-medium text-red-800 border border-red-200 hover:bg-red-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-700"
      >
        <RefreshCwIcon aria-hidden="true" className="w-4 h-4" />
        Try again
      </button>
    </div>
  );
};

export default ForecastPanel;
