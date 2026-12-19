from dataclasses import dataclass
import os
from pathlib import Path

@dataclass(frozen=True)
class Target:
    id: str
    name: str
    kind: str
    url: str | None

# Operator-maintained catalog, never from HTTP input. Review ownership before enabling live mode.
LIVE_TARGETS = (
    Target("commerce", "NERO Commerce", "Sitio web", "https://nero-commerce.vercel.app/"),
    Target("business", "NERO Business", "API", "https://nero-business.onrender.com/api/v1/health"),
    Target("project", "NERO Project", "Sitio web", "https://nero-project-jet.vercel.app/"),
)
DEMO_TARGETS = tuple(Target(t.id, t.name, t.kind, None) for t in LIVE_TARGETS) + (
    Target("worker", "Servicio de procesamiento", "API de ejemplo", None),
)

@dataclass(frozen=True)
class Settings:
    mode: str
    interval: int
    data_dir: Path
    scheduler: bool = True

    def __post_init__(self):
        if self.mode not in ("demo", "live"):
            raise ValueError("NERO_MODE must be demo or live")
        if not 300 <= self.interval <= 3600:
            raise ValueError("NERO_INTERVAL_SECONDS must be between 300 and 3600")

    @property
    def targets(self):
        return DEMO_TARGETS if self.mode == "demo" else LIVE_TARGETS

    @property
    def db_path(self):
        return self.data_dir / f"sentinel-{self.mode}.sqlite3"

    @classmethod
    def from_env(cls):
        return cls(os.getenv("NERO_MODE", "demo"), int(os.getenv("NERO_INTERVAL_SECONDS", "300")),
                   Path(os.getenv("NERO_DATA_DIR", "data")).resolve())
