"""Live adapters — placeholders until real integrations exist. Each must pass the same
contract tests as its mock counterpart before it is enabled."""


class _NotYetIntegrated:
    port = "unknown"

    def __init__(self) -> None:
        raise NotImplementedError(
            f"Live adapter for '{self.port}' is not implemented yet. "
            f"Set RAILSIGHT_{self.port.upper()}=mock."
        )


class ModelInference(_NotYetIntegrated):
    port = "inference"


class VlmDescription(_NotYetIntegrated):
    port = "description"


class FoisIcmsConsist(_NotYetIntegrated):
    port = "consist"


class NtesTrainRunning(_NotYetIntegrated):
    port = "train_running"


class PushSmsNotifier(_NotYetIntegrated):
    port = "notifier"


class CrisMaintenanceSink(_NotYetIntegrated):
    port = "maintenance_sink"
