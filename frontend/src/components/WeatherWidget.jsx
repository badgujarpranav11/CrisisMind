import './WeatherWidget.css'

function WeatherWidget({ weather }) {
  if (!weather) return null

  const alertTone = String(weather.alert || '').toLowerCase().includes('red')
    ? 'critical'
    : (String(weather.alert || '').toLowerCase().includes('orange') ? 'high' : 'low')

  return (
    <section className={`weather-widget ${alertTone}`} aria-labelledby="weather-title">
      <div className="weather-heading">
        <div><p className="eyebrow">WEATHER INTELLIGENCE</p><h3 id="weather-title">Current Conditions</h3></div>
        <span>{weather.alert}</span>
      </div>
      <div className="weather-main"><span aria-hidden="true">☁</span><strong>{weather.weather}</strong><b>{weather.temperature}°C</b></div>
      <div className="weather-metrics"><span>Humidity <b>{weather.humidity}%</b></span><span>Wind <b>{weather.wind_speed} km/h</b></span><span>Rainfall <b>{weather.rainfall} mm</b></span></div>
    </section>
  )
}

export default WeatherWidget
