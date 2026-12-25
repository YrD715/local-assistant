"""Settings editor. Inference and research preferences are saved, not executed."""

from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from local_assistant.core.settings import Settings


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Local Assistant settings")
        self.resize(660, 480)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Model preferences apply when you load the model. Web research is a later phase. No model or website "
            "is opened by saving these settings."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        layout.addLayout(form)
        self.model = self._path(form, "GGUF model", settings.model_path, "GGUF (*.gguf)")
        self.projector = self._path(
            form, "Projector override (blank = auto)", settings.projector_path, "GGUF (*.gguf)"
        )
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
        self.web = self._combo(form, "Internet mode", ("offline", "automatic", "always", "deep"),
                               settings.web_mode)
        self.text_size = self._spin(form, "Text size", 9, 32, settings.text_size)
        self.advanced = QCheckBox()
        self.advanced.setChecked(settings.advanced)
        form.addRow("Advanced view preference", self.advanced)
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

    def value(self) -> Settings:
        return Settings(
            model_path=self.model.text(), projector_path=self.projector.text(),
            server_path=self.server.text(), hardware=self.hardware.currentText(),
            context_size=self.context.value(), threads=self.threads.value(),
            gpu_layers=self.gpu.value(), idle_minutes=self.idle.value(),
            web_mode=self.web.currentText(), advanced=self.advanced.isChecked(),
            text_size=self.text_size.value(), always_on_top=self.on_top.isChecked(),
        )
