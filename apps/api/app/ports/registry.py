from functools import lru_cache

from app.core.config import AdapterMode, get_settings
from app.ports.adapters import live, mock

_ADAPTERS = {
    "inference": (mock.FixtureInference, live.ModelInference),
    "description": (mock.TemplateDescription, live.VlmDescription),
    "consist": (mock.SeedConsist, live.FoisIcmsConsist),
    "train_running": (mock.TimetableTrainRunning, live.NtesTrainRunning),
    "notifier": (mock.ConsoleNotifier, live.PushSmsNotifier),
    "maintenance_sink": (mock.LocalMaintenanceSink, live.CrisMaintenanceSink),
}


@lru_cache
def get_adapter(port: str):
    mode = get_settings().adapter_modes()[port]
    mock_cls, live_cls = _ADAPTERS[port]
    return (live_cls if mode == AdapterMode.live else mock_cls)()
