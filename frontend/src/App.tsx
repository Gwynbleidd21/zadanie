import { useState } from "react";
import ForecastPanel from "./components/ForecastPanel";
import WeatherCard from "./components/WeatherCard";

const CITIES = ["Prague,CZ", "Barcelona,ES", "Banff,CA", "Dubai,AE"];

function App() {
  const [selectedCity, setSelectedCity] = useState<string | null>(null);

  const toggleCity = (city: string) => setSelectedCity((current) => (current === city ? null : city));

  return (
    <main className="min-h-screen bg-gray-100 w-full py-8 px-4">
      <h1 className="sr-only">Weather dashboard</h1>
      <div className="mx-auto max-w-7xl grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-x-2 gap-y-4">
        {CITIES.map((city) => (
          <WeatherCard
            key={city}
            city={city}
            isSelected={city === selectedCity}
            onSelect={() => toggleCity(city)}
          />
        ))}
      </div>
      {selectedCity && <ForecastPanel key={selectedCity} city={selectedCity} />}
    </main>
  );
}

export default App;
