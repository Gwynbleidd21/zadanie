import {
  CircleHelpIcon,
  CloudDrizzleIcon,
  CloudFogIcon,
  CloudIcon,
  CloudLightningIcon,
  CloudRainIcon,
  CloudSnowIcon,
  CloudSunIcon,
  SunIcon,
  type LucideIcon,
} from "lucide-react";

/** Picks an icon for a WMO weather code (as returned by the forecast endpoint). */
export function iconForWeatherCode(code: number | null): LucideIcon {
  if (code === null) return CircleHelpIcon;
  if (code === 0) return SunIcon;
  if (code <= 2) return CloudSunIcon;
  if (code === 3) return CloudIcon;
  if (code === 45 || code === 48) return CloudFogIcon;
  if (code >= 51 && code <= 57) return CloudDrizzleIcon;
  if ((code >= 61 && code <= 67) || (code >= 80 && code <= 82)) return CloudRainIcon;
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return CloudSnowIcon;
  if (code >= 95) return CloudLightningIcon;
  return CircleHelpIcon;
}
