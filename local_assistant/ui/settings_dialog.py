"""Settings editor. Inference and research preferences are saved, not executed."""

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from local_assistant.core.settings import Settings


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Local Assistant settings")
        self.resize(720, 650)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Model preferences apply when you load the model. Web research is a later phase. No model or website "
            "is opened by saving these settings."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        panel = QWidget()
        form = QFormLayout(panel)
        scroll.setWidget(panel)
        layout.addWidget(scroll, 1)
        self.connection = self._combo(form, "Connection", ("managed", "existing-local"),
                                      settings.connection_mode)
        self.port = self._spin(form, "Existing local server port", 1, 65535, settings.external_port)
        self.model = self._path(form, "GGUF model", settings.model_path, "GGUF (*.gguf)")
        self.projector = self._path(
            form, "Projector override (blank = auto)", settings.projector_path, "GGUF (*.gguf)"
        )
        self.projector_mode = self._combo(form, "Projector mode", ("auto", "text-only"),
                                          settings.projector_mode)
        self.server = self._path(
            form, "llama-server (blank = PATH)", settings.server_path, "Executable (*.exe);;All (*)"
        )
        self.hardware = self._combo(form, "Hardware", ("cpu", "gpu", "hybrid", "auto"),
                                    settings.hardware)
        self.context = self._spin(form, "Context tokens", 512, 262144, settings.context_size)
        self.threads = self._spin(form, "CPU threads", 1, 256, settings.threads)
        self.gpu = self._spin(form, "GPU layers", 0, 999, settings.gpu_layers)
        self.idle = self._spin(form, "Idle unload (0 = never, minutes)", 0, 1440,
                               settings.idle_minutes)
        self.batch = self._spin(form, "Batch size (0 = server default)", 0, 8192,
                                settings.batch_size)
        self.ubatch = self._spin(form, "Micro batch (0 = server default)", 0, 8192,
                                 settings.micro_batch_size)
        caches = ("default", "f16", "bf16", "q8_0", "q4_0")
        self.cache_k = self._combo(form, "Key cache type", caches, settings.cache_k)
        self.cache_v = self._combo(form, "Value cache type", caches, settings.cache_v)
        self.flash = self._combo(form, "Flash attention", ("default", "on", "off", "auto"),
                                 settings.flash_attention)
        self.mmap = self._combo(form, "Memory mapping", ("default", "on", "off"),
                                settings.mmap_mode)
        self.reasoning = self._combo(form, "Reasoning", ("auto", "off", "on"), settings.reasoning)
        self.output = self._spin(form, "Maximum response tokens", 64, 16384, settings.max_output)
        self.temperature = self._decimal(form, "Temperature", 0.0, 2.0, settings.temperature)
        self.top_p = self._decimal(form, "Top P", 0.01, 1.0, settings.top_p)
        self.top_k = self._spin(form, "Top K", 0, 1000, settings.top_k)
        self.start_timeout = self._spin(form, "Startup timeout (seconds)", 15, 3600,
                                        settings.startup_timeout)
        self.response_timeout = self._spin(form, "Response read timeout (seconds)", 15, 1800,
                                           settings.response_timeout)
        note = QLabel("Existing-local uses 127.0.0.1 only. Start the server yourself; "
                      "hardware and launch settings apply only to managed servers. "
                      "The API key is requested at connection and never saved.")
        note.setWordWrap(True)
        form.addRow(note)
        self.web = self._combo(form, "Internet mode", ("offline", "automatic", "always", "deep"),
                               settings.web_mode)
        self.text_size = self._spin(form, "Text size", 9, 32, settings.text_size)
        self.advanced = QCheckBox()
        self.advanced.setChecked(settings.advanced)
        form.addRow("Advanced view preference", self.advanced)
        self.hotkey_enabled = QCheckBox()
        self.hotkey_enabled.setChecked(settings.hotkey_enabled)
        form.addRow("Enable global hotkey while running", self.hotkey_enabled)
        self.hotkey_modifier = self._combo(
            form, "Hotkey modifiers", ("Ctrl+Alt", "Ctrl+Shift", "Alt+Shift"),
            settings.hotkey_modifier
        )
        self.hotkey_key = self._combo(
            form, "Hotkey letter", tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ"), settings.hotkey_key
        )
        self.on_top = QCheckBox()
        self.on_top.setChecked(settings.always_on_top)
        form.addRow("Keep window on top", self.on_top)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _path(self, form, label, value, file_filter):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        edit = QLineEdit(value)
        edit.setMaxLength(32767)
        button = QPushButton("Browse…")

        def choose():
            selected, _ = QFileDialog.getOpenFileName(self, label, "", file_filter)
            if selected:
                edit.setText(selected)

        button.clicked.connect(choose)
        layout.addWidget(edit, 1)
        layout.addWidget(button)
        form.addRow(label, row)
        return edit

    @staticmethod
    def _combo(form, label, options, current):
        combo = QComboBox()
        combo.addItems(options)
        combo.setCurrentText(current)
        form.addRow(label, combo)
        return combo

    @staticmethod
    def _spin(form, label, minimum, maximum, value):
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        form.addRow(label, spin)
        return spin

    @staticmethod
    def _decimal(form, label, minimum, maximum, value):
        spin = QDoubleSpinBox()
        spin.setDecimals(2)
        spin.setRange(minimum, maximum)
        spin.setSingleStep(0.05)
        spin.setValue(value)
        form.addRow(label, spin)
        return spin

    def value(self) -> Settings:
        return Settings(
            model_path=self.model.text(), projector_path=self.projector.text(),
            server_path=self.server.text(), hardware=self.hardware.currentText(),
            context_size=self.context.value(), threads=self.threads.value(),
            gpu_layers=self.gpu.value(), idle_minutes=self.idle.value(),
            web_mode=self.web.currentText(), advanced=self.advanced.isChecked(),
            text_size=self.text_size.value(), always_on_top=self.on_top.isChecked(),
            connection_mode=self.connection.currentText(), external_port=self.port.value(),
            projector_mode=self.projector_mode.currentText(), batch_size=self.batch.value(),
            micro_batch_size=self.ubatch.value(), cache_k=self.cache_k.currentText(),
            cache_v=self.cache_v.currentText(), flash_attention=self.flash.currentText(),
            mmap_mode=self.mmap.currentText(), reasoning=self.reasoning.currentText(),
            max_output=self.output.value(), temperature=self.temperature.value(),
            top_p=self.top_p.value(), top_k=self.top_k.value(),
            startup_timeout=self.start_timeout.value(), response_timeout=self.response_timeout.value(),
            hotkey_enabled=self.hotkey_enabled.isChecked(),
            hotkey_modifier=self.hotkey_modifier.currentText(),
            hotkey_key=self.hotkey_key.currentText(),
        )
