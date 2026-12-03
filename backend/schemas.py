from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Etat = Literal["collecte_en_cours", "enrichissement_en_cours", "termine", "meteo_indisponible", "erreur"]


class CreationSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    rayon_km: float = Field(default=10, gt=0, le=500)


class Snapshot(BaseModel):
    id: str
    state: Etat
    collected_at: str
    enriched_at: str = ""
    weather_hours: list[str]
    rayon_km: float
    velib_count: int
    located_count: int
    matched_count: int
    unmatched_count: int
    weather_count: int
    weather_located_count: int
    message: str
    weather_error_code: str | None = None
    weather_http_status: int | None = None
    weather_gateway_code: str | None = None
    weather_scope: Literal['national', 'postes_locaux'] | None = None
    csv_url: str
    map_url: str


class Travail(BaseModel):
    id: str
    state: Etat
    snapshot_id: str | None = None
    message: str


class Mesures(BaseModel):
    temperature_c: float | None = None
    humidite_pct: float | None = None
    vent_kmh: float | None = None
    precipitations_mm: float | None = None


class PosteMeteo(Mesures):
    id: str
    lat: float
    lon: float
    observed_at: str


class Borne(Mesures):
    stationcode: str
    name: str
    velib_lat: float
    velib_lon: float
    numbikesavailable: int | None
    collected_at: str
    meteo_statut: str
    meteo_station_id: str | None
    meteo_station_nom: str | None
    distance_km: float | None
    validity_time: str | None


class Couches(BaseModel):
    snapshot_id: str
    velib: list[Borne]
    meteo: list[PosteMeteo]


class GroupePluie(BaseModel):
    label: str
    station_count: int
    empty_count: int
    empty_share_pct: float | None


class TrancheTemperature(BaseModel):
    label: str
    station_count: int
    mean_bikes: float | None


class PointCapacite(BaseModel):
    stationcode: str
    name: str
    capacity: int
    numbikesavailable: int


class PointTemperature(PointCapacite):
    temperature_c: float
    fill_rate_pct: float
    meteo_station_id: str
    meteo_station_nom: str


class Statistiques(BaseModel):
    snapshot_id: str
    collected_at: str
    enriched_at: str
    station_count: int
    known_availability_count: int
    unknown_availability_count: int
    available_bikes: int | None
    empty_count: int
    empty_share_pct: float | None
    weather_matched_count: int
    rain_groups: list[GroupePluie]
    temperature_bins: list[TrancheTemperature]
    capacity_points: list[PointCapacite]
    temperature_points: list[PointTemperature]
    temperature_weather_station_count: int
